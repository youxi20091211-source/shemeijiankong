from datetime import datetime
import json
from pathlib import Path
import sqlite3
from typing import Dict, List

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_VERSION, PLATFORMS, get_data_dir, get_default_download_dir
from app.database import Database
from app.media_manager import open_path_in_explorer
from app.monitor import MonitorWorker
from app.thumb_loader import ThumbnailLoader
from app.ui.add_dialog import AddCreatorDialog
from app.ui.media_player import MediaPlayerDialog
from app.ui.post_card import PostCard
from app.ui.styles import get_qss
from app.viewer import open_in_app_window


def build_app_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    painter.setBrush(QColor("#0067C0"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)

    painter.setBrush(QColor("#FFFFFF"))
    painter.drawEllipse(24, 24, 16, 16)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen = painter.pen()
    pen.setColor(QColor("#FFFFFF"))
    pen.setWidth(4)
    painter.setPen(pen)
    painter.drawArc(14, 14, 36, 36, 30 * 16, 120 * 16)
    painter.drawArc(14, 14, 36, 36, 210 * 16, 120 * 16)
    painter.end()
    return QIcon(pixmap)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.db = Database()
        self.app_icon = build_app_icon()
        self._last_notified_url = ""
        self._force_quit = False
        self._current_theme = self.db.get_settings().get("theme", "light")
        self._cards_by_url: Dict[str, List[PostCard]] = {}

        self.setWindowTitle(f"博主更新监控助手 v{APP_VERSION}")
        self.setWindowIcon(self.app_icon)
        self.resize(1240, 780)
        self.setMinimumSize(980, 620)

        self.thumb_loader = ThumbnailLoader(self)
        self.thumb_loader.loaded.connect(self._on_thumb_loaded)
        self.thumb_loader.start()

        self._build_ui()
        self._setup_tray()
        self._setup_worker_and_timer()
        self._apply_theme(self._current_theme)

        self._refresh_group_filters()
        self._refresh_kpi_cards()
        self.refresh_creators_table()
        self.refresh_updates_feed()
        self.refresh_downloads_feed()
        self._refresh_login_badges()
        self._load_settings_into_ui()

    # ---- UI Construction ----
    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(236)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(12, 14, 12, 14)
        sb_layout.setSpacing(10)

        brand = QFrame()
        brand.setObjectName("BrandHeader")
        brand_layout = QVBoxLayout(brand)
        brand_layout.setContentsMargins(14, 12, 14, 12)
        brand_layout.setSpacing(2)
        title = QLabel("博主监控助手")
        title.setObjectName("AppTitle")
        subtitle = QLabel(f"v{APP_VERSION} · 小红书 & 抖音")
        subtitle.setObjectName("AppSubtitle")
        brand_layout.addWidget(title)
        brand_layout.addWidget(subtitle)
        sb_layout.addWidget(brand)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("NavList")
        self.nav_list.addItems(
            ["✦  最新动态", "◉  博主管理", "⬇  下载管理", "≡  运行日志", "⚙  程序设置"]
        )
        self.nav_list.setCurrentRow(0)
        self.nav_list.currentRowChanged.connect(self._on_nav_changed)
        sb_layout.addWidget(self.nav_list, 1)

        # Platform login status card
        status_card = QFrame()
        status_card.setObjectName("StatusCard")
        sc_layout = QVBoxLayout(status_card)
        sc_layout.setContentsMargins(12, 10, 12, 10)
        sc_layout.setSpacing(6)
        sc_title = QLabel("平台登录状态")
        sc_title.setStyleSheet("font-size: 11px; font-weight: 700;")
        sc_layout.addWidget(sc_title)

        self.login_status_labels: Dict[str, QLabel] = {}
        for pkey, pinfo in PLATFORMS.items():
            lbl = QLabel(f"○ {pinfo['label']}：未检测")
            lbl.setStyleSheet("font-size: 11px;")
            self.login_status_labels[pkey] = lbl
            sc_layout.addWidget(lbl)
        sb_layout.addWidget(status_card)

        self.theme_toggle_btn = QPushButton("🌙 切换深色模式")
        self.theme_toggle_btn.clicked.connect(self._on_toggle_theme)
        sb_layout.addWidget(self.theme_toggle_btn)

        main_layout.addWidget(sidebar)

        # Right content area
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(20, 16, 20, 12)
        right_layout.setSpacing(14)

        # Top toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        add_btn = QPushButton("+ 添加博主")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._on_add_creator)

        check_all_btn = QPushButton("↻ 立即检查全部")
        check_all_btn.clicked.connect(self._on_check_all)

        login_xhs_btn = QPushButton("登录小红书")
        login_xhs_btn.clicked.connect(lambda: self._on_login("xiaohongshu"))

        login_dy_btn = QPushButton("登录抖音")
        login_dy_btn.clicked.connect(lambda: self._on_login("douyin"))

        toolbar.addWidget(add_btn)
        toolbar.addWidget(check_all_btn)
        toolbar.addStretch()
        toolbar.addWidget(login_xhs_btn)
        toolbar.addWidget(login_dy_btn)
        right_layout.addLayout(toolbar)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_updates_page())
        self.stack.addWidget(self._build_creators_page())
        self.stack.addWidget(self._build_downloads_page())
        self.stack.addWidget(self._build_logs_page())
        self.stack.addWidget(self._build_settings_page())
        self.stack.setCurrentIndex(0)
        right_layout.addWidget(self.stack, 1)

        main_layout.addWidget(right_panel, 1)

        self.status_label = QLabel("状态：空闲")
        self.statusBar().addWidget(self.status_label, 1)

    def _make_kpi_card(self, label_text: str) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("KpiCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        val = QLabel("0")
        val.setObjectName("KpiValue")
        lbl = QLabel(label_text)
        lbl.setObjectName("KpiLabel")
        lay.addWidget(val)
        lay.addWidget(lbl)
        return card, val

    def _build_updates_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # KPI overview strip
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        c1, self.kpi_creators = self._make_kpi_card("监控博主")
        c2, self.kpi_today = self._make_kpi_card("今日新动态")
        c3, self.kpi_unread = self._make_kpi_card("未读动态")
        c4, self.kpi_downloaded = self._make_kpi_card("已下载作品")
        for c in (c1, c2, c3, c4):
            kpi_row.addWidget(c, 1)
        layout.addLayout(kpi_row)

        # Filter bar
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(8)
        self.platform_filter = QComboBox()
        self.platform_filter.addItem("全部平台", "all")
        for key, info in PLATFORMS.items():
            self.platform_filter.addItem(info["label"], key)
        self.platform_filter.currentIndexChanged.connect(self.refresh_updates_feed)

        self.feed_group_filter = QComboBox()
        self.feed_group_filter.currentIndexChanged.connect(self.refresh_updates_feed)

        self.unread_only_check = QCheckBox("仅看未读")
        self.unread_only_check.toggled.connect(self.refresh_updates_feed)

        mark_all_btn = QPushButton("全部标为已读")
        mark_all_btn.clicked.connect(self._on_mark_all_read)

        filter_bar.addWidget(QLabel("平台："))
        filter_bar.addWidget(self.platform_filter)
        filter_bar.addWidget(QLabel("分组："))
        filter_bar.addWidget(self.feed_group_filter)
        filter_bar.addWidget(self.unread_only_check)
        filter_bar.addStretch()
        filter_bar.addWidget(mark_all_btn)
        layout.addLayout(filter_bar)

        self.feed_scroll = QScrollArea()
        self.feed_scroll.setObjectName("FeedScroll")
        self.feed_scroll.setWidgetResizable(True)

        self.feed_container = QWidget()
        self.feed_container.setObjectName("FeedContainer")
        self.feed_grid = QGridLayout(self.feed_container)
        self.feed_grid.setContentsMargins(2, 2, 10, 10)
        self.feed_grid.setSpacing(14)
        self.feed_scroll.setWidget(self.feed_container)

        layout.addWidget(self.feed_scroll, 1)
        return page

    def _build_creators_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(QLabel("分组："))
        self.creator_group_filter = QComboBox()
        self.creator_group_filter.currentIndexChanged.connect(self.refresh_creators_table)
        bar.addWidget(self.creator_group_filter)

        bar.addStretch()
        import_btn = QPushButton("导入列表 (JSON)")
        import_btn.clicked.connect(self._on_import_creators)
        export_btn = QPushButton("导出列表 (JSON)")
        export_btn.clicked.connect(self._on_export_creators)
        bar.addWidget(import_btn)
        bar.addWidget(export_btn)
        layout.addLayout(bar)

        self.creators_table = QTableWidget(0, 8)
        self.creators_table.setHorizontalHeaderLabels(
            ["平台", "分组", "博主名称", "频率", "状态", "上次检查", "链接 / 异常信息", "操作"]
        )
        self.creators_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.creators_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.creators_table.verticalHeader().setVisible(False)
        self.creators_table.setAlternatingRowColors(True)

        header = self.creators_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)
        self.creators_table.setColumnWidth(2, 130)
        self.creators_table.setColumnWidth(7, 224)

        layout.addWidget(self.creators_table)
        return page

    def _build_downloads_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        top = QHBoxLayout()
        self.dl_dir_info = QLabel("已下载到本地的视频与图集作品（支持直接软件内回放）")
        self.dl_dir_info.setObjectName("CardMeta")
        open_root_btn = QPushButton("📂 打开下载根目录")
        open_root_btn.clicked.connect(self._on_open_download_root)
        top.addWidget(self.dl_dir_info)
        top.addStretch()
        top.addWidget(open_root_btn)
        layout.addLayout(top)

        self.dl_scroll = QScrollArea()
        self.dl_scroll.setObjectName("FeedScroll")
        self.dl_scroll.setWidgetResizable(True)

        self.dl_container = QWidget()
        self.dl_container.setObjectName("FeedContainer")
        self.dl_grid = QGridLayout(self.dl_container)
        self.dl_grid.setContentsMargins(2, 2, 10, 10)
        self.dl_grid.setSpacing(14)
        self.dl_scroll.setWidget(self.dl_container)
        layout.addWidget(self.dl_scroll, 1)
        return page

    def _build_logs_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.addWidget(QLabel("实时运行、解析与下载日志"))
        top.addStretch()
        clear_btn = QPushButton("清空日志")
        clear_btn.clicked.connect(lambda: self.log_view.clear())
        top.addWidget(clear_btn)
        layout.addLayout(top)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        layout.addWidget(self.log_view)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 22, 22, 22)
        card_layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(12)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("浅色（Windows 11 默认）", "light")
        self.theme_combo.addItem("深色（护眼夜间模式）", "dark")

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(3, 1440)
        self.interval_spin.setSuffix(" 分钟")

        dl_row = QHBoxLayout()
        self.download_dir_edit = QLineEdit()
        browse_dl_btn = QPushButton("选择目录...")
        browse_dl_btn.clicked.connect(self._on_browse_download_dir)
        dl_row.addWidget(self.download_dir_edit, 1)
        dl_row.addWidget(browse_dl_btn)

        self.browser_combo = QComboBox()
        self.browser_combo.addItem("Microsoft Edge（Win11 内置，推荐）", "msedge")
        self.browser_combo.addItem("Google Chrome（本机已安装）", "chrome")
        self.browser_combo.addItem("Playwright Chromium（需单独安装内核）", "chromium")

        self.headless_check = QCheckBox("后台无头静默抓取（取消勾选可看到浏览器抓取过程，方便排错）")
        self.notify_check = QCheckBox("发现新动态时弹出 Windows 桌面通知")
        self.tray_check = QCheckBox("点击窗口关闭按钮时最小化到系统托盘继续监控")

        form.addRow("界面主题：", self.theme_combo)
        form.addRow("全局检查间隔：", self.interval_spin)
        form.addRow("作品下载目录：", dl_row)
        form.addRow("浏览器内核：", self.browser_combo)
        form.addRow("抓取模式：", self.headless_check)
        form.addRow("消息提醒：", self.notify_check)
        form.addRow("托盘常驻：", self.tray_check)
        card_layout.addLayout(form)

        path_label = QLabel(f"本地数据、登录态与播放缓存目录：{get_data_dir()}")
        path_label.setObjectName("MutedText")
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card_layout.addWidget(path_label)

        save_row = QHBoxLayout()
        save_row.addStretch()
        save_btn = QPushButton("保存设置")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._on_save_settings)
        save_row.addWidget(save_btn)
        card_layout.addLayout(save_row)

        layout.addWidget(card)
        layout.addStretch()
        return page

    # ---- Theme ----
    def _apply_theme(self, theme: str) -> None:
        self._current_theme = "dark" if theme == "dark" else "light"
        QApplication.instance().setStyleSheet(get_qss(self._current_theme))
        self.theme_toggle_btn.setText(
            "☀ 切换浅色模式" if self._current_theme == "dark" else "🌙 切换深色模式"
        )
        if hasattr(self, "feed_grid"):
            self.refresh_updates_feed()
            self.refresh_downloads_feed()
        if hasattr(self, "login_status_labels"):
            self._refresh_login_badges()

    def _on_toggle_theme(self) -> None:
        new_theme = "light" if self._current_theme == "dark" else "dark"
        self.db.save_settings({"theme": new_theme})
        self._apply_theme(new_theme)
        if hasattr(self, "theme_combo"):
            idx = self.theme_combo.findData(new_theme)
            if idx >= 0:
                self.theme_combo.setCurrentIndex(idx)

    # ---- Tray & Worker ----
    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip("博主更新监控助手")

        menu = QMenu(self)
        show_action = QAction("显示主窗口", self)
        show_action.triggered.connect(self._restore_window)

        check_action = QAction("立即检查全部", self)
        check_action.triggered.connect(self._on_check_all)

        quit_action = QAction("完全退出", self)
        quit_action.triggered.connect(self._quit_application)

        menu.addAction(show_action)
        menu.addAction(check_action)
        menu.addSeparator()
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.messageClicked.connect(self._on_tray_message_clicked)
        self.tray.show()

    def _setup_worker_and_timer(self) -> None:
        self.worker = MonitorWorker(self.db, self)
        self.worker.status_changed.connect(self._on_status_changed)
        self.worker.log_message.connect(self._append_log)
        self.worker.data_updated.connect(self._on_data_updated)
        self.worker.new_posts_batch.connect(self._on_new_posts_batch)
        self.worker.login_finished.connect(self._on_login_finished)
        self.worker.media_ready.connect(self._on_media_ready)
        self.worker.media_failed.connect(self._on_media_failed)
        self.worker.start()

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._on_timer_tick)
        self.poll_timer.start(60 * 1000)

    # ---- Data Refresh ----
    def _refresh_kpi_cards(self) -> None:
        stats = self.db.get_dashboard_stats()
        self.kpi_creators.setText(str(stats["creators"]))
        self.kpi_today.setText(str(stats["today"]))
        self.kpi_unread.setText(str(stats["unread"]))
        self.kpi_downloaded.setText(str(stats["downloaded"]))

        item = self.nav_list.item(0)
        if item:
            item.setText(
                f"✦  最新动态 ({stats['unread']})" if stats["unread"] > 0 else "✦  最新动态"
            )

    def _refresh_login_badges(self) -> None:
        statuses = self.db.get_platform_statuses()
        for pkey, pinfo in PLATFORMS.items():
            lbl = self.login_status_labels.get(pkey)
            if not lbl:
                continue
            st = statuses.get(pkey, {}).get("status", "unknown")
            if st == "valid":
                text = f"● {pinfo['label']}：正常"
                color = "#3FB950" if self._current_theme == "dark" else "#107C10"
            elif st == "expired":
                text = f"● {pinfo['label']}：需重登"
                color = "#FF7B72" if self._current_theme == "dark" else "#C42B1C"
            else:
                text = f"○ {pinfo['label']}：未检测"
                color = "#9AA3B2" if self._current_theme == "dark" else "#636B78"
            lbl.setText(text)
            lbl.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 600;")

    def _refresh_group_filters(self) -> None:
        groups = self.db.list_groups()
        for combo in (self.creator_group_filter, self.feed_group_filter):
            prev = combo.currentData() or "all"
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("全部分组", "all")
            for g in groups:
                combo.addItem(g, g)
            idx = combo.findData(prev)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)

    def _populate_card_grid(self, grid: QGridLayout, container: QWidget, rows: List[Dict], empty_text: str) -> None:
        while grid.count():
            child = grid.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()

        if not rows:
            empty_lbl = QLabel(empty_text)
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_lbl.setObjectName("CardMeta")
            empty_lbl.setStyleSheet("padding: 70px 20px; font-size: 13px;")
            grid.addWidget(empty_lbl, 0, 0, 1, 2)
            return

        cols = 2
        for idx, item in enumerate(rows):
            card = PostCard(item, theme=self._current_theme, parent=container)
            card.play_requested.connect(self._on_request_play)
            card.download_requested.connect(self._on_request_download)
            card.open_local_requested.connect(open_path_in_explorer)
            r, c = divmod(idx, cols)
            grid.addWidget(card, r, c)

            cover_url = item.get("cover_url", "")
            if cover_url:
                local_path = self.thumb_loader.request(cover_url, item.get("platform", ""))
                if local_path:
                    card.set_thumbnail(local_path)
                else:
                    self._cards_by_url.setdefault(cover_url, []).append(card)

        for c in range(cols):
            grid.setColumnStretch(c, 1)
        grid.setRowStretch((len(rows) + cols - 1) // cols, 1)

    def refresh_updates_feed(self) -> None:
        self._cards_by_url.clear()
        platform = self.platform_filter.currentData() or "all"
        group_name = self.feed_group_filter.currentData() or "all"
        unread_only = self.unread_only_check.isChecked()
        rows = self.db.list_updates(platform=platform, group_name=group_name, unread_only=unread_only)
        self._populate_card_grid(
            self.feed_grid,
            self.feed_container,
            rows,
            "暂无符合条件的动态。\n点击左上角「+ 添加博主」或「立即检查全部」开始监控。",
        )
        self._refresh_kpi_cards()

    def refresh_downloads_feed(self) -> None:
        rows = self.db.list_updates(downloaded_only=True, limit=120)
        self._populate_card_grid(
            self.dl_grid,
            self.dl_container,
            rows,
            "还没有已下载的作品。\n在「最新动态」卡片上点击「⬇ 下载」即可保存到本地。",
        )

    def refresh_creators_table(self) -> None:
        group_name = self.creator_group_filter.currentData() or "all"
        creators = self.db.list_creators(group_name=group_name)
        self.creators_table.setRowCount(len(creators))

        for row_idx, creator in enumerate(creators):
            cid = creator["id"]
            platform_label = PLATFORMS.get(creator["platform"], {}).get("label", creator["platform"])
            grp = creator.get("group_name", "默认分组")
            interval = int(creator.get("check_interval_min") or 0)
            interval_str = f"{interval}分钟" if interval > 0 else "跟随全局"

            enabled_str = "监控中" if creator["enabled"] else "已暂停"
            unread = creator.get("unread_count", 0)
            if unread > 0:
                enabled_str += f" ({unread}未读)"

            self.creators_table.setItem(row_idx, 0, QTableWidgetItem(platform_label))
            self.creators_table.setItem(row_idx, 1, QTableWidgetItem(grp))
            self.creators_table.setItem(row_idx, 2, QTableWidgetItem(creator["name"]))
            self.creators_table.setItem(row_idx, 3, QTableWidgetItem(interval_str))
            self.creators_table.setItem(row_idx, 4, QTableWidgetItem(enabled_str))
            self.creators_table.setItem(
                row_idx, 5, QTableWidgetItem(creator["last_checked_at"] or "尚未检查")
            )

            err_or_url = creator["last_error"] or creator["profile_url"]
            note_item = QTableWidgetItem(err_or_url)
            if creator["last_error"]:
                note_item.setForeground(QColor("#C42B1C" if self._current_theme == "light" else "#FF7B72"))
            else:
                note_item.setForeground(QColor("#666D78" if self._current_theme == "light" else "#9AA3B2"))
            self.creators_table.setItem(row_idx, 6, note_item)

            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(4)

            check_btn = QPushButton("检查")
            check_btn.clicked.connect(lambda _=False, c_id=cid: self.worker.enqueue_check_creator(c_id))

            open_btn = QPushButton("主页")
            open_btn.clicked.connect(lambda _=False, url=creator["profile_url"]: open_in_app_window(url))

            edit_btn = QPushButton("编辑")
            edit_btn.clicked.connect(lambda _=False, c_id=cid: self._on_edit_creator(c_id))

            del_btn = QPushButton("删除")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda _=False, c_id=cid: self._on_delete_creator(c_id))

            for b in (check_btn, open_btn, edit_btn, del_btn):
                b.setFixedHeight(26)
                b.setStyleSheet("padding: 2px 8px; font-size: 11px;")
                action_layout.addWidget(b)

            self.creators_table.setCellWidget(row_idx, 7, action_widget)
            self.creators_table.setRowHeight(row_idx, 38)

        self._refresh_kpi_cards()

    def _on_thumb_loaded(self, url: str, local_path: str) -> None:
        cards = self._cards_by_url.pop(url, [])
        for card in cards:
            try:
                card.set_thumbnail(local_path)
            except RuntimeError:
                pass

    def _load_settings_into_ui(self) -> None:
        settings = self.db.get_settings()
        t_idx = self.theme_combo.findData(settings.get("theme", "light"))
        if t_idx >= 0:
            self.theme_combo.setCurrentIndex(t_idx)
        self.interval_spin.setValue(int(settings.get("check_interval_min", "15")))
        self.download_dir_edit.setText(settings.get("download_dir", str(get_default_download_dir())))
        idx = self.browser_combo.findData(settings.get("browser_channel", "msedge"))
        if idx >= 0:
            self.browser_combo.setCurrentIndex(idx)
        self.headless_check.setChecked(settings.get("headless", "1") == "1")
        self.notify_check.setChecked(settings.get("notify_enabled", "1") == "1")
        self.tray_check.setChecked(settings.get("minimize_to_tray", "1") == "1")

    # ---- Playback & Download Slots ----
    def _on_request_play(self, item: Dict) -> None:
        self.db.mark_update_read(item["id"])
        self._refresh_kpi_cards()
        self.status_label.setText(f"状态：正在解析并缓冲媒体以在软件内播放 — {item.get('title', '')[:24]}...")
        self.worker.enqueue_media_fetch(item["id"], "play")

    def _on_request_download(self, item: Dict) -> None:
        self.status_label.setText(f"状态：正在下载作品到本地 — {item.get('title', '')[:24]}...")
        self.worker.enqueue_media_fetch(item["id"], "download")

    def _on_media_ready(
        self, update_id: int, mode: str, media_type: str, files: List[str], saved_path: str
    ) -> None:
        item = self.db.get_update(update_id)
        if not item:
            return
        if mode == "play":
            dlg = MediaPlayerDialog(
                item=item,
                media_type=media_type,
                files=files,
                on_download_requested=self._on_request_download,
                parent=self,
            )
            dlg.exec()
            self.refresh_updates_feed()
            self.refresh_downloads_feed()
        else:
            self.refresh_updates_feed()
            self.refresh_downloads_feed()
            reply = QMessageBox.information(
                self,
                "下载完成",
                f"作品已保存到本地：\n{saved_path}\n\n是否立即打开所在文件夹？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                open_path_in_explorer(saved_path)

    def _on_media_failed(self, _update_id: int, mode: str, error_msg: str) -> None:
        action = "软件内播放" if mode == "play" else "下载"
        QMessageBox.warning(self, f"{action}失败", error_msg)

    # ---- Navigation & CRUD Slots ----
    def _on_nav_changed(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        if idx == 0:
            self._refresh_group_filters()
            self.refresh_updates_feed()
        elif idx == 1:
            self._refresh_group_filters()
            self.refresh_creators_table()
        elif idx == 2:
            self.refresh_downloads_feed()

    def _on_add_creator(self) -> None:
        dlg = AddCreatorDialog(self, existing_groups=self.db.list_groups())
        if dlg.exec():
            data = dlg.get_data()
            try:
                cid = self.db.add_creator(**data)
                self._append_log(f"已添加博主：{data['name']} ({data['platform']} · {data['group_name']})")
                self._refresh_group_filters()
                self.refresh_creators_table()
                self.worker.enqueue_check_creator(cid)
            except sqlite3.IntegrityError:
                QMessageBox.warning(self, "重复添加", "该博主主页链接已经在监控列表中了。")

    def _on_edit_creator(self, creator_id: int) -> None:
        creator = self.db.get_creator(creator_id)
        if not creator:
            return
        dlg = AddCreatorDialog(self, creator=creator, existing_groups=self.db.list_groups())
        if dlg.exec():
            data = dlg.get_data()
            try:
                self.db.update_creator(creator_id, **data)
                self._refresh_group_filters()
                self.refresh_creators_table()
                self.refresh_updates_feed()
            except sqlite3.IntegrityError:
                QMessageBox.warning(self, "链接冲突", "该主页链接已存在。")

    def _on_delete_creator(self, creator_id: int) -> None:
        creator = self.db.get_creator(creator_id)
        if not creator:
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除博主「{creator['name']}」及其历史动态记录吗？",
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_creator(creator_id)
            self._refresh_group_filters()
            self.refresh_creators_table()
            self.refresh_updates_feed()
            self.refresh_downloads_feed()

    def _on_import_creators(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入博主列表", "", "JSON 文件 (*.json);;所有文件 (*)"
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data, list):
                raise ValueError("JSON 格式应为博主数组")
            res = self.db.import_creators(data)
            self._refresh_group_filters()
            self.refresh_creators_table()
            QMessageBox.information(
                self,
                "导入完成",
                f"成功导入 {res['added']} 位博主，跳过重复或无效记录 {res['skipped']} 条。",
            )
        except Exception as exc:
            QMessageBox.warning(self, "导入失败", f"无法解析导入文件：{exc}")

    def _on_export_creators(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出博主列表", "creators_backup.json", "JSON 文件 (*.json)"
        )
        if not path:
            return
        try:
            items = self.db.export_creators()
            Path(path).write_text(
                json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            QMessageBox.information(self, "导出成功", f"已导出 {len(items)} 位博主到：\n{path}")
        except Exception as exc:
            QMessageBox.warning(self, "导出失败", f"保存文件失败：{exc}")

    def _on_browse_download_dir(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self, "选择作品下载保存目录", self.download_dir_edit.text() or str(get_default_download_dir())
        )
        if directory:
            self.download_dir_edit.setText(directory)

    def _on_open_download_root(self) -> None:
        dl_dir = self.db.get_settings().get("download_dir", str(get_default_download_dir()))
        Path(dl_dir).mkdir(parents=True, exist_ok=True)
        open_path_in_explorer(dl_dir)

    def _on_check_all(self) -> None:
        self.worker.enqueue_check_all()

    def _on_timer_tick(self) -> None:
        self.worker.enqueue_check_due()

    def _on_login(self, platform: str) -> None:
        label = PLATFORMS[platform]["label"]
        QMessageBox.information(
            self,
            f"登录 {label}",
            f"即将弹出 {label} 独立窗口。\n请在窗口内扫码完成登录，登录成功后直接关闭该窗口即可保存登录态。",
        )
        self.worker.enqueue_login(platform)

    def _on_login_finished(self, platform: str, ok: bool, message: str) -> None:
        self._refresh_login_badges()
        if not ok:
            QMessageBox.warning(self, "登录提示", message)

    def _on_mark_all_read(self) -> None:
        self.db.mark_all_read()
        self.refresh_updates_feed()
        self.refresh_creators_table()

    def _on_save_settings(self) -> None:
        new_theme = self.theme_combo.currentData()
        dl_dir = self.download_dir_edit.text().strip() or str(get_default_download_dir())
        Path(dl_dir).mkdir(parents=True, exist_ok=True)
        self.db.save_settings(
            {
                "theme": new_theme,
                "check_interval_min": str(self.interval_spin.value()),
                "download_dir": dl_dir,
                "browser_channel": self.browser_combo.currentData(),
                "headless": "1" if self.headless_check.isChecked() else "0",
                "notify_enabled": "1" if self.notify_check.isChecked() else "0",
                "minimize_to_tray": "1" if self.tray_check.isChecked() else "0",
            }
        )
        self._apply_theme(new_theme)
        QMessageBox.information(self, "设置已保存", "新的监控、下载与界面设置已立即生效。")

    def _on_status_changed(self, text: str) -> None:
        self.status_label.setText(f"状态：{text}")

    def _append_log(self, text: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{stamp}] {text}")

    def _on_data_updated(self) -> None:
        self._refresh_group_filters()
        self._refresh_login_badges()
        self._refresh_kpi_cards()
        self.refresh_creators_table()
        self.refresh_updates_feed()
        self.refresh_downloads_feed()

    def _on_new_posts_batch(self, posts: List[Dict[str, str]]) -> None:
        settings = self.db.get_settings()
        if settings.get("notify_enabled", "1") != "1" or not posts:
            return

        first = posts[0]
        self._last_notified_url = first.get("post_url", "")
        if len(posts) == 1:
            title = f"[{first['platform_label']}] {first['creator_name']} 更新了"
            body = first["title"]
        else:
            title = f"发现 {len(posts)} 条博主新动态"
            body = f"最新：[{first['platform_label']}] {first['creator_name']} - {first['title']}"

        self.tray.showMessage(title, body, self.app_icon, 8000)

    def _on_tray_message_clicked(self) -> None:
        self._restore_window()
        self.nav_list.setCurrentRow(0)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._restore_window()

    def _restore_window(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def closeEvent(self, event) -> None:
        settings = self.db.get_settings()
        if not self._force_quit and settings.get("minimize_to_tray", "1") == "1":
            event.ignore()
            self.hide()
            self.tray.showMessage(
                "博主更新监控助手",
                "程序已最小化到系统托盘，将在后台继续监控更新。",
                self.app_icon,
                3000,
            )
            return

        self.poll_timer.stop()
        self.thumb_loader.stop()
        self.thumb_loader.wait(2000)
        self.worker.stop()
        self.worker.wait(3000)
        self.tray.hide()
        event.accept()

    def _quit_application(self) -> None:
        self._force_quit = True
        self.close()
        QApplication.quit()
