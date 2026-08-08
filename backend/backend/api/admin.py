"""
管理后台 API：统计图表、全量会话
"""
import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.user import User
from backend.models.session import Session
from backend.models.message import Message
from backend.dependencies import get_admin_user

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


@router.get("/stats")
async def get_stats(
    days: int = Query(7, ge=1, le=90),
    current_user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """获取管理后台统计数据"""
    # 总量统计
    total_users = (await db.execute(select(func.count(User.id)))).scalar()
    total_sessions = (await db.execute(select(func.count(Session.id)))).scalar()
    total_messages = (await db.execute(select(func.count(Message.id)))).scalar()
    like_count = (await db.execute(
        select(func.count(Message.id)).where(Message.feedback == "like")
    )).scalar()
    dislike_count = (await db.execute(
        select(func.count(Message.id)).where(Message.feedback == "dislike")
    )).scalar()

    # 日均统计（最近 N 天）
    today = datetime.date.today()
    daily_stats = []
    for i in range(days - 1, -1, -1):
        day = today - datetime.timedelta(days=i)
        day_start = datetime.datetime.combine(day, datetime.time.min)
        day_end = datetime.datetime.combine(day, datetime.time.max)

        day_msgs = (await db.execute(
            select(func.count(Message.id)).where(
                Message.created_at >= day_start,
                Message.created_at <= day_end,
                Message.role == "user",
            )
        )).scalar() or 0

        day_likes = (await db.execute(
            select(func.count(Message.id)).where(
                Message.created_at >= day_start,
                Message.created_at <= day_end,
                Message.feedback == "like",
            )
        )).scalar() or 0

        day_dislikes = (await db.execute(
            select(func.count(Message.id)).where(
                Message.created_at >= day_start,
                Message.created_at <= day_end,
                Message.feedback == "dislike",
            )
        )).scalar() or 0

        # 平均响应时间
        avg_time_result = (await db.execute(
            select(func.avg(Message.response_time_ms)).where(
                Message.created_at >= day_start,
                Message.created_at <= day_end,
                Message.role == "assistant",
                Message.response_time_ms.isnot(None),
            )
        )).scalar()

        # 意图分布
        intent_result = await db.execute(
            select(Message.intent, func.count(Message.id)).where(
                Message.created_at >= day_start,
                Message.created_at <= day_end,
                Message.intent.isnot(None),
            ).group_by(Message.intent)
        )
        intent_dist = {row[0]: row[1] for row in intent_result.all()}

        daily_stats.append({
            "date": day.strftime("%Y-%m-%d"),
            "total_questions": day_msgs,
            "avg_response_time_ms": round(avg_time_result or 0, 2),
            "like_count": day_likes,
            "dislike_count": day_dislikes,
            "intent_distribution": intent_dist,
        })

    return {
        "ok": True,
        "total_users": total_users,
        "total_sessions": total_sessions,
        "total_messages": total_messages,
        "feedback_like_count": like_count,
        "feedback_dislike_count": dislike_count,
        "daily_stats": daily_stats,
    }


@router.get("/sessions")
async def list_all_sessions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """查看全量会话记录"""
    total = (await db.execute(select(func.count(Session.id)))).scalar()

    result = await db.execute(
        select(Session)
        .order_by(Session.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    sessions = result.scalars().all()

    items = []
    for s in sessions:
        # 查用户昵称
        user_result = await db.execute(select(User.nickname).where(User.id == s.user_id))
        user_nickname = user_result.scalar_one_or_none() or "未知用户"

        msg_count = (await db.execute(
            select(func.count(Message.id)).where(Message.session_id == s.id)
        )).scalar()

        items.append({
            "session_uid": s.session_uid,
            "user_nickname": user_nickname,
            "title": s.title,
            "status": s.status,
            "message_count": msg_count,
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M:%S") if s.created_at else "",
            "updated_at": s.updated_at.strftime("%Y-%m-%d %H:%M:%S") if s.updated_at else "",
        })

    return {"ok": True, "items": items, "total": total, "page": page, "page_size": page_size}
