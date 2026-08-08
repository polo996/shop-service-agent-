"""
数据库连接（SQLAlchemy 异步）
- 优先 MySQL，配置了密码则用 MySQL
- 否则自动降级 SQLite（零配置、立刻可用）
"""
import os
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from config import MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE

# 判断使用 MySQL 还是 SQLite
USE_MYSQL = bool(MYSQL_PASSWORD)

if USE_MYSQL:
    DATABASE_URL = (
        f"mysql+aiomysql://{MYSQL_USER}:{MYSQL_PASSWORD}"
        f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
        "?charset=utf8mb4"
    )
    SYNC_DATABASE_URL = (
        f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}"
        f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
        "?charset=utf8mb4"
    )
    engine_kwargs = {"echo": False, "pool_size": 20, "max_overflow": 10}
else:
    # SQLite — 零配置，开发直接用
    DB_PATH = os.path.join(os.path.dirname(__file__), "..", "kefu.db")
    DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"
    SYNC_DATABASE_URL = f"sqlite:///{DB_PATH}"
    engine_kwargs = {"echo": False}
    print(f"[DB] MySQL 未配置密码，使用 SQLite: {DB_PATH}")

engine = create_async_engine(DATABASE_URL, **engine_kwargs)
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    """依赖注入：获取数据库会话"""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """创建所有表"""
    from backend.models import user, session, message, knowledge_base, document  # noqa: F401
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("[DB] 所有表已就绪")
