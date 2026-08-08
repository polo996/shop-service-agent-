"""认证相关 Pydantic 模型"""
from pydantic import BaseModel, Field, field_validator
import re


class RegisterRequest(BaseModel):
    phone: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=120)
    password: str = Field(min_length=6, max_length=50)
    nickname: str = Field(default="用户", max_length=50)

    @field_validator("phone")
    @classmethod
    def phone_or_email_required(cls, v, info):
        email = info.data.get("email")
        if not v and not email:
            raise ValueError("手机号或邮箱至少填写一项")
        if v and not re.match(r'^1[3-9]\d{9}$', v):
            raise ValueError("手机号格式不正确")
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v):
        if v and not re.match(r'^[^@]+@[^@]+\.[^@]+$', v):
            raise ValueError("邮箱格式不正确")
        return v


class LoginRequest(BaseModel):
    account: str = Field(min_length=1, max_length=120)  # 手机号或邮箱
    password: str = Field(min_length=1, max_length=50)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    nickname: str
    is_admin: bool


class UserInfo(BaseModel):
    id: int
    phone: str | None
    email: str | None
    nickname: str
    avatar_url: str
    is_admin: bool
    created_at: str

    class Config:
        from_attributes = True
