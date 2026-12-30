import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
from typing import Dict, List, Optional, Tuple

from app.config import PLATFORMS, get_default_download_dir, get_media_cache_dir

HEADERS_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
)


def sanitize_filename(name: str, max_len: int = 50) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", name or "").strip(" ._")
    if not cleaned:
        cleaned = "untitled"
    return cleaned[:max_len]


def open_path_in_explorer(path: str) -> None:
    """Open a file's folder (selecting the file on Windows) or open a directory."""
    if not path:
        return
    p = Path(path)
    if not p.exists():
        if p.parent.exists():
            p = p.parent
        else:
            return

    if sys.platform == "win32":
        if p.is_file():
            subprocess.Popen(["explorer", "/select,", str(p)])
        else:
            os.startfile(str(p))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(p if p.is_dir() else p.parent)])


def _guess_image_ext(url: str, content_type: str = "") -> str:
    ct = (content_type or "").lower()
    if "png" in ct:
        return ".png"
    if "webp" in ct:
        return ".webp"
    if "jpeg" in ct or "jpg" in ct:
        return ".jpg"
    lower = url.lower().split("?")[0]
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        if lower.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext
    return ".jpg"


def _download_bytes_via_urllib(url: str, platform: str) -> Tuple[bytes, str]:
    referer = PLATFORMS.get(platform, {}).get("referer", "")
    headers: Dict[str, str] = {"User-Agent": HEADERS_UA}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=40) as resp:
        ctype = resp.headers.get("Content-Type", "")
        return resp.read(), ctype


def download_binary(
    url: str,
    dest_path: Path,
    platform: str,
    pw_context=None,
) -> Tuple[bool, str, str]:
    """
    Download a remote media URL to dest_path.
    Uses Playwright's authenticated context.request first (inherits platform cookies),
    falling back to urllib with Referer headers.
    Returns (ok, content_type, error_msg).
    """
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    referer = PLATFORMS.get(platform, {}).get("referer", "")
    headers: Dict[str, str] = {"User-Agent": HEADERS_UA}
    if referer:
        headers["Referer"] = referer

    if pw_context is not None:
        try:
            resp = pw_context.request.get(url, headers=headers, timeout=45000)
            if resp.ok:
                data = resp.body()
                if len(data) > 1024:
                    dest_path.write_bytes(data)
                    ctype = resp.headers.get("content-type", "")
                    return True, ctype, ""
        except Exception:
            pass

    try:
        data, ctype = _download_bytes_via_urllib(url, platform)
        if len(data) > 1024:
            dest_path.write_bytes(data)
            return True, ctype, ""
        return False, "", "返回文件体积过小，可能链接已失效"
    except Exception as exc:
        return False, "", str(exc)


def list_local_media_files(path_str: str) -> Tuple[str, List[str]]:
    """
    Inspect a previously saved file or directory and return (media_type, file_paths).
    Returns ('', []) if files no longer exist.
    """
    if not path_str:
        return "", []
    p = Path(path_str)
    if not p.exists():
        return "", []
    if p.is_file():
        if p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm"):
            return "video", [str(p)]
        return "image", [str(p)]

    vids = sorted(str(f) for f in p.iterdir() if f.is_file() and f.suffix.lower() in (".mp4", ".mov", ".webm"))
    if vids:
        return "video", vids
    imgs = sorted(
        str(f)
        for f in p.iterdir()
        if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
    )
    if imgs:
        return "image", imgs
    return "", []


def build_target_paths(
    item: Dict,
    mode: str,
    download_root: Optional[str] = None,
) -> Tuple[Path, str]:
    """
    Return (target_dir, file_stem) for 'play' (cache) or 'download' (user folder).
    """
    platform_label = PLATFORMS.get(item.get("platform", ""), {}).get("label", item.get("platform", "social"))
    creator_safe = sanitize_filename(item.get("creator_name", "creator"), 24)
    title_safe = sanitize_filename(item.get("title", "post"), 36)
    post_id = sanitize_filename(str(item.get("post_id", "0")), 24)

    if mode == "play":
        target_dir = get_media_cache_dir() / f"{item.get('platform', 'p')}_{post_id}"
        return target_dir, title_safe

    base = Path(download_root) if download_root else get_default_download_dir()
    target_dir = base / f"{platform_label}_{creator_safe}"
    stem = f"{title_safe}_{post_id[-6:]}"
    return target_dir, stem


def copy_cached_to_download(
    cached_files: List[str],
    item: Dict,
    media_type: str,
    download_root: Optional[str] = None,
) -> Tuple[str, List[str]]:
    """Copy already-cached local files to user's download folder cleanly."""
    target_dir, stem = build_target_paths(item, mode="download", download_root=download_root)
    target_dir.mkdir(parents=True, exist_ok=True)
    saved: List[str] = []

    if media_type == "video" and cached_files:
        src = Path(cached_files[0])
        dest = target_dir / f"{stem}{src.suffix or '.mp4'}"
        shutil.copy2(src, dest)
        return str(dest), [str(dest)]

    gallery_dir = target_dir / stem
    gallery_dir.mkdir(parents=True, exist_ok=True)
    for idx, src_str in enumerate(cached_files, start=1):
        src = Path(src_str)
        dest = gallery_dir / f"{idx:02d}{src.suffix or '.jpg'}"
        shutil.copy2(src, dest)
        saved.append(str(dest))
    return str(gallery_dir), saved
