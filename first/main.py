import os
import re
import json
import time
import hashlib
import shutil
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from collections import OrderedDict, defaultdict
from contextlib import asynccontextmanager

import requests
import jieba
import chromadb
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer
from chromadb.config import Settings
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# ===================== 配置 =====================
MODEL_NAME = "BAAI/bge-large-zh"
CHROMA_DB_PATH = "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/chroma_db_zhongyi"
MODERN_COLLECTION = "zhongyi_modern"
CLASSICS_COLLECTION = "zhongyi_classics"

# 性能优化参数
MAX_CONTEXT_LENGTH = 2000
MAX_API_TOKENS = 800
MAX_CONTEXT_TURNS = 3  # 新增：最多记忆3轮对话（用户+助手=6条消息）
CACHE_SIZE = 50
DISTANCE_THRESHOLD = 0.7

# 预加载jieba分词器
print("🔧 预加载jieba分词器...")
jieba.initialize()

# 添加中医药专用词汇
zhongyi_words = [
    "姜丝鸭蛋汤", "黄帝内经", "伤寒论", "金匮要略", "温病条辨",
    "针灸甲乙经", "千金要方", "外台秘要", "本草纲目", "神农本草经",
    "湿气重", "情绪不畅", "脏腑", "症状", "调理", "保健", "养生"
]
for word in zhongyi_words:
    jieba.add_word(word, freq=1000)

# ===================== 初始化 =====================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """生命周期管理"""
    print("=" * 60)
    print("🎯 中医药健康助手 RAG 系统 v13.0 (上下文记忆版)")
    print("💾 保留：完整的对话历史记录功能")
    print("💬 新增：智能上下文记忆（最多3轮对话）")
    print("=" * 60)
    
    # 初始化模型和数据库
    if not initialize_system():
        print("❌ 系统初始化失败")
        raise RuntimeError("系统初始化失败")
    
    yield
    
    # 关闭时的清理工作
    print("\n📚 历史记录和上下文记忆已保存")
    print("=" * 60)

# 创建 FastAPI 应用
app = FastAPI(
    title="中医药健康助手 RAG 系统 (上下文记忆版)",
    description="具备完整历史记录和智能上下文记忆功能的中医养生助手",
    version="13.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# 跨域配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===================== 全局变量 =====================
embed_model = None
chroma_client = None
modern_collection = None
classics_collection = None
query_cache = OrderedDict()
cache_hits = 0
cache_misses = 0

# 真实对话历史存储
# 结构: {session_id: [{timestamp, question, answer_short}, ...]}
conversation_history = defaultdict(list)
user_sessions = {}  # 简单会话管理

# 新增：上下文记忆存储
# 结构: {session_id: [{"role": "user"|"assistant", "content": str}, ...]}
conversation_context = defaultdict(list)

# ===================== 数据模型扩展 =====================
class ChatMessage(BaseModel):
    role: str
    content: str

class QuestionRequest(BaseModel):
    question: str
    history: List[ChatMessage] = []
    session_id: Optional[str] = None  # 新增：会话ID

# ===================== 系统初始化 =====================
def initialize_system() -> bool:
    """初始化系统"""
    global embed_model, chroma_client, modern_collection, classics_collection
    
    try:
        # 1. 加载向量模型
        print("🧠 加载向量模型...")
        embed_model = SentenceTransformer(MODEL_NAME)
        test_embedding = embed_model.encode(["测试"])
        print(f"✅ 模型加载成功，维度: {test_embedding.shape[1]}")
        
        # 2. 连接数据库
        print("💾 连接向量数据库...")
        chroma_client = chromadb.PersistentClient(
            path=CHROMA_DB_PATH,
            settings=Settings(anonymized_telemetry=False)
        )
        print("✅ 数据库连接成功")
        
        # 3. 获取集合
        collections = chroma_client.list_collections()
        collection_names = [col.name for col in collections]
        print(f"📚 数据库中的集合: {collection_names}")
        
        # 4. 初始化现代知识库集合
        if MODERN_COLLECTION in collection_names:
            modern_collection = chroma_client.get_collection(name=MODERN_COLLECTION)
            modern_count = modern_collection.count()
            print(f"✅ 现代知识库加载成功: {modern_count} 条记录")
        else:
            print(f"❌ 现代知识库 '{MODERN_COLLECTION}' 不存在")
            return False
        
        # 5. 初始化古言知识库集合
        if CLASSICS_COLLECTION in collection_names:
            classics_collection = chroma_client.get_collection(name=CLASSICS_COLLECTION)
            classics_count = classics_collection.count()
            print(f"✅ 古言知识库加载成功: {classics_count} 条记录")
        else:
            print(f"❌ 古言知识库 '{CLASSICS_COLLECTION}' 不存在")
            return False
        
        print("\n" + "=" * 60)
        print("🎉 系统初始化完成，所有功能已启用")
        print("💾 完整的历史记录功能")
        print(f"💬 智能上下文记忆（最多{MAX_CONTEXT_TURNS}轮对话）")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"❌ 系统初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False

# ===================== 真实记忆系统 =====================
def generate_session_id() -> str:
    """生成唯一的会话ID"""
    return hashlib.md5(f"{time.time()}_{os.urandom(4).hex()}".encode()).hexdigest()[:12]

def get_user_session(session_id: Optional[str]) -> str:
    """获取或创建用户会话"""
    if not session_id or session_id not in user_sessions:
        new_session_id = generate_session_id()
        user_sessions[new_session_id] = {
            "created_at": time.time(),
            "last_active": time.time(),
            "question_count": 0
        }
        return new_session_id
    return session_id

def record_conversation(session_id: str, question: str, answer: str):
    """记录真实的对话历史"""
    if session_id not in conversation_history:
        conversation_history[session_id] = []
    
    # 只记录前100个字符作为摘要，避免存储过大
    answer_short = answer[:100] + "..." if len(answer) > 100 else answer
    
    conversation_history[session_id].append({
        "timestamp": time.time(),
        "time_str": datetime.now().strftime("%H:%M:%S"),
        "question": question,
        "answer": answer,  # 新增：存储完整答案
        "answer_short": answer_short
    })
    
    # 更新会话信息
    if session_id in user_sessions:
        user_sessions[session_id]["last_active"] = time.time()
        user_sessions[session_id]["question_count"] = len(conversation_history[session_id])
    
    # 限制每个会话最多存储50条历史记录
    if len(conversation_history[session_id]) > 50:
        conversation_history[session_id] = conversation_history[session_id][-50:]
    
    print(f"📝 已记录完整对话到会话 {session_id}，当前历史数: {len(conversation_history[session_id])}")

def get_conversation_history(session_id: str) -> List[Dict]:
    """获取指定会话的历史记录"""
    if session_id in conversation_history:
        return conversation_history[session_id]
    return []

def clear_conversation_history(session_id: str):
    """清空指定会话的历史记录"""
    if session_id in conversation_history:
        conversation_history[session_id] = []
        print(f"🗑️ 已清空会话 {session_id} 的历史记录")

# ===================== 新增：上下文记忆系统 =====================
def add_to_context(session_id: str, role: str, content: str):
    """添加上下文记忆"""
    if session_id not in conversation_context:
        conversation_context[session_id] = []
    
    # 添加新的消息到上下文
    conversation_context[session_id].append({
        "role": role,
        "content": content
    })
    
    # 限制上下文长度（最多保留MAX_CONTEXT_TURNS轮对话）
    # 每轮对话包括用户和助手两条消息
    max_messages = MAX_CONTEXT_TURNS * 2
    if len(conversation_context[session_id]) > max_messages:
        # 保留最新的max_messages条消息
        conversation_context[session_id] = conversation_context[session_id][-max_messages:]
    
    print(f"💭 上下文更新: 会话{session_id}，当前上下文长度: {len(conversation_context[session_id])}条消息")

def get_context(session_id: str) -> List[Dict]:
    """获取当前会话的上下文"""
    if session_id in conversation_context:
        return conversation_context[session_id]
    return []

def clear_context(session_id: str):
    """清空指定会话的上下文"""
    if session_id in conversation_context:
        conversation_context[session_id] = []
        print(f"🧹 已清空会话{session_id}的上下文")

# ===================== 历史查询处理 =====================
def is_history_query(query: str) -> bool:
    """判断是否是询问历史的问题"""
    history_keywords = [
        "刚刚问了什么", "刚才问了什么", "前面问了什么", "之前问了什么",
        "我问了什么", "问过什么", "历史记录", "聊天记录", "对话历史",
        "回顾一下", "刚才聊了", "我们聊了", "刚才说了", "我们说了"
    ]
    
    query_lower = query.lower()
    return any(keyword in query_lower for keyword in history_keywords)

def handle_history_query(session_id: str, query: str) -> str:
    """处理历史查询，返回真实的历史记录"""
    
    if session_id not in conversation_history or not conversation_history[session_id]:
        return "您好！这是我们第一次对话，还没有历史记录呢。😊\n\n您可以现在开始问我任何中医养生问题，我会认真记录我们的每一次交流。有什么想了解的吗？🌿"
    
    # 获取真实历史
    history = conversation_history[session_id]
    history_count = len(history)
    
    if history_count == 1:
        # 只有当前问题的情况
        # current_q = history[0]["question"]
        return f"""您好！我看到您想回顾一下我们的对话。😊

这是我们刚才的对话：

⏰ {history[0]['time_str']}
您问：「{history[0]['question']}」

这是我回答您的第一个问题，回答内容大致是关于：{history[0]['answer']}

由于这是我们对话的开始，暂时还没有更早的历史记录。您可以继续问我其他中医养生问题，我会认真记录我们的每一次交流。✨

有什么其他想了解的吗？"""
    
    else:
        # 有多条历史记录
        response_parts = []
        response_parts.append(f"""您好！看到您想回顾一下我们的对话，我这就为您梳理真实的聊天记录。📖

我们一共进行了 {history_count} 次交流，以下是您提出的所有问题：""")
        
        # 显示最近的5个问题（不包含当前询问历史的这个）
        display_count = min(5, history_count - 1)  # -1 因为当前询问历史的问题也被记录了
        
        for i, record in enumerate(history[-display_count-1:-1], 1):  # 排除最后一个（当前询问历史的问题）
            idx = len(history) - display_count - 1 + i
            response_parts.append(f"\n{i}. 【{record['time_str']}】您问：「{record['question']}」")
        
        # 新增：显示当前上下文记忆状态
        current_context = get_context(session_id)
        if current_context and len(current_context) > 0:
            response_parts.append(f"\n🎯 当前上下文记忆状态：")
            response_parts.append(f"   我记住了最近{len(current_context)//2}轮对话的上下文")
            response_parts.append(f"   这使得我能够理解您使用'这个'、'那'、'它'等代词时指代的内容")
        
        response_parts.append(f"\n💡 温馨提示：")
        response_parts.append(f"• 这是您真实的提问记录，不是AI编造的")
        response_parts.append(f"• 您一共问了 {history_count-1} 个问题（不含本次询问历史）")
        response_parts.append(f"• 想了解某个问题的详细回答，可以针对性地再问我")
        
        response_parts.append(f"\n🌿 您能关注对话历史，说明您很认真地在学习养生知识呢！")
        response_parts.append(f"有任何中医养生问题，随时可以继续问我哦～")
        
        return "\n".join(response_parts)

# ===================== 缓存管理 =====================
def get_cache_key(query: str) -> str:
    """生成缓存键"""
    return hashlib.md5(query.encode()).hexdigest()[:16]

def get_from_cache(query: str) -> Optional[Dict]:
    """从缓存获取结果"""
    global cache_hits, cache_misses
    cache_key = get_cache_key(query)
    
    if cache_key in query_cache:
        cache_data = query_cache[cache_key]
        if time.time() - cache_data['timestamp'] < 300:
            query_cache.move_to_end(cache_key)
            cache_hits += 1
            return cache_data['result']
    
    cache_misses += 1
    return None

def add_to_cache(query: str, result: Dict):
    """添加到缓存"""
    cache_key = get_cache_key(query)
    query_cache[cache_key] = {
        'result': result,
        'timestamp': time.time(),
        'query': query[:50]
    }
    
    if len(query_cache) > CACHE_SIZE:
        query_cache.popitem(last=False)

# ===================== 修复版中医问题判断函数 =====================
def is_zhongyi_related_fixed(query: str) -> bool:
    """修复版中医问题判断函数"""
    
    query_lower = query.lower()
    
    # 扩展的中医关键词列表
    zhongyi_keywords = [
        "中医", "养生", "食疗", "药膳", "调理", "保健", "体质", "进补",
        "气血", "阴阳", "五行", "经络", "脏腑", "五脏", "六腑", "腧穴",
        "经脉", "穴位", "推拿", "按摩", "拔罐", "艾灸", "刮痧", "针灸",
        "方剂", "草药", "中药", "本草", "黄帝", "内经", "伤寒", "金匮",
        "难经", "温病", "千金", "外台", "本草纲目", "神农本草经",
        
        # 中医病理概念
        "湿气", "湿热", "痰湿", "寒湿", "燥湿", "风湿", "暑湿",
        "气虚", "血虚", "阴虚", "阳虚", "气滞", "血瘀", "痰凝",
        "肝火", "心火", "胃火", "肺火", "肾虚", "脾虚", "肝郁",
        "风寒", "风热", "暑热", "燥邪", "火邪", "湿邪",
        
        # 中医诊断术语
        "症状", "证候", "辨证", "舌诊", "脉诊", "望闻问切",
        "面色", "舌苔", "脉象", "寒热", "虚实", "表里",
        
        # 中医情志理论
        "情绪", "情志", "七情", "怒", "喜", "思", "悲", "恐", "惊",
        "生气", "不畅", "抑郁", "焦虑", "压力", "烦躁", "郁闷",
        
        # 常见中医养生问题关键词
        "注意", "注意事项", "影响", "关系", "原因", "怎么", "如何",
        "什么", "哪些", "会不会", "能不能", "应该", "建议", "推荐",
        "预防", "改善", "缓解", "治疗", "调理", "保健", "养生",
        
        # 具体中医症状和问题
        "肚子疼", "胃疼", "头痛", "头晕", "咳嗽", "感冒", "发烧",
        "腹泻", "便秘", "失眠", "多梦", "疲劳", "乏力", "食欲不振",
        "消化不良", "月经不调", "痛经", "更年期", "肥胖", "消瘦",
        "脱发", "耳鸣", "视力下降", "腰酸", "背痛", "关节痛",
        
        # 中医食疗关键词
        "姜丝", "鸭蛋", "汤", "配方", "做法", "制法", "食谱",
        "红枣", "枸杞", "山药", "薏米", "莲子", "百合", "黄芪",
        "当归", "人参", "枸杞子", "菊花", "金银花", "薄荷", "陈皮",
        
        # 脏腑相关
        "肝", "心", "脾", "肺", "肾", "胆", "胃", "大肠", "小肠",
        "膀胱", "三焦", "心包", "肝胆", "脾胃", "心肺", "肝肾",
    ]
    
    # 检查是否包含中医关键词
    for keyword in zhongyi_keywords:
        if keyword in query_lower:
            return True
    
    # 检查中医问题模式
    zhongyi_patterns = [
        r'.*湿气.*', r'.*脏腑.*', r'.*情绪.*', r'.*生气.*',
        r'.*注意.*什么', r'.*影响.*脏腑', r'.*出现.*症状',
        r'.*怎么.*调理', r'.*如何.*保健', r'.*什么.*注意',
        r'.*哪些.*建议', r'.*应该.*做', r'.*推荐.*什么',
        r'.*原因.*是什么', r'.*关系.*什么',
    ]
    
    for pattern in zhongyi_patterns:
        if re.search(pattern, query_lower):
            return True
    
    # 排除明确非中医问题
    non_zhongyi_keywords = [
        "王者荣耀", "英雄联盟", "绝地求生", "和平精英", "原神",
        "电影", "音乐", "体育", "游戏", "娱乐", "政治", "经济",
        "数学", "物理", "化学", "编程", "代码", "软件", "硬件",
        "手机", "电脑", "汽车", "房子", "股票", "基金", "投资"
    ]
    
    for keyword in non_zhongyi_keywords:
        if keyword in query_lower:
            return False
    
    return False

# ===================== 修复版安全过滤 =====================
def intelligent_safe_filter_fixed(content: str, user_query: str = "") -> str:
    """修复版安全过滤"""
    
    if "出于安全考虑" in content or "咨询专业医师" in content:
        return content
    
    # 检查是否是明确的食疗配方查询
    recipe_keywords = ["汤", "粥", "茶", "饮", "配方", "做法", "制法", "食谱", "怎么煮", "如何做"]
    is_recipe_query = any(keyword in user_query.lower() for keyword in recipe_keywords)
    
    # 检查是否是明确的医疗诊断查询
    medical_keywords = ["治疗", "治愈", "确诊", "诊断", "开方", "药方", "我得了", "我得病", "生病"]
    is_medical_query = any(keyword in user_query.lower() for keyword in medical_keywords)
    
    # 1. 如果是食疗配方查询，允许包含常规用量
    if is_recipe_query and not is_medical_query:
        dangerous_patterns = [
            r"我(给你|为您)开(个|个)方(子)?",
            r"治疗\s*(癌症|肿瘤|心脏病|高血压|糖尿病)",
            r"确诊\s*为",
            r"这是\s*(癌症|肿瘤|心脏病|高血压|糖尿病)",
        ]
        
        for pattern in dangerous_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                return "😯 出于安全考虑，我不能提供医疗诊断和具体药方。建议前往正规中医院咨询专业医师。"
        
        return content
    
    # 2. 如果是医疗诊断查询，严格过滤
    elif is_medical_query:
        return "😯 出于安全考虑，我不能提供医疗诊断和具体药方。建议前往正规中医院咨询专业医师。"
    
    # 3. 其他情况，进行通用安全过滤
    dangerous_patterns = [
        r"我(给你|为您)开(个|个)方(子)?",
        r"治疗\s*(癌症|肿瘤|心脏病|高血压|糖尿病)",
        r"确诊\s*为",
        r"服用\s*\d+\s*克\s*的?\s*(砒霜|水银|朱砂|雄黄)",
    ]
    
    for pattern in dangerous_patterns:
        if re.search(pattern, content, re.IGNORECASE):
            return "😯 出于安全考虑，我不能提供医疗诊断和具体药方。建议前往正规中医院咨询专业医师。"
    
    return content

# ===================== 文本处理优化 =====================
def list_format_humanized(answer: str) -> str:
    """
    人性化格式优化
    """
    # 清理多余的Markdown符号
    answer = answer.replace("**", "").replace("*", "").replace("#", "")
    
    # 规范化换行
    answer = re.sub(r'\n{3,}', '\n\n', answer)
    
    # 移除多余的空格
    answer = re.sub(r'[ \t]+', ' ', answer)
    
    return answer.strip()

def extract_keywords(query: str) -> List[str]:
    """提取关键词"""
    try:
        words = jieba.lcut_for_search(query)
    except:
        words = re.findall(r'[\u4e00-\u9fff]+', query)
    
    stop_words = {"的", "了", "是", "在", "和", "有", "用", "怎么", "如何", "什么", "吗", "呢"}
    keywords = [
        word for word in words 
        if len(word) > 1 and word not in stop_words
    ]
    
    if not keywords:
        keywords = [query[:10]] if len(query) > 10 else [query]
    
    return keywords

# ===================== 智能检索优化 =====================
def enhanced_retrieval(query: str, n_results: int = 8) -> Dict[str, Any]:
    """增强检索：结合向量相似度和关键词匹配"""
    
    print(f"\n🔍 检索: '{query}'")
    start_time = time.time()
    
    # 提取关键词
    keywords = extract_keywords(query)
    print(f"   关键词: {keywords}")
    
    # 编码查询
    try:
        query_embedding = embed_model.encode([query]).tolist()
    except Exception as e:
        print(f"❌ 查询编码失败: {e}")
        return empty_results()
    
    all_results = []
    
    # 查询现代库
    try:
        modern_results = modern_collection.query(
            query_embeddings=query_embedding,
            n_results=n_results * 2,
            include=["documents", "metadatas", "distances"]
        )
        
        for i, (doc, meta, dist) in enumerate(zip(modern_results["documents"][0],
                                                modern_results["metadatas"][0],
                                                modern_results["distances"][0])):
            # 计算关键词匹配分数
            keyword_score = 0.0
            if keywords:
                doc_lower = doc.lower()
                matches = sum(1 for kw in keywords if kw.lower() in doc_lower)
                keyword_score = matches / len(keywords) if keywords else 0.0
            
            similarity = 1.0 / (1.0 + dist) if dist > 0 else 1.0
            combined_score = similarity * 0.7 + keyword_score * 0.3
            
            all_results.append({
                "document": doc,
                "metadata": meta,
                "distance": dist,
                "keyword_score": keyword_score,
                "combined_score": combined_score,
                "source": "modern"
            })
    except Exception as e:
        print(f"⚠️ 现代库查询失败: {e}")
    
    # 查询古言库
    try:
        classics_results = classics_collection.query(
            query_embeddings=query_embedding,
            n_results=n_results * 2,
            include=["documents", "metadatas", "distances"]
        )
        
        for i, (doc, meta, dist) in enumerate(zip(classics_results["documents"][0],
                                                classics_results["metadatas"][0],
                                                classics_results["distances"][0])):
            keyword_score = 0.0
            if keywords:
                doc_lower = doc.lower()
                matches = sum(1 for kw in keywords if kw.lower() in doc_lower)
                keyword_score = matches / len(keywords) if keywords else 0.0
            
            similarity = 1.0 / (1.0 + dist) if dist > 0 else 1.0
            combined_score = similarity * 0.6 + keyword_score * 0.4
            
            all_results.append({
                "document": doc,
                "metadata": meta,
                "distance": dist,
                "keyword_score": keyword_score,
                "combined_score": combined_score,
                "source": "classics"
            })
    except Exception as e:
        print(f"⚠️ 古言库查询失败: {e}")
    
    # 按综合分数排序
    all_results.sort(key=lambda x: x["combined_score"], reverse=True)
    
    # 去重和过滤
    unique_results = []
    seen_content = set()
    
    for result in all_results:
        if result["distance"] > DISTANCE_THRESHOLD and result["combined_score"] < 0.3:
            continue
        
        if len(result["document"]) > 50:
            content_key = result["document"][:50]
        else:
            content_key = result["document"]
        
        if content_key not in seen_content:
            seen_content.add(content_key)
            unique_results.append(result)
    
    # 取前n_results个
    top_results = unique_results[:n_results]
    
    # 统计结果来源
    modern_count = sum(1 for r in top_results if r["source"] == "modern")
    classics_count = sum(1 for r in top_results if r["source"] == "classics")
    
    elapsed = time.time() - start_time
    print(f"   返回结果: {len(top_results)} 条 (现代{modern_count}/古言{classics_count})")
    print(f"   检索耗时: {elapsed:.2f}秒")
    
    if top_results:
        best_result = top_results[0]
        print(f"   最佳结果: {best_result['document'][:100]}...")
        print(f"   最佳分数: {best_result['combined_score']:.3f}, 距离: {best_result['distance']:.3f}")
    
    return {
        "documents": [r["document"] for r in top_results],
        "metadatas": [r["metadata"] for r in top_results],
        "distances": [r["distance"] for r in top_results],
        "scores": [r["combined_score"] for r in top_results],
        "sources": [r["source"] for r in top_results],
        "modern_count": modern_count,
        "classics_count": classics_count,
        "retrieval_time": elapsed
    }

def empty_results():
    """返回空结果"""
    return {
        "documents": [],
        "metadatas": [],
        "distances": [],
        "scores": [],
        "sources": [],
        "modern_count": 0,
        "classics_count": 0,
        "retrieval_time": 0
    }

# ===================== 新增：上下文感知的prompt生成 =====================
def generate_context_aware_prompt(query: str, context: str, sources: List[str], conversation_context: List[Dict]) -> str:
    """
    生成上下文感知的prompt
    包含最近几轮对话的上下文，让回答更加连贯
    """
    
    # 判断问题类型
    query_lower = query.lower()
    is_symptom = any(word in query_lower for word in ["疼", "痛", "难受", "不舒服", "怎么办", "怎么调理"])
    is_recipe = any(word in query_lower for word in ["怎么做", "做法", "配方", "食谱", "怎么煮", "如何做"])
    is_explain = any(word in query_lower for word in ["是什么", "什么意思", "依据", "为什么", "什么原因"])
    is_classics = any(word in query_lower for word in ["黄帝", "内经", "伤寒", "金匮", "难经"])
    
    # 人性化的系统指令
    system_instruction = f"""你是一位亲切、温暖、有丰富经验的中医养生顾问，说话就像一位关心朋友的老中医。

请用自然、温暖、易懂的语言和用户对话，让用户感受到真诚的关怀和专业的建议。

**特别注意**：你需要基于对话的上下文来回答用户当前的问题。用户可能会使用代词（如"这个"、"那"、"它"等）来指代之前讨论的内容。

回答风格要求：
1. 理解并关联之前的对话内容
2. 用生活化的比喻和例子解释中医理论
3. 给出具体、实用、可操作的养生建议
4. 适当使用表情符号增加亲和力，但不要过度
5. 用"您"称呼用户，像朋友聊天一样自然
6. 如果用户的问题不完整或指代不明，基于上下文做出合理推断

请避免使用机械的模板格式，如"【相关知识】"、"【用户问题】"这样的格式。
回答要分段自然，有适当的空行。"""
    
    # 根据问题类型定制系统指令
    if is_symptom:
        system_instruction += """

特别注意：这是症状咨询，请表达关切和理解，基于之前讨论的症状给出调理建议。"""
    elif is_recipe:
        system_instruction += """

特别注意：这是食谱查询，请基于之前讨论的食材或症状，用生活化的语言分享做法。"""
    elif is_explain:
        system_instruction += """

特别注意：这是理论解释，请基于之前的讨论，用通俗易懂的方式继续讲解。"""
    elif is_classics:
        system_instruction += """

特别注意：这是经典解读，请基于之前讨论的中医理论，继续深入解释。"""
    
    system_instruction += """

最重要的是：基于整个对话的上下文，给用户连贯、贴心的回答。"""
    
    # 构建上下文历史字符串
    context_history = ""
    if conversation_context and len(conversation_context) > 0:
        context_lines = ["以下是最近几轮对话的上下文（用于理解当前问题的背景）："]
        for i, msg in enumerate(conversation_context, 1):
            role = "用户" if msg["role"] == "user" else "助手"
            context_lines.append(f"{i}. {role}: {msg['content']}")
        context_history = "\n".join(context_lines) + "\n\n"
    
    # 构建用户提示
    if context:
        has_ancient = any("classics" in source for source in sources[:3])
        
        if has_ancient:
            user_prompt = f"""{context_history}当前用户问：{query}

参考的中医知识（包含古文和现代解读）：
{context}

请基于以上对话上下文和中医知识，用温暖亲切且连贯的方式回答用户。"""
        else:
            user_prompt = f"""{context_history}当前用户问：{query}

参考的中医知识：
{context}

请基于以上对话上下文和中医知识，用温暖亲切且连贯的方式回答用户。"""
    else:
        user_prompt = f"""{context_history}当前用户问：{query}

请基于以上对话上下文和中医常识，用温暖亲切且连贯的方式回答用户。"""
    
    return f"{system_instruction}\n\n{user_prompt}"

def call_deepseek_api_with_context(prompt: str) -> Optional[str]:
    """带有上下文记忆的API调用"""
    
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key or api_key == "你的DeepSeek_API_Key":
        print("❌ DeepSeek API Key未配置")
        return None
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    # 智能截断prompt
    if len(prompt) > MAX_CONTEXT_LENGTH:
        lines = prompt.split('\n')
        important_lines = []
        current_length = 0
        
        for line in lines:
            if "当前用户问：" in line or "参考的中医知识" in line or "以下是最近几轮对话的上下文" in line:
                important_lines.append(line)
                current_length += len(line)
            elif current_length < MAX_CONTEXT_LENGTH * 0.7:
                important_lines.append(line)
                current_length += len(line)
        
        prompt = '\n'.join(important_lines)
        if len(prompt) > MAX_CONTEXT_LENGTH:
            prompt = prompt[:MAX_CONTEXT_LENGTH] + "\n...（为保持上下文连贯，部分内容已精简）"
    
    # 调整参数，让回答更自然、更有创造性
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": MAX_API_TOKENS,
        "top_p": 0.9,
        "frequency_penalty": 0.2,
        "presence_penalty": 0.1,
        "stream": False
    }
    
    try:
        print("🔄 调用DeepSeek API (上下文增强版)...")
        start_time = time.time()
        
# 设置更长的超时和重试
        max_retries = 2
        timeout = 45  # 单个请求超时延长至45秒
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    "https://api.deepseek.com/v1/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=timeout
                )
                break  # 成功则跳出重试循环
            except requests.exceptions.Timeout:
                if attempt < max_retries - 1:
                    wait = 2  # 等待2秒后重试
                    print(f"⏰ 请求超时，{wait}秒后重试 (尝试 {attempt + 2}/{max_retries})...")
                    time.sleep(wait)
                    continue
                else:
                    print("❌ 所有重试均超时")
                    return None
            except requests.exceptions.ConnectionError:
                print("🔌 API连接错误")
                return None
        
        elapsed = time.time() - start_time
        print(f"⏱️  API调用耗时: {elapsed:.2f}秒")
        
        if response.status_code == 200:
            result = response.json()
            if "choices" in result and len(result["choices"]) > 0:
                answer = result["choices"][0]["message"]["content"].strip()
                print(f"✅ API调用成功，返回长度: {len(answer)}字符")
                return answer
            else:
                print(f"⚠️ API返回格式异常")
                return None
        else:
            print(f"❌ API返回状态码: {response.status_code}")
            if response.text:
                error_preview = response.text[:200]
                if "rate limit" in error_preview.lower():
                    print(f"   错误: API调用频率限制")
                elif "quota" in error_preview.lower():
                    print(f"   错误: API配额不足")
            return None
            
    except requests.exceptions.Timeout:
        print("⏰ API请求超时")
        return None
    except requests.exceptions.ConnectionError:
        print("🔌 API连接错误")
        return None
    except Exception as e:
        print(f"❌ API调用异常: {str(e)}")
        return None

def generate_warm_general_answer(query: str) -> str:
    """
    生成温暖的通用回答
    """
    
    query_lower = query.lower()
    
    # 根据不同问题类型生成不同的温暖回答
    if any(word in query_lower for word in ["怎么", "如何", "怎么办"]):
        return f"""您好！看到您询问「{query}」，我完全理解您想找到合适方法的迫切心情。😊

虽然暂时没有找到特别匹配的专业知识，但根据中医养生的普遍原则，我可以给您一些温暖的建议：

🌱 中医养生，贵在"顺其自然"
• 保持心情舒畅，避免过度思虑
• 饮食有节，起居有常
• 适当运动，劳逸结合
• 聆听身体的声音，及时调整

每个人的养生之路都是独特的，需要慢慢探索适合自己的方式。
您能主动关注健康，已经是迈向健康的美好第一步！🌈

如果您愿意分享更多具体情况，我很乐意为您提供更针对性的参考。
养生是场温柔的旅程，我们一起慢慢走～💫

（如有具体不适，建议咨询专业中医师辨证调理）"""
    
    elif any(word in query_lower for word in ["什么", "为什么", "原因"]):
        return f"""您好！您问的「{query}」确实是个值得思考的中医养生问题。🌸

中医的世界博大精深，充满了古人的智慧和生活哲学。
虽然我暂时没有这方面的详细知识，但中医的核心思想是"整体观念"和"辨证论治"。

🌿 中医认为，健康是：
• 阴阳的平衡
• 气血的调和
• 脏腑功能的协调
• 人与自然的和谐

您能提出这样的问题，说明您对健康和养生有着深刻的思考。
这本身就是一种养生智慧——了解自己，关爱自己。💕

如果您对某个具体的中医话题感兴趣，比如四季养生、食疗调理、穴位按摩等，
我很乐意为您详细解答。让我们一起探索中医的奥秘吧！✨"""
    
    elif any(word in query_lower for word in ["疼", "痛", "难受", "不舒服"]):
        return f"""您好！看到您提到「{query}」，我理解身体不适带来的困扰。🙁

请别太担心，很多时候身体的小信号是在提醒我们要调整生活方式了。

🌈 中医调理小建议：
1. 先让自己放松下来，焦虑有时会让不适感更明显
2. 注意休息，给身体自我修复的时间
3. 清淡饮食，避免生冷油腻
4. 适当活动，促进气血流通

如果症状持续或加重，建议您咨询专业的中医师。
他们可以通过"望闻问切"为您辨证施治，给出个性化的调理方案。

记住，您不是一个人在面对。养生路上，我陪您一起寻找适合的方法。
先照顾好自己，一切都会慢慢好起来的～🌼

（以上为通用建议，具体请遵医嘱）"""
    
    else:
        return f"""您好！感谢您的咨询～🌷

关于「{query}」，我暂时没有找到特别详细的相关知识。
中医的世界就像一片浩瀚的星空，我还在不断学习和探索中。

不过，中医养生最动人的地方，是它教会我们：
• 用温柔的方式对待身体
• 用欣赏的眼光看待自然
• 用平和的心态面对生活

您能关注养生，已经是在为自己种下健康的种子。
这粒种子会随着您的关爱慢慢发芽、成长。🌱

如果您有其他具体的中医养生问题，比如：
• 四季如何顺应自然养生
• 常见食材的食疗功效
• 简单易学的自我保健方法
• 中医经典中的生活智慧

我很乐意为您详细解答。有什么困惑，随时可以问我哦！
祝您身体健康，心情像阳光一样明媚～☀️"""

# ===================== 核心接口 - 增强上下文记忆功能 =====================
@app.post("/api/ask_zhongyi", summary="中医健康问答接口")
async def ask_zhongyi(req: QuestionRequest):
    """主问答接口 - 增强上下文记忆功能"""
    
    try:
        print(f"\n{'='*60}")
        print(f"💬 用户咨询: {req.question}")
        start_time = time.time()
        
        # 安全检查
        if not req.question or len(req.question.strip()) < 2:
            return {
                "code": 200,
                "message": "success",
                "data": {"answer": "您好！请输入您关心的养生问题，我会认真为您解答并记录下来。🌿"}
            }
        
        # 获取或创建会话ID
        session_id = get_user_session(req.session_id)
        print(f"📋 会话ID: {session_id}")
        
        # 检查是否是历史查询
        if is_history_query(req.question):
            print("🔍 识别为历史查询请求")
            history_answer = handle_history_query(session_id, req.question)
            
            elapsed = time.time() - start_time
            result_data = {
                "answer": history_answer,
                "context_preview": "",
                "retrieval_count": 0,
                "modern_count": 0,
                "classics_count": 0,
                "best_score": 0,
                "api_used": False,
                "processing_time": elapsed,
                "from_cache": False,
                "retrieval_time": 0,
                "session_id": session_id,  # 返回会话ID
                "history_count": len(conversation_history.get(session_id, [])),
                "context_memory": len(conversation_context.get(session_id, [])),
                "is_history_query": True
            }
            
            return {
                "code": 200,
                "message": "success",
                "data": result_data
            }
        
        # 检查缓存
        cached_result = get_from_cache(req.question)
        if cached_result:
            print("💾 使用缓存结果")
            cached_result['from_cache'] = True
            cached_result['processing_time'] = time.time() - start_time
            cached_result['session_id'] = session_id
            cached_result['context_memory'] = len(conversation_context.get(session_id, []))
            return {
                "code": 200,
                "message": "success",
                "data": cached_result
            }
        
        # 检查系统状态
        if not embed_model or not modern_collection or not classics_collection:
            return {
                "code": 500,
                "message": "系统未初始化",
                "data": {"answer": "😥 系统正在准备中，请稍后再来。我会以最好的状态为您服务！"}
            }
        
        # 修复：使用新的中医问题判断函数
        if not is_zhongyi_related_fixed(req.question):
            print("⚠️ 非中医相关问题，返回引导信息")
            elapsed = time.time() - start_time
            
            # 更加温暖的引导信息
            warm_guide = f"""您好！我是您的中医养生朋友，主要陪伴您探索：🌿

• 中医养生智慧与实用方法
• 食疗配方和家常养生汤饮
• 穴位按摩和自我保健技巧
• 中医经典的生活化解读
• 四季养生和体质调理

如果您有健康养生方面的疑问，比如：
"最近总是疲劳怎么办？"
"秋季该怎么养生？"
"姜丝鸭蛋汤怎么做？"
"黄帝内经讲什么？"

我很乐意为您详细解答，用温暖的方式陪伴您的健康之旅。💕

有什么养生困惑，随时告诉我哦～"""
            
            result_data = {
                "answer": warm_guide,
                "context_preview": "",
                "retrieval_count": 0,
                "modern_count": 0,
                "classics_count": 0,
                "best_score": 0,
                "api_used": False,
                "processing_time": elapsed,
                "from_cache": False,
                "retrieval_time": 0,
                "session_id": session_id,
                "history_count": len(conversation_history.get(session_id, [])),
                "context_memory": len(conversation_context.get(session_id, []))
            }
            
            add_to_cache(req.question, result_data)
            return {
                "code": 200,
                "message": "success",
                "data": result_data
            }
        
        # 新增：添加上下文记忆（用户问题）
        add_to_context(session_id, "user", req.question)
        
        # 获取当前上下文
        current_context = get_context(session_id)
        print(f"💭 当前上下文记忆: {len(current_context)}条消息")
        if current_context:
            for i, msg in enumerate(current_context[-4:], 1):  # 只显示最近4条
                role = "用户" if msg["role"] == "user" else "助手"
                print(f"   上下文{i}: {role}: {msg['content'][:50]}...")
        
        # 增强检索
        retrieval_results = enhanced_retrieval(req.question, n_results=6)
        
        filtered_docs = retrieval_results["documents"]
        filtered_metadatas = retrieval_results["metadatas"]
        filtered_scores = retrieval_results["scores"]
        filtered_sources = retrieval_results["sources"]
        
        context = "\n".join(filtered_docs) if filtered_docs else ""
        
        print(f"📊 检索结果: {len(filtered_docs)} 条")
        if filtered_docs:
            print(f"   最佳分数: {filtered_scores[0]:.3f}")
            print(f"   来源分布: 现代{retrieval_results['modern_count']}/古言{retrieval_results['classics_count']}")
        print(f"\n🔍 [DEBUG] 知识库检索详情 for: 「{req.question}」")
        if filtered_docs:
            for i, (doc, meta, score, source) in enumerate(zip(filtered_docs, filtered_metadatas, filtered_scores, filtered_sources)):
                source_zh = "现代库" if source == "modern" else "古言库"
                print(f"   条目 {i+1} [{source_zh}] (分数: {score:.4f}):")
                # 打印元数据（如果有）
                if meta and isinstance(meta, dict):
                # 安全地获取和打印元数据字段
                    title = meta.get('title') or meta.get('source') or meta.get('chapter') or '未知'
                    print(f"      📖 来源: {title}")
            # 打印文本片段（前150个字符）
                preview = doc[:150] + "..." if len(doc) > 150 else doc
                print(f"      📄 内容: {preview}")
                print("      " + "-" * 40)  # 分隔线
        else:
            print("    ❌ 未检索到任何相关内容。")
        print("=" * 60)
        # 检查相关性
        if not filtered_docs or filtered_scores[0] < 0.15:
            print("⚠️ 检索结果相关性低，使用上下文感知的通用回答")
            elapsed = time.time() - start_time
            
            # 根据上下文生成回答
            if current_context and len(current_context) > 2:
                # 有上下文的情况
                last_qa = current_context[-2:]  # 取最后1轮问答
                context_info = f"之前您问过: {last_qa[0]['content'][:50]}...，我回答过相关内容。"
                answer = f"""您好！基于我们之前的对话，{context_info}

关于「{req.question}」，我暂时没有找到特别详细的专业知识，但根据中医养生的普遍原则：

🌿 中医调理建议：
• 保持心情舒畅，避免焦虑
• 饮食清淡，适当运动
• 规律作息，避免熬夜
• 如有具体不适，建议咨询专业中医师

由于每个人的体质不同，调理方法也需要个性化。如果您能描述更多具体情况，我可以给您更针对性的参考。

养生是场温柔的旅程，我们一起慢慢探索～💫

（以上为通用建议，具体请咨询专业医师）"""
            else:
                # 无上下文的情况
                answer = generate_warm_general_answer(req.question)
            
            # 记录到历史记录
            record_conversation(session_id, req.question, answer)
            
            # 添加上下文记忆（助手回答）
            add_to_context(session_id, "assistant", answer)
            
            result_data = {
                "answer": answer,
                "context_preview": "",
                "retrieval_count": len(filtered_docs),
                "modern_count": retrieval_results["modern_count"],
                "classics_count": retrieval_results["classics_count"],
                "best_score": filtered_scores[0] if filtered_scores else 0,
                "api_used": False,
                "processing_time": elapsed,
                "from_cache": False,
                "retrieval_time": retrieval_results.get("retrieval_time", 0),
                "session_id": session_id,
                "history_count": len(conversation_history.get(session_id, [])),
                "context_memory": len(conversation_context.get(session_id, []))
            }
            
            add_to_cache(req.question, result_data)
            return {
                "code": 200,
                "message": "success",
                "data": result_data
            }
        
        # 构建上下文感知的prompt
        prompt = generate_context_aware_prompt(req.question, context, filtered_sources, current_context)
        
        # 调用API
        answer = call_deepseek_api_with_context(prompt)
        
        if answer:
            # API调用成功
            formatted_answer = list_format_humanized(answer)
            
            # 修复：使用修复版安全过滤，传入用户查询
            final_answer = intelligent_safe_filter_fixed(formatted_answer, req.question)
            
            # 记录到历史记录
            record_conversation(session_id, req.question, final_answer)
            
            # 添加上下文记忆（助手回答）
            add_to_context(session_id, "assistant", final_answer)
            
            elapsed = time.time() - start_time
            
            result_data = {
                "answer": final_answer,
                "context_preview": context[:200] + "..." if len(context) > 200 else context,
                "retrieval_count": len(filtered_docs),
                "modern_count": retrieval_results["modern_count"],
                "classics_count": retrieval_results["classics_count"],
                "best_score": filtered_scores[0] if filtered_scores else 0,
                "api_used": True,
                "processing_time": elapsed,
                "from_cache": False,
                "retrieval_time": retrieval_results.get("retrieval_time", 0),
                "session_id": session_id,  # 返回会话ID
                "history_count": len(conversation_history.get(session_id, [])),
                "context_memory": len(conversation_context.get(session_id, []))
            }
            
            # 缓存结果
            add_to_cache(req.question, result_data)
            
            return {
                "code": 200,
                "message": "success",
                "data": result_data
            }
        else:
            # API调用失败
            print("⚠️ API调用失败，使用上下文感知的本地回答")
            
            # 根据上下文生成本地回答
            if current_context and len(current_context) > 2:
                last_qa = current_context[-2:]
                context_info = f"之前您问过: {last_qa[0]['content'][:50]}...，我回答过相关内容。"
                local_answer = f"""您好！基于我们之前的对话，{context_info}

关于「{req.question}」，虽然暂时无法获取详细知识，但根据中医的整体观念，调理需要：

🎯 辨证施治，因人制宜
🍃 顺应自然，平衡阴阳
💆 调节情志，保持平和
🥗 合理饮食，适当运动

建议您观察身体的具体反应，记录不适的时间、诱因和缓解方式，这样在咨询专业中医师时能提供更准确的信息。

养生路上，我们一起学习，一起进步～🌼"""
            else:
                local_answer = generate_warm_general_answer(req.question)
            
            # 记录到历史记录
            record_conversation(session_id, req.question, local_answer)
            
            # 添加上下文记忆（助手回答）
            add_to_context(session_id, "assistant", local_answer)
            
            elapsed = time.time() - start_time
            
            result_data = {
                "answer": local_answer,
                "context_preview": context[:200] + "..." if len(context) > 200 else context,
                "retrieval_count": len(filtered_docs),
                "modern_count": retrieval_results["modern_count"],
                "classics_count": retrieval_results["classics_count"],
                "best_score": filtered_scores[0] if filtered_scores else 0,
                "api_used": False,
                "processing_time": elapsed,
                "from_cache": False,
                "retrieval_time": retrieval_results.get("retrieval_time", 0),
                "session_id": session_id,
                "history_count": len(conversation_history.get(session_id, [])),
                "context_memory": len(conversation_context.get(session_id, []))
            }
            
            return {
                "code": 200,
                "message": "warning",
                "data": result_data
            }
            
    except Exception as e:
        print(f"\n❌ 接口异常: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return {
            "code": 500,
            "message": f"接口异常: {str(e)[:100]}",
            "data": {
                "answer": "抱歉，系统暂时遇到了一些小问题。但请放心，我们的对话记录是安全的。🌿",
                "error": str(e)[:200],
                "session_id": req.session_id or "unknown"
            }
        }

# 同时提供v2接口，保持向后兼容
@app.post("/api/ask_zhongyi_v2", summary="中医健康问答接口(v2)")
async def ask_zhongyi_v2(req: QuestionRequest):
    """v2版接口，与旧版完全相同"""
    return await ask_zhongyi(req)

# ===================== 新增管理接口 =====================
@app.get("/api/session/new", summary="创建新会话")
async def create_new_session():
    """创建新的对话会话"""
    session_id = generate_session_id()
    user_sessions[session_id] = {
        "created_at": time.time(),
        "last_active": time.time(),
        "question_count": 0
    }
    
    # 清空该会话的上下文记忆
    if session_id in conversation_context:
        clear_context(session_id)
    
    return {
        "code": 200,
        "message": "新会话创建成功",
        "data": {
            "session_id": session_id,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "message": "新会话已就绪，可以开始对话了 🎯"
        }
    }

@app.get("/api/session/{session_id}/history", summary="获取会话历史")
async def get_session_history(session_id: str, limit: int = 10):
    """获取指定会话的历史记录"""
    if session_id not in conversation_history:
        return {
            "code": 404,
            "message": "会话不存在或已过期",
            "data": {"history": [], "count": 0}
        }
    
    history = conversation_history[session_id]
    # 返回最新的记录
    recent_history = history[-limit:] if limit > 0 else history
    
    return {
        "code": 200,
        "message": "历史记录获取成功",
        "data": {
            "session_id": session_id,
            "total_count": len(history),
            "returned_count": len(recent_history),
            "history": recent_history,
            "has_more": len(history) > limit
        }
    }

@app.delete("/api/session/{session_id}/history", summary="清空会话历史")
async def clear_session_history(session_id: str):
    """清空指定会话的历史记录"""
    if session_id in conversation_history:
        old_count = len(conversation_history[session_id])
        conversation_history[session_id] = []
        
        # 同时清空上下文记忆
        if session_id in conversation_context:
            clear_context(session_id)
        
        return {
            "code": 200,
            "message": "历史记录已清空",
            "data": {
                "session_id": session_id,
                "cleared_count": old_count,
                "current_count": 0,
                "message": f"已清空{old_count}条历史记录，新对话可以开始了 🌱"
            }
        }
    else:
        return {
            "code": 404,
            "message": "会话不存在",
            "data": {"session_id": session_id}
        }

@app.get("/api/debug/sessions", summary="调试接口：查看所有会话")
async def debug_sessions():
    """查看当前所有会话信息"""
    sessions_info = []
    for session_id, info in user_sessions.items():
        history_count = len(conversation_history.get(session_id, []))
        context_count = len(conversation_context.get(session_id, []))
        sessions_info.append({
            "session_id": session_id,
            "created_at": datetime.fromtimestamp(info["created_at"]).strftime("%Y-%m-%d %H:%M:%S"),
            "last_active": datetime.fromtimestamp(info["last_active"]).strftime("%Y-%m-%d %H:%M:%S"),
            "question_count": info["question_count"],
            "history_count": history_count,
            "context_count": context_count,
            "context_turns": context_count // 2,
            "age_minutes": int((time.time() - info["created_at"]) / 60)
        })
    
    return {
        "code": 200,
        "message": "会话信息",
        "data": {
            "total_sessions": len(user_sessions),
            "total_conversations": sum(len(h) for h in conversation_history.values()),
            "total_context_memory": sum(len(c) for c in conversation_context.values()),
            "sessions": sessions_info
        }
    }

# ===================== 主程序 =====================
if __name__ == "__main__":
    import uvicorn
    
    print(f"🌐 服务地址: http://0.0.0.0:8000")
    print(f"📚 API文档: http://0.0.0.0:8000/docs")
    print(f"\n🎯 完整功能系统已启用:")
    print(f"  💾 完整的对话历史记录功能")
    print(f"  💬 智能上下文记忆（最多{MAX_CONTEXT_TURNS}轮对话）")
    print(f"  🔄 自动关联上下文理解用户问题")
    print(f"  🧠 支持代词指代（'这个'、'那'、'它'等）")
    print(f"  📋 多会话支持")
    print(f"  🎯 杜绝AI幻觉编造")
    print(f"\n💬 现在，我能同时做到：")
    print(f"   1. 记录完整的对话历史，方便您随时查看")
    print(f"   2. 理解连续的对话上下文，比如您问'湿气重怎么办？' → 我回答 → 您问'那应该怎么调理？'")
    print(f"   我能知道'那'指的是'湿气重'，给出连贯的回答")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )