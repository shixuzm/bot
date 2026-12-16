"""Resolve an explicit model route into an immutable, secret-free target snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from bot.domain.models import ProviderProfile, ProviderProtocol, utc_now
from providers.errors import (
    InvalidConfigurationError,
    ModelNotFoundError,
    ProviderNotFoundError,
    RouteNotFoundError,
    UnsupportedProtocolError,
)


class ProfileReader(Protocol):
    """Minimal read-only Profile boundary required by the router."""

    def get_profile(self, profile_id: str) -> ProviderProfile | None: ...


class RouteReader(Protocol):
    """Read-only persistent Route boundary."""

    def get_route(self, route_id: str) -> ModelRoute | None: ...


class ModelRoute(BaseModel):
    """Persistent or in-memory explicit route to one Provider Profile and model."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    profile_id: str = Field(min_length=1)
    model_id: str | None = None
    enabled: bool = True
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("id", "profile_id")
    @classmethod
    def normalize_identifiers(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Route ID 和 Profile ID 不能为空")
        return value

    @field_validator("model_id")
    @classmethod
    def normalize_model_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Route model_id 必须是非空字符串或 None")
        return value


@dataclass(frozen=True, slots=True)
class ResolvedModel:
    """Immutable model target snapshot; never contains credentials or SDK clients."""

    route_id: str
    profile_id: str
    profile_name: str
    protocol: ProviderProtocol
    base_url: str
    model_id: str
    profile_version: str
    route_version: str = ""
    allow_private_network: bool = False


class ModelRouter:
    """Resolve a route once; execution code consumes the returned snapshot only."""

    def __init__(
        self,
        profile_reader: ProfileReader,
        route_reader: RouteReader | None = None,
    ) -> None:
        self._profile_reader = profile_reader
        self._route_reader = route_reader

    def resolve(self, route: ModelRoute | str) -> ResolvedModel:
        if isinstance(route, str):
            if self._route_reader is None:
                raise InvalidConfigurationError("按 ID 解析 Route 时必须配置 RouteReader")
            stored_route = self._route_reader.get_route(route)
            if stored_route is None:
                raise RouteNotFoundError("请求的模型 Route 不存在")
            route = stored_route
        if not isinstance(route, ModelRoute):
            raise InvalidConfigurationError("模型路由类型无效")
        if not route.enabled:
            raise InvalidConfigurationError("模型 Route 已禁用")

        # This is the sole Profile read for this resolution. ResolvedModel stores
        # all non-secret target identity needed by the later Provider Factory.
        profile = self._profile_reader.get_profile(route.profile_id)
        if profile is None or profile.id != route.profile_id:
            raise ProviderNotFoundError("Route 指向的 Provider Profile 不存在或 ID 不匹配")
        if not profile.enabled:
            raise InvalidConfigurationError("Provider Profile 已禁用")

        if profile.protocol != ProviderProtocol.OPENAI_CHAT:
            raise UnsupportedProtocolError(
                "当前 PydanticAI 原生 Provider 路径仅支持 OpenAI Chat-compatible 协议"
            )

        model_id = route.model_id or profile.default_model_id
        if not model_id:
            raise InvalidConfigurationError(
                "Route 未指定 model_id，且 Provider Profile 未配置默认模型"
            )

        available_models = {item.model_id for item in profile.models}
        if model_id not in available_models:
            raise ModelNotFoundError("Route 指定的模型未配置在 Provider Profile 中")

        return ResolvedModel(
            route_id=route.id,
            profile_id=profile.id,
            profile_name=profile.name,
            protocol=profile.protocol,
            base_url=profile.base_url,
            model_id=model_id,
            profile_version=profile.updated_at.isoformat(),
            route_version=route.updated_at.isoformat(),
            allow_private_network=profile.allow_private_network,
        )
