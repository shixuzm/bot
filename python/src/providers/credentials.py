"""Provider 运行时凭据；与 Profile 元数据分离，普通序列化不输出秘密。"""
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")


class ProviderCredentials(BaseModel):
    """调用 Adapter 所需的 API Key 与自定义 Header。"""

    model_config = ConfigDict(hide_input_in_errors=True)

    api_key: str = Field(default="", repr=False, exclude=True)
    headers: dict[str, str] = Field(default_factory=dict, repr=False, exclude=True)

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, value: dict[str, str]) -> dict[str, str]:
        seen: set[str] = set()
        for name, header_value in value.items():
            if not _HEADER_NAME.fullmatch(name):
                raise ValueError("自定义 Header 名称无效")
            normalized = name.casefold()
            if normalized in seen:
                raise ValueError("自定义 Header 名称不能仅大小写不同")
            seen.add(normalized)
            if "\\r" in header_value or "\\n" in header_value:
                raise ValueError("自定义 Header 值不能包含换行符")
        return value
