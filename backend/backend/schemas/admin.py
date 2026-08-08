"""管理后台相关 Pydantic 模型"""
from pydantic import BaseModel


class DailyStatItem(BaseModel):
    date: str
    total_questions: int
    avg_response_time_ms: float
    like_count: int
    dislike_count: int
    intent_distribution: dict | None = None


class AdminStatsResponse(BaseModel):
    total_users: int
    total_sessions: int
    total_messages: int
    feedback_like_count: int
    feedback_dislike_count: int
    daily_stats: list[DailyStatItem]
