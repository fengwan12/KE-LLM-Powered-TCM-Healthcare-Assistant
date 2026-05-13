import os
import re
import json
import numpy as np
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings
from tqdm import tqdm
import hashlib

# ===================== 配置区 =====================
# 现代资料文件夹（所有标准、规范、术语）
MODERN_FOLDER = r"D:\AAA作业\毕业论文\系统\中医健康助手\data\processed"
# 古言资料文件夹（《黄帝内经》等）
CLASSICS_FOLDER = r"D:\AAA作业\毕业论文\系统\中医健康助手\data\classics"
# 向量库路径
CHROMA_DB_PATH = "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/chroma_db_zhongyi"
# 向量模型
MODEL_NAME = "BAAI/bge-large-zh"

# 两个独立的集合名
MODERN_COLLECTION = "zhongyi_modern"
CLASSICS_COLLECTION = "zhongyi_classics"

# ===================== 初始化工具 =====================
print("🔄 正在加载向量模型...")
try:
    embed_model = SentenceTransformer(MODEL_NAME)
    print(f"✅ 向量模型加载完成: {MODEL_NAME}")
    print(f"🔢 向量维度: {embed_model.encode(['测试']).shape[1]}")
except Exception as e:
    print(f"❌ 模型加载失败: {e}")
    # 尝试备用模型
    print("🔄 尝试加载备用模型...")
    embed_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    print("✅ 备用模型加载成功")

print("🔄 正在连接向量数据库...")
try:
    chroma_client = chromadb.PersistentClient(
        path=CHROMA_DB_PATH,
        settings=Settings(anonymized_telemetry=False)
    )
    print(f"✅ 向量数据库连接成功: {CHROMA_DB_PATH}")
except Exception as e:
    print(f"❌ 数据库连接失败: {e}")
    exit()

# ===================== 判断文本类型 =====================
def detect_text_type(text: str) -> str:
    """判断文本是现代文还是古文"""
    text_sample = text[:500] if len(text) > 500 else text
    
    # 古文特征
    ancient_keywords = ["曰", "云", "谓", "乃", "之", "乎", "矣", "也", "哉", "邪", 
                       "黄帝", "岐伯", "素问", "灵枢", "伤寒", "金匮", "难经",
                       "五脏", "六腑", "经脉", "气血", "阴阳", "五行", "腠理"]
    
    # 现代文特征
    modern_keywords = ["标准", "规范", "术语", "操作", "技术", "临床", "诊疗",
                      "第1部分", "第2部分", "第3部分", "编制", "规划", "纲要"]
    
    ancient_count = sum(1 for keyword in ancient_keywords if keyword in text_sample)
    modern_count = sum(1 for keyword in modern_keywords if keyword in text_sample)
    
    # 检查标点使用比例（古文多使用"。"，现代文多使用"。"和"。"）
    punctuation_patterns = {
        'ancient': text_sample.count('。') + text_sample.count('，'),
        'modern': text_sample.count(';') + text_sample.count('：') + text_sample.count('、')
    }
    
    # 综合判断
    if ancient_count > 2 or (ancient_count > modern_count and punctuation_patterns['ancient'] > punctuation_patterns['modern']):
        return "classics"
    elif modern_count > 2 or ("标准" in text_sample and "规范" in text_sample):
        return "modern"
    elif "《" in text_sample and "》" in text_sample:
        return "classics"
    else:
        # 默认根据文件夹判断
        return "unknown"

# ===================== 文本预处理函数 =====================
def preprocess_modern_text(text: str) -> str:
    """现代文本预处理"""
    # 移除多余空格和换行
    text = re.sub(r'\s+', ' ', text)
    # 移除页眉页脚等无用信息
    lines = text.split('\n')
    cleaned_lines = []
    for line in lines:
        line = line.strip()
        # 跳过明显无用行
        if len(line) < 5:
            continue
        if any(word in line for word in ["页码", "目录", "索引", "参考文献"]):
            continue
        cleaned_lines.append(line)
    return ' '.join(cleaned_lines)

def preprocess_classics_text(text: str) -> str:
    """古文预处理"""
    # 移除标点和多余空格，保留基本格式
    text = re.sub(r'[^\u4e00-\u9fff\w\s。，；！？、：]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def split_modern_text(text: str, min_length: int = 50, max_length: int = 300) -> list:
    """拆分现代文本"""
    # 先按段落拆分
    paragraphs = re.split(r'[\n\r]+', text)
    chunks = []
    
    for para in paragraphs:
        para = para.strip()
        if len(para) < min_length:
            continue
        
        # 如果段落过长，按句子拆分
        if len(para) > max_length:
            # 中文句子分割
            sentences = re.split(r'[。！？；]', para)
            current_chunk = ""
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(current_chunk) + len(sent) <= max_length:
                    current_chunk += sent + "。"
                else:
                    if len(current_chunk) >= min_length:
                        chunks.append(current_chunk.strip())
                    current_chunk = sent + "。"
            if len(current_chunk) >= min_length:
                chunks.append(current_chunk.strip())
        else:
            chunks.append(para)
    
    return chunks

def split_classics_text(text: str, min_length: int = 20, max_length: int = 150) -> list:
    """拆分古文文本"""
    # 古文字数较少，按句拆分
    sentences = re.split(r'[。！？；]', text)
    chunks = []
    current_chunk = ""
    
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        
        # 古文通常较短，合并到合适长度
        if len(current_chunk) + len(sent) <= max_length:
            current_chunk += sent + "。"
        else:
            if len(current_chunk) >= min_length:
                chunks.append(current_chunk.strip())
            current_chunk = sent + "。"
    
    if len(current_chunk) >= min_length:
        chunks.append(current_chunk.strip())
    
    return chunks

def get_file_category(filename: str) -> str:
    """根据文件名判断类别"""
    filename_lower = filename.lower()
    
    # 古言经典
    classics_keywords = ["黄帝内经", "伤寒论", "金匮要略", "难经", "素问", "灵枢"]
    for keyword in classics_keywords:
        if keyword in filename_lower:
            return "classics"
    
    # 现代标准
    modern_keywords = ["标准", "规范", "术语", "操作", "技术", "临床", "诊疗", "规划", "纲要"]
    for keyword in modern_keywords:
        if keyword in filename_lower:
            return "modern"
    
    # 根据文件夹判断
    return "modern"  # 默认现代

# ===================== 主处理函数 =====================
def process_files():
    """处理所有文件并构建知识库"""
    
    modern_chunks = []
    classics_chunks = []
    modern_metadata = []
    classics_metadata = []
    
    # 处理所有文件夹
    all_folders = [(MODERN_FOLDER, "modern"), (CLASSICS_FOLDER, "classics")]
    
    for folder_path, folder_type in all_folders:
        if not os.path.exists(folder_path):
            print(f"⚠️ 文件夹不存在: {folder_path}")
            continue
        
        print(f"\n📂 处理文件夹: {folder_path}")
        print(f"📁 类型: {folder_type}")
        
        # 获取所有txt文件
        txt_files = []
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                if file.endswith(".txt"):
                    txt_files.append(os.path.join(root, file))
        
        print(f"📄 找到 {len(txt_files)} 个txt文件")
        
        for file_path in tqdm(txt_files, desc=f"处理{folder_type}文件"):
            try:
                # 读取文件
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            except:
                try:
                    with open(file_path, 'r', encoding='gbk') as f:
                        content = f.read()
                except:
                    print(f"❌ 无法读取文件: {file_path}")
                    continue
            
            # 根据文件名或内容判断类型
            file_category = get_file_category(os.path.basename(file_path))
            if file_category == "unknown":
                file_category = detect_text_type(content)
            
            # 预处理和拆分
            if file_category == "modern":
                processed_content = preprocess_modern_text(content)
                chunks = split_modern_text(processed_content)
                for chunk in chunks:
                    if len(chunk) > 20:  # 确保有内容
                        modern_chunks.append(chunk)
                        modern_metadata.append({
                            "source": os.path.basename(file_path),
                            "type": "modern",
                            "file_path": file_path
                        })
            else:  # classics
                processed_content = preprocess_classics_text(content)
                chunks = split_classics_text(processed_content)
                for chunk in chunks:
                    if len(chunk) > 10:  # 古文可以更短
                        classics_chunks.append(chunk)
                        classics_metadata.append({
                            "source": os.path.basename(file_path),
                            "type": "classics",
                            "file_path": file_path
                        })
    
    print(f"\n📊 处理结果统计:")
    print(f"   现代文本片段: {len(modern_chunks)} 个")
    print(f"   古文文本片段: {len(classics_chunks)} 个")
    
    return modern_chunks, modern_metadata, classics_chunks, classics_metadata

def create_collection_with_data(collection_name, chunks, metadatas):
    """创建集合并导入数据"""
    try:
        # 删除已存在的集合
        try:
            chroma_client.delete_collection(name=collection_name)
            print(f"🗑️  已删除旧集合: {collection_name}")
        except:
            pass
        
        # 创建新集合
        collection = chroma_client.create_collection(
            name=collection_name,
            metadata={"description": f"中医药知识库 - {collection_name}"}
        )
        print(f"✅ 创建集合: {collection_name}")
        
        # 批量导入
        batch_size = 100
        total_batches = (len(chunks) + batch_size - 1) // batch_size
        
        for i in tqdm(range(0, len(chunks), batch_size), desc=f"导入{collection_name}"):
            batch_chunks = chunks[i:i+batch_size]
            batch_metadatas = metadatas[i:i+batch_size]
            
            # 生成唯一ID
            batch_ids = [f"{collection_name}_{hashlib.md5((chunk + str(i)).encode()).hexdigest()[:16]}" 
                        for i, chunk in enumerate(batch_chunks)]
            
            # 编码文本
            embeddings = embed_model.encode(batch_chunks).tolist()
            
            # 添加到集合
            collection.add(
                embeddings=embeddings,
                documents=batch_chunks,
                metadatas=batch_metadatas,
                ids=batch_ids
            )
        
        count = collection.count()
        print(f"✅ {collection_name} 导入完成，共 {count} 条记录")
        return collection
        
    except Exception as e:
        print(f"❌ 创建集合 {collection_name} 失败: {e}")
        return None

def test_collections():
    """测试两个集合的检索效果"""
    print("\n🔍 测试检索效果:")
    
    # 获取两个集合
    try:
        modern_collection = chroma_client.get_collection(name=MODERN_COLLECTION)
        classics_collection = chroma_client.get_collection(name=CLASSICS_COLLECTION)
    except:
        print("❌ 集合不存在，请先运行构建")
        return
    
    test_queries = [
        "姜丝鸭蛋汤配方",
        "感冒怎么用中医治疗",
        "黄帝内经讲的是什么",
        "中医养生方法",
        "针灸操作规范"
    ]
    
    for query in test_queries:
        print(f"\n📝 测试查询: '{query}'")
        
        # 现代库查询
        query_embedding = embed_model.encode([query]).tolist()
        modern_results = modern_collection.query(
            query_embeddings=query_embedding,
            n_results=3
        )
        
        # 古言库查询
        classics_results = classics_collection.query(
            query_embeddings=query_embedding,
            n_results=3
        )
        
        print(f"   📚 现代库结果: {len(modern_results['documents'][0])} 条")
        if modern_results['documents'][0]:
            print(f"      最近结果: {modern_results['documents'][0][0][:100]}...")
        
        print(f"   📜 古言库结果: {len(classics_results['documents'][0])} 条")
        if classics_results['documents'][0]:
            print(f"      最近结果: {classics_results['documents'][0][0][:100]}...")

def save_knowledge_to_json(modern_chunks, modern_metadata, classics_chunks, classics_metadata):
    """保存知识库到JSON文件，供后续查看"""
    data = {
        "modern": [],
        "classics": []
    }
    
    for i, (chunk, meta) in enumerate(zip(modern_chunks, modern_metadata)):
        data["modern"].append({
            "id": i,
            "content": chunk,
            "metadata": meta
        })
    
    for i, (chunk, meta) in enumerate(zip(classics_chunks, classics_metadata)):
        data["classics"].append({
            "id": i,
            "content": chunk,
            "metadata": meta
        })
    
    output_path = os.path.join(CHROMA_DB_PATH, "knowledge_summary.json")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 知识库摘要已保存到: {output_path}")
    print(f"   现代知识: {len(data['modern'])} 条")
    print(f"   古言知识: {len(data['classics'])} 条")

# ===================== 主程序 =====================
if __name__ == "__main__":
    print("=" * 60)
    print("中医药知识库重建工具")
    print("=" * 60)
    print(f"📁 现代资料路径: {MODERN_FOLDER}")
    print(f"📁 古言资料路径: {CLASSICS_FOLDER}")
    print(f"💾 向量库路径: {CHROMA_DB_PATH}")
    print("=" * 60)
    
    # 1. 处理文件
    print("\n📄 开始处理文件...")
    modern_chunks, modern_metadata, classics_chunks, classics_metadata = process_files()
    
    if not modern_chunks and not classics_chunks:
        print("❌ 没有找到可处理的文本内容，请检查文件路径")
        exit()
    
    # 2. 构建现代知识库
    print("\n🏗️  构建现代知识库...")
    modern_collection = create_collection_with_data(MODERN_COLLECTION, modern_chunks, modern_metadata)
    
    # 3. 构建古言知识库
    print("\n🏗️  构建古言知识库...")
    classics_collection = create_collection_with_data(CLASSICS_COLLECTION, classics_chunks, classics_metadata)
    
    if modern_collection and classics_collection:
        # 4. 保存摘要
        save_knowledge_to_json(modern_chunks, modern_metadata, classics_chunks, classics_metadata)
        
        # 5. 测试检索
        test_collections()
        
        print("\n" + "=" * 60)
        print("🎉 知识库重建完成！")
        print("=" * 60)
        print(f"✅ 现代知识库: {MODERN_COLLECTION} ({modern_collection.count()} 条)")
        print(f"✅ 古言知识库: {CLASSICS_COLLECTION} ({classics_collection.count()} 条)")
        print("\n📝 下一步:")
        print("   1. 使用新的后端代码（支持双集合检索）")
        print("   2. 重启服务测试")
        print("=" * 60)
    else:
        print("❌ 知识库构建失败，请检查错误信息")