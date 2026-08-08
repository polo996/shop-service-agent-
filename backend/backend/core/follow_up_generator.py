"""
追问建议生成 — AI 回答后自动生成 2-3 个追问建议
"""
import json
from typing import List

from graph.llm_client import get_llm
from langchain_core.messages import HumanMessage, SystemMessage

FOLLOW_UP_PROMPT = """根据以下对话，生成 2-3 个用户可能追问的问题建议。
只输出 JSON 数组，不要任何额外文本：

["问题1", "问题2", "问题3"]

用户问题：{user_question}
AI 回答：{ai_answer}
"""


def generate_follow_ups(user_question: str, ai_answer: str, intent: str = "") -> List[str]:
    """根据意图返回追问建议（本地规则，无需 LLM 调用）"""
    return _default_follow_ups(intent)


def _default_follow_ups(intent: str) -> List[str]:
    """根据意图返回默认追问建议"""
    defaults = {
        "product_inquiry": ["这个商品有什么优惠吗？", "可以退换吗？", "有类似的推荐吗？"],
        "after_sales": ["退款多久到账？", "需要自己承担运费吗？", "可以换别的商品吗？"],
        "logistics": ["能改地址吗？", "发什么快递？", "大概几天能到？"],
        "complaint": ["能帮我加急处理吗？", "怎么联系快递？", "可以补偿吗？"],
    }
    return defaults.get(intent, ["能再说详细一点吗？", "还有其他问题吗？", "怎么联系人工客服？"])
