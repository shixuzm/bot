"""内部统一模型调用契约；不暴露厂商 SDK 请求或响应对象。"""
from enum import Enum

from pydantic import BaseModel, Field


class ChatRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ChatMessage(BaseModel):
    role: ChatRole
    content: str


class ModelRequest(BaseModel):
    model_id: str
    messages: list[ChatMessage]
    temperature: float | None = None
    max_tokens: int | None = None


class UsageInfo(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ModelResponse(BaseModel):
    model_id: str
    content: str
    finish_reason: str | None = None
    usage: UsageInfo | None = None


class ModelStreamEvent(BaseModel):
    type: str
    text_delta: str = ""
    usage: UsageInfo | None = None
