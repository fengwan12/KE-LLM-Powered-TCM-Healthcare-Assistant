# scripts/process_txt_files.py
from pathlib import Path
import os

def read_txt_file(txt_path):
    """读取TXT文件，尝试多种编码"""
    encodings = ['utf-8', 'gbk', 'gb2312', 'utf-16']
    
    for encoding in encodings:
        try:
            with open(txt_path, 'r', encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    
    # 如果所有编码都失败，尝试二进制读取
    try:
        with open(txt_path, 'rb') as f:
            content = f.read()
            # 尝试用最常见的编码解码
            for encoding in encodings:
                try:
                    return content.decode(encoding)
                except:
                    continue
    except:
        pass
    
    return ""

def main():
    """处理所有TXT文件"""
    raw_dir = Path("D:/AAA作业/毕业论文/系统/中医健康助手/data/raw")
    processed_dir = Path("D:/AAA作业/毕业论文/系统/中医健康助手/data/processed")
    processed_dir.mkdir(exist_ok=True)
    
    print("开始处理TXT文件...")
    
    # 查找所有TXT文件
    txt_files = []
    for txt_file in raw_dir.rglob("*.txt"):
        txt_files.append(txt_file)
    
    print(f"找到 {len(txt_files)} 个TXT文件")
    
    success_count = 0
    for txt_file in txt_files:
        print(f"处理: {txt_file.name}")
        
        # 读取文件
        content = read_txt_file(txt_file)
        
        if not content.strip():
            print(f"  ⚠️ 警告: 文件内容为空")
            continue
        
        # 简单清洗（去除首尾空白）
        cleaned_content = content.strip()
        
        # 保存到processed目录
        # 保持相对路径结构
        relative_path = txt_file.relative_to(raw_dir)
        output_path = processed_dir / relative_path
        
        # 确保输出目录存在
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(cleaned_content)
        
        print(f"  ✅ 已保存: {output_path}")
        success_count += 1
    
    print(f"\n处理完成！成功处理 {success_count}/{len(txt_files)} 个TXT文件")

if __name__ == "__main__":
    main()