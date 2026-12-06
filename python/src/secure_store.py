"""兼容旧导入路径；新代码请从 bot.storage.secure_store 导入。"""
from bot.storage.secure_store import SecureStore

__all__ = ["SecureStore"]
