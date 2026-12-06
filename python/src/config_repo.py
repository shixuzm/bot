"""兼容旧导入路径；新代码请从 bot.storage.config_repo 导入。"""
from bot.storage.config_repo import ConfigRepository, FILE_MODE

__all__ = ["ConfigRepository", "FILE_MODE"]
