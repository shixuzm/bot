"""Fernet 本机加解密；密钥通过完整临时文件原子发布。"""
import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from .paths import fernet_key_file

FILE_MODE = 0o600
DIR_MODE = 0o700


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


class SecureStore:
    def __init__(self, key_file: Path | None = None):
        self.key_file = Path(key_file or fernet_key_file)

    def load_or_create_key(self) -> bytes:
        self.key_file.parent.mkdir(parents=True, exist_ok=True, mode=DIR_MODE)
        if os.name != "nt":
            self.key_file.parent.chmod(DIR_MODE)
        try:
            key = self.key_file.read_bytes()
        except FileNotFoundError:
            key = self._create_key_atomically()
        try:
            Fernet(key)
        except (TypeError, ValueError) as exc:
            raise ValueError("本地加密密钥文件无效或已损坏") from exc
        if os.name != "nt":
            self.key_file.chmod(FILE_MODE)
        return key

    def _create_key_atomically(self) -> bytes:
        key = Fernet.generate_key()
        fd, name = tempfile.mkstemp(
            dir=self.key_file.parent, prefix=self.key_file.name + ".", suffix=".tmp"
        )
        temp_path = Path(name)
        try:
            if os.name != "nt":
                os.fchmod(fd, FILE_MODE)
            with os.fdopen(fd, "wb") as file:
                file.write(key)
                file.flush()
                os.fsync(file.fileno())
            try:
                # 硬链接只会在完整临时文件已关闭后出现，避免其他进程读到半成品。
                os.link(temp_path, self.key_file)
                _fsync_directory(self.key_file.parent)
                return key
            except FileExistsError:
                return self.key_file.read_bytes()
        finally:
            temp_path.unlink(missing_ok=True)
            _fsync_directory(self.key_file.parent)

    def encrypt_secret(self, plaintext: str) -> str:
        if not isinstance(plaintext, str):
            raise TypeError("待加密内容必须是字符串")
        if plaintext == "":
            return ""
        return Fernet(self.load_or_create_key()).encrypt(
            plaintext.encode("utf-8")
        ).decode("ascii")

    def decrypt_secret(self, token: str) -> str:
        """只使用已存在的密钥解密；解密路径绝不创建或替换密钥。"""
        if token == "":
            return ""
        if not isinstance(token, str):
            raise TypeError("密文必须是字符串")
        try:
            key = self.key_file.read_bytes()
        except FileNotFoundError as exc:
            raise ValueError("本地加密密钥缺失；为保护现有密文，拒绝自动生成新密钥") from exc
        try:
            return Fernet(key).decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, TypeError, ValueError, UnicodeEncodeError, UnicodeDecodeError) as exc:
            raise ValueError("本地密钥无法解开已保存的本地秘密") from exc
