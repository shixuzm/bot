"""内部统一模型调用契约；不暴露厂商 SDK 请求或响应对象。"""
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ChatRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ChatMessage(BaseModel):
    """纯文本消息；多模态 content parts 与工具调用结构留待独立契约版本。"""

    role: ChatRole
    content: str


class ModelRequest(BaseModel):
    """一次模型调用请求。temperature 未指定时保持 None，不将 0 误判为缺省。"""

    model_id: str = Field(min_length=1)
    messages: list[ChatMessage] = Field(min_length=1)
    temperature: float | None = Field(default=None, ge=0, le=2, strict=True)
    max_tokens: int | None = Field(default=None, gt=0, strict=True)

    @field_validator("model_id")
    @classmethod
    def normalize_model_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("model_id 不能为空")
        return value


class UsageInfo(BaseModel):
    """上游实际提供的 Token 用量；未提供的字段保持 None，不伪装为零。"""

    prompt_tokens: int | None = Field(default=None, ge=0, strict=True)
    completion_tokens: int | None = Field(default=None, ge=0, strict=True)
    total_tokens: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_total_tokens(self) -> "UsageInfo":
        # 只有三个字段均由上游提供且非 None 时，才验证总量一致性。
        values = (self.prompt_tokens, self.completion_tokens, self.total_tokens)
        if all(value is not None for value in values):
            expected = self.prompt_tokens + self.completion_tokens
            if self.total_tokens != expected:
                raise ValueError("total_tokens 必须等于 prompt_tokens 与 completion_tokens 之和")
        return self


class ModelResponse(BaseModel):
    model_id: str = Field(min_length=1)
    content: str
    finish_reason: str | None = None
    usage: UsageInfo | None = None

    @field_validator("model_id")
    @classmethod
    def normalize_model_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("model_id 不能为空")
        return value


class StreamEventType(str, Enum):
    START = "start"
    TEXT_DELTA = "text_delta"
    USAGE = "usage"
    END = "end"
    ERROR = "error"


class ModelStreamEvent(BaseModel):
    """单个流事件。

    error_message 仅为旧调用方的兼容输入，不参与 repr、序列化或对外输出。
    对外安全摘要必须由错误码映射生成，禁止传递底层异常文本。
    """

    model_config = ConfigDict(hide_input_in_errors=True)

    type: StreamEventType
    text_delta: str = ""
    usage: UsageInfo | None = None
    error_code: str | None = Field(default=None, min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    error_message: str | None = Field(default=None, max_length=256, repr=False, exclude=True)

    @model_validator(mode="after")
    def validate_payload(self) -> "ModelStreamEvent":
        if self.type == StreamEventType.USAGE and self.usage is None:
            raise ValueError("usage 事件必须包含 usage")
        if self.type == StreamEventType.ERROR and not (self.error_code and self.error_code.strip()):
            raise ValueError("error 事件必须包含非空 error_code")
        if self.type != StreamEventType.USAGE and self.usage is not None:
            raise ValueError("只有 usage 事件可以携带 usage")
        if self.type != StreamEventType.TEXT_DELTA and self.text_delta:
            raise ValueError("只有 text_delta 事件可以携带文本增量")
        if self.type != StreamEventType.ERROR and self.error_code:
            raise ValueError("只有 error 事件可以携带 error_code")
        if self.type == StreamEventType.ERROR and self.text_delta:
            raise ValueError("error 事件不能携带文本增量")
        return self


class StreamEventValidator:
    """校验单条流的生命周期：start -> (delta|usage)* -> (end|error)。

    asyncio.CancelledError 属于调用方取消信号，应由 Adapter 原样传播；
    Adapter 必须在 finally 中关闭底层响应流，不得伪装成 end/error 事件。
    """

    def __init__(self) -> None:
        self._started = False
        self._finished = False

    def accept(self, event: ModelStreamEvent) -> None:
        if self._finished:
            raise ValueError("流已进入终态，不能再接收事件")

        if not self._started:
            if event.type != StreamEventType.START:
                raise ValueError("流的第一个事件必须是 start")
            self._started = True
            return

        if event.type == StreamEventType.START:
            raise ValueError("同一条流不能重复发送 start")

        if event.type in {StreamEventType.END, StreamEventType.ERROR}:
            self._finished = True
            return

        if event.type not in {StreamEventType.TEXT_DELTA, StreamEventType.USAGE}:
            raise ValueError(f"不允许的流事件类型: {event.type.value}")

    def finish(self) -> None:
        if not self._started:
            raise ValueError("流未发送 start")
        if not self._finished:
            raise ValueError("流结束前必须发送 end 或 error")
