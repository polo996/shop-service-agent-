"""用户表"""
import datetime
from sqlalchemy import String, Integer, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=True, default=None)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=True, default=None)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    nickname: Mapped[str] = mapped_column(String(50), default="用户")
    avatar_url: Mapped[str] = mapped_column(String(500), default="")
    daily_question_count: Mapped[int] = mapped_column(Integer, default=0)
    last_question_date: Mapped[datetime.date | None] = mapped_column(nullable=True)
    is_admin: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # relationships
    sessions = relationship("Session", back_populates="user", lazy="dynamic")
    messages = relationship("Message", back_populates="user", lazy="dynamic")
