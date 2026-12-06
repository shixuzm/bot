"""本地 Profile 配置仓库：元数据存 JSON，Key 与请求头只存 Fernet 密文。"""
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from models import ProviderProfile, utc_now
from paths import cache_dir as default_cache_dir
from paths import config_dir as default_config_dir
from paths import profiles_file, remote_cache_dir, secrets_file
from secure_store import SecureStore

FILE_MODE = 0o600
_CACHE_NAME = re.compile(r"[A-Za-z0-9_.-]+")


class ConfigRepository:
    def __init__(
        self,
        config_path: Path | None = None,
        cache_path: Path | None = None,
        secure_store: SecureStore | None = None,
    ):
        self.config_dir = config_path or default_config_dir
        self.cache_dir = cache_path or default_cache_dir
        self.profiles_file = self.config_dir / profiles_file.name
        self.secrets_file = self.config_dir / secrets_file.name
        self.remote_cache_dir = self.cache_dir / remote_cache_dir.name
        self.secure_store = secure_store or SecureStore(self.config_dir / "fernet.key")

    def list_profiles(self) -> list[ProviderProfile]:
        return [self._attach_headers(ProviderProfile(**item)) for item in self._read_json(self.profiles_file, [])]

    def get_profile(self, profile_id: str) -> ProviderProfile | None:
        for profile in self.list_profiles():
            if profile.id == profile_id:
                return profile
        return None

    def save_profile(
        self,
        profile: ProviderProfile,
        api_key: str | None = None,
    ) -> ProviderProfile:
        self._ensure_config_dir()
        profiles = self.list_profiles()
        existing = self.get_profile(profile.id)

        profile.created_at = existing.created_at if existing else utc_now()
        profile.updated_at = utc_now()

        profiles = [item for item in profiles if item.id != profile.id]
        profiles.append(profile)
        metadata = [item.model_dump(mode="json", exclude_none=True) for item in profiles]
        for item in metadata:
            item.pop("headers", None)
        self._write_json(self.profiles_file, metadata)

        secrets = self._read_json(self.secrets_file, {})
        record = secrets.get(profile.id)
        record = record if isinstance(record, dict) else {}
        if api_key is not None:
            if api_key == "":
                record.pop("api_key", None)
            else:
                record["api_key"] = self.secure_store.encrypt_secret(api_key)
        record["headers"] = self.secure_store.encrypt_secret(
            json.dumps(profile.headers, ensure_ascii=False, sort_keys=True)
        )
        secrets[profile.id] = record
        self._write_json(self.secrets_file, secrets)
        return profile

    def delete_profile(self, profile_id: str) -> None:
        profiles = [item for item in self.list_profiles() if item.id != profile_id]
        metadata = [item.model_dump(mode="json", exclude_none=True) for item in profiles]
        for item in metadata:
            item.pop("headers", None)
        self._write_json(self.profiles_file, metadata)
        secrets = self._read_json(self.secrets_file, {})
        secrets.pop(profile_id, None)
        self._write_json(self.secrets_file, secrets)

    def get_api_key(self, profile_id: str) -> str:
        record = self._secret_record(profile_id)
        return self.secure_store.decrypt_secret(record.get("api_key", ""))

    def get_headers(self, profile_id: str) -> dict[str, str]:
        record = self._secret_record(profile_id)
        token = record.get("headers", "")
        if not token:
            return {}
        try:
            return json.loads(self.secure_store.decrypt_secret(token))
        except json.JSONDecodeError as exc:
            raise ValueError("已保存的请求头 JSON 损坏") from exc

    def _attach_headers(self, profile: ProviderProfile) -> ProviderProfile:
        profile.headers = self.get_headers(profile.id)
        return profile

    def _secret_record(self, profile_id: str) -> dict:
        record = self._read_json(self.secrets_file, {}).get(profile_id)
        return record if isinstance(record, dict) else {}

    def save_remote_cache(self, name: str, payload: dict) -> None:
        self._validate_cache_name(name)
        self._ensure_cache_dir()
        data = {"fetched_at": datetime.now(timezone.utc).isoformat(), "payload": payload}
        self._write_json(self.remote_cache_dir / f"{name}.json", data)

    def read_remote_cache(self, name: str) -> dict | None:
        self._validate_cache_name(name)
        path = self.remote_cache_dir / f"{name}.json"
        if not path.exists():
            return None
        return self._read_json(path, {}).get("payload")

    def _ensure_config_dir(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.config_dir.chmod(0o700)

    def _ensure_cache_dir(self) -> None:
        self.remote_cache_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.remote_cache_dir.chmod(0o700)

    def _validate_cache_name(self, name: str) -> None:
        if not _CACHE_NAME.fullmatch(name):
            raise ValueError("缓存名称只能包含字母、数字、下划线、点和短横线")

    def _read_json(self, path: Path, default):
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"本地配置文件损坏: {path.name}") from exc

    def _write_json(self, path: Path, data) -> None:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with tmp_path.open("w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
            tmp_path.replace(path)
            path.chmod(FILE_MODE)
        finally:
            tmp_path.unlink(missing_ok=True)
