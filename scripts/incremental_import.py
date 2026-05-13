# scripts/incremental_import.py
"""
安全增量导入工具 - 只添加新资料，不覆盖旧数据
使用方法：
    1. 将新资料放入指定文件夹（如 data/new_files）
    2. 运行: python incremental_import.py
    3. 如需预览：python incremental_import.py --dry-run
"""

import os
import re
import json
import hashlib
from pathlib import Path
from typing import List, Dict, Tuple
import argparse

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

# ===================== 配置（请根据实际情况修改） =====================
# 向量库路径（与您现有的保持一致）
CHROMA_DB_PATH = "D:/AAA作业/毕业论文/系统/中医健康助手/scripts/chroma_db_zhongyi"

# 新资料存放的文件夹（可以修改，支持多个）
NEW_DATA_FOLDERS = [
    "D:/AAA作业/毕业论文/系统/中医健康助手/data/new_modern",   # 现代新资料
    "D:/AAA作业/毕业论文/系统/中医健康助手/data/new_classics",  # 古言新资料
]

# 向量模型（与您现有的一致）
MODEL_NAME = "BAAI/bge-large-zh"

# 分块参数（与您原有逻辑保持一致）
MODERN_MIN_CHARS = 50
MODERN_MAX_CHARS = 500
CLASSICS_MIN_CHARS = 20
CLASSICS_MAX_CHARS = 150

# 记录已导入文件的哈希文件（用于去重）
RECORD_FILE = "./imported_files.json"

# ===================== 初始化 =====================
print("🚀 初始化增量导入工具...")
print("⚠️  本工具只会添加新内容，绝不会删除或覆盖现有知识库")

# 加载向量模型
print("🔄 加载向量模型...")
embed_model = SentenceTransformer(MODEL_NAME)
print("✅ 向量模型加载完成")

# 连接向量数据库
chroma_client = chromadb.PersistentClient(
    path=CHROMA_DB_PATH,
    settings=Settings(anonymized_telemetry=False)
)
print(f"✅ 向量数据库连接成功: {CHROMA_DB_PATH}")

# 获取两个集合（注意：这里不创建，只获取，如果不存在会报错，避免误操作）
try:
    modern_collection = chroma_client.get_collection(name="zhongyi_modern")
    print("✅ 现代库 (zhongyi_modern) 已连接")
except Exception as e:
    print(f"❌ 现代库不存在: {e}")
    print("   请先运行 rebuild_knowledge.py 构建初始知识库")
    exit(1)

try:
    classics_collection = chroma_client.get_collection(name="zhongyi_classics")
    print("✅ 古言库 (zhongyi_classics) 已连接")
except Exception as e:
    print(f"❌ 古言库不存在: {e}")
    print("   请先运行 rebuild_knowledge.py 构建初始知识库")
    exit(1)

# 加载已导入记录
if os.path.exists(RECORD_FILE):
    with open(RECORD_FILE, "r", encoding="utf-8") as f:
        imported_records = json.load(f)
    print(f"📋 已加载导入记录，共 {len(imported_records)} 个文件/片段哈希")
else:
    imported_records = {}
    print("📋 无历史导入记录，将全新导入")

# ===================== 工具函数 =====================
def get_file_hash(file_path: str) -> str:
    """计算文件的MD5哈希，用于判断文件是否已经导入过"""
    with open(file_path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()

def get_text_hash(text: str) -> str:
    """计算文本片段的哈希，用于去重"""
    return hashlib.md5(text.encode("utf-8")).hexdigest()

def classify_file(file_path: str) -> str:
    """判断文件属于现代库还是古言库"""
    path_lower = file_path.lower()
    # 如果文件在 new_classics 文件夹或文件名包含 classics/古籍等，归为古言
    if "new_classics" in path_lower or "classics" in path_lower or "古籍" in path_lower:
        return "classics"
    # 否则归为现代
    return "modern"

def preprocess_modern_text(text: str) -> str:
    """现代文本预处理（与 rebuild_knowledge.py 保持一致）"""
    text = re.sub(r'\s+', ' ', text)
    lines = text.split('\n')
    cleaned = []
    for line in lines:
        line = line.strip()
        if len(line) < 5:
            continue
        if any(word in line for word in ["页码", "目录", "索引", "参考文献"]):
            continue
        cleaned.append(line)
    return ' '.join(cleaned)

def preprocess_classics_text(text: str) -> str:
    """古文预处理（与 rebuild_knowledge.py 保持一致）"""
    text = re.sub(r'[^\u4e00-\u9fff\w\s。，；！？、：]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def split_modern_text(text: str) -> List[str]:
    """拆分现代文本"""
    paragraphs = re.split(r'[\n\r]+', text)
    chunks = []
    for para in paragraphs:
        para = para.strip()
        if len(para) < MODERN_MIN_CHARS:
            continue
        if len(para) > MODERN_MAX_CHARS:
            sentences = re.split(r'[。！？；]', para)
            current = ""
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(current) + len(sent) <= MODERN_MAX_CHARS:
                    current += sent + "。"
                else:
                    if len(current) >= MODERN_MIN_CHARS:
                        chunks.append(current)
                    current = sent + "。"
            if len(current) >= MODERN_MIN_CHARS:
                chunks.append(current)
        else:
            chunks.append(para)
    return chunks

def split_classics_text(text: str) -> List[str]:
    """拆分古文文本"""
    sentences = re.split(r'[。！？；]', text)
    chunks = []
    current = ""
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(current) + len(sent) <= CLASSICS_MAX_CHARS:
            current += sent + "。"
        else:
            if len(current) >= CLASSICS_MIN_CHARS:
                chunks.append(current)
            current = sent + "。"
    if len(current) >= CLASSICS_MIN_CHARS:
        chunks.append(current)
    return chunks

def add_chunks_to_collection(collection, chunks, source_file, dry_run=False):
    """将片段添加到指定的集合中（去重）"""
    new_chunks = []
    new_metadatas = []
    
    for chunk in chunks:
        chunk_hash = get_text_hash(chunk)
        # 检查是否已经导入过
        if chunk_hash in imported_records:
            print(f"   ⏭️  跳过已存在片段: {chunk[:50]}...")
            continue
        new_chunks.append(chunk)
        new_metadatas.append({
            "source": os.path.basename(source_file),
            "type": collection.name,
            "file_path": source_file,
            "hash": chunk_hash
        })
        # 记录哈希
        imported_records[chunk_hash] = {
            "file": source_file,
            "timestamp": str(Path(source_file).stat().st_mtime)
        }
    
    if not new_chunks:
        print("   ℹ️  所有片段均已存在，无新增")
        return 0
    
    if dry_run:
        print(f"   🔍 干运行模式：将添加 {len(new_chunks)} 个片段")
        for i, chunk in enumerate(new_chunks[:3]):
            print(f"      {i+1}. {chunk[:80]}...")
        if len(new_chunks) > 3:
            print(f"      ... 还有 {len(new_chunks)-3} 个")
        return len(new_chunks)
    
    # 批量编码并添加
    print(f"   🧠 正在编码 {len(new_chunks)} 个片段...")
    embeddings = embed_model.encode(new_chunks, show_progress_bar=True).tolist()
    
    # 生成唯一ID
    base_id = collection.count()
    ids = [f"{collection.name}_inc_{base_id + i}" for i in range(len(new_chunks))]
    
    # 批量添加
    batch_size = 100
    for i in range(0, len(new_chunks), batch_size):
        collection.add(
            embeddings=embeddings[i:i+batch_size],
            documents=new_chunks[i:i+batch_size],
            metadatas=new_metadatas[i:i+batch_size],
            ids=ids[i:i+batch_size]
        )
    print(f"   ✅ 成功添加 {len(new_chunks)} 个片段")
    return len(new_chunks)

def process_file(file_path: str, dry_run=False):
    """处理单个文件：读取、预处理、分块、添加"""
    print(f"\n📄 处理文件: {file_path}")
    
    # 检查文件是否已经完整导入过（基于文件哈希）
    file_hash = get_file_hash(file_path)
    if file_hash in imported_records:
        print(f"   ⏭️  文件已导入过（哈希匹配），跳过")
        return 0
    
    # 读取文件
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
    except UnicodeDecodeError:
        try:
            with open(file_path, "r", encoding="gbk") as f:
                content = f.read()
        except Exception as e:
            print(f"   ❌ 无法读取文件: {e}")
            return 0
    
    if not content.strip():
        print("   ⚠️  文件内容为空")
        return 0
    
    # 判断类别
    category = classify_file(file_path)
    print(f"   📂 归类为: {'古言库' if category == 'classics' else '现代库'}")
    
    # 预处理和分块
    if category == "modern":
        processed = preprocess_modern_text(content)
        chunks = split_modern_text(processed)
        collection = modern_collection
    else:
        processed = preprocess_classics_text(content)
        chunks = split_classics_text(processed)
        collection = classics_collection
    
    if not chunks:
        print("   ⚠️  未生成任何有效片段")
        return 0
    
    print(f"   📊 生成了 {len(chunks)} 个原始片段")
    
    # 添加片段（去重）
    added = add_chunks_to_collection(collection, chunks, file_path, dry_run)
    
    # 如果成功添加了至少一个片段，记录文件哈希（避免重复处理整个文件）
    if added > 0 and not dry_run:
        imported_records[file_hash] = {
            "file": file_path,
            "timestamp": str(Path(file_path).stat().st_mtime),
            "added_chunks": added
        }
    
    return added

# ===================== 主程序 =====================
def main():
    parser = argparse.ArgumentParser(description="增量导入新资料到知识库")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不实际导入")
    args = parser.parse_args()
    
    if args.dry_run:
        print("\n⚠️  干运行模式：仅预览，不会修改知识库\n")
    else:
        print("\n🚀 正式导入模式：将向现有知识库添加新内容\n")
    
    total_added = 0
    all_files = []
    
    # 收集所有待处理的文件
    for folder in NEW_DATA_FOLDERS:
        folder_path = Path(folder)
        if not folder_path.exists():
            print(f"⚠️  文件夹不存在，跳过: {folder}")
            continue
        txt_files = list(folder_path.rglob("*.txt"))
        if not txt_files:
            print(f"⚠️  文件夹中没有 txt 文件: {folder}")
            continue
        all_files.extend(txt_files)
        print(f"📁 从 {folder} 找到 {len(txt_files)} 个 txt 文件")
    
    if not all_files:
        print("\n❌ 没有找到任何新文件，请检查 NEW_DATA_FOLDERS 配置")
        return
    
    print(f"\n📊 共发现 {len(all_files)} 个待处理文件")
    
    # 逐个处理
    for file_path in all_files:
        added = process_file(str(file_path), args.dry_run)
        total_added += added
    
    # 保存导入记录（干运行模式不保存）
    if not args.dry_run:
        with open(RECORD_FILE, "w", encoding="utf-8") as f:
            json.dump(imported_records, f, ensure_ascii=False, indent=2)
        print(f"\n💾 导入记录已保存到 {RECORD_FILE}")
    
    print("\n" + "="*60)
    print(f"📊 增量导入完成！")
    print(f"   新增片段总数: {total_added}")
    if args.dry_run:
        print("   (干运行模式，未实际修改知识库)")
    else:
        print(f"   现代库总量: {modern_collection.count()} 条")
        print(f"   古言库总量: {classics_collection.count()} 条")
    print("="*60)

if __name__ == "__main__":
    main()