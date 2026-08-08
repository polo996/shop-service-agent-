"""对话相关 Pydantic 模型"""
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: str | None = Field(default=None, description="会话 UID，不传则创建新会话")
    message: str = Field(min_length=1, max_length=500)
    kb_id: int | None = Field(default=None, description="指定知识库，不传则自动路由")


class ChatStreamEvent(BaseModel):
    """SSE 事件基类"""
    type: str
    content: str | None = None
    status: str | None = None


class SourceItem(BaseModel):
    doc_name: str
    snippet: str
    score: float


class FollowUpEvent(BaseModel):
    type: str = "followup"
    questions: list[str]
