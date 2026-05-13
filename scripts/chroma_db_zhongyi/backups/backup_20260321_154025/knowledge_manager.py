import os
import re
import json
import argparse
import hashlib
from datetime import datetime
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import numpy as np
from tqdm import tqdm

class KnowledgeBaseManager:
    """知识库管理器，支持全量和增量更新"""
    
    def __init__(self, config_path="knowledge_config.json"):
        # 加载配置
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
        else:
            self.config = {
                "modern_folders": [
                    r"D:\AAA作业\毕业论文\系统\中医健康助手\data\processed"
                ],
                "classics_folders": [
                    r"D:\AAA作业\毕业论文\系统\中医健康助手\data\classics"
                ],
                "new_data_folder": r"D:\AAA作业\毕业论文\系统\中医健康助手\data\new",
                "chroma_db_path": "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/chroma_db_zhongyi",
                "model_name": "BAAI/bge-large-zh",
                "modern_collection": "zhongyi_modern",
                "classics_collection": "zhongyi_classics",
                "processed_log": "processed_files.json"
            }
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        
        # 初始化
        self.processed_log_path = os.path.join(
            self.config["chroma_db_path"], 
            self.config["processed_log"]
        )
        self.processed_log = self._load_processed_log()
        
        print("🔄 初始化知识库管理器...")
        self.embed_model = SentenceTransformer(self.config["model_name"])
        self.chroma_client = chromadb.PersistentClient(
            path=self.config["chroma_db_path"],
            settings=Settings(anonymized_telemetry=False)
        )
        print("✅ 初始化完成")
    
    def _load_processed_log(self):
        """加载已处理文件记录"""
        if os.path.exists(self.processed_log_path):
            with open(self.processed_log_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"modern": {}, "classics": {}}
    
    def _save_processed_log(self):
        """保存处理记录"""
        os.makedirs(os.path.dirname(self.processed_log_path), exist_ok=True)
        with open(self.processed_log_path, 'w', encoding='utf-8') as f:
            json.dump(self.processed_log, f, ensure_ascii=False, indent=2)
    
    def _calculate_file_hash(self, filepath):
        """计算文件哈希"""
        with open(filepath, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()
    
    def _detect_file_type(self, filepath, filename):
        """检测文件类型"""
        # 1. 根据文件名
        filename_lower = filename.lower()
        
        classics_keywords = ["黄帝内经", "伤寒论", "金匮要略", "难经", "素问", "灵枢"]
        modern_keywords = ["标准", "规范", "术语", "操作", "技术", "临床", "诊疗"]
        
        for keyword in classics_keywords:
            if keyword in filename_lower:
                return "classics"
        
        for keyword in modern_keywords:
            if keyword in filename_lower:
                return "modern"
        
        # 2. 根据内容
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                sample = f.read(2000)
        except:
            return "modern"  # 默认现代
        
        ancient_count = sum(1 for word in ["曰", "云", "谓", "黄帝", "岐伯", "五脏", "六腑"] if word in sample)
        modern_count = sum(1 for word in ["标准", "规范", "术语", "第", "条", "项"] if word in sample)
        
        return "classics" if ancient_count > modern_count else "modern"
    
    def _process_file(self, filepath, file_type):
        """处理单个文件"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
        except:
            try:
                with open(filepath, 'r', encoding='gbk') as f:
                    content = f.read()
            except Exception as e:
                print(f"❌ 读取失败 {filepath}: {e}")
                return []
        
        # 预处理
        if file_type == "modern":
            content = re.sub(r'\s+', ' ', content)
            # 按段落拆分
            paragraphs = [p.strip() for p in re.split(r'[\n\r]+', content) if len(p.strip()) > 20]
            return paragraphs[:100]  # 限制最多100段
        else:
            content = re.sub(r'\s+', ' ', content)
            # 按句子拆分
            sentences = [s.strip() + "。" for s in re.split(r'[。！？；]', content) if len(s.strip()) > 5]
            return sentences[:200]  # 限制最多200句
    
    def get_all_txt_files(self, folders, file_type):
        """获取所有txt文件"""
        all_files = []
        for folder in folders:
            if not os.path.exists(folder):
                continue
            for root, dirs, files in os.walk(folder):
                for file in files:
                    if file.endswith(".txt"):
                        filepath = os.path.join(root, file)
                        all_files.append((filepath, file))
        
        return all_files
    
    def rebuild_full(self):
        """全量重建知识库"""
        print("=" * 60)
        print("🏗️  全量重建知识库")
        print("=" * 60)
        
        # 清空记录
        self.processed_log = {"modern": {}, "classics": {}}
        
        # 处理现代文件
        print("\n📁 处理现代文件...")
        modern_files = self.get_all_txt_files(self.config["modern_folders"], "modern")
        modern_chunks = []
        modern_metadatas = []
        
        for filepath, filename in tqdm(modern_files, desc="现代文件"):
            chunks = self._process_file(filepath, "modern")
            if chunks:
                file_hash = self._calculate_file_hash(filepath)
                file_key = f"{filename}_{file_hash[:8]}"
                
                for i, chunk in enumerate(chunks):
                    modern_chunks.append(chunk)
                    modern_metadatas.append({
                        "source": filename,
                        "file_path": filepath,
                        "chunk_index": i
                    })
                
                self.processed_log["modern"][file_key] = {
                    "path": filepath,
                    "hash": file_hash,
                    "processed_time": datetime.now().isoformat(),
                    "chunk_count": len(chunks)
                }
        
        # 处理古言文件
        print("\n📁 处理古言文件...")
        classics_files = self.get_all_txt_files(self.config["classics_folders"], "classics")
        classics_chunks = []
        classics_metadatas = []
        
        for filepath, filename in tqdm(classics_files, desc="古言文件"):
            chunks = self._process_file(filepath, "classics")
            if chunks:
                file_hash = self._calculate_file_hash(filepath)
                file_key = f"{filename}_{file_hash[:8]}"
                
                for i, chunk in enumerate(chunks):
                    classics_chunks.append(chunk)
                    classics_metadatas.append({
                        "source": filename,
                        "file_path": filepath,
                        "chunk_index": i
                    })
                
                self.processed_log["classics"][file_key] = {
                    "path": filepath,
                    "hash": file_hash,
                    "processed_time": datetime.now().isoformat(),
                    "chunk_count": len(chunks)
                }
        
        print(f"\n📊 处理结果:")
        print(f"   现代文件: {len(modern_files)} 个 → {len(modern_chunks)} 片段")
        print(f"   古言文件: {len(classics_files)} 个 → {len(classics_chunks)} 片段")
        
        # 重建向量库
        self._rebuild_collection(
            self.config["modern_collection"], 
            modern_chunks, 
            modern_metadatas, 
            "现代"
        )
        
        self._rebuild_collection(
            self.config["classics_collection"], 
            classics_chunks, 
            classics_metadatas, 
            "古言"
        )
        
        # 保存记录
        self._save_processed_log()
        
        print("\n" + "=" * 60)
        print("🎉 全量重建完成！")
        print("=" * 60)
    
    def _rebuild_collection(self, collection_name, chunks, metadatas, label):
        """重建单个集合"""
        print(f"\n🏗️  重建{label}知识库...")
        
        try:
            # 删除旧集合
            try:
                self.chroma_client.delete_collection(name=collection_name)
            except:
                pass
            
            # 创建新集合
            collection = self.chroma_client.create_collection(
                name=collection_name,
                metadata={"description": f"中医药知识库 - {label}"}
            )
            
            # 批量导入
            batch_size = 100
            for i in tqdm(range(0, len(chunks), batch_size), desc=f"导入{label}"):
                batch_end = i + batch_size
                batch_embeddings = self.embed_model.encode(chunks[i:batch_end]).tolist()
                batch_ids = [f"{label}_{i+j}" for j in range(len(chunks[i:batch_end]))]
                
                collection.add(
                    embeddings=batch_embeddings,
                    documents=chunks[i:batch_end],
                    metadatas=metadatas[i:batch_end],
                    ids=batch_ids
                )
            
            print(f"✅ {label}知识库: {collection.count()} 条")
            
        except Exception as e:
            print(f"❌ 重建{label}知识库失败: {e}")
    
    def incremental_update(self):
        """增量更新"""
        print("=" * 60)
        print("🔄 增量更新知识库")
        print("=" * 60)
        
        new_folder = self.config["new_data_folder"]
        if not os.path.exists(new_folder):
            print(f"❌ 新增文件夹不存在: {new_folder}")
            return
        
        # 获取新增文件
        new_files = []
        for root, dirs, files in os.walk(new_folder):
            for file in files:
                if file.endswith(".txt"):
                    filepath = os.path.join(root, file)
                    new_files.append((filepath, file))
        
        if not new_files:
            print("✅ 没有新增文件")
            return
        
        print(f"📄 发现 {len(new_files)} 个新增文件")
        
        modern_updates = []
        classics_updates = []
        modern_metadatas = []
        classics_metadatas = []
        
        for filepath, filename in tqdm(new_files, desc="处理新增文件"):
            # 计算哈希
            file_hash = self._calculate_file_hash(filepath)
            file_key = f"{filename}_{file_hash[:8]}"
            
            # 检测类型
            file_type = self._detect_file_type(filepath, filename)
            
            # 检查是否已处理
            if file_type == "modern" and file_key in self.processed_log["modern"]:
                print(f"⏭️  已处理: {filename} (现代)")
                continue
            elif file_type == "classics" and file_key in self.processed_log["classics"]:
                print(f"⏭️  已处理: {filename} (古言)")
                continue
            
            # 处理文件
            chunks = self._process_file(filepath, file_type)
            if not chunks:
                continue
            
            # 记录
            file_info = {
                "path": filepath,
                "hash": file_hash,
                "processed_time": datetime.now().isoformat(),
                "chunk_count": len(chunks)
            }
            
            if file_type == "modern":
                modern_updates.extend(chunks)
                for i, chunk in enumerate(chunks):
                    modern_metadatas.append({
                        "source": filename,
                        "file_path": filepath,
                        "chunk_index": i
                    })
                self.processed_log["modern"][file_key] = file_info
                print(f"✅ 新增现代文件: {filename} ({len(chunks)}片段)")
            else:
                classics_updates.extend(chunks)
                for i, chunk in enumerate(chunks):
                    classics_metadatas.append({
                        "source": filename,
                        "file_path": filepath,
                        "chunk_index": i
                    })
                self.processed_log["classics"][file_key] = file_info
                print(f"✅ 新增古言文件: {filename} ({len(chunks)}片段)")
        
        # 更新向量库
        if modern_updates:
            self._update_collection(
                self.config["modern_collection"],
                modern_updates,
                modern_metadatas,
                "现代"
            )
        
        if classics_updates:
            self._update_collection(
                self.config["classics_collection"],
                classics_updates,
                classics_metadatas,
                "古言"
            )
        
        # 保存记录
        self._save_processed_log()
        
        print("\n" + "=" * 60)
        print("🎉 增量更新完成！")
        print(f"   新增现代: {len(modern_updates)} 片段")
        print(f"   新增古言: {len(classics_updates)} 片段")
        print("=" * 60)
        
        # 清空新增文件夹（可选）
        # for filepath, _ in new_files:
        #     os.remove(filepath)
        # print("🗑️  已清空新增文件夹")
    
    def _update_collection(self, collection_name, chunks, metadatas, label):
        """更新集合"""
        try:
            collection = self.chroma_client.get_collection(name=collection_name)
            old_count = collection.count()
            
            # 生成ID
            ids = []
            for i in range(len(chunks)):
                chunk_hash = hashlib.md5(chunks[i].encode()).hexdigest()[:16]
                ids.append(f"{label}_{old_count + i}_{chunk_hash}")
            
            # 批量添加
            batch_size = 100
            for i in tqdm(range(0, len(chunks), batch_size), desc=f"更新{label}"):
                batch_end = i + batch_size
                batch_embeddings = self.embed_model.encode(chunks[i:batch_end]).tolist()
                
                collection.add(
                    embeddings=batch_embeddings,
                    documents=chunks[i:batch_end],
                    metadatas=metadatas[i:batch_end],
                    ids=ids[i:batch_end]
                )
            
            new_count = collection.count()
            print(f"✅ {label}知识库: {old_count} → {new_count} (+{len(chunks)})")
            
        except Exception as e:
            print(f"❌ 更新{label}知识库失败: {e}")
    
    def show_status(self):
        """显示状态"""
        print("=" * 60)
        print("📊 知识库状态")
        print("=" * 60)
        
        try:
            modern_count = self.chroma_client.get_collection(
                name=self.config["modern_collection"]
            ).count()
            classics_count = self.chroma_client.get_collection(
                name=self.config["classics_collection"]
            ).count()
            
            print(f"📚 现代知识库: {modern_count} 条")
            print(f"📜 古言知识库: {classics_count} 条")
            print(f"📁 已处理现代文件: {len(self.processed_log['modern'])} 个")
            print(f"📁 已处理古言文件: {len(self.processed_log['classics'])} 个")
            
        except Exception as e:
            print(f"❌ 获取状态失败: {e}")
        
        print("=" * 60)
    
    def cleanup(self):
        """清理新增文件夹"""
        new_folder = self.config["new_data_folder"]
        if os.path.exists(new_folder):
            for root, dirs, files in os.walk(new_folder):
                for file in files:
                    if file.endswith(".txt"):
                        os.remove(os.path.join(root, file))
            print(f"🗑️  已清空新增文件夹: {new_folder}")

# ===================== 主程序 =====================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="中医药知识库管理工具")
    parser.add_argument("--mode", choices=["rebuild", "update", "status", "cleanup"], 
                       default="update", help="运行模式: rebuild(全量重建), update(增量更新), status(查看状态), cleanup(清理)")
    parser.add_argument("--config", default="knowledge_config.json", help="配置文件路径")
    
    args = parser.parse_args()
    
    manager = KnowledgeBaseManager(args.config)
    
    if args.mode == "rebuild":
        manager.rebuild_full()
    elif args.mode == "update":
        manager.incremental_update()
    elif args.mode == "status":
        manager.show_status()
    elif args.mode == "cleanup":
        manager.cleanup()