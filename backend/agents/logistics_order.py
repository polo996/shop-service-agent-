"""
③-2 物流订单 Agent
职责：订单查询、物流追踪、配送问题
"""
from typing import Any, Dict

from .base import AgentBase


class LogisticsOrderAgent(AgentBase):
    def __init__(self):
        super().__init__(
            name="物流订单Agent",
            description="订单查询、物流追踪、配送咨询",
            capabilities=["订单查询", "物流轨迹", "修改地址", "催单"],
        )

    def process(
        self,
        query: str,
        order_id: str = "",
        buyer_nick: str = "",
        context: str = "",
    ) -> Dict[str, Any]:
        """处理订单/物流查询"""
        # 有订单号 → 给出友好提示
        if order_id:
            return {
                "response": (
                    f"已收到您的订单查询请求（订单号：{order_id}）。\n\n"
                    "当前系统暂未接入外部订单数据。\n"
                    "如需查询订单状态，建议您：\n"
                    "1. 直接在购物平台查看订单详情\n"
                    "2. 输入「人工」转接客服帮您查询\n\n"
                    "请问还有其他可以帮您的吗？"
                )
            }

        # 有买家昵称 → 友好提示
        if buyer_nick:
            return {
                "response": (
                    f"已收到您的查询请求。\n"
                    "当前系统暂未接入外部订单数据。\n"
                    "输入「人工」可转接客服帮您查询订单和物流信息。"
                )
            }

        # 无信息 → 引导提供
        return {
            "response": (
                "您好，为了帮您查询订单/物流，请提供以下任一信息：\n"
                "• 订单编号\n"
                "• 收件人手机号后4位\n"
                "• 购买时用的昵称\n\n"
                "也可以输入「人工」转接客服帮您查询 😊"
            )
        }
