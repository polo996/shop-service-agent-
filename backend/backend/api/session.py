"""
会话 API：历史会话列表、会话详情
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.user import User
from backend.models.session import Session
from backend.models.message import Message
from backend.dependencies import get_current_user

router = APIRouter(prefix="/api/sessions", tags=["会话"])


@router.get("")
async def list_sessions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的历史会话列表"""
    total_q = select(func.count(Session.id)).where(
        Session.user_id == current_user.id
    )
    total = (await db.execute(total_q)).scalar()

    result = await db.execute(
        select(Session)
        .where(Session.user_id == current_user.id)
        .order_by(desc(Session.updated_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    sessions = result.scalars().all()

    items = []
    for s in sessions:
        # 取最后一条消息作为预览
        last_msg_result = await db.execute(
            select(Message.content)
            .where(Message.session_id == s.id)
            .order_by(desc(Message.created_at))
            .limit(1)
        )
        last_msg = last_msg_result.scalar_one_or_none()

        # 统计消息数
        count_q = select(func.count(Message.id)).where(Message.session_id == s.id)
        msg_count = (await db.execute(count_q)).scalar()

        items.append({
            "session_uid": s.session_uid,
            "title": s.title,
            "status": s.status,
            "last_message": last_msg[:100] if last_msg else "",
            "message_count": msg_count,
            "created_at": s.created_at.strftime("%Y-%m-%d %H:%M:%S") if s.created_at else "",
            "updated_at": s.updated_at.strftime("%Y-%m-%d %H:%M:%S") if s.updated_at else "",
        })

    return {
        "ok": True,
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{session_uid}")
async def get_session_detail(
    session_uid: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取会话详情（含完整对话记录）"""
    result = await db.execute(
        select(Session).where(
            Session.session_uid == session_uid,
            Session.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    # 单独查询消息（lazy="dynamic" 不支持 joinedload）
    msg_result = await db.execute(
        select(Message)
        .where(Message.session_id == session.id)
        .order_by(Message.created_at)
    )
    messages = []
    for msg in msg_result.scalars().all():
        messages.append({
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "intent": msg.intent,
            "sources": msg.sources,
            "feedback": msg.feedback,
            "feedback_text": msg.feedback_text,
            "follow_up_questions": msg.follow_up_questions,
            "created_at": msg.created_at.strftime("%Y-%m-%d %H:%M:%S") if msg.created_at else "",
        })

    return {
        "ok": True,
        "session": {
            "session_uid": session.session_uid,
            "title": session.title,
            "status": session.status,
            "created_at": session.created_at.strftime("%Y-%m-%d %H:%M:%S") if session.created_at else "",
            "updated_at": session.updated_at.strftime("%Y-%m-%d %H:%M:%S") if session.updated_at else "",
            "messages": messages,
        },
    }


@router.delete("/{session_uid}")
async def delete_session(
    session_uid: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除会话"""
    result = await db.execute(
        select(Session).where(
            Session.session_uid == session_uid,
            Session.user_id == current_user.id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    await db.delete(session)
    return {"ok": True, "message": "会话已删除"}
