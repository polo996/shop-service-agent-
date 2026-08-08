"""
FastAPI 主入口
智能客服系统 — 后端 API
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import APP_PORT, LOG_LEVEL, UPLOAD_DIR


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化，关闭时清理"""
    # 启动：创建上传目录、初始化数据库
    Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

    from backend.database import init_db
    await init_db()
    print(f"[OK] 数据库表已就绪")

    # 确保默认知识库存在
    from backend.services.kb_service import ensure_default_kb
    await ensure_default_kb()

    # 确保示例文档已导入（首次启动自动向量化）
    from backend.services.kb_service import ensure_sample_documents
    await ensure_sample_documents()

    # 预加载向量模型，避免首次请求等待
    from backend.core.vector_store import VectorStore
    VectorStore._init_client()
    print(f"[OK] 向量模型已预加载")

    print(f"[OK] 智能客服 API 启动: http://localhost:{APP_PORT}")
    print(f"[OK] API 文档: http://localhost:{APP_PORT}/docs")
    yield
    # 关闭
    print("[OK] 服务已关闭")


app = FastAPI(
    title="智能客服 API",
    version="2.0.0",
    description="基于 FastAPI + LangGraph + ChromaDB 的多智能体客服系统",
    lifespan=lifespan,
)

# CORS（开发阶段允许所有来源）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- 注册路由 ----
from backend.api.auth import router as auth_router
from backend.api.session import router as session_router
from backend.api.chat import router as chat_router
from backend.api.knowledge_base import router as kb_router
from backend.api.feedback import router as feedback_router
from backend.api.admin import router as admin_router

app.include_router(auth_router)
app.include_router(session_router)
app.include_router(chat_router)
app.include_router(kb_router)
app.include_router(feedback_router)
app.include_router(admin_router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}


# ---- 启动入口 ----
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=APP_PORT,
        log_level=LOG_LEVEL.lower(),
        reload=True,
    )
