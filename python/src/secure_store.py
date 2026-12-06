"""Fernet 本机加解密；密钥以独占创建方式写入，避免并发初始化覆盖。"""
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from paths import fernet_key_file

FILE_MODE = 0o600
DIR_MODE = 0o700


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
            key = self._create_key_exclusively()
        try:
            Fernet(key)
        except (TypeError, ValueError) as exc:
            raise ValueError("本地加密密钥文件无效或已损坏") from exc
        if os.name != "nt":
            self.key_file.chmod(FILE_MODE)
        return key

    def _create_key_exclusively(self) -> bytes:
        key = Fernet.generate_key()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        try:
            fd = os.open(self.key_file, flags, FILE_MODE)
        except FileExistsError:
            # 另一个进程已先创建密钥，必须读取它而不是覆盖。
            return self.key_file.read_bytes()
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(key)
                file.flush()
                os.fsync(file.fileno())
        except Exception:
            self.key_file.unlink(missing_ok=True)
            raise
        return key

    def encrypt_secret(self, plaintext: str) -> str:
        if not isinstance(plaintext, str):
            raise TypeError("待加密内容必须是字符串")
        if plaintext == "":
            return ""
        return Fernet(self.load_or_create_key()).encrypt(
            plaintext.encode("utf-8")
        ).decode("ascii")

    def decrypt_secret(self, token: str) -> str:
        if token == "":
            return ""
        if not isinstance(token, str):
            raise TypeError("密文必须是字符串")
        try:
            return Fernet(self.load_or_create_key()).decrypt(
                token.encode("ascii")
            ).decode("utf-8")
        except (InvalidToken, UnicodeEncodeError, UnicodeDecodeError) as exc:
            raise ValueError("本地密钥无法解开已保存的本地秘密") from exc
