"""
LangGraph 工作流定义
架构：Gateway → Orchestrator → Sub-Agents → Final Response

流程：
1. gateway_node      — 接待：意图识别、情绪检测、信息提取
2. orchestrator_node — 大脑：路由决策、异常检查（→ 可能直接转 final）
3. shopping_guide / logistics_order / after_sales / human_handoff
4. final_response_node — 统一输出格式化
"""
from datetime import datetime
from typing import Any, Dict

from langgraph.graph import StateGraph

from .state import AgentState
from .llm_client import get_llm
from agents import create_all_agents
from knowledge_base.rag_engine import get_rag


# ---- 全局实例 ----
_agents = None
_rag = None


def _get_agents():
    global _agents
    if _agents is None:
        _agents = create_all_agents(get_llm())
    return _agents


# ===================================================================
# 节点
# ===================================================================

def gateway_node(state: AgentState) -> AgentState:
    """接待节点：意图识别"""
    agents = _get_agents()
    gw = agents["gateway"]
    query = state.get("customer_query", "")

    state.setdefault("tools_used", [])
    state.setdefault("persisted_dialogue", [])
    state.setdefault("retry_count", 0)

    analysis = gw.analyze(query)
    state["intent"] = analysis.get("intent", "other")
    state["sentiment"] = analysis.get("sentiment", "neutral")
    state["confidence"] = analysis.get("confidence", 0.5)
    state["extracted_info"] = analysis.get("extracted", {})
    state["tools_used"].append("gateway_analysis")

    pd = list(state.get("persisted_dialogue") or [])
    pd.append({
        "content": query,
        "is_user": True,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
    state["persisted_dialogue"] = pd

    return state


def orchestrator_node(state: AgentState) -> AgentState:
    """大脑节点：路由决策 + 异常检测"""
    agents = _get_agents()
    orch = agents["orchestrator"]

    analysis = {
        "intent": state.get("intent", "other"),
        "sentiment": state.get("sentiment", "neutral"),
        "confidence": state.get("confidence", 0.5),
    }

    should_escalate, reason = orch.check_escalation(
        session_id=state.get("session_id", ""),
        gateway_analysis=analysis,
        api_error=state.get("api_error"),
        agent_error=state.get("agent_error"),
    )

    if should_escalate:
        state["route_target"] = "human_handoff"
        state["handoff_reason"] = reason or "系统自动转接"
    else:
        state["route_target"] = orch.route(analysis)

    state["tools_used"].append("orchestrator_route")
    return state


def shopping_guide_node(state: AgentState) -> AgentState:
    """导购子 Agent"""
    agents = _get_agents()
    rag = get_rag()

    agent = agents["shopping_guide"]
    query = state.get("customer_query", "")
    context = rag.get_context(query)

    result = agent.process(query=query, context=context)

    if result.get("error"):
        state["agent_error"] = result["error"]
        state["response"] = result.get("response", "导购服务异常")
    else:
        state["response"] = result["response"]
        agents["orchestrator"].reset_retry(state.get("session_id", ""))

    state["current_agent"] = agent.name
    state["products"] = result.get("products", [])
    state["tools_used"].append("shopping_guide")
    return state


def logistics_node(state: AgentState) -> AgentState:
    """物流/订单子 Agent"""
    agents = _get_agents()

    agent = agents["logistics_order"]
    extracted = state.get("extracted_info", {})

    result = agent.process(
        query=state.get("customer_query", ""),
        order_id=extracted.get("order_id", ""),
        buyer_nick=extracted.get("buyer_nick", ""),
    )

    if result.get("error"):
        state["agent_error"] = result["error"]
    else:
        agents["orchestrator"].reset_retry(state.get("session_id", ""))

    state["response"] = result["response"]
    state["current_agent"] = agent.name
    state["tools_used"].append("logistics_order")
    return state


def after_sales_node(state: AgentState) -> AgentState:
    """售后子 Agent"""
    agents = _get_agents()
    rag = get_rag()

    agent = agents["after_sales"]
    extracted = state.get("extracted_info", {})
    context = rag.get_context(state.get("customer_query", ""))

    result = agent.process(
        query=state.get("customer_query", ""),
        buyer_nick=extracted.get("buyer_nick", ""),
        context=context,
    )

    if result.get("error"):
        state["agent_error"] = result["error"]
    else:
        agents["orchestrator"].reset_retry(state.get("session_id", ""))

    state["response"] = result["response"]
    state["current_agent"] = agent.name
    state["tools_used"].append("after_sales")
    return state


def human_handoff_node(state: AgentState) -> AgentState:
    """转人工节点"""
    agents = _get_agents()
    handoff = agents["human_handoff"]

    reason = state.get("handoff_reason", "顾客要求转人工")
    extracted = state.get("extracted_info", {})

    result = handoff.handoff(
        reason=reason,
        session_id=state.get("session_id", ""),
        state=state,
        buyer_nick=extracted.get("buyer_nick", ""),
    )

    state["response"] = result["response"]
    state["handoff_triggered"] = True
    state["current_agent"] = "人工客服"
    state["tools_used"].append("human_handoff")
    return state


def final_response_node(state: AgentState) -> AgentState:
    """最终响应格式化"""
    agent_name = state.get("current_agent", "智能客服")
    response = state.get("response", "抱歉，无法处理您的请求")

    state["response"] = f"【{agent_name}】{response}"

    pd = list(state.get("persisted_dialogue") or [])
    pd.append({
        "content": response,
        "is_user": False,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
    state["persisted_dialogue"] = pd

    return state


# ===================================================================
# 路由函数
# ===================================================================
def route_after_orchestrator(state: AgentState) -> str:
    target = state.get("route_target", "shopping_guide")
    route_map = {
        "shopping_guide": "shopping_guide",
        "logistics_order": "logistics_order",
        "after_sales": "after_sales",
        "human_handoff": "human_handoff",
    }
    return route_map.get(target, "shopping_guide")


# ===================================================================
# 构建图
# ===================================================================
def make_graph():
    workflow = StateGraph(AgentState)

    workflow.add_node("gateway", gateway_node)
    workflow.add_node("orchestrator", orchestrator_node)
    workflow.add_node("shopping_guide", shopping_guide_node)
    workflow.add_node("logistics_order", logistics_node)
    workflow.add_node("after_sales", after_sales_node)
    workflow.add_node("human_handoff", human_handoff_node)
    workflow.add_node("final_response", final_response_node)

    workflow.set_entry_point("gateway")
    workflow.add_edge("gateway", "orchestrator")

    workflow.add_conditional_edges(
        "orchestrator",
        route_after_orchestrator,
        {
            "shopping_guide": "shopping_guide",
            "logistics_order": "logistics_order",
            "after_sales": "after_sales",
            "human_handoff": "human_handoff",
        },
    )

    workflow.add_edge("shopping_guide", "final_response")
    workflow.add_edge("logistics_order", "final_response")
    workflow.add_edge("after_sales", "final_response")
    workflow.add_edge("human_handoff", "final_response")

    workflow.set_finish_point("final_response")

    app = workflow.compile()
    print("[OK] 客服 LangGraph 工作流构建完成")
    return app
