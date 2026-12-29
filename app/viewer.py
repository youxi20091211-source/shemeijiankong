import os
import shutil
import subprocess
import sys
import webbrowser
from typing import Optional

from app.config import get_viewer_profile_dir


def _find_windows_edge() -> Optional[str]:
    """Locate Win11 built-in Microsoft Edge executable."""
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        candidates.append(
            os.path.join(local_app_data, r"Microsoft\Edge\Application\msedge.exe")
        )
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return None


def open_in_app_window(url: str) -> bool:
    """
    Open a post or creator URL inside a standalone frameless Win11 app window
    (Microsoft Edge App Mode) instead of jumping into the user's normal browser tabs.
    Uses a dedicated viewer profile so it never collides with Playwright's scraper lock.
    Returns True if launched in app mode, False if fell back to default browser.
    """
    if not url or not url.startswith(("http://", "https://")):
        return False

    if sys.platform == "win32":
        edge = _find_windows_edge()
        if edge:
            profile_dir = get_viewer_profile_dir()
            profile_dir.mkdir(parents=True, exist_ok=True)
            try:
                subprocess.Popen(
                    [
                        edge,
                        f"--app={url}",
                        f"--user-data-dir={profile_dir}",
                        "--window-size=1120,760",
                        "--no-first-run",
                        "--no-default-browser-check",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
            except Exception:
                pass

    webbrowser.open(url)
    return False
