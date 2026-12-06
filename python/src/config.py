"""临时开发兜底配置：从 .env 读取单组参数。多 Profile、本地加密配置与 Key 存储属于 PRD-02。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_base_url: str = ""
    openai_api_key: str = ""
    openai_model: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = ""
    app_env: str = "development"
    log_level: str = "info"


settings = Settings()
