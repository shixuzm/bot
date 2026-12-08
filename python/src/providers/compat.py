"""默认 OpenAI Chat 兼容契约归一化；不做未实现协议的出站翻译。"""
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from bot.domain.models import ProviderProtocol

from providers.contracts import (
    ChatMessage,
    ChatRole,
    ModelRequest,
    ModelResponse,
    ModelStreamEvent,
    StreamEventType,
)
from providers.errors import InvalidConfigurationError, UnsupportedProtocolError

DEFAULT_PROTOCOL = ProviderProtocol.OPENAI_CHAT

_SAFE_ERROR_SUMMARIES = {
    "authentication_error": "模型服务认证失败",
    "missing_credential_error": "模型服务凭据缺失",
    "provider_connection_error": "模型服务连接失败",
    "request_timeout_error": "模型请求超时",
    "model_not_found_error": "请求的模型不存在",
    "provider_response_error": "模型服务返回无效响应",
    "stream_interrupted_error": "模型流式响应中断",
}


def safe_error_summary(error_code: str) -> str:
    """仅根据受控错误码生成摘要；绝不回显上游异常文本。"""
    return _SAFE_ERROR_SUMMARIES.get(error_code, "模型服务请求失败")


def normalize_chat_role(value: str) -> ChatRole:
    try:
        return ChatRole(value)
    except ValueError as exc:
        # 不把调用方提供的原始角色值写入异常，避免错误文本成为回显通道。
        raise InvalidConfigurationError("不支持的消息角色") from exc


def normalize_message(raw: Mapping[str, Any]) -> ChatMessage:
    role = raw.get("role")
    content = raw.get("content")
    if not isinstance(role, str) or not isinstance(content, str):
        raise InvalidConfigurationError("消息必须包含字符串 role 和 content")
    return ChatMessage(role=normalize_chat_role(role), content=content)


def normalize_request(raw: Mapping[str, Any]) -> ModelRequest:
    # 显式 model_id 优先；即使它为空也不能静默回退到另一个字段。
    model_id = raw["model_id"] if "model_id" in raw else raw.get("model")
    messages = raw.get("messages")
    if not isinstance(model_id, str) or not model_id:
        raise InvalidConfigurationError("请求必须包含非空 model_id 或 model")
    if not isinstance(messages, list) or not messages:
        raise InvalidConfigurationError("请求必须包含非空 messages 列表")

    normalized_messages: list[ChatMessage] = []
    for item in messages:
        if not isinstance(item, Mapping):
            raise InvalidConfigurationError("消息条目必须是字典")
        normalized_messages.append(normalize_message(item))

    try:
        return ModelRequest(
            model_id=model_id,
            messages=normalized_messages,
            temperature=raw.get("temperature"),
            max_tokens=raw.get("max_tokens"),
        )
    except ValidationError as exc:
        raise InvalidConfigurationError("模型请求契约格式无效") from exc


def normalize_response(response: ModelResponse) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model_id": response.model_id,
        "content": response.content,
        "finish_reason": response.finish_reason,
    }
    if response.usage is not None:
        payload["usage"] = response.usage.model_dump(mode="json")
    return payload


def normalize_stream_event(event: ModelStreamEvent) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": event.type.value,
        "text_delta": event.text_delta,
    }
    if event.usage is not None:
        payload["usage"] = event.usage.model_dump(mode="json")
    if event.type == StreamEventType.ERROR:
        payload["error_code"] = event.error_code
        payload["error_message"] = safe_error_summary(event.error_code or "")
    return payload


def ensure_default_protocol(protocol: ProviderProtocol) -> None:
    if protocol != DEFAULT_PROTOCOL:
        raise UnsupportedProtocolError(
            f"默认兼容接口仅支持 {DEFAULT_PROTOCOL.value}；{protocol.value} 需要独立 Adapter"
        )
