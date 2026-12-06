"""兼容旧导入路径；新代码请从 bot.storage.secure_store 导入。"""
from bot.storage.secure_store import DIR_MODE, FILE_MODE, SecureStore

__all__ = ["SecureStore", "FILE_MODE", "DIR_MODE"]
