"""兼容旧导入路径；新代码请从 bot.storage.credential_backend 导入。"""
from bot.storage.credential_backend import (
    CredentialBackend,
    CredentialBackendError,
    EncryptedFileCredentialBackend,
)

__all__ = ["CredentialBackend", "CredentialBackendError", "EncryptedFileCredentialBackend"]
