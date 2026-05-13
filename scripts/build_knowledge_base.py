import os
import json
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings
from chromadb.errors import NotFoundError
from tqdm import tqdm
import numpy as np

# ========== 核心配置（全量修正+缓存提速） ==========
MODEL_NAME = "BAAI/bge-large-zh"
CHROMA_DB_PATH = "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/chroma_db_zhongyi"
COLLECTION_NAME = "zhongyi_knowledge"
KNOWLEDGE_JSON_PATH = "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/knowledge_list.json"
EMBEDDING_CACHE_PATH = "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/knowledge_embeddings.npy"
METADATA_CACHE_PATH = "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/knowledge_metadata.json"

# ========== 初始化模型和数据库 ==========
try:
    model = SentenceTransformer(MODEL_NAME)
    print("✅ 向量模型加载成功！")
except Exception as e:
    raise RuntimeError(f"❌ 向量模型加载失败: {str(e)}")

try:
    chroma_client = chromadb.PersistentClient(
        path=CHROMA_DB_PATH,
        settings=Settings(anonymized_telemetry=False)
    )
    abs_path = os.path.abspath(CHROMA_DB_PATH)
    print(f"🔍 向量库存储路径：{abs_path}")
    print("✅ ChromaDB初始化成功！")
except Exception as e:
    raise RuntimeError(f"❌ ChromaDB初始化失败: {str(e)}")

# ========== 安全创建集合 ==========
try:
    chroma_client.delete_collection(name=COLLECTION_NAME)
    print("⚠️ 已删除旧集合，准备导入新数据")
except NotFoundError:
    print("ℹ️ 未找到旧集合，直接创建新集合")

collection = chroma_client.create_collection(
    name=COLLECTION_NAME, 
    metadata={"description": "中医健康知识库-结构化知识点"}
)
print(f"✅ 成功创建集合：{COLLECTION_NAME}")

# ========== 核心函数：读取JSON+缓存向量 ==========
def load_knowledge_from_json(json_path):
    texts = []
    metadatas = []
    ids = []
    id_count = 1

    print(f"\n📖 正在读取JSON文件：{json_path}")
    if not os.path.exists(json_path):
        raise FileNotFoundError(
            f"\n❌ JSON文件不存在！请检查：\n"
            f"  预期路径：{json_path}"
        )

    with open(json_path, "r", encoding="utf-8") as f:
        knowledge_list = json.load(f)

    if not isinstance(knowledge_list, list):
        if isinstance(knowledge_list, dict) and "data" in knowledge_list:
            knowledge_list = knowledge_list["data"]
            print(f"🔍 JSON是字典格式，已提取data字段下的列表")
        else:
            raise ValueError(
                f"\n❌ JSON格式错误！\n"
                f"  预期格式：列表（[]）\n"
                f"  当前格式：{type(knowledge_list)}"
            )

    total_raw = len(knowledge_list)
    print(f"\n🔍 检测到JSON中有 {total_raw} 条原始知识点")

    for idx, knowledge in enumerate(tqdm(knowledge_list, desc="处理知识点")):
        if isinstance(knowledge, dict):
            content = knowledge.get("content", "").strip() or knowledge.get("text", "").strip()
            title = knowledge.get("title", f"知识点{idx+1}")
        elif isinstance(knowledge, str):
            content = knowledge.strip()
            title = f"知识点{idx+1}"
        else:
            continue

        if not content:
            continue

        texts.append(content)
        metadatas.append({
            "source": "scripts/knowledge_list.json",
            "title": title,
            "index": idx + 1,
            "id": f"id_{id_count}"
        })
        ids.append(f"id_{id_count}")
        id_count += 1

    total_valid = len(texts)
    print(f"\n✅ JSON读取完成！")
    print(f"  原始数量：{total_raw} 条")
    print(f"  有效数量：{total_valid} 条")
    return texts, metadatas, ids

# ========== 核心优化：向量缓存逻辑（修复长度校验） ==========
def get_embeddings_with_cache(texts, cache_path):
    """生成向量，优先读缓存，避免重复计算"""
    if os.path.exists(cache_path):
        print(f"\n💾 发现向量缓存文件，正在校验...")
        embeddings = np.load(cache_path)
        if len(embeddings) == len(texts):
            print("✅ 缓存校验通过，直接读取！")
            return embeddings
        else:
            print(f"⚠️ 缓存数量不匹配！缓存：{len(embeddings)} 条，文本：{len(texts)} 条，将重新生成...")
            os.remove(cache_path)

    print("\n🔄 正在生成文本向量（开启批量加速）...")
    embeddings = model.encode(
        texts,
        show_progress_bar=True,
        batch_size=128,
        device="cuda" if model.device.type == "cuda" else "cpu"
    )
    np.save(cache_path, embeddings)
    print(f"\n💾 向量已保存到缓存文件：{cache_path}")
    return embeddings

# ========== 加载数据+导入向量库（修复批量边界） ==========
try:
    texts, metadatas, ids = load_knowledge_from_json(KNOWLEDGE_JSON_PATH)

    embeddings = get_embeddings_with_cache(texts, EMBEDDING_CACHE_PATH)
    with open(METADATA_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(metadatas, f, ensure_ascii=False, indent=2)

    print("\n📤 正在导入向量库...")
    batch_size = 1000
    for i in tqdm(range(0, len(texts), batch_size), desc="导入批次"):
        batch_end = min(i + batch_size, len(texts))
        batch_embeddings = embeddings[i:batch_end].tolist()
        
        if len(batch_embeddings) != len(texts[i:batch_end]):
            print(f"⚠️ 批次 {i} 向量长度不匹配，跳过该批次")
            continue
        
        collection.add(
            embeddings=batch_embeddings,
            documents=texts[i:batch_end],
            metadatas=metadatas[i:batch_end],
            ids=ids[i:batch_end]
        )

    final_count = collection.count()
    print(f"\n🎉 向量知识库构建完成！")
    print(f"📊 最终导入数量：{final_count} 条")
    print(f"📁 向量库存储路径：{CHROMA_DB_PATH}")
    print(f"📛 集合名称：{COLLECTION_NAME}")

except Exception as e:
    print(f"\n❌ 构建失败：{str(e)}")
    raise e