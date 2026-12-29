import hashlib
from pathlib import Path
import queue
import urllib.request
from typing import Dict, Set, Tuple

from PySide6.QtCore import QThread, Signal

from app.config import PLATFORMS, get_thumb_cache_dir

HEADERS_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
)


def get_cached_thumb_path(url: str) -> Path:
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()
    return get_thumb_cache_dir() / f"{digest}.img"


class ThumbnailLoader(QThread):
    """Background downloader and disk cache for Xiaohongshu & Douyin cover images."""

    loaded = Signal(str, str)  # url, local_file_path

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._queue: "queue.Queue[Tuple[str, str]]" = queue.Queue()
        self._pending: Set[str] = set()
        self._failed: Set[str] = set()
        self._stop = False
        get_thumb_cache_dir().mkdir(parents=True, exist_ok=True)

    def request(self, url: str, platform: str = "") -> str:
        """Return local path immediately if cached; otherwise enqueue background fetch."""
        if not url or not url.startswith(("http://", "https://")):
            return ""
        cache_path = get_cached_thumb_path(url)
        if cache_path.exists() and cache_path.stat().st_size > 256:
            return str(cache_path)
        if url in self._pending or url in self._failed:
            return ""
        self._pending.add(url)
        self._queue.put((url, platform))
        return ""

    def stop(self) -> None:
        self._stop = True
        self._queue.put(("", ""))

    def run(self) -> None:
        while not self._stop:
            try:
                url, platform = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if not url:
                continue

            cache_path = get_cached_thumb_path(url)
            try:
                referer = PLATFORMS.get(platform, {}).get("referer", "")
                headers: Dict[str, str] = {"User-Agent": HEADERS_UA}
                if referer:
                    headers["Referer"] = referer
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = resp.read()
                if len(data) > 256:
                    cache_path.write_bytes(data)
                    self.loaded.emit(url, str(cache_path))
                else:
                    self._failed.add(url)
            except Exception:
                self._failed.add(url)
            finally:
                self._pending.discard(url)
