"""
③-3 售后维权 Agent
职责：退款查询、退款政策、售后处理
"""
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage

from .base import AgentBase

AFTERSALES_PROMPT = """你是{shop_name}的售后专员「小智」。
请根据顾客的售后问题和以下信息，给出专业、耐心的回复。

退款政策：
{refund_policy}

历史上下文：
{context}

要求：
1. 先理解顾客问题的核心（退款？退货？质量问题？发错？）
2. 根据政策给出明确可执行的处理方案
3. 说明需要顾客配合的事项（如拍照、填写原因等）
4. 语气耐心、真诚，让顾客感到被重视
5. 如果需要人工介入，主动告知转接流程
"""

# 默认退款政策（可修改）
DEFAULT_REFUND_POLICY = (
    "7天无理由退货：商品完好，运费买家承担\n"
    "质量问题：提供照片核实后，运费我们承担\n"
    "发错/少发：核实后立即补发，运费我们承担\n"
    "物流破损：拍照留存，向快递索赔后为您退款\n"
    "退款时效：收到退货后3个工作日内退款"
)


class AfterSalesAgent(AgentBase):
    def __init__(self):
        super().__init__(
            name="售后Agent",
            description="退款、退货、投诉处理",
            capabilities=["退款查询", "退款政策", "退货指引", "投诉处理", "维权协助"],
        )

    def process(
        self,
        query: str,
        buyer_nick: str = "",
        context: str = "",
    ) -> Dict[str, Any]:
        """处理售后请求"""
        prompt = AFTERSALES_PROMPT.format(
            shop_name=self._shop_name(),
            refund_policy=DEFAULT_REFUND_POLICY,
            context=context or "无",
        )

        messages = [
            SystemMessage(content=prompt),
            HumanMessage(content=f"顾客售后问题：{query}\n买家：{buyer_nick}"),
        ]

        try:
            resp = self.llm.invoke(messages)
            return {"response": getattr(resp, "content", str(resp))}
        except Exception as e:
            return {
                "response": "售后系统暂时繁忙，请您稍等，或输入「人工」转接客服优先处理。",
                "error": str(e),
            }

    def _shop_name(self) -> str:
        from config import SHOP_NAME
        return SHOP_NAME
