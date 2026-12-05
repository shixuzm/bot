"""最小 Agent 骨架：校验配置与模型客户端初始化；不发起真实请求（密钥留空时跳过）。"""
from config import settings


def build_openai_client():
    if not settings.openai_api_key:
        return None
    from openai import OpenAI

    return OpenAI(base_url=settings.openai_base_url or None, api_key=settings.openai_api_key)


def main() -> None:
    client = build_openai_client()
    print(f"env={settings.app_env} model={settings.openai_model or '(未配置)'}")
    print("OpenAI 客户端已初始化" if client else "未配置 API Key，客户端留空；填入 .env 后可用")


if __name__ == "__main__":
    main()
