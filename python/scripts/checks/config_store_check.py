"""PRD-02 本地配置、加密 Key 与远程缓存自检；不调用真实模型。"""
import tempfile
from pathlib import Path

from bot.storage.config_repo import ConfigRepository
from bot.domain.models import CapabilityState, ModelMeta, ProviderProfile, ProviderProtocol
from providers.credentials import ProviderCredentials


def expect_value_error(fn, label: str) -> None:
    try:
        fn()
    except ValueError:
        return
    raise AssertionError(label)


def make_profile() -> ProviderProfile:
    return ProviderProfile(
        name="DeepSeek",
        protocol=ProviderProtocol.OPENAI_CHAT,
        base_url="https://api.deepseek.com/",
        models=[
            ModelMeta(
                model_id="deepseek-flash",
                source="manual",
                tool_use=CapabilityState.UNKNOWN,
            )
        ],
    )


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo = ConfigRepository(config_path=root / "config", cache_path=root / "cache")

        assert repo.list_profiles() == []
        assert repo.get_profile("missing") is None
        assert repo.get_api_key("missing") == ""
        assert repo.get_headers("missing") == {}

        profile = make_profile()
        repo.save_profile(
            profile,
            credentials=ProviderCredentials(
                api_key="test-key",
                headers={"X-Api-Key": "secret-header"},
            ),
        )

        loaded = repo.get_profile(profile.id)
        assert loaded is not None
        assert loaded.base_url == "https://api.deepseek.com"
        assert not hasattr(loaded, "headers")
        credentials = repo.get_credentials(profile.id)
        assert credentials.api_key == "test-key"
        assert credentials.headers == {"X-Api-Key": "secret-header"}

        profile_raw = repo.profiles_file.read_text(encoding="utf-8")
        secrets_raw = repo.secrets_file.read_text(encoding="utf-8")
        assert "test-key" not in profile_raw
        assert "test-key" not in secrets_raw
        assert "secret-header" not in profile_raw
        assert "secret-header" not in secrets_raw

        repo.save_remote_cache("models", {"model_id": "deepseek-flash"})
        cached = repo.read_remote_cache("models")
        assert cached == {"model_id": "deepseek-flash"}

        for cache_name in ["bad/name", "bad name"]:
            expect_value_error(
                lambda name=cache_name: repo.save_remote_cache(name, {}),
                f"非法缓存名应拒绝: {cache_name}",
            )

        repo.delete_profile(profile.id)
        assert repo.get_profile(profile.id) is None
        assert repo.get_api_key(profile.id) == ""
        assert repo.get_headers(profile.id) == {}
        assert "headers" not in repo.profiles_file.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        edge = ConfigRepository(config_path=root / "config", cache_path=root / "cache")
        edge._ensure_config_dir()
        edge.profiles_file.write_text("{bad", encoding="utf-8")
        expect_value_error(lambda: edge.list_profiles(), "损坏 Profile JSON 应归一化为 ValueError")
        edge.secrets_file.write_text("{bad", encoding="utf-8")
        expect_value_error(lambda: edge.get_api_key("x"), "损坏 Secret JSON 应归一化为 ValueError")

        edge = ConfigRepository(config_path=root / "edge-config", cache_path=root / "edge-cache")
        profile = make_profile()
        edge.save_profile(profile, api_key="test-key")

        secrets = edge._read_json(edge.secrets_file, {})
        record = secrets[profile.id]
        record["api_key"] = "not-a-fernet-token"
        edge._write_json(edge.secrets_file, secrets)
        expect_value_error(lambda: edge.get_api_key(profile.id), "损坏 API Key 应归一化为 ValueError")

        record["headers"] = edge.secure_store.encrypt_secret("{broken")
        edge._write_json(edge.secrets_file, secrets)
        expect_value_error(lambda: edge.get_headers(profile.id), "损坏请求头 JSON 应归一化为 ValueError")

    print("PRD-02 本地 Profile、加密 Key、请求头与远程缓存边界自检通过")


if __name__ == "__main__":
    main()
