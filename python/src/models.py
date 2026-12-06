"""Provider、模型元数据与能力标记的本地 Pydantic 模型。"""
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_profile_id() -> str:
    return uuid4().hex


class ProviderProtocol(str, Enum):
    OPENAI_CHAT = "openai_chat"
    OPENAI_RESPONSES = "openai_responses"
    ANTHROPIC_MESSAGES = "anthropic_messages"
    GEMINI_NATIVE = "gemini_native"


class CapabilityState(str, Enum):
    UNKNOWN = "unknown"
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"


class ModelMeta(BaseModel):
    model_id: str
    display_name: str | None = None
    context_window: int | None = None
    max_output_tokens: int | None = None
    tool_use: CapabilityState = CapabilityState.UNKNOWN
    image_in: CapabilityState = CapabilityState.UNKNOWN
    reasoning: CapabilityState = CapabilityState.UNKNOWN
    reasoning_levels: list[str] = Field(default_factory=list)
    source: str = "manual"
    fetched_at: datetime | None = None


class ProviderProfile(BaseModel):
    id: str = Field(default_factory=new_profile_id)
    name: str
    protocol: ProviderProtocol
    base_url: str
    headers: dict[str, str] = Field(default_factory=dict)
    models: list[ModelMeta] = Field(default_factory=list)
    enabled: bool = True
    notes: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def normalize_base_url(self) -> "ProviderProfile":
        self.base_url = self.base_url.rstrip("/")
        return self
