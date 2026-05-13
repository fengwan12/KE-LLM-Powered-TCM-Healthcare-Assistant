# scripts/extract_pdf_force_ocr.py
"""
强制OCR解决方案 - 将所有PDF页面当作图片进行OCR识别
"""

import os
import io
import fitz  # PyMuPDF
import numpy as np
from PIL import Image
import easyocr
from pathlib import Path
import time
import warnings
warnings.filterwarnings('ignore')

class ForceOCRProcessor:
    def __init__(self, lang=['ch_sim', 'en']):
        """初始化OCR处理器"""
        print("🔄 初始化EasyOCR...")
        self.reader = easyocr.Reader(
            lang, 
            gpu=False,  # 使用CPU模式
            download_enabled=True,
            model_storage_directory='./models'
        )
        print("✅ EasyOCR初始化完成")
    
    def extract_text_from_pdf(self, pdf_path, dpi=300):
        """强制OCR提取PDF文本"""
        print(f"\n📄 处理文件: {Path(pdf_path).name}")
        
        all_text = []
        doc = fitz.open(pdf_path)
        
        for page_num in range(len(doc)):
            start_time = time.time()
            page = doc[page_num]
            
            print(f"  第{page_num+1}/{len(doc)}页: ", end="")
            
            # 将PDF页面转换为高质量图片
            try:
                # 提高DPI获取更清晰的图片
                matrix = fitz.Matrix(dpi/72, dpi/72)
                pix = page.get_pixmap(matrix=matrix)
                img_data = pix.tobytes("ppm")
                pil_image = Image.open(io.BytesIO(img_data))
                
                # 预处理图像（提高OCR准确率）
                pil_image = self.preprocess_image(pil_image)
                
                # OCR识别
                text = self.ocr_image(pil_image)
                
                if text.strip():
                    # 计算处理时间
                    elapsed = time.time() - start_time
                    char_count = len(text)
                    print(f"识别成功 - {char_count}字符 ({elapsed:.1f}秒)")
                    all_text.append(f"--- 第 {page_num+1} 页 ---\n{text}")
                else:
                    print("⚠️ 未识别到文字")
                    
            except Exception as e:
                print(f"❌ 处理失败: {str(e)[:50]}...")
        
        doc.close()
        return "\n\n".join(all_text)
    
    def preprocess_image(self, image):
        """图像预处理，提高OCR准确率"""
        try:
            # 转换为灰度图
            if image.mode != 'L':
                image = image.convert('L')
            
            # 使用numpy增强对比度
            img_array = np.array(image)
            
            # 直方图均衡化（增强对比度）
            from PIL import ImageOps
            image = ImageOps.equalize(image)
            
            # 二值化处理（可选）
            # threshold = 150
            # img_array = np.where(img_array > threshold, 255, 0)
            # image = Image.fromarray(img_array.astype('uint8'))
            
            return image
            
        except Exception:
            return image
    
    def ocr_image(self, image):
        """执行OCR识别"""
        try:
            # 转换为numpy数组
            img_array = np.array(image)
            
            # 使用EasyOCR识别
            results = self.reader.readtext(
                img_array,
                paragraph=True,  # 按段落输出
                detail=0,  # 只返回文本
                batch_size=5,
                width_ths=0.7,  # 合并行的宽度阈值
                ycenter_ths=0.5  # 合并行的垂直中心阈值
            )
            
            # 清理和合并结果
            text = self.clean_ocr_results(results)
            return text
            
        except Exception as e:
            print(f"OCR错误: {e}")
            return ""
    
    def clean_ocr_results(self, results):
        """清理OCR结果"""
        if not results:
            return ""
        
        cleaned_lines = []
        for line in results:
            line = str(line).strip()
            if line:
                # 去除常见的OCR错误
                line = line.replace('..', '.')
                line = line.replace('.,', ',')
                line = line.replace(' .', '.')
                line = ' '.join(line.split())  # 合并多余空格
                
                # 简单的中文检测（保留至少一个中文字符的行）
                if any('\u4e00' <= c <= '\u9fff' for c in line) or len(line) > 10:
                    cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)

def process_pdfs():
    """批量处理PDF文件"""
    # 设置路径
    raw_dir = Path("D:/AAA作业/毕业论文/系统/中医健康助手/data/raw")
    processed_dir = Path("D:/AAA作业/毕业论文/系统/中医健康助手/data/processed_ocr_force")
    processed_dir.mkdir(exist_ok=True, parents=True)
    
    # 查找PDF文件
    pdf_files = list(raw_dir.rglob("*.pdf"))
    pdf_files += list(raw_dir.rglob("*.PDF"))
    
    if not pdf_files:
        print("❌ 未找到PDF文件！")
        return
    
    print(f"🔍 找到 {len(pdf_files)} 个PDF文件")
    
    # 初始化OCR处理器
    processor = ForceOCRProcessor()
    
    # 处理每个PDF
    success_count = 0
    for i, pdf_file in enumerate(pdf_files, 1):
        print(f"\n{'='*50}")
        print(f"[{i}/{len(pdf_files)}] 处理: {pdf_file.name}")
        
        try:
            # 提取文本
            text = processor.extract_text_from_pdf(pdf_file, dpi=300)
            
            if text.strip():
                # 保存结果
                output_path = processed_dir / f"{pdf_file.stem}.txt"
                with open(output_path, 'w', encoding='utf-8', errors='ignore') as f:
                    f.write(text)
                
                # 统计信息
                char_count = len(text)
                print(f"✅ 已保存: {output_path.name} ({char_count:,} 字符)")
                success_count += 1
            else:
                print(f"⚠️ 未提取到文本内容")
                
                # 记录失败文件
                with open(processed_dir / "failed.txt", 'a', encoding='utf-8') as f:
                    f.write(f"{pdf_file.name}\n")
                    
        except Exception as e:
            print(f"❌ 处理失败: {e}")
    
    # 生成摘要
    print(f"\n{'='*50}")
    print(f"🎉 处理完成！")
    print(f"📊 成功: {success_count}/{len(pdf_files)}")
    print(f"📁 输出目录: {processed_dir.absolute()}")
    print('='*50)

if __name__ == "__main__":
    print("🚀 PDF强制OCR文本提取系统")
    print("📝 注意：此方案将所有PDF页面当作图片进行OCR识别")
    print("⏳ 处理时间可能较长，请耐心等待...")
    
    # 检查依赖
    try:
        import fitz
        import easyocr
        import numpy as np
        from PIL import Image
    except ImportError as e:
        print(f"❌ 缺少依赖库: {e}")
        print("请运行: pip install pymupdf easyocr pillow numpy")
        exit(1)
    
    # 开始处理
    process_pdfs()