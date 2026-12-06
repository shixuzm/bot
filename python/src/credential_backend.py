"""凭据后端抽象。V1 使用本地 Fernet 文件；OS keyring 只留后置适配点。"""
from typing import Protocol, runtime_checkable


@runtime_checkable
class CredentialBackend(Protocol):
    """按命名空间与键读写秘密；未来系统凭据库实现该协议。"""

    def get_secret(self, namespace: str, key: str) -> str:
        ...

    def set_secret(self, namespace: str, key: str, value: str) -> None:
        ...

    def delete_secret(self, namespace: str, key: str) -> None:
        ...


class SystemKeyringNotEnabled(RuntimeError):
    """OS 凭据库尚未接入；V1 不导入 keyring 依赖。"""
