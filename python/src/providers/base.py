"""Adapter 与模型客户端契约；Registry 独立解析 Adapter，Factory 和具体 Adapter 后续实现。"""
from collections.abc import AsyncIterator
from typing import Protocol

from bot.domain.models import ProviderProfile, ProviderProtocol

from providers.contracts import ModelRequest, ModelResponse, ModelStreamEvent
from providers.credentials import ProviderCredentials


class ModelClient(Protocol):
    """Bot 内部模型调用端口；Agent Runtime 的接入方式由 PRD-02.3-A 决策门确定。"""

    async def chat(self, request: ModelRequest) -> ModelResponse: ...

    async def stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamEvent]: ...


class ProviderAdapter(Protocol):
    """协议适配层：构造请求、解析响应、处理流式事件和错误映射。"""

    protocol: ProviderProtocol

    def create_client(
        self,
        profile: ProviderProfile,
        credentials: ProviderCredentials,
    ) -> ModelClient: ...
