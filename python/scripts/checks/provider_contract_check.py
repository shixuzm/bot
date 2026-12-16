"""PRD-02.1 契约自检：接口可导入、凭据不进普通序列化、Provider 层不依赖存储或厂商 SDK。"""
from contextlib import suppress
from pathlib import Path

from bot.domain.models import ModelMeta, ProviderProfile, ProviderProtocol

from providers.base import ModelClient, ProviderAdapter
from providers.compat import (
    DEFAULT_PROTOCOL,
    ensure_default_protocol,
    normalize_request,
    normalize_response,
    normalize_stream_event,
)
from providers.contracts import ChatMessage, ChatRole, ModelRequest, ModelResponse, ModelStreamEvent, UsageInfo
from providers.credentials import ProviderCredentials
from providers.errors import (
    InvalidConfigurationError,
    MissingCredentialError,
    ProviderError,
    StreamInterruptedError,
    UnsupportedProtocolError,
)


def check_contracts() -> None:
    message = ChatMessage(role=ChatRole.USER, content="hello")
    request = ModelRequest(
        model_id="model-a",
        messages=[message],
        temperature=0.2,
        max_tokens=128,
    )
    usage = UsageInfo(prompt_tokens=3, completion_tokens=5, total_tokens=8)
    response = ModelResponse(
        model_id="model-a",
        content="ok",
        finish_reason="stop",
        usage=usage,
    )
    event = ModelStreamEvent(type="text_delta", text_delta="ok", usage=None)

    assert request.messages == [message]
    assert response.usage == usage
    assert event.text_delta == "ok"

    model = ModelMeta(model_id="model-a")
    profile = ProviderProfile(
        name="demo",
        protocol=ProviderProtocol.OPENAI_CHAT,
        base_url="https://example.com/",
        models=[model],
        default_model_id="model-a",
    )
    assert profile.base_url == "https://example.com"
    assert profile.default_model_id == "model-a"
    assert not hasattr(profile, "headers")
    assert "headers" not in profile.model_dump(mode="json")

    with suppress(ValueError):
        ProviderProfile(
            name="bad-default",
            protocol=ProviderProtocol.OPENAI_CHAT,
            base_url="https://example.com/",
            models=[model],
            default_model_id="missing-model",
        )
        raise AssertionError("default_model_id 必须指向已配置模型")

    assert issubclass(MissingCredentialError, ProviderError)
    assert issubclass(StreamInterruptedError, ProviderError)


def check_credential_boundary() -> None:
    credentials = ProviderCredentials(
        api_key="secret-key",
        headers={"X-Api-Key": "secret-header"},
    )
    dumped = credentials.model_dump(mode="json")
    assert "api_key" not in dumped
    assert "headers" not in dumped

    shown = repr(credentials)
    assert "secret-key" not in shown
    assert "secret-header" not in shown
    profile = ProviderProfile(
        name="safe-profile",
        protocol=ProviderProtocol.OPENAI_CHAT,
        base_url="https://example.com",
    )
    assert "secret-key" not in repr(profile)
    assert "secret-header" not in repr(profile)


def check_default_compat() -> None:
    raw_request = {
        "model": "model-a",
        "messages": [{"role": "user", "content": "hi"}],
        "temperature": 0.1,
        "max_tokens": 64,
    }
    request = normalize_request(raw_request)
    assert request.model_id == "model-a"
    assert request.messages == [ChatMessage(role=ChatRole.USER, content="hi")]
    assert request.temperature == 0.1
    assert request.max_tokens == 64

    usage = UsageInfo(prompt_tokens=2, completion_tokens=3, total_tokens=5)
    response = ModelResponse(
        model_id="model-a",
        content="ok",
        finish_reason="stop",
        usage=usage,
    )
    event = ModelStreamEvent(type="text_delta", text_delta="ok", usage=None)
    response_payload = normalize_response(response)
    event_payload = normalize_stream_event(event)
    assert response_payload["usage"] == usage.model_dump(mode="json")
    assert event_payload["text_delta"] == "ok"

    error_event = ModelStreamEvent(
        type="error",
        error_code="provider_response_error",
        error_message="upstream response failed",
    )
    error_payload = normalize_stream_event(error_event)
    assert error_payload["error_code"] == "provider_response_error"
    assert error_payload["error_message"] == "模型服务返回无效响应"
    assert error_event.error_message == "upstream response failed"
    assert "error_message" not in error_event.model_dump(mode="json")
    assert "upstream response failed" not in repr(error_event)
    assert "upstream response failed" not in error_event.model_dump_json()

    secret_error = ModelStreamEvent(
        type="error",
        error_code="provider_response_error",
        error_message="Authorization: Bearer sk-test-do-not-leak",
    )
    for rendered in (
        repr(secret_error),
        str(secret_error.model_dump(mode="json")),
        secret_error.model_dump_json(),
        str(normalize_stream_event(secret_error)),
    ):
        assert "sk-test-do-not-leak" not in rendered
        assert "Authorization" not in rendered
    assert normalize_stream_event(
        ModelStreamEvent(type="error", error_code="unknown_upstream_code")
    )["error_message"] == "模型服务请求失败"

    ensure_default_protocol(DEFAULT_PROTOCOL)
    for protocol in ProviderProtocol:
        if protocol == DEFAULT_PROTOCOL:
            continue
        try:
            ensure_default_protocol(protocol)
        except UnsupportedProtocolError:
            pass
        else:
            raise AssertionError(f"未实现协议不应被默认兼容层接受: {protocol.value}")

    bad_request = {"model": "model-a", "messages": [{"role": "unknown", "content": "hi"}]}
    try:
        normalize_request(bad_request)
    except InvalidConfigurationError:
        pass
    else:
        raise AssertionError("非法消息角色应归一化为 InvalidConfigurationError")


def check_provider_dependencies() -> None:
    package = Path(__file__).resolve().parents[2] / "src" / "providers"
    forbidden = ("openai", "anthropic", "pydantic_ai", "bot.integrations", "bot.application", "config_repo", "secure_store", "from config import", "import config", "from bot.core.config import", "import bot.core.config")
    for source in package.glob("**/*.py"):
        text = source.read_text(encoding="utf-8")
        for item in forbidden:
            assert item not in text, f"{source.name} 不应依赖 {item}"


def main() -> None:
    check_contracts()
    check_credential_boundary()
    check_default_compat()
    check_provider_dependencies()
    assert issubclass(ProviderAdapter, object)
    assert issubclass(ModelClient, object)
    print("PRD-02.1 Provider 契约自检通过：接口、凭据边界与依赖隔离正常")


if __name__ == "__main__":
    main()
