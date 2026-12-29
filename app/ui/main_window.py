from datetime import datetime
import sqlite3
import webbrowser
from typing import Dict, List

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_VERSION, PLATFORMS, get_data_dir
from app.database import Database
from app.monitor import MonitorWorker
from app.ui.add_dialog import AddCreatorDialog


def build_app_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    painter.setBrush(QColor("#0067C0"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)

    # Radar / pulse rings inside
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

        self.setWindowTitle(f"博主更新监控助手 v{APP_VERSION}")
        self.setWindowIcon(self.app_icon)
        self.resize(1120, 700)
        self.setMinimumSize(920, 580)

        self._build_ui()
        self._setup_tray()
        self._setup_worker_and_timer()

        self.refresh_creators_table()
        self.refresh_updates_table()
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
        sidebar.setFixedWidth(210)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(10, 14, 10, 14)
        sb_layout.setSpacing(6)

        title = QLabel("博主监控助手")
        title.setObjectName("AppTitle")
        subtitle = QLabel("小红书 · 抖音 · Win11")
        subtitle.setObjectName("AppSubtitle")
        sb_layout.addWidget(title)
        sb_layout.addWidget(subtitle)

        self.nav_list = QListWidget()
        self.nav_list.setObjectName("NavList")
        self.nav_list.addItems(["博主管理", "最新动态", "运行日志", "程序设置"])
        self.nav_list.setCurrentRow(0)
        self.nav_list.currentRowChanged.connect(self._on_nav_changed)
        sb_layout.addWidget(self.nav_list, 1)

        data_hint = QLabel(f"数据目录已持久化\n支持系统托盘后台运行")
        data_hint.setStyleSheet("color: #6B6B6B; font-size: 11px; padding: 6px;")
        sb_layout.addWidget(data_hint)
        main_layout.addWidget(sidebar)

        # Right content area
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(18, 16, 18, 12)
        right_layout.setSpacing(12)

        # Top action toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        add_btn = QPushButton("+ 添加博主")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._on_add_creator)

        check_all_btn = QPushButton("立即检查全部")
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

        # Pages
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_creators_page())
        self.stack.addWidget(self._build_updates_page())
        self.stack.addWidget(self._build_logs_page())
        self.stack.addWidget(self._build_settings_page())
        right_layout.addWidget(self.stack, 1)

        main_layout.addWidget(right_panel, 1)

        self.status_label = QLabel("状态：空闲")
        self.statusBar().addWidget(self.status_label, 1)

    def _build_creators_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.creators_table = QTableWidget(0, 6)
        self.creators_table.setHorizontalHeaderLabels(
            ["平台", "博主名称", "状态", "上次检查", "备注 / 异常信息", "操作"]
        )
        self.creators_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.creators_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.creators_table.verticalHeader().setVisible(False)
        self.creators_table.setAlternatingRowColors(True)

        header = self.creators_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.creators_table.setColumnWidth(1, 150)
        self.creators_table.setColumnWidth(5, 220)

        layout.addWidget(self.creators_table)
        return page

    def _build_updates_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        filter_bar = QHBoxLayout()
        self.platform_filter = QComboBox()
        self.platform_filter.addItem("全部平台", "all")
        for key, info in PLATFORMS.items():
            self.platform_filter.addItem(info["label"], key)
        self.platform_filter.currentIndexChanged.connect(self.refresh_updates_table)

        self.unread_only_check = QCheckBox("仅看未读")
        self.unread_only_check.toggled.connect(self.refresh_updates_table)

        mark_all_btn = QPushButton("全部标为已读")
        mark_all_btn.clicked.connect(self._on_mark_all_read)

        filter_bar.addWidget(QLabel("筛选："))
        filter_bar.addWidget(self.platform_filter)
        filter_bar.addWidget(self.unread_only_check)
        filter_bar.addStretch()
        filter_bar.addWidget(mark_all_btn)
        layout.addLayout(filter_bar)

        self.updates_table = QTableWidget(0, 5)
        self.updates_table.setHorizontalHeaderLabels(
            ["状态", "平台", "博主", "作品标题（双击打开）", "发现时间"]
        )
        self.updates_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.updates_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.updates_table.verticalHeader().setVisible(False)
        self.updates_table.cellDoubleClicked.connect(self._on_update_double_clicked)

        header = self.updates_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.updates_table.setColumnWidth(2, 130)

        layout.addWidget(self.updates_table)
        return page

    def _build_logs_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.addWidget(QLabel("实时运行与抓取日志"))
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
        card_layout.setContentsMargins(20, 20, 20, 20)
        card_layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(12)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(3, 1440)
        self.interval_spin.setSuffix(" 分钟")

        self.browser_combo = QComboBox()
        self.browser_combo.addItem("Microsoft Edge（Win11 内置，推荐）", "msedge")
        self.browser_combo.addItem("Google Chrome（本机已安装）", "chrome")
        self.browser_combo.addItem("Playwright Chromium（需单独安装内核）", "chromium")

        self.headless_check = QCheckBox("后台无头静默抓取（取消勾选可看到浏览器抓取过程，方便排错）")
        self.notify_check = QCheckBox("发现新动态时弹出 Windows 桌面通知")
        self.tray_check = QCheckBox("点击窗口关闭按钮时最小化到系统托盘继续监控")

        form.addRow("定时检查间隔：", self.interval_spin)
        form.addRow("浏览器内核：", self.browser_combo)
        form.addRow("抓取模式：", self.headless_check)
        form.addRow("消息提醒：", self.notify_check)
        form.addRow("托盘常驻：", self.tray_check)
        card_layout.addLayout(form)

        path_label = QLabel(f"本地数据与登录态目录：{get_data_dir()}")
        path_label.setStyleSheet("color: #666666; font-size: 12px;")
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
        self.worker.start()

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._on_timer_tick)
        self._apply_timer_interval()

    def _apply_timer_interval(self) -> None:
        settings = self.db.get_settings()
        minutes = max(3, int(settings.get("check_interval_min", "15")))
        self.poll_timer.start(minutes * 60 * 1000)
        self._append_log(f"已设定后台自动轮询间隔：每 {minutes} 分钟检查一次。")

    # ---- Data Refresh ----
    def refresh_creators_table(self) -> None:
        creators = self.db.list_creators()
        self.creators_table.setRowCount(len(creators))

        for row_idx, creator in enumerate(creators):
            cid = creator["id"]
            platform_label = PLATFORMS.get(creator["platform"], {}).get("label", creator["platform"])
            enabled_str = "监控中" if creator["enabled"] else "已暂停"
            unread = creator.get("unread_count", 0)
            if unread > 0:
                enabled_str += f" ({unread}未读)"

            self.creators_table.setItem(row_idx, 0, QTableWidgetItem(platform_label))
            self.creators_table.setItem(row_idx, 1, QTableWidgetItem(creator["name"]))
            self.creators_table.setItem(row_idx, 2, QTableWidgetItem(enabled_str))
            self.creators_table.setItem(
                row_idx, 3, QTableWidgetItem(creator["last_checked_at"] or "尚未检查")
            )

            err_or_url = creator["last_error"] or creator["profile_url"]
            note_item = QTableWidgetItem(err_or_url)
            if creator["last_error"]:
                note_item.setForeground(QColor("#C42B1C"))
            else:
                note_item.setForeground(QColor("#666666"))
            self.creators_table.setItem(row_idx, 4, note_item)

            # Action buttons cell
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(4)

            check_btn = QPushButton("检查")
            check_btn.clicked.connect(lambda _=False, c_id=cid: self.worker.enqueue_check_creator(c_id))

            open_btn = QPushButton("主页")
            open_btn.clicked.connect(lambda _=False, url=creator["profile_url"]: webbrowser.open(url))

            edit_btn = QPushButton("编辑")
            edit_btn.clicked.connect(lambda _=False, c_id=cid: self._on_edit_creator(c_id))

            del_btn = QPushButton("删除")
            del_btn.setObjectName("DangerBtn")
            del_btn.clicked.connect(lambda _=False, c_id=cid: self._on_delete_creator(c_id))

            for b in (check_btn, open_btn, edit_btn, del_btn):
                b.setFixedHeight(26)
                b.setStyleSheet("padding: 2px 8px; font-size: 11px;")
                action_layout.addWidget(b)

            self.creators_table.setCellWidget(row_idx, 5, action_widget)
            self.creators_table.setRowHeight(row_idx, 38)

    def refresh_updates_table(self) -> None:
        platform = self.platform_filter.currentData() or "all"
        unread_only = self.unread_only_check.isChecked()
        rows = self.db.list_updates(platform=platform, unread_only=unread_only)

        self._current_updates = rows
        self.updates_table.setRowCount(len(rows))
        for row_idx, item in enumerate(rows):
            status_item = QTableWidgetItem("未读" if item["is_read"] == 0 else "已读")
            if item["is_read"] == 0:
                status_item.setForeground(QColor("#0067C0"))
            else:
                status_item.setForeground(QColor("#888888"))

            platform_label = PLATFORMS.get(item["platform"], {}).get("label", item["platform"])
            self.updates_table.setItem(row_idx, 0, status_item)
            self.updates_table.setItem(row_idx, 1, QTableWidgetItem(platform_label))
            self.updates_table.setItem(row_idx, 2, QTableWidgetItem(item["creator_name"]))
            self.updates_table.setItem(row_idx, 3, QTableWidgetItem(item["title"]))
            self.updates_table.setItem(row_idx, 4, QTableWidgetItem(item["detected_at"]))
            self.updates_table.setRowHeight(row_idx, 34)

    def _load_settings_into_ui(self) -> None:
        settings = self.db.get_settings()
        self.interval_spin.setValue(int(settings.get("check_interval_min", "15")))
        idx = self.browser_combo.findData(settings.get("browser_channel", "msedge"))
        if idx >= 0:
            self.browser_combo.setCurrentIndex(idx)
        self.headless_check.setChecked(settings.get("headless", "1") == "1")
        self.notify_check.setChecked(settings.get("notify_enabled", "1") == "1")
        self.tray_check.setChecked(settings.get("minimize_to_tray", "1") == "1")

    # ---- Slots & Actions ----
    def _on_nav_changed(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        if idx == 0:
            self.refresh_creators_table()
        elif idx == 1:
            self.refresh_updates_table()

    def _on_add_creator(self) -> None:
        dlg = AddCreatorDialog(self)
        if dlg.exec():
            data = dlg.get_data()
            try:
                cid = self.db.add_creator(**data)
                self._append_log(f"已添加博主：{data['name']} ({data['platform']})")
                self.refresh_creators_table()
                self.worker.enqueue_check_creator(cid)
            except sqlite3.IntegrityError:
                QMessageBox.warning(self, "重复添加", "该博主主页链接已经在监控列表中了。")

    def _on_edit_creator(self, creator_id: int) -> None:
        creator = self.db.get_creator(creator_id)
        if not creator:
            return
        dlg = AddCreatorDialog(self, creator=creator)
        if dlg.exec():
            data = dlg.get_data()
            try:
                self.db.update_creator(creator_id, **data)
                self.refresh_creators_table()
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
            self.refresh_creators_table()
            self.refresh_updates_table()

    def _on_check_all(self) -> None:
        self.worker.enqueue_check_all()

    def _on_timer_tick(self) -> None:
        self._append_log("触发定时轮询任务...")
        self.worker.enqueue_check_all()

    def _on_login(self, platform: str) -> None:
        label = PLATFORMS[platform]["label"]
        QMessageBox.information(
            self,
            f"登录 {label}",
            f"即将弹出 {label} 浏览器窗口。\n请在窗口内扫码完成登录，登录成功后直接关闭浏览器窗口即可保存登录态。",
        )
        self.worker.enqueue_login(platform)

    def _on_login_finished(self, platform: str, ok: bool, message: str) -> None:
        if not ok:
            QMessageBox.warning(self, "登录提示", message)

    def _on_update_double_clicked(self, row: int, _col: int) -> None:
        if 0 <= row < len(self._current_updates):
            item = self._current_updates[row]
            if item["post_url"]:
                webbrowser.open(item["post_url"])
            self.db.mark_update_read(item["id"])
            self.refresh_updates_table()
            self.refresh_creators_table()

    def _on_mark_all_read(self) -> None:
        self.db.mark_all_read()
        self.refresh_updates_table()
        self.refresh_creators_table()

    def _on_save_settings(self) -> None:
        self.db.save_settings(
            {
                "check_interval_min": str(self.interval_spin.value()),
                "browser_channel": self.browser_combo.currentData(),
                "headless": "1" if self.headless_check.isChecked() else "0",
                "notify_enabled": "1" if self.notify_check.isChecked() else "0",
                "minimize_to_tray": "1" if self.tray_check.isChecked() else "0",
            }
        )
        self._apply_timer_interval()
        QMessageBox.information(self, "设置已保存", "新的监控设置已立即生效。")

    def _on_status_changed(self, text: str) -> None:
        self.status_label.setText(f"状态：{text}")

    def _append_log(self, text: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{stamp}] {text}")

    def _on_data_updated(self) -> None:
        self.refresh_creators_table()
        self.refresh_updates_table()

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
        if self._last_notified_url:
            webbrowser.open(self._last_notified_url)
        else:
            self._restore_window()
            self.nav_list.setCurrentRow(1)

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
        self.worker.stop()
        self.worker.wait(3000)
        self.tray.hide()
        event.accept()

    def _quit_application(self) -> None:
        self._force_quit = True
        self.close()
        QApplication.quit()
