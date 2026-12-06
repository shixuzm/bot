"""兼容旧导入路径；新代码请从 bot.storage.paths 导入。"""
from bot.storage.paths import (
    APP_NAME,
    cache_dir,
    config_dir,
    fernet_key_file,
    profiles_file,
    remote_cache_dir,
    secrets_file,
)

__all__ = [
    "APP_NAME", "cache_dir", "config_dir", "fernet_key_file",
    "profiles_file", "remote_cache_dir", "secrets_file",
]
