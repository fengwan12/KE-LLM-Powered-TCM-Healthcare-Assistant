# scripts/verify_extraction.py
from pathlib import Path

def verify_results():
    """验证处理结果"""
    processed_dir = Path("../data/processed")
    
    if not processed_dir.exists():
        print("❌ processed目录不存在")
        return
    
    # 统计文件
    txt_files = list(processed_dir.rglob("*.txt"))
    
    print("="*60)
    print("数据提取验证报告")
    print("="*60)
    
    print(f"总共提取了 {len(txt_files)} 个文本文件")
    print("\n文件列表:")
    
    total_chars = 0
    for i, txt_file in enumerate(txt_files[:10], 1):  # 只显示前10个
        with open(txt_file, 'r', encoding='utf-8') as f:
            content = f.read()
            chars = len(content)
            total_chars += chars
        
        # 显示相对路径
        rel_path = txt_file.relative_to(processed_dir)
        print(f"{i:2d}. {rel_path} ({chars:,} 字符)")
    
    if len(txt_files) > 10:
        print(f"... 还有 {len(txt_files)-10} 个文件")
    
    print(f"\n总字符数: {total_chars:,}")
    print(f"平均每个文件: {total_chars//len(txt_files):,} 字符")
    
    # 检查几个示例文件的内容
    print("\n示例文件内容预览:")
    for i, txt_file in enumerate(txt_files[:3], 1):
        with open(txt_file, 'r', encoding='utf-8') as f:
            content = f.read()
            preview = content[:200] + "..." if len(content) > 200 else content
            print(f"\n示例 {i} ({txt_file.name}):")
            print(f"  {preview}")

if __name__ == "__main__":
    verify_results()