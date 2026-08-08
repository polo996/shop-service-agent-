"""
OpenAI 兼容 API 客户端（支持流式 + 非流式）
"""
import json
import time
from typing import Any, Dict, List, Optional

import requests

from config import (
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
    HTTP_TIMEOUT,
    HTTP_MAX_RETRIES,
)


class CustomResponse:
    def __init__(self, content: str):
        self.content = content


class LLMClient:
    """OpenAI 兼容 LLM 客户端"""

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "",
        model: str = "",
    ):
        self.api_key = api_key or OPENAI_API_KEY
        self.base_url = base_url or OPENAI_BASE_URL
        self.model = model or OPENAI_MODEL
        self.timeout = HTTP_TIMEOUT
        self.max_retries = HTTP_MAX_RETRIES
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

    # ------------------------------------------------------------------
    # 消息格式化
    # ------------------------------------------------------------------
    def _format_messages(self, messages) -> List[Dict]:
        fm = []
        for msg in messages:
            if hasattr(msg, "content"):
                if hasattr(msg, "type"):
                    role_map = {"human": "user", "ai": "assistant", "system": "system"}
                    role = role_map.get(msg.type, "user")
                    fm.append({"role": role, "content": msg.content})
                else:
                    fm.append({"role": "user", "content": msg.content})
            else:
                fm.append({"role": "user", "content": str(msg)})
        return fm

    def _safe_print(self, text: str):
        try:
            print(text)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 非流式
    # ------------------------------------------------------------------
    def invoke(self, messages):
        fm = self._format_messages(messages)
        self._safe_print(f"[LLM] invoke model={self.model} msgs={len(fm)}")

        for attempt in range(self.max_retries):
            try:
                resp = requests.post(
                    f"{self.base_url}/chat/completions",
                    json={"model": self.model, "messages": fm},
                    headers=self.headers,
                    timeout=self.timeout,
                )
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                return CustomResponse(content)
            except requests.exceptions.RequestException as e:
                self._safe_print(f"[LLM] attempt {attempt+1} failed: {e}")
                if attempt == self.max_retries - 1:
                    raise Exception(f"LLM 调用失败: {e}")
                time.sleep(2**attempt)

    # ------------------------------------------------------------------
    # 流式（token by token）
    # ------------------------------------------------------------------
    def stream_invoke(self, messages):
        fm = self._format_messages(messages)
        self._safe_print(f"[LLM] stream model={self.model} msgs={len(fm)}")

        for attempt in range(self.max_retries):
            try:
                resp = requests.post(
                    f"{self.base_url}/chat/completions",
                    json={"model": self.model, "messages": fm, "stream": True, "max_tokens": 512},
                    headers=self.headers,
                    timeout=self.timeout,
                    stream=True,
                )
                resp.raise_for_status()

                for line in resp.iter_lines(decode_unicode=True):
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        return
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk["choices"][0].get("delta", {})
                        token = delta.get("content", "")
                        if token:
                            yield token
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
                return
            except requests.exceptions.RequestException as e:
                self._safe_print(f"[LLM] stream attempt {attempt+1} failed: {e}")
                if attempt == self.max_retries - 1:
                    yield f"\n[调用失败: {e}]"
                else:
                    time.sleep(2**attempt)


# ---- 全局实例 ----
_llm: Optional[LLMClient] = None


def get_llm() -> Optional[LLMClient]:
    global _llm
    if _llm is None:
        if not OPENAI_API_KEY:
            print("[ERROR] API Key 未设置，LLM 不可用")
            return None
        _llm = LLMClient()
        print(f"[OK] LLM 初始化完成 model={OPENAI_MODEL}")
    return _llm
