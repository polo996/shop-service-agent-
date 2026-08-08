"""
全局配置中心
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ---- LLM ----
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "deepseek-chat")

# ---- 店铺 ----
SHOP_NAME = os.getenv("SHOP_NAME", "我的淘宝店")
SHOP_LOGO_URL = os.getenv("SHOP_LOGO_URL", "")

# ---- HTTP ----
HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "30"))
HTTP_MAX_RETRIES = int(os.getenv("HTTP_MAX_RETRIES", "3"))

# ---- 日志 ----
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# ---- FastAPI ----
APP_PORT = int(os.getenv("APP_PORT", "8000"))
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-please")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "168"))  # 7天

# ---- Flask ----
FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "change-me-in-production-please")

# ---- LangGraph ----
LANGGRAPH_API_URL = os.getenv("LANGGRAPH_API_URL", "http://127.0.0.1:2024").rstrip("/")
LANGGRAPH_GRAPH_NAME = os.getenv("LANGGRAPH_GRAPH_NAME", "taobao_customer_service")

# ---- 转人工阈值 ----
MAX_RETRY_ROUNDS = 3
LOW_CONFIDENCE_THRESHOLD = 0.6

# ---- Embedding ----
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", OPENAI_BASE_URL)

# ---- MySQL ----
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "kefu")

# ---- RAG ----
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "5"))
RAG_SCORE_THRESHOLD = float(os.getenv("RAG_SCORE_THRESHOLD", "0.5"))
MAX_QUESTION_LENGTH = int(os.getenv("MAX_QUESTION_LENGTH", "500"))
DAILY_QUESTION_LIMIT = int(os.getenv("DAILY_QUESTION_LIMIT", "100"))
MAX_CONTEXT_TURNS = int(os.getenv("MAX_CONTEXT_TURNS", "3"))

# ---- 文件上传 ----
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))

# ---- ChromaDB ----
CHROMA_DB_DIR = os.getenv("CHROMA_DB_DIR", "./chroma_db")

# ---- 兜底话术 ----
FALLBACK_RESPONSE = os.getenv(
    "FALLBACK_RESPONSE",
    "抱歉，我暂时无法回答这个问题。建议您联系人工客服获取更准确的帮助。"
)
