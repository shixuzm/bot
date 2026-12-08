"""Provider 运行时凭据；与 Profile 元数据分离，普通序列化不输出秘密。"""
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")


class _FrozenHeaders(dict[str, str]):
    """保持 dict 兼容性的只读 Header 容器。"""

    def _immutable(self, *args: object, **kwargs: object) -> None:
        raise TypeError("ProviderCredentials.headers 是只读的")

    __setitem__ = _immutable
    __delitem__ = _immutable
    clear = _immutable
    pop = _immutable
    popitem = _immutable
    setdefault = _immutable
    update = _immutable
    __ior__ = _immutable


class ProviderCredentials(BaseModel):
    """调用 Adapter 所需的 API Key 与自定义 Header。凭据实例创建后不可变。"""

    model_config = ConfigDict(hide_input_in_errors=True, frozen=True)

    api_key: str = Field(default="", repr=False, exclude=True)
    headers: dict[str, str] = Field(
        default_factory=dict, repr=False, exclude=True, validate_default=True
    )

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value: str) -> str:
        # API Key 可能被 Adapter 放入 HTTP 认证 Header；拒绝控制字符，
        # 防止 CR/LF 等字符形成 Header 注入，同时保留厂商密钥原始格式。
        if any(ord(character) < 0x20 or ord(character) == 0x7F for character in value):
            raise ValueError("API Key 不能包含控制字符")
        return value

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, value: dict[str, str]) -> dict[str, str]:
        seen: set[str] = set()
        for name, header_value in value.items():
            if not _HEADER_NAME.fullmatch(name):
                raise ValueError("自定义 Header 名称无效")
            normalized = name.casefold()
            if normalized == "authorization":
                raise ValueError("自定义 Header 不允许覆盖 Authorization；请使用 api_key 凭据字段")
            if normalized in seen:
                raise ValueError("自定义 Header 名称不能仅大小写不同")
            seen.add(normalized)
            if any(ord(character) < 0x20 or ord(character) == 0x7F for character in header_value):
                raise ValueError("自定义 Header 值不能包含控制字符")
        return _FrozenHeaders(value)
