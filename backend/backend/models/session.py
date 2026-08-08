"""对话会话表"""
import datetime
import uuid
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def gen_session_uuid() -> str:
    return uuid.uuid4().hex[:12]


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_uid: Mapped[str] = mapped_column(
        String(32), unique=True, default=gen_session_uuid, index=True
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), default="新对话")
    knowledge_base_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("knowledge_bases.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | closed
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # relationships
    user = relationship("User", back_populates="sessions")
    messages = relationship("Message", back_populates="session", lazy="dynamic",
                            order_by="Message.created_at")
    knowledge_base = relationship("KnowledgeBase", back_populates="sessions")
