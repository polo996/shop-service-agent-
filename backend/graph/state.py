"""
LangGraph 状态定义
"""
from typing import Any, Dict, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    """客服工作流状态"""

    # ---- 基础 ----
    session_id: str
    customer_query: str
    messages: List[Any]

    # ---- Gateway 分析 ----
    intent: str
    sentiment: str
    confidence: float
    extracted_info: Dict[str, str]

    # ---- 调度 ----
    current_agent: str
    next_agent: str
    route_target: str

    # ---- 子 Agent 结果 ----
    response: str
    api_error: Optional[str]
    agent_error: Optional[str]
    products: List[Dict]

    # ---- 转人工 ----
    handoff_triggered: bool
    handoff_reason: str

    # ---- 持久化 ----
    persisted_dialogue: List[Dict[str, Any]]
    tools_used: List[str]
    retry_count: int
