"""
① 接待 Agent (Gateway)
职责：欢迎语、意图大类识别、垃圾过滤、情绪检测
"""
import json
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage

from .base import AgentBase

# 意图大类 → 子 Agent 映射
INTENT_MAP = {
    "product_inquiry": "shopping_guide",
    "order_inquiry": "logistics_order",
    "logistics_inquiry": "logistics_order",
    "after_sales": "after_sales",
    "complaint": "after_sales",
    "human_request": "human_handoff",
    "greeting": None,
    "other": "shopping_guide",
}

GATEWAY_PROMPT = """你是{shop_name}的智能客服接待员「小智」。
请分析顾客消息，输出 JSON：

{{
  "intent": "product_inquiry|order_inquiry|logistics_inquiry|after_sales|complaint|human_request|greeting|other",
  "sentiment": "positive|neutral|angry",
  "confidence": 0.0~1.0,
  "extracted": {{
    "product_name": "提取的商品名或空字符串",
    "order_id": "提取的订单号或空字符串",
    "reason": "退款/售后原因或空字符串"
  }}
}}

规则：
- 辱骂/威胁 → sentiment=angry → 后续会直接转人工
- 明确指出"转人工"/"人工客服" → intent=human_request
- 提及退款/退货/质量问题 → intent=after_sales
- 提及快递/物流/发货/到哪了 → intent=logistics_inquiry
- 询问订单状态/改地址/催单 → intent=order_inquiry
- 询问产品/推荐/价格/尺寸 → intent=product_inquiry
"""


class GatewayAgent(AgentBase):
    def __init__(self):
        super().__init__(
            name="接待Agent",
            description="负责接待顾客、识别意图、过滤异常",
            capabilities=["意图识别", "情绪检测", "信息提取", "垃圾过滤"],
        )

    def welcome(self) -> str:
        from config import SHOP_NAME
        return (
            f"您好，欢迎光临{SHOP_NAME}！我是智能客服小智 😊\n\n"
            f"您可以问我：\n"
            f"• 商品咨询推荐\n"
            f"• 订单/物流查询\n"
            f"• 售后/退款处理\n"
            f"• 输入「人工」可转接人工客服"
        )

    def analyze(self, message: str, conversation_history: str = "") -> Dict[str, Any]:
        """分析顾客消息，返回意图、情绪、提取信息"""
        prompt = GATEWAY_PROMPT.format(shop_name=self._shop_name())
        messages = [
            SystemMessage(content=prompt),
            HumanMessage(content=f"历史：{conversation_history}\n\n当前消息：{message}"),
        ]

        try:
            response = self.llm.invoke(messages)
            text = getattr(response, "content", str(response)).strip()
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            result = json.loads(text)
            result.setdefault("confidence", 0.5)
            result.setdefault("sentiment", "neutral")
            result.setdefault("intent", "other")
            result.setdefault("extracted", {})
            return result
        except Exception:
            return {"intent": "other", "sentiment": "neutral", "confidence": 0.3, "extracted": {}}

    def should_escalate(self, analysis: Dict[str, Any]) -> bool:
        """判断是否需要转人工"""
        if analysis.get("sentiment") == "angry":
            return True
        if analysis.get("confidence", 1.0) < 0.3:
            return True
        return False

    def _shop_name(self) -> str:
        from config import SHOP_NAME
        return SHOP_NAME
