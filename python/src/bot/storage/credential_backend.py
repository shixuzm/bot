"""凭据后端抽象及 Fernet 文件实现。"""
import json
import os
import tempfile
from pathlib import Path
from typing import Protocol, runtime_checkable

from .secure_store import SecureStore


def _fsync_directory(path: Path) -> None:
    """Persist directory-entry changes after atomic filesystem operations."""
    if os.name == "nt":
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    fd = os.open(path, flags)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class CredentialBackendError(ValueError):
    """凭据文件或单条凭据无法读取。"""


@runtime_checkable
class CredentialBackend(Protocol):
    """按命名空间与键读写秘密；调用方不依赖具体存储实现。"""

    def get_secret(self, namespace: str, key: str) -> str:
        ...

    def set_secret(self, namespace: str, key: str, value: str) -> None:
        ...

    def delete_secret(self, namespace: str, key: str) -> None:
        ...


class EncryptedFileCredentialBackend:
    """兼容现有 secrets.json 格式的本地加密凭据后端。"""

    FILE_MODE = 0o600

    def __init__(self, path: Path, secure_store: SecureStore):
        self.path = Path(path)
        self.secure_store = secure_store

    def get_secret(self, namespace: str, key: str) -> str:
        self._validate_key(namespace, key)
        data = self._read()
        record = data.get(namespace, {})
        if not isinstance(record, dict):
            raise CredentialBackendError(f"凭据命名空间损坏: {namespace}")
        token = record.get(key, "")
        if not token:
            return ""
        if not isinstance(token, str):
            raise CredentialBackendError(f"凭据记录格式错误: {namespace}/{key}")
        try:
            return self.secure_store.decrypt_secret(token)
        except (ValueError, TypeError) as exc:
            raise CredentialBackendError(
                f"凭据无法解密（本地密钥缺失、损坏或不匹配）: {namespace}/{key}"
            ) from exc

    def set_secret(self, namespace: str, key: str, value: str) -> None:
        self._validate_key(namespace, key)
        if not isinstance(value, str):
            raise TypeError("凭据值必须是字符串")
        data = self._read()
        if data and not self.secure_store.key_file.exists():
            raise CredentialBackendError(
                "本地加密密钥缺失且已有凭据密文；拒绝创建新密钥或修改现有凭据"
            )
        record = data.get(namespace, {})
        if not isinstance(record, dict):
            raise CredentialBackendError(f"凭据命名空间损坏: {namespace}")
        record = dict(record)
        if value == "":
            record.pop(key, None)
        else:
            record[key] = self.secure_store.encrypt_secret(value)
        if record:
            data[namespace] = record
        else:
            data.pop(namespace, None)
        self._write(data)

    def delete_secret(self, namespace: str, key: str) -> None:
        self._validate_key(namespace, key)
        data = self._read()
        record = data.get(namespace)
        if not isinstance(record, dict):
            return
        record = dict(record)
        record.pop(key, None)
        if record:
            data[namespace] = record
        else:
            data.pop(namespace, None)
        self._write(data)

    @staticmethod
    def _validate_key(namespace: str, key: str) -> None:
        if not namespace or not key or any(ord(ch) < 32 for ch in namespace + key):
            raise ValueError("凭据命名空间和键不能为空或包含控制字符")

    def _read(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CredentialBackendError(f"凭据文件损坏: {self.path.name}") from exc
        if not isinstance(value, dict):
            raise CredentialBackendError(f"凭据文件根节点格式错误: {self.path.name}")
        return value

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name != "nt":
            self.path.parent.chmod(0o700)
        fd, tmp_name = tempfile.mkstemp(
            dir=self.path.parent, prefix=self.path.name + ".", suffix=".tmp"
        )
        tmp_path = Path(tmp_name)
        try:
            if os.name != "nt":
                os.fchmod(fd, self.FILE_MODE)
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            tmp_path.replace(self.path)
            _fsync_directory(self.path.parent)
        finally:
            tmp_path.unlink(missing_ok=True)
