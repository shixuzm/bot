"""本地配置与缓存路径；跨系统目录由 platformdirs 解析。"""
from pathlib import Path

from platformdirs import PlatformDirs

APP_NAME = "local-ai-bot"

_dirs = PlatformDirs(appname=APP_NAME, appauthor=False, roaming=True)
config_dir = Path(_dirs.user_config_dir)
cache_dir = Path(_dirs.user_cache_dir)
remote_cache_dir = cache_dir / "remote"

profiles_file = config_dir / "profiles.json"
routes_file = config_dir / "routes.json"
secrets_file = config_dir / "secrets.json"
fernet_key_file = config_dir / "fernet.key"
