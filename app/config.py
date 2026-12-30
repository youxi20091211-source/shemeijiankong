import os
import sys
from pathlib import Path

APP_NAME = "CreatorMonitor"
APP_VERSION = "3.0.0"

PLATFORMS = {
    "xiaohongshu": {
        "label": "小红书",
        "login_url": "https://www.xiaohongshu.com/explore",
        "domain_hints": ("xiaohongshu.com", "xhslink.com"),
        "referer": "https://www.xiaohongshu.com/",
        "badge_bg": "#FFE7EC",
        "badge_fg": "#E11D48",
        "badge_bg_dark": "#4C1D29",
        "badge_fg_dark": "#FB7185",
    },
    "douyin": {
        "label": "抖音",
        "login_url": "https://www.douyin.com/",
        "domain_hints": ("douyin.com", "v.douyin.com"),
        "referer": "https://www.douyin.com/",
        "badge_bg": "#E6F4F7",
        "badge_fg": "#0E7490",
        "badge_bg_dark": "#163A44",
        "badge_fg_dark": "#67E8F9",
    },
}

PRESET_GROUPS = ["默认分组", "穿搭", "科技", "美食", "旅行", "生活", "知识", "影视"]


def get_default_download_dir() -> Path:
    return Path.home() / "Downloads" / APP_NAME


DEFAULT_SETTINGS = {
    "check_interval_min": "15",
    "browser_channel": "msedge",  # msedge (Win11 built-in) | chrome | chromium
    "headless": "1",
    "notify_enabled": "1",
    "minimize_to_tray": "1",
    "theme": "light",  # light | dark
    "download_dir": str(get_default_download_dir()),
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


def get_media_cache_dir() -> Path:
    return get_data_dir() / "media_cache"


def ensure_directories() -> None:
    get_data_dir().mkdir(parents=True, exist_ok=True)
    get_thumb_cache_dir().mkdir(parents=True, exist_ok=True)
    get_media_cache_dir().mkdir(parents=True, exist_ok=True)
    get_viewer_profile_dir().mkdir(parents=True, exist_ok=True)
    get_default_download_dir().mkdir(parents=True, exist_ok=True)
    for platform in PLATFORMS:
        get_profile_dir(platform).mkdir(parents=True, exist_ok=True)
