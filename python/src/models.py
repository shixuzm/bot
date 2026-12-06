"""Provider、模型元数据与能力标记的本地 Pydantic 模型。"""
from datetime import datetime, timezone
from enum import Enum
from urllib.parse import urlsplit
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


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
    model_id: str = Field(min_length=1)
    display_name: str | None = None
    context_window: int | None = Field(default=None, gt=0)
    max_output_tokens: int | None = Field(default=None, gt=0)
    tool_use: CapabilityState = CapabilityState.UNKNOWN
    image_in: CapabilityState = CapabilityState.UNKNOWN
    reasoning: CapabilityState = CapabilityState.UNKNOWN
    reasoning_levels: list[str] = Field(default_factory=list)
    # source 保留用于兼容旧配置；新代码可按能力字段记录来源。
    source: str = "manual"
    capability_sources: dict[str, str] = Field(default_factory=dict)
    fetched_at: datetime | None = None

    @field_validator("model_id")
    @classmethod
    def normalize_model_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("模型 ID 不能为空")
        return value

    @field_validator("reasoning_levels")
    @classmethod
    def normalize_reasoning_levels(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))


class ProviderProfile(BaseModel):
    id: str = Field(default_factory=new_profile_id, min_length=1)
    name: str = Field(min_length=1)
    protocol: ProviderProtocol
    base_url: str = Field(min_length=1)
    # 过渡内存字段：不落 Profile 元数据；运行时凭据由 ProviderCredentials 承载。
    headers: dict[str, str] = Field(default_factory=dict)
    models: list[ModelMeta] = Field(default_factory=list)
    default_model_id: str | None = None
    enabled: bool = True
    notes: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Provider 名称不能为空")
        return value

    @field_validator("base_url")
    @classmethod
    def normalize_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Provider Base URL 必须是有效的 HTTP 或 HTTPS URL")
        if parsed.username or parsed.password:
            raise ValueError("Base URL 不允许嵌入用户名或密码，请使用凭据字段")
        if parsed.query or parsed.fragment:
            raise ValueError("Base URL 不允许包含 query 或 fragment")
        return value

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, values: dict[str, str]) -> dict[str, str]:
        normalized: dict[str, str] = {}
        for key, value in values.items():
            name = key.strip()
            if not name or any(ch in name for ch in "\r\n:"):
                raise ValueError("请求头名称无效")
            if not isinstance(value, str) or any(ch in value for ch in "\r\n"):
                raise ValueError(f"请求头值无效: {name}")
            normalized[name] = value
        return normalized

    @field_validator("default_model_id")
    @classmethod
    def normalize_default_model_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        return value

    @model_validator(mode="after")
    def validate_model_ids(self) -> "ProviderProfile":
        ids = [model.model_id for model in self.models]
        if len(ids) != len(set(ids)):
            raise ValueError("同一个 Provider 中不能存在重复模型 ID")
        if self.default_model_id and self.default_model_id not in set(ids):
            raise ValueError("default_model_id 必须对应 Profile 已配置的模型")
        return self
