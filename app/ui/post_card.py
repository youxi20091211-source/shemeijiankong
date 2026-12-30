from pathlib import Path
from typing import Any, Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from app.config import PLATFORMS


def _rounded_pixmap(image_path: str, width: int, height: int, radius: int = 10) -> QPixmap:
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
    """Sleek v3.0 vertical media card for 2-column Win11 feed grid."""

    play_requested = Signal(dict)
    download_requested = Signal(dict)
    open_local_requested = Signal(str)

    THUMB_W = 410
    THUMB_H = 216

    def __init__(self, item: Dict[str, Any], theme: str = "light", parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self.theme = theme
        self.cover_url = item.get("cover_url", "")
        is_unread = item.get("is_read", 0) == 0
        self.setObjectName("PostCardUnread" if is_unread else "PostCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Top badge row
        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        platform_label = PLATFORMS.get(item["platform"], {}).get("label", item["platform"])
        pinfo = PLATFORMS.get(item["platform"], {})
        if theme == "dark":
            bg = pinfo.get("badge_bg_dark", "#2E3440")
            fg = pinfo.get("badge_fg_dark", "#E5E9F0")
        else:
            bg = pinfo.get("badge_bg", "#EEF1F5")
            fg = pinfo.get("badge_fg", "#333333")

        badge = QLabel(platform_label)
        badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border-radius: 6px; "
            "padding: 2px 8px; font-size: 11px; font-weight: 700;"
        )
        top_row.addWidget(badge)

        media_type = item.get("media_type", "unknown")
        type_text = "▶ 视频" if media_type == "video" else ("🖼 图文" if media_type == "image" else "作品")
        t_bg = "#2A3244" if theme == "dark" else "#EDF2FA"
        t_fg = "#93C5FD" if theme == "dark" else "#1D4ED8"
        type_badge = QLabel(type_text)
        type_badge.setStyleSheet(
            f"background-color: {t_bg}; color: {t_fg}; border-radius: 6px; "
            "padding: 2px 7px; font-size: 11px; font-weight: 600;"
        )
        top_row.addWidget(type_badge)

        group_name = item.get("group_name", "默认分组")
        g_bg = "#2A2F3A" if theme == "dark" else "#F1F3F7"
        g_fg = "#B8C0CC" if theme == "dark" else "#525A65"
        group_badge = QLabel(group_name)
        group_badge.setStyleSheet(
            f"background-color: {g_bg}; color: {g_fg}; border-radius: 6px; "
            "padding: 2px 7px; font-size: 11px;"
        )
        top_row.addWidget(group_badge)

        top_row.addStretch()

        if is_unread:
            unread_lbl = QLabel("● 新动态")
            unread_color = "#60B2FF" if theme == "dark" else "#0067C0"
            unread_lbl.setStyleSheet(f"color: {unread_color}; font-size: 11px; font-weight: 700;")
            top_row.addWidget(unread_lbl)

        layout.addLayout(top_row)

        # Cover thumbnail (clickable -> play in app)
        self.thumb_label = QLabel()
        self.thumb_label.setObjectName("ThumbPlaceholder")
        self.thumb_label.setFixedHeight(self.THUMB_H)
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.thumb_label.setText(f"{platform_label} · 点击直接播放")
        self.thumb_label.mousePressEvent = self._on_thumb_click
        layout.addWidget(self.thumb_label)

        # Title
        title_lbl = QLabel(item.get("title", "（无标题）"))
        title_lbl.setObjectName("CardTitle")
        title_lbl.setWordWrap(True)
        title_lbl.setMinimumHeight(38)
        title_lbl.setMaximumHeight(44)
        layout.addWidget(title_lbl)

        # Creator + time row
        meta_row = QHBoxLayout()
        creator_lbl = QLabel(item.get("creator_name", ""))
        creator_lbl.setObjectName("CardMeta")
        creator_lbl.setStyleSheet("font-weight: 600;")
        time_lbl = QLabel(item.get("detected_at", ""))
        time_lbl.setObjectName("MutedText")
        meta_row.addWidget(creator_lbl)
        meta_row.addStretch()
        meta_row.addWidget(time_lbl)
        layout.addLayout(meta_row)

        # Action buttons row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        play_text = "▶ 软件内播放" if media_type != "image" else "🖼 软件内看图"
        self.play_btn = QPushButton(play_text)
        self.play_btn.setObjectName("PrimaryBtn")
        self.play_btn.setFixedHeight(32)
        self.play_btn.clicked.connect(lambda: self.play_requested.emit(self.item))
        btn_row.addWidget(self.play_btn, 1)

        local_path = item.get("local_media_path", "")
        if local_path and Path(local_path).exists():
            dl_btn = QPushButton("✓ 已下载 · 打开")
            dl_btn.setObjectName("SuccessBtn")
            dl_btn.setFixedHeight(32)
            dl_btn.clicked.connect(lambda: self.open_local_requested.emit(local_path))
        else:
            dl_btn = QPushButton("⬇ 下载")
            dl_btn.setFixedHeight(32)
            dl_btn.clicked.connect(lambda: self.download_requested.emit(self.item))
        self.dl_btn = dl_btn
        btn_row.addWidget(dl_btn)

        layout.addLayout(btn_row)

    def _on_thumb_click(self, _event) -> None:
        self.play_requested.emit(self.item)

    def set_thumbnail(self, local_path: str) -> None:
        if not local_path or not Path(local_path).exists():
            return
        w = max(self.THUMB_W, self.thumb_label.width())
        pix = _rounded_pixmap(local_path, w, self.THUMB_H, 10)
        if not pix.isNull():
            self.thumb_label.setText("")
            self.thumb_label.setPixmap(pix)
