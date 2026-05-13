import chromadb
from chromadb.config import Settings

# 用 PersistentClient 加载磁盘上的库
client = chromadb.PersistentClient(path="./chroma_db_zhongyi")
collection = client.get_or_create_collection(name="zhongyi_knowledge")

print(f"✅ 向量库最终总条数：{collection.count()}")