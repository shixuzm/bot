"""Fernet 本机加解密；API Key 与敏感请求头只保存密文，明文不写入文件或日志。"""
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from paths import fernet_key_file

FILE_MODE = 0o600


class SecureStore:
    def __init__(self, key_file: Path | None = None):
        self.key_file = key_file or fernet_key_file

    def load_or_create_key(self) -> bytes:
        self.key_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.key_file.exists():
            key = self.key_file.read_bytes()
            self.key_file.chmod(FILE_MODE)
            return key

        key = Fernet.generate_key()
        self.key_file.write_bytes(key)
        self.key_file.chmod(FILE_MODE)
        return key

    def encrypt_secret(self, plaintext: str) -> str:
        if plaintext == "":
            return ""
        fernet = Fernet(self.load_or_create_key())
        return fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt_secret(self, token: str) -> str:
        if token == "":
            return ""
        fernet = Fernet(self.load_or_create_key())
        try:
            return fernet.decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeEncodeError, UnicodeDecodeError) as exc:
            raise ValueError("本地密钥无法解开已保存的本地秘密") from exc
