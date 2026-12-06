"""PR-2b 本地配置、加密 Key 与远程缓存自检；不调用真实模型。"""
import tempfile
from pathlib import Path

from config_repo import ConfigRepository
from models import CapabilityState, ModelMeta, ProviderProfile, ProviderProtocol


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo = ConfigRepository(config_path=root / "config", cache_path=root / "cache")

        profile = ProviderProfile(
            name="DeepSeek",
            protocol=ProviderProtocol.OPENAI_CHAT,
            base_url="https://api.deepseek.com/",
            headers={"X-Api-Key": "secret-header"},
            models=[
                ModelMeta(
                    model_id="deepseek-flash",
                    source="manual",
                    tool_use=CapabilityState.UNKNOWN,
                )
            ],
        )
        repo.save_profile(profile, api_key="test-key")

        loaded = repo.get_profile(profile.id)
        assert loaded is not None
        assert loaded.base_url == "https://api.deepseek.com"
        assert loaded.headers == {"X-Api-Key": "secret-header"}
        assert repo.get_api_key(profile.id) == "test-key"
        assert repo.get_headers(profile.id) == {"X-Api-Key": "secret-header"}

        profile_raw = repo.profiles_file.read_text(encoding="utf-8")
        secrets_raw = repo.secrets_file.read_text(encoding="utf-8")
        assert "test-key" not in profile_raw
        assert "test-key" not in secrets_raw
        assert "secret-header" not in profile_raw
        assert "secret-header" not in secrets_raw

        repo.save_remote_cache("models", {"model_id": "deepseek-flash"})
        cached = repo.read_remote_cache("models")
        assert cached == {"model_id": "deepseek-flash"}

        repo.delete_profile(profile.id)
        assert repo.get_profile(profile.id) is None
        assert repo.get_api_key(profile.id) == ""
        assert repo.get_headers(profile.id) == {}
        assert "headers" not in repo.profiles_file.read_text(encoding="utf-8")

    print("PR-2b 本地 Profile、加密 Key 与远程缓存自检通过")


if __name__ == "__main__":
    main()
