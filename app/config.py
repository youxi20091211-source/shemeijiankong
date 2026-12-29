import os
import sys
from pathlib import Path

APP_NAME = "CreatorMonitor"
APP_VERSION = "2.0.0"

PLATFORMS = {
    "xiaohongshu": {
        "label": "小红书",
        "login_url": "https://www.xiaohongshu.com/explore",
        "domain_hints": ("xiaohongshu.com", "xhslink.com"),
        "referer": "https://www.xiaohongshu.com/",
        "badge_bg": "#FFE8EC",
        "badge_fg": "#D92344",
        "badge_bg_dark": "#4A1E26",
        "badge_fg_dark": "#FF8095",
    },
    "douyin": {
        "label": "抖音",
        "login_url": "https://www.douyin.com/",
        "domain_hints": ("douyin.com", "v.douyin.com"),
        "referer": "https://www.douyin.com/",
        "badge_bg": "#E8F4F6",
        "badge_fg": "#0B6E7D",
        "badge_bg_dark": "#183940",
        "badge_fg_dark": "#6AD4E3",
    },
}

PRESET_GROUPS = ["默认分组", "穿搭", "科技", "美食", "旅行", "生活", "知识"]

DEFAULT_SETTINGS = {
    "check_interval_min": "15",
    "browser_channel": "msedge",  # msedge (Win11 built-in) | chrome | chromium
    "headless": "1",
    "notify_enabled": "1",
    "minimize_to_tray": "1",
    "theme": "light",  # light | dark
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


def get_viewer_profile_dir() -> Path:
    return get_data_dir() / "viewer_profile"


def get_thumb_cache_dir() -> Path:
    return get_data_dir() / "thumb_cache"


def ensure_directories() -> None:
    get_data_dir().mkdir(parents=True, exist_ok=True)
    get_thumb_cache_dir().mkdir(parents=True, exist_ok=True)
    get_viewer_profile_dir().mkdir(parents=True, exist_ok=True)
    for platform in PLATFORMS:
        get_profile_dir(platform).mkdir(parents=True, exist_ok=True)
