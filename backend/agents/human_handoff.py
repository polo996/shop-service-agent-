"""
③-4 人工辅助 Agent
职责：转人工、生成对话摘要、工单创建、自动学习记录
"""
import uuid
from typing import Any, Dict, Optional


class HumanHandoffAgent:
    """人工客服转接器 — 转接的同时自动记录待学习问题"""

    def __init__(self):
        self.name = "人工辅助Agent"
        self.description = "转接人工客服、创建工单、生成摘要、持续学习"

    def handoff(
        self,
        reason: str,
        session_id: str = "",
        state: Optional[Dict[str, Any]] = None,
        buyer_nick: str = "",
    ) -> Dict[str, Any]:
        """执行转人工操作，同时自动创建学习记录"""
        summary = self._summarize(state)

        # ---------- 自动学习记录 ----------
        learned_id = None
        try:
            from knowledge_base.learned_store import get_learned_store
            store = get_learned_store()

            customer_query = ""
            intent = ""
            if state:
                customer_query = state.get("customer_query", "")
                intent = state.get("intent", "")
            if not customer_query:
                records = (state or {}).get("persisted_dialogue") or []
                for msg in reversed(records):
                    if msg.get("is_user"):
                        customer_query = msg.get("content", "")
                        break

            if customer_query.strip():
                record = store.add(
                    question=customer_query,
                    answer="",
                    context=summary,
                    session_id=session_id,
                    intent=intent,
                )
                learned_id = record["id"]
        except Exception:
            pass  # 学习记录失败不阻塞转人工

        return {
            "response": (
                f"{reason}\n\n"
                f"工单已生成，客服将尽快联系您。\n"
                f"在此期间您可以继续留言，消息会追加到工单中。\n\n"
                f"[工单信息]\n"
                f"会话ID: {session_id}\n"
                f"买家: {buyer_nick}\n"
                f"对话摘要: {summary}"
            ),
            "handoff_triggered": True,
            "learned_id": learned_id,
            "ticket": {
                "session_id": session_id,
                "buyer": buyer_nick,
                "reason": reason,
                "summary": summary,
            },
        }

    def _summarize(self, state: Optional[Dict[str, Any]]) -> str:
        """从 state 生成对话摘要"""
        if not state:
            return "无对话记录"
        records = state.get("persisted_dialogue") or []
        if not records:
            return "无对话记录"
        recent = records[-6:]
        lines = []
        for msg in recent:
            role = "顾客" if msg.get("is_user") else "客服"
            lines.append(f"{role}: {msg.get('content', '')[:100]}")
        return " | ".join(lines)

    def create_ticket(
        self,
        buyer_nick: str,
        reason: str,
        dialogue: str,
    ) -> str:
        """模拟创建工单，返回工单 ID"""
        ticket_id = f"TK-{uuid.uuid4().hex[:8].upper()}"
        print(f"[TICKET] 创建工单 {ticket_id} | 买家={buyer_nick} | 原因={reason}")
        print(f"[TICKET] 对话: {dialogue[:200]}")
        return ticket_id
