"""兼容旧导入路径；新代码请从 bot.domain.models 导入。"""
from bot.domain.models import (
    CapabilityState,
    ModelMeta,
    ProviderProfile,
    ProviderProtocol,
    new_profile_id,
    utc_now,
)

__all__ = [
    "CapabilityState",
    "ModelMeta",
    "ProviderProfile",
    "ProviderProtocol",
    "new_profile_id",
    "utc_now",
]
