# 客服系统 — 后端

## 技术栈

- **Python 3.11+** + **FastAPI** + **Flask**
- **LangGraph** — 多智能体工作流编排
- **ChromaDB** — 向量存储与语义检索
- **SQLAlchemy 2.0** — ORM（MySQL / SQLite 自动切换）
- **JWT** (python-jose + bcrypt) — 用户认证

## 快速启动

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

复制 `.env.example` 为 `.env`，填入 LLM API Key：

```env
# 必填：LLM API Key（DeepSeek 或其他 OpenAI 兼容服务）
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_BASE_URL=https://api.deepseek.com/v1
OPENAI_MODEL=deepseek-chat

# 可选：生成随机密钥
SECRET_KEY=your-random-secret-key
```

### 3. 选择数据库

- **开发环境**：不填 `MYSQL_PASSWORD`，系统自动使用 SQLite（零配置）
- **生产环境**：填入 MySQL 密码即自动切换

```env
# 留空 = SQLite（开发推荐）
MYSQL_PASSWORD=

# 填入 = MySQL（生产推荐）
MYSQL_PASSWORD=your_mysql_password
```

### 4. 启动服务

```bash
# FastAPI 后端（端口 8000）
python -m backend.main
```

首次启动时：
- 自动创建数据库表
- 自动创建默认知识库
- 自动下载中文嵌入模型（text2vec-base-chinese, ~110MB）

### 5. 访问

| 地址 | 说明 |
|------|------|
| `http://localhost:8000/docs` | Swagger API 文档 |
| `http://localhost:8000/api/health` | 健康检查 |

## 项目结构

```
backend/
├── backend/                     # FastAPI 后端
│   ├── main.py                  # 入口
│   ├── database.py              # 数据库连接
│   ├── dependencies.py          # JWT 依赖
│   ├── models/                  # 数据模型
│   ├── schemas/                 # Pydantic 模型
│   ├── api/                     # API 路由
│   ├── services/                # 业务逻辑
│   └── core/                    # 核心模块（向量、解析、意图识别）
├── agents/                      # AI Agent
│   ├── gateway_agent.py         # 接待：意图识别
│   ├── orchestrator.py          # 调度：路由 + 转人工
│   ├── shopping_guide.py        # 导购
│   ├── logistics_order.py       # 物流订单
│   ├── after_sales.py           # 售后
│   └── human_handoff.py         # 转人工 + 持续学习
├── graph/                       # LangGraph 工作流
│   ├── state.py                 # 状态定义
│   ├── workflow.py              # 工作流图
│   └── llm_client.py            # LLM 客户端
├── knowledge_base/              # 知识库
│   ├── rag_engine.py            # RAG 引擎
│   ├── learned_store.py         # 持续学习
│   └── kb_config.yaml           # FAQ 配置
├── web/                         # Flask Web 端
│   ├── app.py                   # 入口
│   └── templates/               # HTML 模板
├── 数据库初始化脚本/
│   └── init.sql                 # 建表语句 + 初始数据
├── config.py                    # 全局配置
├── .env.example                 # 环境变量模板
├── requirements.txt             # 依赖
└── README.md                    # 本文件
```

## 环境变量完整列表

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `OPENAI_API_KEY` | (必填) | LLM API 密钥 |
| `OPENAI_BASE_URL` | `https://api.deepseek.com/v1` | LLM API 地址 |
| `OPENAI_MODEL` | `deepseek-chat` | 模型名称 |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | 嵌入模型 |
| `EMBEDDING_BASE_URL` | (同 OPENAI_BASE_URL) | 嵌入 API 地址，留空用本地模型 |
| `MYSQL_PASSWORD` | (空) | MySQL 密码，留空自动用 SQLite |
| `SECRET_KEY` | (建议修改) | JWT 签名密钥 |
| `RAG_TOP_K` | 5 | 检索返回条数 |
| `RAG_SCORE_THRESHOLD` | 0.5 | 相似度阈值 |
| `FALLBACK_RESPONSE` | "建议联系人工客服" | 兜底话术 |
| `CHUNK_SIZE` | 500 | 文档切片大小 |
| `DAILY_QUESTION_LIMIT` | 100 | 每日提问配额 |
