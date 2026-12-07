"""Provider 运行时凭据；与 Profile 元数据分离，普通序列化不输出秘密。"""
from pydantic import BaseModel, Field


class ProviderCredentials(BaseModel):
    """调用 Adapter 所需的 API Key 与自定义 Header。"""

    api_key: str = Field(default="", repr=False, exclude=True)
    headers: dict[str, str] = Field(default_factory=dict, repr=False, exclude=True)
