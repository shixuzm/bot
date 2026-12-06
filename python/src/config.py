"""兼容旧导入路径；新代码请从 bot.core.config 导入。"""
from bot.core.config import Settings, settings

__all__ = ["Settings", "settings"]
