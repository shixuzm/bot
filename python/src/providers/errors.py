"""Provider 层内部异常；适配层负责把厂商 SDK 异常映射到这些类型。"""


class ProviderError(RuntimeError):
    """Provider 层所有内部异常的基类。"""


class ProviderNotFoundError(ProviderError):
    """请求的 Provider Profile 不存在。"""


class RouteNotFoundError(ProviderError):
    """请求的模型 Route 不存在。"""

class StaleResolvedModelError(ProviderError):
    """ResolvedModel 与当前 Profile 版本不一致，必须重新解析 Route。"""


class UnsupportedProtocolError(ProviderError):
    """Adapter 不支持所选协议。"""


class DuplicateAdapterRegistrationError(ProviderError):
    """同一外部协议被重复注册到 Adapter Registry。"""


class InvalidConfigurationError(ProviderError):
    """Profile 的 Base URL、协议或模型配置无效。"""


class MissingCredentialError(ProviderError):
    """调用所需凭据缺失或为空。"""


class AuthenticationError(ProviderError):
    """认证失败或凭据无效。"""


class ProviderConnectionError(ProviderError):
    """网络连接失败；命名避免遮蔽 Python 内置 ConnectionError。"""


class RequestTimeoutError(ProviderError):
    """模型请求超时。"""


class ModelNotFoundError(ProviderError):
    """请求的模型不存在于该 Provider。"""


class ModelCatalogError(ProviderError):
    """模型目录获取、解析或规范化失败。"""


class ProviderResponseError(ProviderError):
    """Provider 返回畸形、不可解析或不符合契约的响应。"""


class StreamInterruptedError(ProviderError):
    """流式响应意外提前中断；调用方主动取消应原样传播 asyncio.CancelledError。"""


class ProviderRuntimeClosedError(ProviderError):
    """Provider Runtime 已关闭，拒绝新的模型租约。"""


class ProviderRuntimeLoopError(ProviderError):
    """Provider Runtime 被不同事件循环使用；拒绝跨循环共享异步 Client。"""


class ActiveProviderLeasesError(ProviderError):
    """Provider Runtime 仍有活动租约，拒绝提前关闭共享 Client。"""


class ProviderClientCloseError(ProviderError):
    """共享 HTTP Client 关闭失败；资源保留在 Runtime 中，可重试清理。"""
