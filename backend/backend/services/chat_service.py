"""
对话服务 — RAG 全链路编排
用户问题 → 意图识别 → 配额检查 → 路由知识库 → 向量检索
→ 拼接 Prompt（含多轮历史 + 知识来源）→ LLM 流式生成
→ 生成追问建议 → 保存 AI 消息 → 返回
"""
import json
import time
import datetime
from typing import AsyncGenerator, List, Dict, Any, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from config import (
    RAG_TOP_K,
    RAG_SCORE_THRESHOLD,
    FALLBACK_RESPONSE,
    MAX_CONTEXT_TURNS,
    SHOP_NAME,
)
from backend.models.user import User
from backend.models.session import Session
from backend.models.message import Message
from backend.models.knowledge_base import KnowledgeBase
from backend.core.vector_store import VectorStore
from backend.core.intent_classifier import classify_intent
from backend.core.follow_up_generator import generate_follow_ups
from backend.services.quota_service import check_quota, increment_quota
from graph.llm_client import get_llm
from langchain_core.messages import HumanMessage, SystemMessage


async def build_chat_context(
    db: AsyncSession,
    user_message: str,
    session_id_pk: int | None,
    user: User,
    kb_id: Optional[int] = None,
) -> Dict[str, Any]:
    """构建对话上下文：意图、知识库路由、检索结果、多轮历史"""
    # 1. 配额检查
    has_quota, remaining = await check_quota(user, db)
    if not has_quota:
        raise QuotaExceededError(f"今日提问次数已达上限，请明天再来")

    # 2. 意图识别
    intent_result = classify_intent(user_message)
    intent = intent_result["intent"]

    # 3. 路由知识库
    if kb_id:
        kb_result = await db.execute(
            select(KnowledgeBase).where(KnowledgeBase.id == kb_id)
        )
        kb = kb_result.scalar_one_or_none()
    else:
        kb = await _route_kb(db, user_message, intent)

    # 4. 向量检索
    search_results = []
    if kb:
        vs = VectorStore(kb.collection_name)
        doc_results = vs.search(user_message, top_k=RAG_TOP_K)
        faq_results = vs.search_faq(user_message, top_k=2)
        search_results = doc_results + faq_results
        search_results.sort(key=lambda x: x.get("score", 0), reverse=True)

    # 5. 多轮历史（最近 N 轮）
    history_messages = []
    if session_id_pk:
        history_result = await db.execute(
            select(Message)
            .where(Message.session_id == session_id_pk)
            .order_by(desc(Message.created_at))
            .limit(MAX_CONTEXT_TURNS * 2)
        )
        history_messages = list(reversed(history_result.scalars().all()))

    # 6. 判断是否触发兜底
    above_threshold = [r for r in search_results if r.get("score", 0) >= RAG_SCORE_THRESHOLD]
    is_fallback = len(above_threshold) == 0

    return {
        "intent": intent,
        "confidence": intent_result["confidence"],
        "kb": kb,
        "kb_id": kb.id if kb else None,
        "search_results": above_threshold[:RAG_TOP_K],
        "history_messages": history_messages,
        "is_fallback": is_fallback,
        "remaining_quota": remaining - 1,
    }


async def _route_kb(db: AsyncSession, query: str, intent: str) -> Optional[KnowledgeBase]:
    """自动路由到最相关的知识库"""
    result = await db.execute(select(KnowledgeBase))
    kbs = result.scalars().all()
    if not kbs:
        return None
    if len(kbs) == 1:
        return kbs[0]

    best_kb = kbs[0]
    best_score = 0.0
    for kb in kbs:
        try:
            vs = VectorStore(kb.collection_name)
            results = vs.search(query, top_k=1)
            if results and results[0].get("score", 0) > best_score:
                best_score = results[0]["score"]
                best_kb = kb
        except Exception:
            continue
    return best_kb


async def stream_chat_response(
    db: AsyncSession,
    user: User,
    user_message: str,
    session_id_pk: int,
    session_uid: str,
    kb_id: Optional[int] = None,
) -> AsyncGenerator[str, None]:
    """
    流式 RAG 对话生成器
    session 和 user_msg 已在 chat API 层提交，这里只做 LLM 调用 + 保存 AI 回复
    """
    start_time = time.time()

    # 重新查询 user 使其附加到当前 stream_db session（原 user 可能来自已关闭的 session）
    user_result = await db.execute(select(User).where(User.id == user.id))
    user = user_result.scalar_one()

    # ---- Step 1: 构建上下文 ----
    try:
        ctx = await build_chat_context(db, user_message, session_id_pk, user, kb_id)
    except QuotaExceededError as e:
        yield _sse({"type": "error", "content": str(e)})
        yield "data: [DONE]\n\n"
        return

    intent = ctx["intent"]
    kb = ctx["kb"]
    search_results = ctx["search_results"]
    history_messages = ctx["history_messages"]
    is_fallback = ctx["is_fallback"]

    # 发送状态
    yield _sse({
        "type": "status",
        "status": "analyzed",
        "intent": intent,
        "kb_name": kb.name if kb else "",
        "remaining_quota": ctx["remaining_quota"],
    })

    # 发送知识来源
    if search_results:
        sources = [
            {
                "doc_name": r.get("doc_name", r.get("question", "")),
                "snippet": (r.get("snippet") or r.get("text") or r.get("answer", ""))[:200],
                "score": r.get("score", 0),
            }
            for r in search_results
        ]
        yield _sse({"type": "sources", "items": sources})

    # ---- Step 2: 兜底 / LLM 生成 ----
    if is_fallback:
        full_response = FALLBACK_RESPONSE
        for token in full_response:
            yield _sse({"type": "token", "content": token})
            time.sleep(0.02)
    else:
        llm = get_llm()
        if llm is None:
            yield _sse({"type": "error", "content": "LLM 未配置"})
            yield "data: [DONE]\n\n"
            return

        system_prompt = _build_system_prompt(search_results, kb, history_messages)
        messages = [SystemMessage(content=system_prompt)]

        for hmsg in history_messages:
            if hmsg.role == "user":
                messages.append(HumanMessage(content=hmsg.content))
            elif hmsg.role == "assistant":
                from langchain_core.messages import AIMessage
                messages.append(AIMessage(content=hmsg.content))

        messages.append(HumanMessage(content=f"顾客问题：{user_message}"))

        full_response = ""
        try:
            for token in llm.stream_invoke(messages):
                full_response += token
                yield _sse({"type": "token", "content": token})
        except Exception as e:
            yield _sse({"type": "error", "content": f"LLM 调用失败: {e}"})
            yield "data: [DONE]\n\n"
            return

    # ---- Step 3: 生成追问建议 ----
    follow_ups = generate_follow_ups(user_message, full_response, intent)
    yield _sse({"type": "followup", "questions": follow_ups})

    # ---- Step 4: 保存 AI 回复 ----
    response_time = int((time.time() - start_time) * 1000)
    ai_msg = Message(
        session_id=session_id_pk,
        user_id=user.id,
        role="assistant",
        content=full_response,
        intent=intent,
        sources=[{
            "doc_name": r.get("doc_name", r.get("question", "")),
            "snippet": (r.get("snippet") or r.get("text") or r.get("answer", ""))[:200],
            "score": r.get("score", 0),
        } for r in search_results] if search_results else None,
        follow_up_questions=follow_ups,
        response_time_ms=response_time,
    )
    db.add(ai_msg)
    await db.flush()

    # 更新会话时间
    from sqlalchemy import update
    await db.execute(
        update(Session).where(Session.id == session_id_pk).values(updated_at=datetime.datetime.now())
    )

    # 增加配额
    await increment_quota(user, db)

    # 显式提交
    await db.commit()

    # ---- Step 5: 完成 ----
    yield _sse({
        "type": "done",
        "session_id": session_uid,
        "message_id": ai_msg.id,
        "intent": intent,
        "is_fallback": is_fallback,
    })
    yield "data: [DONE]\n\n"


def _build_system_prompt(
    search_results: List[Dict],
    kb: Optional[KnowledgeBase],
    history: List[Message],
) -> str:
    """构建 System Prompt（含知识库上下文 + 引用要求）"""
    shop = SHOP_NAME
    kb_name = kb.name if kb else "通用知识库"

    prompt = (
        f"你是「{shop}」的专业客服。请根据以下知识库「{kb_name}」中的内容回答顾客问题。\n\n"
    )

    if search_results:
        prompt += "参考知识（请基于以下内容回答，并在回答中标注来源）：\n"
        for i, r in enumerate(search_results, 1):
            source_name = r.get("doc_name") or r.get("question") or f"来源{i}"
            text = r.get("text") or r.get("answer") or r.get("snippet", "")
            prompt += f"[{i}] 来自《{source_name}》：{text[:200]}\n"
        prompt += "\n"

    prompt += "规则：基于知识回答，简洁准确，不编造。知识不足时建议联系人工客服。"
    return prompt


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


class QuotaExceededError(Exception):
    pass
