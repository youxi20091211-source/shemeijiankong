from collections import defaultdict
import json
from pathlib import Path
import queue
import random
import time
from typing import Any, Dict, List, Tuple

from PySide6.QtCore import QThread, Signal

from app.browser_manager import interactive_login, open_persistent_context
from app.config import PLATFORMS
from app.database import Database
from app.media_manager import (
    _guess_image_ext,
    build_target_paths,
    copy_cached_to_download,
    download_binary,
    list_local_media_files,
)
from app.scrapers.base import ResolvedMedia, ScrapeResult
from app.scrapers.douyin import resolve_douyin_post_media, scrape_douyin_profile
from app.scrapers.xiaohongshu import resolve_xhs_post_media, scrape_xiaohongshu_profile


class MonitorWorker(QThread):
    """
    Single dedicated worker thread for all Playwright operations:
    creator scraping, interactive login, and on-demand media resolution/download.
    """

    status_changed = Signal(str)
    log_message = Signal(str)
    data_updated = Signal()
    new_posts_batch = Signal(list)
    login_finished = Signal(str, bool, str)
    # update_id, mode ('play'|'download'), media_type ('video'|'image'), files_list, saved_path
    media_ready = Signal(int, str, str, list, str)
    # update_id, mode, error_msg
    media_failed = Signal(int, str, str)

    def __init__(self, db: Database, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._jobs: "queue.Queue[Tuple[str, Any]]" = queue.Queue()
        self._stop_flag = False

    def enqueue_check_all(self) -> None:
        self._jobs.put(("check_all", None))

    def enqueue_check_due(self) -> None:
        self._jobs.put(("check_due", None))

    def enqueue_check_creator(self, creator_id: int) -> None:
        self._jobs.put(("check_one", creator_id))

    def enqueue_login(self, platform: str) -> None:
        self._jobs.put(("login", platform))

    def enqueue_media_fetch(self, update_id: int, mode: str) -> None:
        """mode: 'play' (cache for in-app player) or 'download' (save to download_dir)."""
        self._jobs.put(("media_fetch", (update_id, mode)))

    def stop(self) -> None:
        self._stop_flag = True
        self._jobs.put(("stop", None))

    def run(self) -> None:
        self.log_message.emit("后台监控与媒体服务线程已启动。")
        while not self._stop_flag:
            try:
                job_type, payload = self._jobs.get(timeout=0.5)
            except queue.Empty:
                continue

            if job_type == "stop":
                break
            elif job_type == "login":
                self._handle_login(str(payload))
            elif job_type == "check_one":
                creator = self.db.get_creator(int(payload))
                if creator:
                    self._check_creators([creator])
            elif job_type == "check_due":
                settings = self.db.get_settings()
                global_interval = int(settings.get("check_interval_min", "15"))
                due = self.db.get_due_creators(global_interval)
                if due:
                    self._check_creators(due)
            elif job_type == "check_all":
                creators = [c for c in self.db.list_creators() if c["enabled"]]
                if not creators:
                    self.status_changed.emit("空闲（暂无启用的监控博主）")
                else:
                    self._check_creators(creators)
            elif job_type == "media_fetch":
                update_id, mode = payload
                self._handle_media_fetch(int(update_id), str(mode))

        self.log_message.emit("后台监控线程已停止。")

    def _handle_login(self, platform: str) -> None:
        label = PLATFORMS.get(platform, {}).get("label", platform)
        settings = self.db.get_settings()
        channel = settings.get("browser_channel", "msedge")
        self.status_changed.emit(f"正在打开 {label} 登录窗口...")
        self.log_message.emit(f"已打开 {label} 浏览器窗口，请扫码登录完成后直接关闭浏览器窗口。")

        try:
            interactive_login(platform=platform, browser_channel=channel)
            msg = f"{label} 登录窗口已关闭，登录态已保存到本地。"
            self.db.set_platform_status(platform, "valid", "已扫码保存登录态")
            self.log_message.emit(msg)
            self.data_updated.emit()
            self.login_finished.emit(platform, True, msg)
        except Exception as exc:
            msg = f"打开 {label} 登录窗口失败: {exc}"
            self.log_message.emit(msg)
            self.login_finished.emit(platform, False, msg)
        finally:
            self.status_changed.emit("空闲")

    def _scrape(self, platform: str, context, url: str) -> ScrapeResult:
        if platform == "xiaohongshu":
            return scrape_xiaohongshu_profile(context, url)
        elif platform == "douyin":
            return scrape_douyin_profile(context, url)
        return ScrapeResult(ok=False, error=f"不支持的平台: {platform}")

    def _resolve_media(self, platform: str, context, post_url: str) -> ResolvedMedia:
        if platform == "xiaohongshu":
            return resolve_xhs_post_media(context, post_url)
        elif platform == "douyin":
            return resolve_douyin_post_media(context, post_url)
        return ResolvedMedia(ok=False, error=f"不支持的平台: {platform}")

    def _handle_media_fetch(self, update_id: int, mode: str) -> None:
        item = self.db.get_update(update_id)
        if not item:
            self.media_failed.emit(update_id, mode, "未找到该动态记录。")
            return

        settings = self.db.get_settings()
        download_root = settings.get("download_dir", "")
        action_cn = "准备播放" if mode == "play" else "下载作品"
        title_short = item.get("title", "")[:24]

        # 1. Check if already downloaded locally
        existing_type, existing_files = list_local_media_files(item.get("local_media_path", ""))
        if existing_files:
            self.media_ready.emit(
                update_id, mode, existing_type, existing_files, item.get("local_media_path", "")
            )
            return

        # 2. Check if already cached for playback
        cache_dir, _ = build_target_paths(item, mode="play")
        cached_type, cached_files = list_local_media_files(str(cache_dir))
        if cached_files:
            if mode == "play":
                self.media_ready.emit(update_id, mode, cached_type, cached_files, str(cache_dir))
                return
            saved_path, saved_files = copy_cached_to_download(
                cached_files, item, cached_type, download_root=download_root
            )
            self.db.update_post_media(update_id, local_media_path=saved_path)
            self.data_updated.emit()
            self.log_message.emit(f"已从缓存保存到下载目录：{saved_path}")
            self.media_ready.emit(update_id, mode, cached_type, saved_files, saved_path)
            return

        # 3. Need to download (and possibly resolve fresh URL via Playwright)
        platform = item["platform"]
        headless = settings.get("headless", "1") == "1"
        channel = settings.get("browser_channel", "msedge")
        self.status_changed.emit(f"正在{action_cn}：{title_short}...")
        self.log_message.emit(f"开始{action_cn}：[{item['creator_name']}] {item['title']}")

        target_dir, stem = build_target_paths(item, mode=mode, download_root=download_root)
        target_dir.mkdir(parents=True, exist_ok=True)

        # Try existing direct video_url quickly without launching browser if available
        stored_video = item.get("video_url", "")
        if stored_video.startswith("http"):
            dest = target_dir / (f"{stem}.mp4" if mode == "download" else "video.mp4")
            ok, _, _ = download_binary(stored_video, dest, platform)
            if ok:
                saved_path = str(dest)
                if mode == "download":
                    self.db.update_post_media(update_id, media_type="video", local_media_path=saved_path)
                    self.data_updated.emit()
                self.log_message.emit(f"{action_cn}完成：{saved_path}")
                self.status_changed.emit("空闲")
                self.media_ready.emit(update_id, mode, "video", [saved_path], saved_path)
                return

        # Launch Playwright persistent context to resolve fresh signed URLs and download with cookies
        try:
            with open_persistent_context(
                platform=platform,
                headless=headless,
                browser_channel=channel,
            ) as context:
                resolved = self._resolve_media(platform, context, item["post_url"])
                if not resolved.ok:
                    # Fallback to stored image_urls or cover_url if any
                    stored_imgs = []
                    try:
                        stored_imgs = json.loads(item.get("image_urls") or "[]")
                    except Exception:
                        stored_imgs = []
                    if not stored_imgs and item.get("cover_url"):
                        stored_imgs = [item["cover_url"]]
                    if not stored_imgs:
                        self.log_message.emit(f"{action_cn}失败：{resolved.error}")
                        self.media_failed.emit(update_id, mode, resolved.error)
                        return
                    resolved = ResolvedMedia(ok=True, media_type="image", image_urls=stored_imgs)

                self.db.update_post_media(
                    update_id,
                    media_type=resolved.media_type,
                    video_url=resolved.video_url,
                    image_urls=resolved.image_urls,
                )

                if resolved.media_type == "video" and resolved.video_url:
                    dest = target_dir / (f"{stem}.mp4" if mode == "download" else "video.mp4")
                    ok, _, err = download_binary(resolved.video_url, dest, platform, pw_context=context)
                    if not ok:
                        self.log_message.emit(f"视频下载失败：{err}")
                        self.media_failed.emit(update_id, mode, f"视频下载失败：{err}")
                        return
                    saved_path = str(dest)
                    if mode == "download":
                        self.db.update_post_media(update_id, local_media_path=saved_path)
                        self.data_updated.emit()
                    self.log_message.emit(f"视频{action_cn}完成：{saved_path}")
                    self.media_ready.emit(update_id, mode, "video", [saved_path], saved_path)
                    return

                # Image gallery download
                img_dir = (target_dir / stem) if mode == "download" else target_dir
                img_dir.mkdir(parents=True, exist_ok=True)
                saved_imgs: List[str] = []
                for idx, img_url in enumerate(resolved.image_urls, start=1):
                    tmp_dest = img_dir / f"{idx:02d}.jpg"
                    ok, ctype, _ = download_binary(img_url, tmp_dest, platform, pw_context=context)
                    if ok:
                        ext = _guess_image_ext(img_url, ctype)
                        final_dest = img_dir / f"{idx:02d}{ext}"
                        if final_dest != tmp_dest:
                            tmp_dest.replace(final_dest)
                        saved_imgs.append(str(final_dest))

                if not saved_imgs:
                    self.media_failed.emit(update_id, mode, "图片下载失败，可能链接已受限或需要重新登录。")
                    return

                saved_path = str(img_dir)
                if mode == "download":
                    self.db.update_post_media(update_id, local_media_path=saved_path)
                    self.data_updated.emit()
                self.log_message.emit(f"图集{action_cn}完成（共 {len(saved_imgs)} 张）：{saved_path}")
                self.media_ready.emit(update_id, mode, "image", saved_imgs, saved_path)
        except Exception as exc:
            err_msg = f"{action_cn}过程异常：{exc}"
            self.log_message.emit(err_msg)
            self.media_failed.emit(update_id, mode, err_msg)
        finally:
            self.status_changed.emit("空闲")

    def _check_creators(self, creators: List[Dict[str, Any]]) -> None:
        settings = self.db.get_settings()
        headless = settings.get("headless", "1") == "1"
        channel = settings.get("browser_channel", "msedge")

        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for creator in creators:
            grouped[creator["platform"]].append(creator)

        newly_notified: List[Dict[str, str]] = []

        for platform, group in grouped.items():
            if self._stop_flag:
                break
            label = PLATFORMS.get(platform, {}).get("label", platform)
            self.status_changed.emit(f"正在检查 {label} ({len(group)} 位博主)...")
            self.log_message.emit(f"开始检查 {label}，共 {len(group)} 位博主。")

            try:
                with open_persistent_context(
                    platform=platform,
                    headless=headless,
                    browser_channel=channel,
                ) as context:
                    for idx, creator in enumerate(group):
                        if self._stop_flag:
                            break
                        name = creator["name"]
                        url = creator["profile_url"]
                        cid = creator["id"]
                        is_first_run = creator.get("initialized", 0) == 0

                        self.status_changed.emit(f"正在检查 [{label}] {name} ({idx + 1}/{len(group)})")
                        result = self._scrape(platform, context, url)

                        if not result.ok:
                            self.db.mark_creator_checked(cid, error=result.error, mark_initialized=False)
                            self.log_message.emit(f"[{label}] {name} 检查失败：{result.error}")
                            if result.need_login:
                                self.db.set_platform_status(platform, "expired", "需要重新扫码登录或过验证")
                        else:
                            self.db.set_platform_status(platform, "valid", "抓取正常")
                            inserted = self.db.save_posts(
                                creator_id=cid,
                                posts=[p.to_dict() for p in result.posts],
                                mark_as_read=is_first_run,
                            )
                            self.db.mark_creator_checked(cid, error="", mark_initialized=True)

                            if is_first_run:
                                self.log_message.emit(
                                    f"[{label}] {name} 首次初始化完成，已收录基线作品 {len(inserted)} 条（不触发通知）。"
                                )
                            elif inserted:
                                self.log_message.emit(
                                    f"[{label}] {name} 发现 {len(inserted)} 条新动态！"
                                )
                                for post in inserted:
                                    newly_notified.append(
                                        {
                                            "platform_label": label,
                                            "creator_name": name,
                                            "title": post["title"],
                                            "post_url": post["post_url"],
                                        }
                                    )
                            else:
                                self.log_message.emit(f"[{label}] {name} 暂无新动态。")

                        self.data_updated.emit()

                        if idx < len(group) - 1 and not self._stop_flag:
                            time.sleep(random.uniform(2.0, 4.5))
            except Exception as exc:
                err_msg = f"{label} 浏览器启动或运行失败: {exc}"
                self.log_message.emit(err_msg)
                for creator in group:
                    self.db.mark_creator_checked(creator["id"], error=err_msg)
                self.data_updated.emit()

        if newly_notified:
            self.new_posts_batch.emit(newly_notified)

        self.status_changed.emit("空闲")
