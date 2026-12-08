"""本地 Profile 仓库：元数据与密文通过可恢复事务协调写入。"""
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import portalocker

from bot.domain.models import ProviderProfile, utc_now
from providers.credentials import ProviderCredentials
from .paths import cache_dir as default_cache_dir
from .paths import config_dir as default_config_dir
from .paths import profiles_file, remote_cache_dir, secrets_file
from .secure_store import SecureStore
from ._filesystem import ensure_directory, fsync_directory

FILE_MODE = 0o600
_CACHE_NAME = re.compile(r"[A-Za-z0-9_.-]+")


class ConfigRepository:
    def __init__(self, config_path=None, cache_path=None, secure_store=None, credential_backend=None):
        self.config_dir = Path(config_path or default_config_dir)
        self.cache_dir = Path(cache_path or default_cache_dir)
        self.profiles_file = self.config_dir / profiles_file.name
        self.secrets_file = self.config_dir / secrets_file.name
        self.remote_cache_dir = self.cache_dir / remote_cache_dir.name
        self.journal_file = self.config_dir / "profiles.transaction.json"
        self.lock_file = self.config_dir / "profiles.lock"
        self.secure_store = secure_store or SecureStore(self.config_dir / "fernet.key")
        if credential_backend is None:
            from .credential_backend import EncryptedFileCredentialBackend
            credential_backend = EncryptedFileCredentialBackend(self.secrets_file, self.secure_store)
        self.credential_backend = credential_backend

    def list_profiles(self):
        with self._locked():
            self._recover_transaction()
            metadata = self._read_json(self.profiles_file, [])
            if not isinstance(metadata, list):
                raise ValueError("Profile 元数据根节点必须是数组")
            profiles = []
            for item in metadata:
                profiles.append(ProviderProfile(**item))
            return profiles

    def get_profile(self, profile_id):
        with self._locked():
            self._recover_transaction()
            metadata = self._read_json(self.profiles_file, [])
            if not isinstance(metadata, list):
                raise ValueError("Profile 元数据根节点必须是数组")
            for item in metadata:
                if item.get("id") == profile_id:
                    return ProviderProfile(**item)
            return None

    def save_profile(self, profile, api_key=None, credentials: ProviderCredentials | None = None):
        """保存 Profile 元数据；凭据必须通过独立参数传入，不挂载到 Profile 对象。"""
        self._ensure_config_dir()
        with self._locked():
            self._recover_transaction()
            metadata = self._read_json(self.profiles_file, [])
            secrets = self._read_json(self.secrets_file, {})
            if not isinstance(metadata, list) or not isinstance(secrets, dict):
                raise ValueError("本地 Profile 或凭据文件结构损坏")
            existing_data = next((item for item in metadata if item.get("id") == profile.id), None)
            profile.created_at = (
                ProviderProfile(**existing_data).created_at if existing_data else utc_now()
            )
            profile.updated_at = utc_now()
            new_metadata = [item for item in metadata if item.get("id") != profile.id]
            serialized = profile.model_dump(mode="json", exclude_none=True)
            new_metadata.append(serialized)

            headers_json = (
                json.dumps(credentials.headers, ensure_ascii=False, sort_keys=True)
                if credentials is not None else None
            )
            api_key_value = credentials.api_key if credentials is not None else api_key
            if self._uses_file_backend():
                if secrets and not self.secure_store.key_file.exists():
                    raise ValueError(
                        "本地加密密钥缺失且已有凭据密文；拒绝创建新密钥或修改现有凭据"
                    )
                record = secrets.get(profile.id, {})
                if not isinstance(record, dict):
                    raise ValueError(f"Profile 凭据记录结构损坏: {profile.id}")
                record = dict(record)
                if api_key_value is not None:
                    if api_key_value:
                        record["api_key"] = self.secure_store.encrypt_secret(api_key_value)
                    else:
                        record.pop("api_key", None)
                if headers_json is not None:
                    record["headers"] = self.secure_store.encrypt_secret(headers_json)
                secrets[profile.id] = record
                self._commit_documents(new_metadata, secrets)
            else:
                previous = {
                    "api_key": self.credential_backend.get_secret(profile.id, "api_key"),
                    "headers": self.credential_backend.get_secret(profile.id, "headers"),
                }
                try:
                    if api_key_value is not None:
                        if api_key_value:
                            self.credential_backend.set_secret(profile.id, "api_key", api_key_value)
                        else:
                            self.credential_backend.delete_secret(profile.id, "api_key")
                    if headers_json is not None:
                        self.credential_backend.set_secret(profile.id, "headers", headers_json)
                    self._commit_documents(new_metadata, secrets)
                except Exception as exc:
                    rollback_failures = self._restore_external_secrets(profile.id, previous)
                    if rollback_failures:
                        raise RuntimeError("外部凭据写入失败，且回滚不完整；请检查凭据后端状态") from exc
                    raise
        return profile

    def delete_profile(self, profile_id):
        self._ensure_config_dir()
        with self._locked():
            self._recover_transaction()
            metadata = self._read_json(self.profiles_file, [])
            secrets = self._read_json(self.secrets_file, {})
            if not isinstance(metadata, list) or not isinstance(secrets, dict):
                raise ValueError("本地 Profile 或凭据文件结构损坏")
            # 不解密其他 Profile；损坏记录也可以被单独删除。
            new_metadata = [item for item in metadata if item.get("id") != profile_id]
            if self._uses_file_backend():
                secrets.pop(profile_id, None)
                self._commit_documents(new_metadata, secrets)
            else:
                previous = {
                    "api_key": self.credential_backend.get_secret(profile_id, "api_key"),
                    "headers": self.credential_backend.get_secret(profile_id, "headers"),
                }
                try:
                    self.credential_backend.delete_secret(profile_id, "api_key")
                    self.credential_backend.delete_secret(profile_id, "headers")
                    self._commit_documents(new_metadata, secrets)
                except Exception as exc:
                    rollback_failures = self._restore_external_secrets(profile_id, previous)
                    if rollback_failures:
                        raise RuntimeError("删除 Profile 失败，且外部凭据回滚不完整；请检查凭据后端状态") from exc
                    raise

    def backup_encryption_key(self, destination, passphrase):
        """Export an encrypted backup of the local file-backend key."""
        if not self._uses_file_backend():
            raise ValueError("当前凭据后端不使用本地 Fernet 密钥")
        with self._locked():
            self._recover_transaction()
            self.secure_store.create_encrypted_backup(destination, passphrase)

    def restore_encryption_key_backup(self, source, passphrase):
        """Restore a missing local key only after validating every stored ciphertext."""
        if not self._uses_file_backend():
            raise ValueError("当前凭据后端不使用本地 Fernet 密钥")
        with self._locked():
            self._recover_transaction()
            if self.secure_store.key_file.exists():
                raise FileExistsError("本地加密密钥已存在；拒绝覆盖")
            candidate_key = self.secure_store.decode_encrypted_backup(source, passphrase)
            secrets = self._read_json(self.secrets_file, {})
            if not isinstance(secrets, dict):
                raise ValueError("本地凭据文件结构损坏，拒绝恢复密钥")
            for namespace, record in secrets.items():
                if not isinstance(record, dict):
                    raise ValueError("本地凭据命名空间损坏，拒绝恢复密钥")
                for token in record.values():
                    if not isinstance(token, str):
                        raise ValueError("本地凭据记录格式错误，拒绝恢复密钥")
                    if token:
                        self.secure_store._decrypt_with_key(token, candidate_key)
            self.secure_store.install_key(candidate_key)

    def get_credentials(self, profile_id) -> ProviderCredentials:
        """显式读取运行时凭据；解密失败会向调用方报告，不伪装成空凭据。"""
        with self._locked():
            self._recover_transaction()
            api_key = self.credential_backend.get_secret(profile_id, "api_key")
            headers = self._read_headers(profile_id)
            return ProviderCredentials(api_key=api_key or "", headers=headers)

    def get_api_key(self, profile_id):
        """兼容旧调用方；新代码应使用 get_credentials。"""
        return self.get_credentials(profile_id).api_key

    def get_headers(self, profile_id):
        """兼容旧调用方；新代码应使用 get_credentials。"""
        return self.get_credentials(profile_id).headers

    def _uses_file_backend(self):
        from .credential_backend import EncryptedFileCredentialBackend
        return isinstance(self.credential_backend, EncryptedFileCredentialBackend)

    def _restore_external_secrets(self, profile_id, previous):
        # 回滚时必须区分恢复旧值与删除新建值；空值通过 delete_secret 清理。
        # 回滚失败必须反馈给调用方，不能静默留下部分凭据。
        failures = []
        for key, value in previous.items():
            try:
                if value:
                    self.credential_backend.set_secret(profile_id, key, value)
                else:
                    self.credential_backend.delete_secret(profile_id, key)
            except Exception:
                failures.append(key)
        return failures

    def _read_headers(self, profile_id):
        raw = self.credential_backend.get_secret(profile_id, "headers")
        if not raw:
            return {}
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Profile 请求头 JSON 损坏: {profile_id}") from exc
        if not isinstance(value, dict) or any(
            not isinstance(k, str) or not isinstance(v, str) for k, v in value.items()
        ):
            raise ValueError(f"Profile 请求头格式错误: {profile_id}")
        return value

    def save_remote_cache(self, name, payload):
        self._validate_cache_name(name)
        self._ensure_cache_dir()
        data = {"fetched_at": datetime.now(timezone.utc).isoformat(), "payload": payload}
        self._write_json(self.remote_cache_dir / f"{name}.json", data)

    def read_remote_cache(self, name):
        self._validate_cache_name(name)
        path = self.remote_cache_dir / f"{name}.json"
        if not path.exists():
            return None
        return self._read_json(path, {}).get("payload")

    def _locked(self):
        self._ensure_config_dir()
        return portalocker.Lock(str(self.lock_file), mode="a+", timeout=15)

    def _commit_documents(self, metadata, secrets):
        # 日志先持久化；任一文件替换中断后，下次访问会将两份目标文档补齐。
        journal = {"profiles": metadata, "secrets": secrets}
        self._write_json(self.journal_file, journal)
        self._recover_transaction()

    def _recover_transaction(self):
        if not self.journal_file.exists():
            return
        journal = self._read_json(self.journal_file, {})
        if not isinstance(journal, dict) or not isinstance(journal.get("profiles"), list) or not isinstance(journal.get("secrets"), dict):
            raise ValueError("Profile 事务日志损坏，拒绝覆盖现有配置")
        self._write_json(self.profiles_file, journal["profiles"])
        self._write_json(self.secrets_file, journal["secrets"])
        self.journal_file.unlink(missing_ok=True)
        fsync_directory(self.journal_file.parent)

    def _ensure_config_dir(self):
        ensure_directory(self.config_dir, 0o700)

    def _ensure_cache_dir(self):
        ensure_directory(self.remote_cache_dir, 0o700)

    def _validate_cache_name(self, name):
        if not _CACHE_NAME.fullmatch(name):
            raise ValueError("缓存名称只能包含字母、数字、下划线、点和短横线")

    def _read_json(self, path, default):
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"本地配置文件损坏: {path.name}") from exc

    def _write_json(self, path, data):
        ensure_directory(path.parent, 0o700)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
        tmp_path = Path(tmp_name)
        try:
            if os.name != "nt":
                os.fchmod(fd, FILE_MODE)
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            tmp_path.replace(path)
            fsync_directory(path.parent)
        finally:
            tmp_path.unlink(missing_ok=True)
