"""
每日配额管理
"""
import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.user import User
from config import DAILY_QUESTION_LIMIT


async def check_quota(user: User, db: AsyncSession) -> tuple[bool, int]:
    """
    检查用户今日剩余配额
    返回 (是否还有配额, 剩余次数)
    """
    today = datetime.date.today()

    # 新的一天 → 重置计数
    if user.last_question_date != today:
        user.daily_question_count = 0
        user.last_question_date = today
        await db.flush()

    remaining = DAILY_QUESTION_LIMIT - user.daily_question_count
    return remaining > 0, max(remaining, 0)


async def increment_quota(user: User, db: AsyncSession):
    """提问后 +1"""
    today = datetime.date.today()
    if user.last_question_date != today:
        user.daily_question_count = 1
        user.last_question_date = today
    else:
        user.daily_question_count += 1
    await db.flush()
