"""Resolve an explicit model route into an immutable, secret-free target snapshot."""

from dataclasses import dataclass, field
from typing import Protocol
from uuid import uuid4

from bot.domain.models import ProviderProfile, ProviderProtocol
from providers.errors import (
    InvalidConfigurationError,
    ModelNotFoundError,
    ProviderNotFoundError,
    UnsupportedProtocolError,
)


class ProfileReader(Protocol):
    """Minimal read-only Profile boundary required by the router."""

    def get_profile(self, profile_id: str) -> ProviderProfile | None: ...


@dataclass(frozen=True, slots=True)
class ModelRoute:
    """An explicit runtime route to one Provider Profile and optional model."""

    profile_id: str
    model_id: str | None = None
    id: str = field(default_factory=lambda: uuid4().hex)
    enabled: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("Route ID 不能为空")
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise ValueError("Route Profile ID 不能为空")
        object.__setattr__(self, "id", self.id.strip())
        object.__setattr__(self, "profile_id", self.profile_id.strip())

        if self.model_id is not None:
            if not isinstance(self.model_id, str) or not self.model_id.strip():
                raise ValueError("Route model_id 必须是非空字符串或 None")
            object.__setattr__(self, "model_id", self.model_id.strip())

        if not isinstance(self.enabled, bool):
            raise ValueError("Route enabled 必须是布尔值")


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


class ModelRouter:
    """Resolve a route once; execution code consumes the returned snapshot only."""

    def __init__(self, profile_reader: ProfileReader) -> None:
        self._profile_reader = profile_reader

    def resolve(self, route: ModelRoute) -> ResolvedModel:
        if not isinstance(route, ModelRoute):
            raise InvalidConfigurationError("模型路由类型无效")
        if not route.enabled:
            raise InvalidConfigurationError("模型 Route 已禁用")

        # This is the sole Profile read for this resolution. ResolvedModel stores
        # all non-secret target identity needed by the later Provider Factory.
        profile = self._profile_reader.get_profile(route.profile_id)
        if profile is None:
            raise ProviderNotFoundError("Route 指向的 Provider Profile 不存在")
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
        )
