# 中医药健康助手 RAG 系统

<img width="2858" height="1700" alt="网页版" src="https://github.com/user-attachments/assets/1c79c0fc-a889-41d4-b08d-02b8d4505ad3" />

一款基于**检索增强生成(RAG)技术**构建的专业中医健康智能助手，采用**双知识库架构**（现代中医标准+古典医籍），解决通用大模型中医知识不准确、幻觉严重的问题，为用户提供专业、安全、个性化的中医养生咨询服务。

## ✨ 项目特色
### 🔬 专业级中医知识增强
- **双知识库独立检索**：现代中医标准库 + 古典医籍库，分别优化检索策略
- **BGE-large-zh向量模型**：专为中文优化，中医专业术语理解更准确
- **增量导入机制**：支持随时添加新资料，不覆盖原有知识库
- **PDF强制OCR提取**：完美处理扫描版中医古籍和标准文档

### 🧠 智能对话体验
- **3轮上下文记忆**：支持代词指代理解，对话更自然连贯
- **多会话管理**：独立会话隔离，支持切换和历史记录查询
- **智能安全过滤**：严格区分养生建议和医疗诊断，合规安全
- **快捷问题面板**：内置常见中医养生问题，一键提问

### 📱 全平台支持
- **Web端**：Vue3 + Element Plus 现代化响应式界面
- **移动端**：UniApp 跨平台应用，支持iOS/Android
- **RESTful API**：标准接口，方便二次开发和集成

## 🚀 核心功能
| 功能模块 | 详细描述 |
|---------|----------|
| 中医养生问答 | 解答体质调理、食疗药膳、穴位按摩、四季养生等问题 |
| 古典医籍查询 | 检索《黄帝内经》《伤寒论》等经典原文及现代解读 |
| 智能上下文理解 | 支持"那怎么办？""它有什么功效？"等连续对话 |
| 多会话管理 | 创建多个独立会话，历史记录永久保存 |
| 知识库管理 | 一键重建知识库、增量导入新资料、自动去重 |
| 深色/浅色主题 | 支持主题切换，保护眼睛 |
| 回答复制功能 | 一键复制助手回答，方便保存分享 |

## 🛠️ 技术栈
### 后端技术
- **Web框架**：FastAPI
- **向量模型**：BAAI/bge-large-zh
- **向量数据库**：ChromaDB
- **大语言模型**：DeepSeek API
- **文本处理**：jieba、PyMuPDF、EasyOCR
- **数据处理**：NumPy、tqdm

### 前端技术
- **Web端**：Vue3 + Element Plus + Axios
- **移动端**：UniApp + uView UI
- **样式**：CSS3 + 响应式设计

## 📦 快速开始
### 1. 克隆仓库
```bash
git clone https://github.com/你的用户名/zhongyi-health-assistant.git
cd zhongyi-health-assistant
```
### 2.安装后端依赖
```bash
# 创建虚拟环境（推荐）
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# 安装依赖
pip install -r requirements.txt
```
### 3. 准备数据
- 将现代中医资料放入 data/processed/ 目录
- 将古典医籍放入 data/classics/ 目录
- 支持 TXT 和 PDF 格式，PDF 会自动进行 OCR 识别

### 4.构建知识库
```bash
# 处理TXT文件
python scripts/process_txt_files.py

# 处理PDF文件（扫描版也支持）
python scripts/extract_pdf_text.py

# 构建双知识库
python scripts/rebuild_knowledge.py
```
### 5.配置环境变量
在项目根目录创建 .env 文件：
```env
# DeepSeek API Key（在deepseek.com申请）
DEEPSEEK_API_KEY=你的DeepSeek_API_Key
```
### 6.启动后端服务
```bash
python main.py
```
服务将在 http://0.0.0.0:8000 启动，API 文档地址：http://localhost:8000/docs
### 7. 启动 Web 前端
```bash
cd frontend
npm install
npm run dev
```
访问 http://localhost:5173 即可使用

## 📁 项目目录结构
```plaintext
zhongyi-health-assistant/
├── data/                     # 数据目录
│   ├── raw/                  # 原始数据
│   ├── processed/            # 处理后的现代资料
│   └── classics/             # 古典医籍
├── scripts/                  # 工具脚本
│   ├── process_txt_files.py  # TXT文件处理
│   ├── extract_pdf_text.py   # PDF OCR提取
│   ├── rebuild_knowledge.py  # 知识库重建
│   ├── incremental_import.py # 增量导入
│   ├── check_db.py           # 数据库检查
│   └── test_api.py           # API测试
├── frontend/                 # Web前端代码
├── uniapp/                   # 移动端代码
├── chroma_db_zhongyi/        # 向量数据库（自动生成）
├── main.py                   # 后端主程序
├── requirements.txt          # 依赖清单
├── .env                      # 环境变量配置
└── README.md                 # 项目说明
```
## 📸 功能截图
### Web 端界面
<img width="2858" height="1700" alt="网页版" src="https://github.com/user-attachments/assets/daf01fb8-57d9-4099-a614-3d9f5f2a6a45" />

### 智能对话示例
<img width="2880" height="1704" alt="PC端提问以及回答界面" src="https://github.com/user-attachments/assets/eb89012b-1749-4e33-a059-876b9ca26610" />

### 移动端界面
<img width="465" height="1008" alt="手机app" src="https://github.com/user-attachments/assets/dc7ddd44-a6e8-46da-b649-653292dddb7c" />

## ⚠️ 重要声明
- **本系统仅提供中医养生健康建议，不构成医疗诊断和治疗方案。如有身体不适，请及时前往正规医疗机构就诊。**
## 📈 后续规划
- 支持语音输入和语音播报
- 增加体质自测功能
- 优化检索算法，提升回答准确性
- 增加食疗方推荐和食材功效查询
- 支持用户自定义知识库
- 部署 Docker 容器化方案
## 📄 许可证
- 本项目基于 MIT 许可证开源，仅供学习交流使用。
## 🙏 致谢
- 感谢 BAAI 提供的 BGE 向量模型
- 感谢 DeepSeek 提供的大模型 API
- 感谢所有开源中医资料的贡献者
## 📞 联系作者
- GitHub：fengwan12
- 邮箱：2412885472@qq.com
## ⭐ 如果这个项目对你有帮助，欢迎点个 Star 支持一下
