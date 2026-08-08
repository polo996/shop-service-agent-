"""
反馈 API：点赞/踩、文字反馈
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.user import User
from backend.models.message import Message
from backend.dependencies import get_current_user

router = APIRouter(prefix="/api/feedback", tags=["反馈"])


class FeedbackRequest(BaseModel):
    message_id: int
    feedback: str = Field(pattern="^(like|dislike)$")  # like | dislike
    feedback_text: str | None = Field(default=None, max_length=500)


@router.post("")
async def submit_feedback(
    req: FeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """对 AI 回答进行反馈（点赞/踩，可选文字）"""
    result = await db.execute(
        select(Message).where(
            Message.id == req.message_id,
            Message.user_id == current_user.id,
            Message.role == "assistant",
        )
    )
    msg = result.scalar_one_or_none()
    if msg is None:
        raise HTTPException(status_code=404, detail="消息不存在或不可反馈")

    msg.feedback = req.feedback
    if req.feedback_text:
        msg.feedback_text = req.feedback_text

    await db.flush()

    return {
        "ok": True,
        "message": "感谢您的反馈！",
        "feedback": req.feedback,
    }
