"""知识库相关 Pydantic 模型"""
from pydantic import BaseModel, Field


class KBCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)


class KBUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class KBInfo(BaseModel):
    id: int
    name: str
    description: str
    embedding_model: str
    document_count: int = 0
    created_at: str

    class Config:
        from_attributes = True


class DocumentInfo(BaseModel):
    id: int
    knowledge_base_id: int
    filename: str
    file_type: str
    file_size: int
    status: str
    chunk_count: int
    error_message: str | None
    created_at: str

    class Config:
        from_attributes = True


class FAQAddRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=2000)
