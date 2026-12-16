"""Legacy .env configuration smoke check; never creates an SDK client or sends requests."""
from bot.core.config import settings


def main() -> None:
    print(f"env={settings.app_env} model={settings.openai_model or '(未配置)'}")
    if settings.openai_api_key:
        print(
            "检测到旧版 OPENAI_API_KEY 配置；此脚本只检查配置读取，"
            "不会创建 SDK 客户端或发送模型请求。正式调用由 Bot Profile/Provider Runtime 管理。"
        )
    else:
        print(
            "未配置旧版 Provider Key；此脚本只检查配置读取，"
            "不会创建 SDK 客户端或发送模型请求。"
        )


if __name__ == "__main__":
    main()
