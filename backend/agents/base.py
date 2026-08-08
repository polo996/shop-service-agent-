"""
Agent 基类
"""
from typing import Any, Dict, List


class AgentBase:
    """所有 Agent 的基类"""

    def __init__(self, name: str, description: str, capabilities: List[str]):
        self.name = name
        self.description = description
        self.capabilities = capabilities
        self.llm = None

    def set_llm(self, llm):
        self.llm = llm

    def build_info(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "capabilities": self.capabilities,
        }

    # ---------- 共享工具方法 ----------

    @staticmethod
    def safe_get(d: Dict, *keys, default=""):
        """安全取值，避免 KeyError"""
        for k in keys:
            if isinstance(d, dict):
                d = d.get(k, default)
            else:
                return default
        return d if d is not None else default
