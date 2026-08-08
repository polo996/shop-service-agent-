"""
③-1 导购 Agent
职责：商品搜索、推荐、比价、库存查询
"""
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from .base import AgentBase

GUIDE_PROMPT = """你是{shop_name}的专业导购「小智」。
根据顾客的需求和店铺知识，给出专业、有说服力的推荐。

店铺知识：
{product_data}

要求：
1. 推荐最匹配的商品（1-3个），说清理由
2. 提及价格区间、核心卖点
3. 语气热情但不浮夸
4. 如果没有匹配商品，诚实告知并建议联系人工客服获取最新库存信息
"""


class ShoppingGuideAgent(AgentBase):
    def __init__(self):
        super().__init__(
            name="导购Agent",
            description="商品推荐、咨询、比价",
            capabilities=["商品搜索", "库存查询", "比价推荐", "卖点介绍"],
        )

    def process(
        self,
        query: str,
        context: str = "",
    ) -> Dict[str, Any]:
        """处理导购请求"""
        product_name = self._extract_product_name(query)

        prompt = GUIDE_PROMPT.format(
            shop_name=self._shop_name(),
            product_data=context or "暂无商品数据，请基于通用知识回答",
        )

        messages = [
            SystemMessage(content=prompt),
            HumanMessage(content=f"上下文：{context}\n顾客咨询：{query}"),
        ]

        try:
            resp = self.llm.invoke(messages)
            return {
                "response": getattr(resp, "content", str(resp)),
                "products": [],
            }
        except Exception as e:
            return {
                "response": "商品查询遇到问题，请稍后重试或联系人工客服。",
                "error": str(e),
            }

    def _extract_product_name(self, query: str) -> str:
        """简单提取商品名"""
        for prefix in ["有没有", "有卖", "想买", "推荐", "看看", "搜一下"]:
            query = query.replace(prefix, "")
        return query.strip().rstrip("吗？吗?!！。.?")

    def _shop_name(self) -> str:
        from config import SHOP_NAME
        return SHOP_NAME
