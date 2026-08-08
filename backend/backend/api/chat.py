"""
对话 API：SSE 流式对话
"""
import traceback

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from backend.database import async_session_factory
from backend.models.user import User
from backend.models.session import Session
from backend.models.message import Message
from backend.schemas.chat import ChatRequest
from backend.services.auth_service import decode_access_token
from backend.services.chat_service import stream_chat_response
from backend.core.intent_classifier import classify_intent
from config import MAX_QUESTION_LENGTH

router = APIRouter(prefix="/api/chat", tags=["对话"])


async def _auth_user(request: Request) -> User:
    """自包含鉴权：用独立 session 获取用户，session 立即关闭，不干扰后续操作"""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="请先登录")

    token = auth_header[7:]
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Token 无效")

    # 自包含 session：打开 → 查询 → 关闭，不留下任何打开的 session
    async with async_session_factory() as auth_db:
        result = await auth_db.execute(
            select(User).where(User.id == int(user_id))
        )
        user = result.scalar_one_or_none()
        if user is None or not user.is_active:
            raise HTTPException(status_code=401, detail="用户不存在或已禁用")
        # 用 expire_on_commit=False 的 session，user 对象在 session 关闭后仍可访问属性
        # 但为了安全，先访问需要的属性触发加载
        _ = user.id
        _ = user.daily_question_count
        _ = user.last_question_date
        _ = user.is_admin

    return user


@router.post("/stream")
async def chat_stream(
    req: ChatRequest,
    request: Request,
):
    """SSE 流式对话接口"""
    # 校验
    if len(req.message) > MAX_QUESTION_LENGTH:
        raise HTTPException(status_code=400, detail=f"消息过长，最多 {MAX_QUESTION_LENGTH} 字")
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="消息不能为空")

    # 自包含鉴权（不依赖 Depends，避免 get_db() session 生命周期冲突）
    current_user = await _auth_user(request)

    # ---- 查找或创建 Session（自包含 session，显式 commit）----
    async with async_session_factory() as setup_db:
        session_obj = None
        if req.session_id:
            result = await setup_db.execute(
                select(Session).where(
                    Session.session_uid == req.session_id,
                    Session.user_id == current_user.id,
                )
            )
            session_obj = result.scalar_one_or_none()
            if session_obj is None:
                raise HTTPException(status_code=404, detail="会话不存在")

        if session_obj is None:
            session_obj = Session(
                user_id=current_user.id,
                title=req.message.strip()[:50],
                knowledge_base_id=req.kb_id,
            )
            setup_db.add(session_obj)
            await setup_db.flush()
            await setup_db.refresh(session_obj)

        # 保存用户消息
        intent_result = classify_intent(req.message.strip())
        user_msg = Message(
            session_id=session_obj.id,
            user_id=current_user.id,
            role="user",
            content=req.message.strip(),
            intent=intent_result["intent"],
        )
        setup_db.add(user_msg)
        await setup_db.flush()

        session_uid = session_obj.session_uid
        session_id_pk = session_obj.id

        # 显式提交，确保数据在 StreamingResponse 启动前已持久化
        await setup_db.commit()

    # ---- 流式生成（独立 session，再次显式 commit）----
    async def stream_with_own_db():
        async with async_session_factory() as stream_db:
            try:
                async for event in stream_chat_response(
                    db=stream_db,
                    user=current_user,
                    user_message=req.message.strip(),
                    session_id_pk=session_id_pk,
                    session_uid=session_uid,
                    kb_id=req.kb_id,
                ):
                    yield event
            except Exception:
                traceback.print_exc()
                raise

    return StreamingResponse(
        stream_with_own_db(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
