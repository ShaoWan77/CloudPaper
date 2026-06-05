# CloudPaper

CloudPaper 是一个面向云计算课程大作业的云端论文笔记知识库系统，模仿 Obsidian 的论文笔记、概念库和关系图体验。

## 功能

- 输入 arXiv 链接导入论文
- 上传 PDF 导入论文
- 自动提取 PDF 文本
- 使用 DeepSeek API 生成结构化 Markdown 论文笔记
- 自动抽取概念并建立论文-概念关系
- 论文库浏览
- 概念库浏览
- 关系图页面
- 单篇论文问答
- 无网络演示模式：一键生成内置云计算示例论文；未配置 DeepSeek key 时自动使用本地 fallback

当前版本是 MVP：使用 FastAPI BackgroundTasks、SQLite 和本地文件存储。后续可以升级为 Redis + Celery + PostgreSQL + MinIO + Vector DB。

## 配置 DeepSeek API Key

复制环境变量示例：

```bash
cp backend/.env.example backend/.env
```

编辑 `backend/.env`：

```bash
DEEPSEEK_API_KEY=你的 DeepSeek API Key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_TIMEOUT=90
```

如果不填写 `DEEPSEEK_API_KEY`，系统仍然可以运行，会使用本地规则生成笔记和回答，方便课堂无网演示。

## 快速启动

### 推荐：在项目根目录一键启动

第一次运行先安装依赖：

```bash
npm run install:all
```

然后在项目根目录直接运行：

```bash
npm run dev
```

这会同时启动：

- 后端：http://localhost:8000
- 前端：http://localhost:5173

如果你只想分别启动：

```bash
npm run dev:backend
npm run dev:frontend
```

### 手动启动后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 手动启动前端

```bash
cd frontend
npm install --cache ./.npm-cache
npm run dev
```

访问：

```text
http://localhost:5173
```

进入首页后可以直接点击“生成示例论文”，无需联网即可演示论文详情、概念库、关系图和问答。

### Docker Compose

```bash
docker compose up --build
```

## 项目结构

```text
backend/
  app/
    api/          REST API
    models/       SQLAlchemy models
    services/     arXiv, PDF parser, DeepSeek LLM, note generator, QA pipeline
    prompts/      改造后的论文解析 prompt
frontend/
  src/
    api/          API client
    styles/       CSS
    main.tsx      React app
docs/
  architecture.md 架构说明
```

## 课程汇报亮点

- 云端论文处理 Pipeline
- 异步任务模型
- 对象存储抽象
- 元数据数据库
- 知识图谱
- DeepSeek 驱动的单篇论文 RAG 问答原型
- 可扩展到微服务和 Kubernetes
