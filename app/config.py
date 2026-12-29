import os
import sys
from pathlib import Path

APP_NAME = "CreatorMonitor"
APP_VERSION = "1.0.0"

PLATFORMS = {
    "xiaohongshu": {
        "label": "小红书",
        "login_url": "https://www.xiaohongshu.com/explore",
        "domain_hints": ("xiaohongshu.com", "xhslink.com"),
    },
    "douyin": {
        "label": "抖音",
        "login_url": "https://www.douyin.com/",
        "domain_hints": ("douyin.com", "v.douyin.com"),
    },
}

DEFAULT_SETTINGS = {
    "check_interval_min": "15",
    "browser_channel": "msedge",  # msedge (Win11 built-in) | chrome | chromium
    "headless": "1",
    "notify_enabled": "1",
    "minimize_to_tray": "1",
}


def get_data_dir() -> Path:
    """Return persistent user data directory (works in dev and PyInstaller exe)."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


def get_db_path() -> Path:
    return get_data_dir() / "monitor.db"


def get_profile_dir(platform: str) -> Path:
    return get_data_dir() / "browser_profiles" / platform


def ensure_directories() -> None:
    get_data_dir().mkdir(parents=True, exist_ok=True)
    for platform in PLATFORMS:
        get_profile_dir(platform).mkdir(parents=True, exist_ok=True)
