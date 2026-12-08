"""Provider 请求与流事件契约的单元测试。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from pydantic import ValidationError

from providers.compat import normalize_request, normalize_stream_event
from providers.errors import InvalidConfigurationError
from providers.contracts import (
    ChatMessage,
    ChatRole,
    ModelRequest,
    ModelResponse,
    ModelStreamEvent,
    StreamEventType,
    StreamEventValidator,
    UsageInfo,
)


class ModelRequestTests(unittest.TestCase):
    def test_valid_request_preserves_explicit_zero_values(self) -> None:
        request = ModelRequest(
            model_id="  model-a  ",
            messages=[ChatMessage(role=ChatRole.USER, content="hello")],
            temperature=0,
            max_tokens=1,
        )
        self.assertEqual(request.model_id, "model-a")
        self.assertEqual(request.temperature, 0)
        self.assertEqual(request.max_tokens, 1)

    def test_model_id_and_messages_must_not_be_empty(self) -> None:
        message = ChatMessage(role=ChatRole.USER, content="hello")
        for kwargs in (
            {"model_id": "   ", "messages": [message]},
            {"model_id": "model-a", "messages": []},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValidationError):
                ModelRequest(**kwargs)

    def test_temperature_and_max_tokens_boundaries(self) -> None:
        message = ChatMessage(role=ChatRole.USER, content="hello")
        for temperature in (-0.01, 2.01, True, False):
            with self.subTest(temperature=temperature), self.assertRaises(ValidationError):
                ModelRequest(model_id="model-a", messages=[message], temperature=temperature)
        for max_tokens in (0, -1, True):
            with self.subTest(max_tokens=max_tokens), self.assertRaises(ValidationError):
                ModelRequest(model_id="model-a", messages=[message], max_tokens=max_tokens)

    def test_invalid_role_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            ChatMessage(role="developer", content="hello")

    def test_compat_invalid_role_does_not_echo_input(self) -> None:
        secret = "Authorization: Bearer sk-test-role-secret"
        with self.assertRaises(InvalidConfigurationError) as raised:
            normalize_request({
                "model": "model-a",
                "messages": [{"role": secret, "content": "hello"}],
            })

        self.assertNotIn(secret, str(raised.exception))

    def test_compat_model_id_does_not_fall_back_when_explicitly_empty(self) -> None:
        with self.assertRaises(InvalidConfigurationError):
            normalize_request({
                "model_id": "",
                "model": "fallback-model",
                "messages": [{"role": "user", "content": "hello"}],
            })

    def test_compat_normalization_keeps_zero_temperature(self) -> None:
        request = normalize_request({
            "model": "model-a",
            "messages": [{"role": "user", "content": "hello"}],
            "temperature": 0,
            "max_tokens": 8,
        })
        self.assertEqual(request.temperature, 0)
        self.assertEqual(request.max_tokens, 8)


class ModelResponseTests(unittest.TestCase):
    def test_model_id_matches_request_normalization_rules(self) -> None:
        response = ModelResponse(model_id="  provider-model-alias  ", content="ok")
        self.assertEqual(response.model_id, "provider-model-alias")

    def test_model_id_must_not_be_empty(self) -> None:
        for model_id in ("", "   "):
            with self.subTest(model_id=model_id), self.assertRaises(ValidationError):
                ModelResponse(model_id=model_id, content="ok")


class UsageInfoTests(unittest.TestCase):
    def test_explicit_complete_usage_must_be_consistent(self) -> None:
        usage = UsageInfo(prompt_tokens=10, completion_tokens=5, total_tokens=15)
        self.assertEqual(usage.total_tokens, 15)

        with self.assertRaises(ValidationError):
            UsageInfo(prompt_tokens=10, completion_tokens=5, total_tokens=14)

    def test_missing_usage_fields_remain_unknown(self) -> None:
        prompt_only = UsageInfo(prompt_tokens=10)
        completion_only = UsageInfo(completion_tokens=5)
        total_only = UsageInfo(total_tokens=15)
        empty = UsageInfo()

        self.assertEqual(prompt_only.model_dump(), {
            "prompt_tokens": 10, "completion_tokens": None, "total_tokens": None,
        })
        self.assertIsNone(completion_only.prompt_tokens)
        self.assertIsNone(completion_only.total_tokens)
        self.assertIsNone(total_only.prompt_tokens)
        self.assertIsNone(total_only.completion_tokens)
        self.assertIsNone(empty.prompt_tokens)
        self.assertIsNone(empty.completion_tokens)
        self.assertIsNone(empty.total_tokens)

    def test_explicit_zero_usage_is_valid_and_distinct_from_missing(self) -> None:
        usage = UsageInfo(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        self.assertEqual(usage.total_tokens, 0)
        self.assertIsNone(UsageInfo().total_tokens)

    def test_explicit_null_usage_fields_remain_unknown(self) -> None:
        usage = UsageInfo(prompt_tokens=10, completion_tokens=None, total_tokens=None)
        self.assertEqual(usage.prompt_tokens, 10)
        self.assertIsNone(usage.completion_tokens)
        self.assertIsNone(usage.total_tokens)


class CredentialContractTests(unittest.TestCase):
    def test_custom_headers_reject_injection_and_case_duplicates(self) -> None:
        from providers.credentials import ProviderCredentials

        for headers in (
            {"X-Test": "safe\r\nInjected: yes"},
            {"X-Test": "one", "x-test": "two"},
            {"Bad Name": "value"},
        ):
            with self.subTest(headers=headers), self.assertRaises(ValidationError):
                ProviderCredentials(headers=headers)

    def test_custom_headers_reject_all_ascii_control_characters(self) -> None:
        from providers.credentials import ProviderCredentials

        for control in ("\x00", "\x09", "\x1b", "\x7f"):
            with self.subTest(control=ord(control)), self.assertRaises(ValidationError):
                ProviderCredentials(headers={"X-Test": f"prefix{control}suffix"})

    def test_custom_authorization_header_is_rejected(self) -> None:
        from providers.credentials import ProviderCredentials

        for name in ("Authorization", "authorization", "AUTHORIZATION"):
            with self.subTest(name=name), self.assertRaises(ValidationError) as raised:
                ProviderCredentials(headers={name: "Bearer sk-test-secret"})
            self.assertNotIn("sk-test-secret", str(raised.exception))

    def test_custom_headers_accept_normal_values(self) -> None:
        from providers.credentials import ProviderCredentials

        value = ProviderCredentials(headers={"X-Trace-Id": "abc-123"})
        self.assertEqual(value.headers, {"X-Trace-Id": "abc-123"})

    def test_api_key_rejects_control_characters_without_echoing_secret(self) -> None:
        from providers.credentials import ProviderCredentials

        secret = "sk-test-api-key-secret"
        for invalid_api_key in (f"{secret}\r\nInjected: yes", f"{secret}\x00"):
            with self.subTest(invalid_api_key=invalid_api_key), self.assertRaises(ValidationError) as raised:
                ProviderCredentials(api_key=invalid_api_key)

            self.assertNotIn(secret, str(raised.exception))

    def test_api_key_preserves_normal_value_without_serializing_secret(self) -> None:
        from providers.credentials import ProviderCredentials

        secret = "sk-test-compatible-key"
        value = ProviderCredentials(api_key=secret)
        self.assertEqual(value.api_key, secret)
        self.assertNotIn(secret, repr(value))
        self.assertNotIn(secret, str(value.model_dump(mode="json")))

    def test_credentials_cannot_be_mutated_after_validation(self) -> None:
        from providers.credentials import ProviderCredentials

        credentials = ProviderCredentials(
            api_key="sk-test-immutable-key",
            headers={"X-Test": "safe"},
        )
        self.assertIsInstance(credentials.headers, dict)

        with self.assertRaises(ValidationError):
            credentials.api_key = "replacement-key"
        with self.assertRaises(ValidationError):
            credentials.headers = {}

        with self.assertRaises(TypeError):
            credentials.headers["X-Test"] = "mutated"
        with self.assertRaises(TypeError):
            credentials.headers.update({"X-Test": "mutated"})

        empty_credentials = ProviderCredentials()
        with self.assertRaises(TypeError):
            empty_credentials.headers["X-Test"] = "mutated"

    def test_invalid_header_validation_does_not_echo_secret_input(self) -> None:
        from providers.credentials import ProviderCredentials

        secret = "sk-test-validation-secret"
        with self.assertRaises(ValidationError) as raised:
            ProviderCredentials(
                headers={"Authorization": f"Bearer {secret}\r\nInjected: yes"}
            )

        rendered = str(raised.exception)
        self.assertNotIn(secret, rendered)
        self.assertNotIn("Authorization", rendered)


class StreamEventTests(unittest.TestCase):
    def test_valid_stream_lifecycle(self) -> None:
        tracker = StreamEventValidator()
        events = [
            ModelStreamEvent(type="start"),
            ModelStreamEvent(type="text_delta", text_delta="hello"),
            ModelStreamEvent(
                type="usage",
                usage=UsageInfo(prompt_tokens=1, completion_tokens=1, total_tokens=2),
            ),
            ModelStreamEvent(type="end"),
        ]
        for event in events:
            tracker.accept(event)
        tracker.finish()

    def test_error_is_a_valid_terminal_event(self) -> None:
        tracker = StreamEventValidator()
        tracker.accept(ModelStreamEvent(type="start"))
        tracker.accept(ModelStreamEvent(
            type="error",
            error_code="provider_response_error",
            error_message="upstream response failed",
        ))
        tracker.finish()

    def test_stream_must_start_before_deltas(self) -> None:
        tracker = StreamEventValidator()
        with self.assertRaises(ValueError):
            tracker.accept(ModelStreamEvent(type="text_delta", text_delta="x"))

    def test_stream_requires_exactly_one_terminal_event(self) -> None:
        tracker = StreamEventValidator()
        tracker.accept(ModelStreamEvent(type="start"))
        tracker.accept(ModelStreamEvent(type="end"))
        with self.assertRaises(ValueError):
            tracker.accept(ModelStreamEvent(type="end"))

    def test_stream_cannot_restart_or_emit_after_terminal(self) -> None:
        tracker = StreamEventValidator()
        tracker.accept(ModelStreamEvent(type="start"))
        with self.assertRaises(ValueError):
            tracker.accept(ModelStreamEvent(type="start"))

        tracker.accept(ModelStreamEvent(type="end"))
        with self.assertRaises(ValueError):
            tracker.accept(ModelStreamEvent(type="text_delta", text_delta="late"))

    def test_finish_requires_terminal_event(self) -> None:
        tracker = StreamEventValidator()
        tracker.accept(ModelStreamEvent(type="start"))
        with self.assertRaises(ValueError):
            tracker.finish()

    def test_event_payload_rejects_text_on_non_delta_events(self) -> None:
        for event_type in ("start", "usage", "end", "error"):
            kwargs = {"type": event_type, "text_delta": "unexpected"}
            if event_type == "usage":
                kwargs["usage"] = UsageInfo(prompt_tokens=1, completion_tokens=0, total_tokens=1)
            elif event_type == "error":
                kwargs["error_code"] = "provider_error"
            with self.subTest(event_type=event_type), self.assertRaises(ValidationError):
                ModelStreamEvent(**kwargs)

    def test_event_payload_matches_event_type(self) -> None:
        with self.assertRaises(ValidationError):
            ModelStreamEvent(type="usage")
        with self.assertRaises(ValidationError):
            ModelStreamEvent(type="error")
        with self.assertRaises(ValidationError):
            ModelStreamEvent(
                type="text_delta",
                usage=UsageInfo(prompt_tokens=1, completion_tokens=0, total_tokens=1),
            )

    def test_compat_stream_serializes_enum_as_string(self) -> None:
        payload = normalize_stream_event(ModelStreamEvent(type=StreamEventType.TEXT_DELTA, text_delta="hi"))
        self.assertEqual(payload["type"], "text_delta")

    def test_compat_error_event_does_not_leak_raw_exception_text(self) -> None:
        secret = "sk-test-do-not-leak"
        event = ModelStreamEvent(
            type="error",
            error_code="provider_response_error",
            error_message=f"upstream failed with Authorization: Bearer {secret}",
        )
        for rendered in (
            repr(event),
            str(event.model_dump(mode="json")),
            event.model_dump_json(),
        ):
            self.assertNotIn(secret, rendered)
            self.assertNotIn("Authorization", rendered)

        payload = normalize_stream_event(event)
        self.assertEqual(payload["error_code"], "provider_response_error")
        self.assertEqual(payload["error_message"], "模型服务返回无效响应")
        self.assertNotIn(secret, str(payload))
        self.assertNotIn("Authorization", str(payload))

        unknown_payload = normalize_stream_event(
            ModelStreamEvent(type="error", error_code="unknown_upstream_code")
        )
        self.assertEqual(unknown_payload["error_message"], "模型服务请求失败")

        normal_payload = normalize_stream_event(
            ModelStreamEvent(type=StreamEventType.TEXT_DELTA, text_delta="hi")
        )
        self.assertNotIn("error_code", normal_payload)
        self.assertNotIn("error_message", normal_payload)


if __name__ == "__main__":
    unittest.main()
