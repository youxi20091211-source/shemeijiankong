from collections import defaultdict
import queue
import random
import time
from typing import Any, Dict, List, Tuple

from PySide6.QtCore import QThread, Signal

from app.browser_manager import interactive_login, open_persistent_context
from app.config import PLATFORMS
from app.database import Database
from app.scrapers.base import ScrapeResult
from app.scrapers.douyin import scrape_douyin_profile
from app.scrapers.xiaohongshu import scrape_xiaohongshu_profile


class MonitorWorker(QThread):
    """
    Single dedicated worker thread for all Playwright operations.
    Playwright sync API must run on one thread; using a job queue guarantees
    scheduled checks, manual refreshes, and interactive logins never collide
    on the same persistent browser profile.
    """

    status_changed = Signal(str)
    log_message = Signal(str)
    data_updated = Signal()
    new_posts_batch = Signal(list)  # list of dicts: {platform_label, creator_name, title, post_url}
    login_finished = Signal(str, bool, str)  # platform, ok, message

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

    def stop(self) -> None:
        self._stop_flag = True
        self._jobs.put(("stop", None))

    def run(self) -> None:
        self.log_message.emit("后台监控线程已启动。")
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
