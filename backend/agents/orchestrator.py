"""
② 大脑调度层 (Orchestrator)
职责：
- 根据 Gateway 分析结果路由到子 Agent
- 维护跨 Agent 的对话上下文
- 异常兜底决策 → 触发转人工
- 重试计数 & 降级逻辑
"""
from typing import Any, Dict, Optional, Tuple

from .base import AgentBase
from .gateway_agent import INTENT_MAP


# 需要转人工的异常场景
HUMAN_ESCALATION_REASONS = {
    "api_unavailable": "系统服务暂时不可用，已为您转接人工客服",
    "max_retries": "您的问题比较复杂，已为您转接人工客服处理",
    "low_confidence": "为更准确地帮到您，已转接人工客服",
    "angry_customer": "非常理解您的心情，已为您转接专属客服优先处理",
    "sensitive_operation": "此操作需要人工审核，已为您转接",
}


class Orchestrator(AgentBase):
    def __init__(self):
        super().__init__(
            name="大脑调度层",
            description="负责任务路由、异常处理、转人工决策",
            capabilities=["路由分发", "异常兜底", "上下文管理", "降级控制"],
        )
        self.retry_counts: Dict[str, int] = {}  # session_id → retry count

    # ------------------------------------------------------------------
    # 路由
    # ------------------------------------------------------------------
    def route(self, gateway_analysis: Dict[str, Any]) -> str:
        """根据 Gateway 分析结果选择子 Agent"""
        intent = gateway_analysis.get("intent", "other")
        return INTENT_MAP.get(intent, "shopping_guide")

    # ------------------------------------------------------------------
    # 异常决策
    # ------------------------------------------------------------------
    def check_escalation(
        self,
        session_id: str,
        gateway_analysis: Dict[str, Any],
        api_error: Optional[str] = None,
        agent_error: Optional[str] = None,
    ) -> Tuple[bool, Optional[str]]:
        """
        判断是否需要转人工
        返回 (是否转人工, 转接原因)
        """
        # 1. 顾客情绪激动
        if gateway_analysis.get("sentiment") == "angry":
            return True, HUMAN_ESCALATION_REASONS["angry_customer"]

        # 2. 明确指出要人工
        if gateway_analysis.get("intent") == "human_request":
            return True, "已为您转接人工客服，请稍候"

        # 3. API 不可用
        if api_error and "API 调用失败" in api_error:
            return True, HUMAN_ESCALATION_REASONS["api_unavailable"]

        # 4. Agent 处理失败
        if agent_error:
            self.retry_counts[session_id] = self.retry_counts.get(session_id, 0) + 1
            if self.retry_counts[session_id] >= 3:
                self.retry_counts.pop(session_id, None)
                return True, HUMAN_ESCALATION_REASONS["max_retries"]

        # 5. 低置信度
        if gateway_analysis.get("confidence", 1.0) < 0.3:
            return True, HUMAN_ESCALATION_REASONS["low_confidence"]

        return False, None

    def reset_retry(self, session_id: str):
        """成功后重置重试计数"""
        self.retry_counts.pop(session_id, None)

    # ------------------------------------------------------------------
    # 上下文管理
    # ------------------------------------------------------------------
    def build_context(
        self,
        session_id: str,
        state: Dict[str, Any],
        max_turns: int = 5,
    ) -> str:
        """从 state 中取出最近 N 轮对话作为上下文"""
        records = state.get("persisted_dialogue") or []
        tail = records[-(max_turns * 2):]  # 每轮 = 用户 + AI 两条
        lines = []
        for msg in tail:
            role = "顾客" if msg.get("is_user") else "客服"
            ts = msg.get("timestamp", "")
            lines.append(f"[{ts}] {role}: {msg.get('content', '')}")
        return "\n".join(lines)
