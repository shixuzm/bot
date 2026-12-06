"""临时客户端自检骨架：校验空 Key 兜底；PRD-02 将改为 Profile → pydantic-ai Model 工厂，不沿用裸 OpenAI client。"""
from bot.core.config import settings


def build_openai_client():
    if not settings.openai_api_key:
        return None
    from openai import OpenAI

    return OpenAI(base_url=settings.openai_base_url or None, api_key=settings.openai_api_key)


def main() -> None:
    client = build_openai_client()
    print(f"env={settings.app_env} model={settings.openai_model or '(未配置)'}")
    print("OpenAI 客户端已初始化" if client else "未配置 Provider Key，客户端留空；本地配置由 PRD-02 管理，.env 仅兜底")


if __name__ == "__main__":
    main()
