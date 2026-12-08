"""Fernet 本机加解密；密钥通过完整临时文件原子发布。"""
import base64
import json
import os
import secrets
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from ._filesystem import ensure_directory, fsync_directory
from .paths import fernet_key_file

FILE_MODE = 0o600
DIR_MODE = 0o700
_BACKUP_FORMAT = "bot-fernet-key-backup"
_BACKUP_VERSION = 1
_BACKUP_SCRYPT_N = 2**14
_BACKUP_SCRYPT_R = 8
_BACKUP_SCRYPT_P = 1


class SecureStore:
    def __init__(self, key_file: Path | None = None):
        self.key_file = Path(key_file or fernet_key_file)

    def load_or_create_key(self) -> bytes:
        ensure_directory(self.key_file.parent, DIR_MODE)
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
            with self.key_file.open("rb") as key_handle:
                os.fsync(key_handle.fileno())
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
                # 先发布完整密钥，再同步目录，确保硬链接目录项持久化。
                os.link(temp_path, self.key_file)
                fsync_directory(self.key_file.parent)
                return key
            except FileExistsError:
                return self.key_file.read_bytes()
        finally:
            temp_path.unlink(missing_ok=True)
            fsync_directory(self.key_file.parent)

    @staticmethod
    def _validate_backup_passphrase(passphrase: str) -> bytes:
        if not isinstance(passphrase, str):
            raise TypeError("备份口令必须是字符串")
        if len(passphrase) < 12:
            raise ValueError("备份口令至少需要 12 个字符")
        return passphrase.encode("utf-8")

    def create_encrypted_backup(self, destination: Path, passphrase: str) -> None:
        """Create an encrypted, exclusive backup of the existing Fernet key."""
        password = self._validate_backup_passphrase(passphrase)
        destination = Path(destination).resolve()
        if destination == self.key_file.resolve():
            raise ValueError("密钥备份不能覆盖原始密钥文件")
        if not destination.parent.is_dir():
            raise FileNotFoundError("密钥备份目标目录必须已存在")
        key = self.key_file.read_bytes()
        Fernet(key)

        salt = secrets.token_bytes(16)
        derived = Scrypt(
            salt=salt,
            length=32,
            n=_BACKUP_SCRYPT_N,
            r=_BACKUP_SCRYPT_R,
            p=_BACKUP_SCRYPT_P,
        ).derive(password)
        wrapping_key = base64.urlsafe_b64encode(derived)
        token = Fernet(wrapping_key).encrypt(key).decode("ascii")
        document = {
            "format": _BACKUP_FORMAT,
            "version": _BACKUP_VERSION,
            "kdf": {
                "name": "scrypt",
                "n": _BACKUP_SCRYPT_N,
                "r": _BACKUP_SCRYPT_R,
                "p": _BACKUP_SCRYPT_P,
                "salt": base64.urlsafe_b64encode(salt).decode("ascii"),
            },
            "cipher": "fernet",
            "token": token,
        }
        payload = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")

        fd, name = tempfile.mkstemp(
            dir=destination.parent, prefix=destination.name + ".", suffix=".tmp"
        )
        temp_path = Path(name)
        try:
            if os.name != "nt":
                os.fchmod(fd, FILE_MODE)
            with os.fdopen(fd, "wb") as file:
                file.write(payload)
                file.flush()
                os.fsync(file.fileno())
            # Hard-link publication is atomic and refuses to overwrite an existing backup.
            os.link(temp_path, destination)
            fsync_directory(destination.parent)
        finally:
            temp_path.unlink(missing_ok=True)
            fsync_directory(destination.parent)

    def decode_encrypted_backup(self, source: Path, passphrase: str) -> bytes:
        """Decrypt and validate a key backup without installing or modifying the key."""
        password = self._validate_backup_passphrase(passphrase)
        try:
            document = json.loads(Path(source).read_text(encoding="utf-8"))
            if (
                not isinstance(document, dict)
                or document.get("format") != _BACKUP_FORMAT
                or document.get("version") != _BACKUP_VERSION
                or document.get("cipher") != "fernet"
            ):
                raise ValueError
            kdf = document.get("kdf")
            if (
                not isinstance(kdf, dict)
                or kdf.get("name") != "scrypt"
                or kdf.get("n") != _BACKUP_SCRYPT_N
                or kdf.get("r") != _BACKUP_SCRYPT_R
                or kdf.get("p") != _BACKUP_SCRYPT_P
            ):
                raise ValueError
            salt = base64.b64decode(kdf["salt"], altchars=b"-_", validate=True)
            if len(salt) != 16:
                raise ValueError
            token = document["token"]
            if not isinstance(token, str):
                raise ValueError
            derived = Scrypt(
                salt=salt,
                length=32,
                n=_BACKUP_SCRYPT_N,
                r=_BACKUP_SCRYPT_R,
                p=_BACKUP_SCRYPT_P,
            ).derive(password)
            wrapping_key = base64.urlsafe_b64encode(derived)
            key = Fernet(wrapping_key).decrypt(token.encode("ascii"))
            Fernet(key)
            return key
        except (OSError, KeyError, TypeError, ValueError, UnicodeError, InvalidToken) as exc:
            raise ValueError("密钥备份口令错误或备份文件损坏") from exc

    def install_key(self, key: bytes) -> None:
        """Atomically install a validated key only when no key currently exists."""
        try:
            Fernet(key)
        except (TypeError, ValueError) as exc:
            raise ValueError("待恢复的本地加密密钥无效") from exc
        ensure_directory(self.key_file.parent, DIR_MODE)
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
            # A hard link provides atomic no-overwrite installation.
            os.link(temp_path, self.key_file)
            fsync_directory(self.key_file.parent)
        finally:
            temp_path.unlink(missing_ok=True)
            fsync_directory(self.key_file.parent)

    def replace_key_atomically(self, expected_key: bytes, new_key: bytes) -> None:
        """Replace the current key only if it still matches the expected old key."""
        try:
            Fernet(expected_key)
            Fernet(new_key)
        except (TypeError, ValueError) as exc:
            raise ValueError("密钥轮换材料无效") from exc
        ensure_directory(self.key_file.parent, DIR_MODE)
        fd, name = tempfile.mkstemp(
            dir=self.key_file.parent, prefix=self.key_file.name + ".", suffix=".tmp"
        )
        temp_path = Path(name)
        try:
            if os.name != "nt":
                os.fchmod(fd, FILE_MODE)
            with os.fdopen(fd, "wb") as file:
                file.write(new_key)
                file.flush()
                os.fsync(file.fileno())
            current_key = self.key_file.read_bytes()
            if current_key != expected_key:
                raise RuntimeError("本地密钥在轮换期间发生变化；拒绝覆盖")
            os.replace(temp_path, self.key_file)
            fsync_directory(self.key_file.parent)
        finally:
            temp_path.unlink(missing_ok=True)
            fsync_directory(self.key_file.parent)

    @staticmethod
    def _decrypt_with_key(token: str, key: bytes) -> str:
        try:
            return Fernet(key).decrypt(token.encode("ascii")).decode("utf-8")
        except (InvalidToken, TypeError, ValueError, UnicodeError) as exc:
            raise ValueError("候选密钥无法解开现有本地秘密") from exc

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
            return self._decrypt_with_key(token, key)
        except ValueError as exc:
            raise ValueError("本地密钥无法解开已保存的本地秘密") from exc
