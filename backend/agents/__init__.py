"""Agent 集合入口"""
from .base import AgentBase
from .gateway_agent import GatewayAgent
from .orchestrator import Orchestrator
from .shopping_guide import ShoppingGuideAgent
from .logistics_order import LogisticsOrderAgent
from .after_sales import AfterSalesAgent
from .human_handoff import HumanHandoffAgent


def create_all_agents(llm=None):
    """创建并初始化所有 Agent"""
    gateway = GatewayAgent()
    orchestrator = Orchestrator()
    shopping = ShoppingGuideAgent()
    logistics = LogisticsOrderAgent()
    after_sales = AfterSalesAgent()
    handoff = HumanHandoffAgent()

    for agent in [gateway, orchestrator, shopping, logistics, after_sales]:
        agent.set_llm(llm)

    return {
        "gateway": gateway,
        "orchestrator": orchestrator,
        "shopping_guide": shopping,
        "logistics_order": logistics,
        "after_sales": after_sales,
        "human_handoff": handoff,
    }
