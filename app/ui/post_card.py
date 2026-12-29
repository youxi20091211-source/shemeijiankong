from pathlib import Path
from typing import Any, Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from app.config import PLATFORMS


def _rounded_pixmap(image_path: str, width: int, height: int, radius: int = 8) -> QPixmap:
    src = QPixmap(image_path)
    if src.isNull():
        return QPixmap()
    scaled = src.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = max(0, (scaled.width() - width) // 2)
    y = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(x, y, width, height)

    target = QPixmap(width, height)
    target.fill(Qt.GlobalColor.transparent)
    painter = QPainter(target)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, width, height, radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return target


class PostCard(QFrame):
    detail_requested = Signal(dict)
    open_window_requested = Signal(dict)
    mark_read_requested = Signal(int)

    def __init__(self, item: Dict[str, Any], theme: str = "light", parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self.theme = theme
        self.cover_url = item.get("cover_url", "")
        is_unread = item.get("is_read", 0) == 0
        self.setObjectName("PostCardUnread" if is_unread else "PostCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        # Cover thumbnail
        self.thumb_label = QLabel()
        self.thumb_label.setObjectName("ThumbPlaceholder")
        self.thumb_label.setFixedSize(144, 96)
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        platform_label = PLATFORMS.get(item["platform"], {}).get("label", item["platform"])
        self.thumb_label.setText(platform_label)
        layout.addWidget(self.thumb_label)

        # Middle content
        body = QVBoxLayout()
        body.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        badge = QLabel(platform_label)
        pinfo = PLATFORMS.get(item["platform"], {})
        if theme == "dark":
            bg = pinfo.get("badge_bg_dark", "#2E3440")
            fg = pinfo.get("badge_fg_dark", "#E5E9F0")
        else:
            bg = pinfo.get("badge_bg", "#EEF1F5")
            fg = pinfo.get("badge_fg", "#333333")
        badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border-radius: 5px; "
            "padding: 2px 7px; font-size: 11px; font-weight: 600;"
        )
        top_row.addWidget(badge)

        group_name = item.get("group_name", "默认分组")
        group_badge = QLabel(group_name)
        g_bg = "#2F3542" if theme == "dark" else "#F0F2F5"
        g_fg = "#B8C0CC" if theme == "dark" else "#525A65"
        group_badge.setStyleSheet(
            f"background-color: {g_bg}; color: {g_fg}; border-radius: 5px; "
            "padding: 2px 7px; font-size: 11px;"
        )
        top_row.addWidget(group_badge)

        creator_lbl = QLabel(item.get("creator_name", ""))
        creator_lbl.setObjectName("CardMeta")
        creator_lbl.setStyleSheet("font-weight: 600;")
        top_row.addWidget(creator_lbl)

        hint = item.get("published_hint", "")
        if hint:
            hint_lbl = QLabel(f"· {hint}")
            hint_lbl.setObjectName("MutedText")
            top_row.addWidget(hint_lbl)

        top_row.addStretch()

        if is_unread:
            unread_lbl = QLabel("● 未读")
            unread_lbl.setStyleSheet("color: #0067C0; font-size: 11px; font-weight: 600;")
            if theme == "dark":
                unread_lbl.setStyleSheet("color: #60B2FF; font-size: 11px; font-weight: 600;")
            top_row.addWidget(unread_lbl)

        body.addLayout(top_row)

        title_lbl = QLabel(item.get("title", "（无标题）"))
        title_lbl.setObjectName("CardTitle")
        title_lbl.setWordWrap(True)
        body.addWidget(title_lbl, 1)

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)
        time_lbl = QLabel(f"发现于 {item.get('detected_at', '')}")
        time_lbl.setObjectName("MutedText")
        bottom_row.addWidget(time_lbl)
        bottom_row.addStretch()

        detail_btn = QPushButton("应用内预览")
        detail_btn.setFixedHeight(27)
        detail_btn.clicked.connect(lambda: self.detail_requested.emit(self.item))

        open_btn = QPushButton("独立窗口查看")
        open_btn.setObjectName("PrimaryBtn")
        open_btn.setFixedHeight(27)
        open_btn.clicked.connect(lambda: self.open_window_requested.emit(self.item))

        bottom_row.addWidget(detail_btn)
        bottom_row.addWidget(open_btn)
        body.addLayout(bottom_row)

        layout.addLayout(body, 1)

    def set_thumbnail(self, local_path: str) -> None:
        if not local_path or not Path(local_path).exists():
            return
        pix = _rounded_pixmap(local_path, 144, 96, 8)
        if not pix.isNull():
            self.thumb_label.setText("")
            self.thumb_label.setPixmap(pix)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.detail_requested.emit(self.item)
        super().mousePressEvent(event)


class PostDetailDialog(QDialog):
    """In-app post preview dialog so users can inspect updates without leaving the app."""

    def __init__(
        self,
        item: Dict[str, Any],
        thumb_path: str = "",
        on_open_window=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.item = item
        self.on_open_window = on_open_window
        platform_label = PLATFORMS.get(item["platform"], {}).get("label", item["platform"])
        self.setWindowTitle(f"{platform_label} · {item.get('creator_name', '')}")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 18)
        layout.setSpacing(12)

        if thumb_path and Path(thumb_path).exists():
            cover_lbl = QLabel()
            cover_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pix = _rounded_pixmap(thumb_path, 480, 270, 10)
            if not pix.isNull():
                cover_lbl.setPixmap(pix)
                layout.addWidget(cover_lbl)

        meta = QLabel(
            f"{platform_label}  |  {item.get('creator_name', '')}  |  分组：{item.get('group_name', '默认分组')}"
        )
        meta.setObjectName("CardMeta")
        layout.addWidget(meta)

        title_lbl = QLabel(item.get("title", "（无标题）"))
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet("font-size: 16px; font-weight: 700; line-height: 1.4;")
        title_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(title_lbl)

        time_info = f"发现时间：{item.get('detected_at', '')}"
        if item.get("published_hint"):
            time_info += f"    信息：{item['published_hint']}"
        time_lbl = QLabel(time_info)
        time_lbl.setObjectName("MutedText")
        layout.addWidget(time_lbl)

        url_lbl = QLabel(item.get("post_url", ""))
        url_lbl.setObjectName("MutedText")
        url_lbl.setWordWrap(True)
        url_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(url_lbl)

        btn_row = QHBoxLayout()
        copy_btn = QPushButton("复制链接")
        copy_btn.clicked.connect(self._copy_url)
        btn_row.addWidget(copy_btn)
        btn_row.addStretch()

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        open_btn = QPushButton("独立无栏窗口查看原帖")
        open_btn.setObjectName("PrimaryBtn")
        open_btn.clicked.connect(self._open_window)
        btn_row.addWidget(open_btn)

        layout.addLayout(btn_row)

    def _copy_url(self) -> None:
        QApplication.clipboard().setText(self.item.get("post_url", ""))

    def _open_window(self) -> None:
        if self.on_open_window:
            self.on_open_window(self.item)
        self.accept()
