import os
import json
from pathlib import Path
from typing import List, Dict, Any
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import hashlib

class TCMKnowledgeBase:
    def __init__(self, persist_dir: str = "./chroma_db"):
        """
        初始化中医知识库
        
        参数:
            persist_dir: 向量数据库持久化目录
        """
        # 初始化嵌入模型（使用中文优化模型）
        print("加载嵌入模型...")
        self.embed_model = SentenceTransformer('BAAI/bge-large-zh-v1.5')
        print("嵌入模型加载完成")
        
        # 初始化ChromaDB客户端
        print(f"初始化向量数据库，存储路径: {persist_dir}")
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # 创建或获取集合
        self.collection = self.client.get_or_create_collection(
            name="tcm_health_knowledge",
            metadata={"description": "中医健康知识库"}
        )
        print("知识库集合准备就绪")
    
    def load_documents_from_dir(self, data_dir: str) -> List[Dict[str, Any]]:
        """
        从目录加载中医文档
        
        参数:
            data_dir: 原始数据目录路径
            
        返回:
            文档列表，每个文档是字典格式
        """
        documents = []
        data_path = Path(data_dir)
        
        # 支持的文件扩展名
        valid_extensions = {'.txt', '.md', '.json'}
        
        print(f"开始从 {data_dir} 加载文档...")
        
        for file_path in data_path.rglob("*"):
            if file_path.suffix in valid_extensions and file_path.is_file():
                try:
                    # 读取文件内容
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read().strip()
                    
                    if content:  # 跳过空文件
                        # 按段落分割（简单的按空行分割）
                        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
                        
                        for idx, para in enumerate(paragraphs):
                            if len(para) > 50:  # 只处理长度大于50字符的段落
                                doc_id = hashlib.md5(f"{file_path}_{idx}".encode()).hexdigest()
                                
                                documents.append({
                                    "id": doc_id,
                                    "content": para,
                                    "source": str(file_path.relative_to(data_path)),
                                    "paragraph_idx": idx,
                                    "metadata": {
                                        "file_path": str(file_path),
                                        "file_name": file_path.name,
                                        "directory": str(file_path.parent.relative_to(data_path))
                                    }
                                })
                        
                        print(f"  ✓ 已加载: {file_path.name} ({len(paragraphs)} 个段落)")
                        
                except Exception as e:
                    print(f"  ✗ 加载失败 {file_path.name}: {str(e)}")
        
        print(f"文档加载完成，共 {len(documents)} 个知识片段")
        return documents
    
    def add_documents_to_collection(self, documents: List[Dict[str, Any]]):
        """
        将文档添加到向量数据库集合
        
        参数:
            documents: 文档列表
        """
        if not documents:
            print("没有可添加的文档")
            return
        
        print("开始向量化文档并添加到数据库...")
        
        # 分批处理，避免内存不足
        batch_size = 50
        total_batches = (len(documents) + batch_size - 1) // batch_size
        
        for batch_idx in range(total_batches):
            start_idx = batch_idx * batch_size
            end_idx = min(start_idx + batch_size, len(documents))
            batch_docs = documents[start_idx:end_idx]
            
            print(f"处理批次 {batch_idx + 1}/{total_batches} ({len(batch_docs)} 个文档)")
            
            # 准备数据
            ids = [doc["id"] for doc in batch_docs]
            contents = [doc["content"] for doc in batch_docs]
            metadatas = [doc["metadata"] for doc in batch_docs]
            
            # 生成嵌入向量
            embeddings = self.embed_model.encode(contents).tolist()
            
            # 添加到集合
            self.collection.add(
                embeddings=embeddings,
                documents=contents,
                metadatas=metadatas,
                ids=ids
            )
            
            print(f"  ✓ 已添加批次 {batch_idx + 1}")
        
        print(f"知识库构建完成，共添加 {len(documents)} 个知识片段")
    
    def search_similar(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """
        语义搜索相似文档
        
        参数:
            query: 查询文本
            top_k: 返回最相似的数量
            
        返回:
            相似文档列表
        """
        if self.collection.count() == 0:
            print("知识库为空，请先添加文档")
            return []
        
        # 生成查询向量
        query_embedding = self.embed_model.encode(query).tolist()
        
        # 执行搜索
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self.collection.count())
        )
        
        # 格式化结果
        similar_docs = []
        if results['documents']:
            for i, (doc, metadata, distance) in enumerate(zip(
                results['documents'][0],
                results['metadatas'][0],
                results['distances'][0]
            )):
                similar_docs.append({
                    "rank": i + 1,
                    "content": doc,
                    "metadata": metadata,
                    "similarity": 1 - distance,  # 余弦距离转相似度
                    "score": float(1 - distance)
                })
        
        return similar_docs
    
    def get_collection_info(self) -> Dict[str, Any]:
        """获取集合信息"""
        return {
            "name": self.collection.name,
            "count": self.collection.count(),
            "metadata": self.collection.metadata
        }

def main():
    """主函数：构建知识库"""
    print("=" * 60)
    print("中医知识库构建工具")
    print("=" * 60)
    
    # 1. 初始化知识库
    kb = TCMKnowledgeBase(persist_dir="./chroma_db_tcm")
    
    # 2. 加载文档
    data_dir = "../data/raw"  # 相对于backend目录
    if not os.path.exists(data_dir):
        print(f"数据目录不存在: {data_dir}")
        print("请创建 data/raw 目录并放入中医知识文件")
        return
    
    documents = kb.load_documents_from_dir(data_dir)
    
    if not documents:
        print("没有找到可用的文档，请检查数据目录")
        return
    
    # 3. 添加到向量数据库
    kb.add_documents_to_collection(documents)
    
    # 4. 显示统计信息
    info = kb.get_collection_info()
    print(f"\n知识库统计:")
    print(f"  集合名称: {info['name']}")
    print(f"  文档数量: {info['count']}")
    
    # 5. 测试搜索
    print("\n测试搜索功能...")
    test_queries = ["失眠怎么办", "上火的症状", "脾胃虚弱如何调理"]
    
    for query in test_queries:
        print(f"\n查询: '{query}'")
        results = kb.search_similar(query, top_k=2)
        
        if results:
            for result in results:
                print(f"  [{result['rank']}] 相似度: {result['score']:.3f}")
                print(f"     内容: {result['content'][:80]}...")
        else:
            print("  未找到相关文档")
    
    print("\n✅ 知识库构建完成！")

if __name__ == "__main__":
    main()