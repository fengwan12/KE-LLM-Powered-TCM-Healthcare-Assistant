import os
import re
import json
import numpy as np
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings

# ===================== 配置区（你不用改！） =====================
DATA_FOLDER = r"D:\AAA作业\毕业论文\系统\中医健康助手\data\processed"
NEW_DATA_FILES = ["classics"]
CHROMA_DB_PATH = "./chroma_db_zhongyi"
MODEL_NAME = "BAAI/bge-large-zh"

MIN_CHARS = 8    # 古言很短，必须低
MAX_CHARS = 150

# 彻底关闭过滤，防止经典被误杀
FILTER_KEYWORDS = []
DUPLICATE_THRESHOLD = 0.98

KNOWLEDGE_SAVE_PATH = "./knowledge_list.json"
BATCH_SIZE = 5000
INCREMENTAL_MODE = True  # 永远不删旧数据！

# ===================== 初始化 =====================
print("🔄 加载向量模型...")
embed_model = SentenceTransformer(MODEL_NAME)
print("✅ 向量模型加载完成")

chroma_client = chromadb.Client(Settings(
    persist_directory=CHROMA_DB_PATH,
    anonymized_telemetry=False
))
collection = chroma_client.get_or_create_collection(name="zhongyi_knowledge")
print("✅ 向量库连接成功")

# ===================== 工具函数 =====================
def filter_invalid_content(text: str) -> bool:
    # 只过滤真正空的内容
    if not text.strip():
        return False
    if re.fullmatch(r'^\s*[\d\W\s]*$', text):
        return False
    return True

def should_process_file(file_relative_path: str) -> bool:
    if not INCREMENTAL_MODE:
        return True
    # 兼容 Windows 斜杠
    p = file_relative_path.replace("\\", "/")
    for nd in NEW_DATA_FILES:
        nd_norm = nd.replace("\\", "/")
        if nd_norm in p:
            return True
    return False

def preprocess_ancient_text(text: str) -> str:
    text = re.sub(r'\n+', '\n', text).strip()
    text = re.sub(r'\s+', '', text)
    # 中医常见通假字
    tj = {"藏": "脏", "府": "腑", "眞": "真", "衆": "众"}
    for k, v in tj.items():
        text = text.replace(k, v)
    return text

def split_text_into_chunks(text: str) -> list:
    chunks = []
    # 古言专用：按句子切，不搞复杂逻辑
    sents = re.split(r'(?<=[。；？！、])', text)
    current = ""
    for s in sents:
        s = s.strip()
        if not s:
            continue
        if len(current) + len(s) <= MAX_CHARS:
            current += s
        else:
            if len(current) >= MIN_CHARS:
                chunks.append(current)
            current = s
    if len(current) >= MIN_CHARS:
        chunks.append(current)
    return chunks

def cosine_similarity(vec1, vec2):
    vec1 = vec1 / (np.linalg.norm(vec1) + 1e-9)
    vec2 = vec2 / (np.linalg.norm(vec2) + 1e-9)
    return np.dot(vec1, vec2)

def remove_duplicate_chunks(chunks):
    if len(chunks) <= 1:
        return chunks
    emb = embed_model.encode(chunks)
    uniq = [chunks[0]]
    uniq_emb = [emb[0]]
    for i in range(1, len(chunks)):
        dup = False
        for ue in uniq_emb:
            if cosine_similarity(emb[i], ue) > DUPLICATE_THRESHOLD:
                dup = True
                break
        if not dup:
            uniq.append(chunks[i])
            uniq_emb.append(emb[i])
    return uniq

def process_all_files(root):
    all_knowledge = []
    processed = 0
    for rt, _, files in os.walk(root):
        for f in files:
            if not f.endswith(".txt"):
                continue
            fp = os.path.join(rt, f)
            rel = os.path.relpath(fp, root)
            if not should_process_file(rel):
                continue
            processed += 1
            print(f"\n📄 处理：{rel}")
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    content = f.read()
            except:
                with open(fp, "r", encoding="gbk") as f:
                    content = f.read()
            content = preprocess_ancient_text(content)
            chunks = split_text_into_chunks(content)
            chunks = remove_duplicate_chunks(chunks)
            print(f"   ✅ 有效片段：{len(chunks)}")
            for c in chunks:
                all_knowledge.append({"content": c, "source": rel})
    print(f"\n📊 本次新增文件：{processed} 个")
    return all_knowledge

# ===================== 主流程：绝对不删旧数据 =====================
if __name__ == "__main__":
    if INCREMENTAL_MODE:
        new_knowledge = process_all_files(DATA_FOLDER)
        if not new_knowledge:
            print("\n✅ 没有新增内容")
            exit()

        # 读取旧知识
        old = []
        if os.path.exists(KNOWLEDGE_SAVE_PATH):
            with open(KNOWLEDGE_SAVE_PATH, "r", encoding="utf-8") as f:
                old = json.load(f)

        # 合并去重
        content_set = set()
        combined = []
        for item in old + new_knowledge:
            if item["content"] not in content_set:
                content_set.add(item["content"])
                combined.append(item)

        # 保存
        with open(KNOWLEDGE_SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(combined, f, ensure_ascii=False, indent=2)

        # 增量导入：绝对不删旧数据
        docs = [x["content"] for x in new_knowledge]
        metas = [{"source": x["source"]} for x in new_knowledge]
        now_count = collection.count()
        ids = [f"knowledge_{now_count + i}" for i in range(len(docs))]

        for i in range(0, len(docs), BATCH_SIZE):
            collection.add(
                documents=docs[i:i+BATCH_SIZE],
                metadatas=metas[i:i+BATCH_SIZE],
                ids=ids[i:i+BATCH_SIZE]
            )

        print(f"\n🎉 增量导入成功！")
        print(f"📦 本次新增：{len(new_knowledge)} 条")
        print(f"📊 向量库总量：{collection.count()} 条")

    else:
        print("❌ 请保持 INCREMENTAL_MODE = True，不要全量模式！")