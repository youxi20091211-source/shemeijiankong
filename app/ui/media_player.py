from pathlib import Path
from typing import Any, Dict, List

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from app.config import PLATFORMS
from app.media_manager import open_path_in_explorer


def _format_ms(ms: int) -> str:
    sec = max(0, int(ms // 1000))
    m, s = divmod(sec, 60)
    return f"{m:02d}:{s:02d}"


class MediaPlayerDialog(QDialog):
    """
    Native in-app Win11 media player (QMediaPlayer + QVideoWidget) for videos
    and high-resolution gallery viewer for photo carousels. Zero browser jump.
    """

    def __init__(
        self,
        item: Dict[str, Any],
        media_type: str,
        files: List[str],
        on_download_requested=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.item = item
        self.media_type = media_type
        self.files = files
        self.on_download_requested = on_download_requested
        self._img_index = 0
        self._player = None
        self._audio = None
        self._is_seeking = False

        platform_label = PLATFORMS.get(item.get("platform", ""), {}).get("label", "")
        self.setWindowTitle(f"{platform_label} · {item.get('creator_name', '')} — 软件内播放")
        self.resize(900, 680)
        self.setMinimumSize(680, 520)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # Header info bar
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_lbl = QLabel(item.get("title", "（无标题）"))
        title_lbl.setStyleSheet("font-size: 15px; font-weight: 700;")
        title_lbl.setWordWrap(True)
        meta_lbl = QLabel(
            f"{platform_label} · {item.get('creator_name', '')} · 分组：{item.get('group_name', '默认分组')} · 发现于 {item.get('detected_at', '')}"
        )
        meta_lbl.setObjectName("MutedText")
        title_box.addWidget(title_lbl)
        title_box.addWidget(meta_lbl)
        header.addLayout(title_box, 1)
        root.addLayout(header)

        # Stage container
        stage = QFrame()
        stage.setStyleSheet("background-color: #0D0F14; border-radius: 12px;")
        stage_layout = QVBoxLayout(stage)
        stage_layout.setContentsMargins(8, 8, 8, 8)
        stage_layout.setSpacing(6)

        if self.media_type == "video" and self.files:
            self._build_video_stage(stage_layout)
        else:
            self._build_gallery_stage(stage_layout)

        root.addWidget(stage, 1)

        # Bottom action bar
        footer = QHBoxLayout()
        footer.setSpacing(8)

        copy_btn = QPushButton("复制原帖链接")
        copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(self.item.get("post_url", ""))
        )
        footer.addWidget(copy_btn)

        local_saved = item.get("local_media_path", "")
        if local_saved and Path(local_saved).exists():
            open_dir_btn = QPushButton("打开已下载目录")
            open_dir_btn.clicked.connect(lambda: open_path_in_explorer(local_saved))
            footer.addWidget(open_dir_btn)
        elif self.on_download_requested:
            dl_btn = QPushButton("⬇ 下载保存到本地")
            dl_btn.setObjectName("PrimaryBtn")
            dl_btn.clicked.connect(self._on_download_click)
            footer.addWidget(dl_btn)

        footer.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

    # ---- Video Player ----
    def _build_video_stage(self, parent_layout: QVBoxLayout) -> None:
        self.video_widget = QVideoWidget()
        parent_layout.addWidget(self.video_widget, 1)

        self._audio = QAudioOutput(self)
        self._audio.setVolume(0.85)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoOutput(self.video_widget)

        controls = QHBoxLayout()
        controls.setContentsMargins(6, 4, 6, 4)
        controls.setSpacing(10)

        self.play_btn = QPushButton("⏸ 暂停")
        self.play_btn.setFixedWidth(82)
        self.play_btn.clicked.connect(self._toggle_play)
        controls.addWidget(self.play_btn)

        self.time_lbl = QLabel("00:00 / 00:00")
        self.time_lbl.setStyleSheet("color: #DCE2EE; font-size: 12px; min-width: 92px;")
        controls.addWidget(self.time_lbl)

        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 0)
        self.seek_slider.sliderPressed.connect(self._on_seek_start)
        self.seek_slider.sliderReleased.connect(self._on_seek_end)
        controls.addWidget(self.seek_slider, 1)

        self.rate_combo = QComboBox()
        for rate in ("0.75x", "1.0x", "1.25x", "1.5x", "2.0x"):
            self.rate_combo.addItem(rate, float(rate[:-1]))
        self.rate_combo.setCurrentIndex(1)
        self.rate_combo.setFixedWidth(74)
        self.rate_combo.currentIndexChanged.connect(self._on_rate_changed)
        controls.addWidget(self.rate_combo)

        vol_lbl = QLabel("🔊")
        vol_lbl.setStyleSheet("color: #DCE2EE;")
        controls.addWidget(vol_lbl)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(85)
        self.vol_slider.setFixedWidth(88)
        self.vol_slider.valueChanged.connect(lambda v: self._audio.setVolume(v / 100.0))
        controls.addWidget(self.vol_slider)

        parent_layout.addLayout(controls)

        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.playbackStateChanged.connect(self._on_state_changed)

        self._player.setSource(QUrl.fromLocalFile(self.files[0]))
        self._player.play()

    def _toggle_play(self) -> None:
        if not self._player:
            return
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            self._player.play()

    def _on_state_changed(self, state) -> None:
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setText("⏸ 暂停")
        else:
            self.play_btn.setText("▶ 播放")

    def _on_duration_changed(self, duration: int) -> None:
        self.seek_slider.setRange(0, duration)
        self._update_time_label(self._player.position() if self._player else 0, duration)

    def _on_position_changed(self, pos: int) -> None:
        if not self._is_seeking:
            self.seek_slider.setValue(pos)
        self._update_time_label(pos, self._player.duration() if self._player else 0)

    def _on_seek_start(self) -> None:
        self._is_seeking = True

    def _on_seek_end(self) -> None:
        self._is_seeking = False
        if self._player:
            self._player.setPosition(self.seek_slider.value())

    def _on_rate_changed(self) -> None:
        if self._player:
            self._player.setPlaybackRate(float(self.rate_combo.currentData()))

    def _update_time_label(self, pos: int, dur: int) -> None:
        self.time_lbl.setText(f"{_format_ms(pos)} / {_format_ms(dur)}")

    # ---- Image Gallery Viewer ----
    def _build_gallery_stage(self, parent_layout: QVBoxLayout) -> None:
        self.img_label = QLabel("加载图片中...")
        self.img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img_label.setStyleSheet("color: #B4BCCB;")
        parent_layout.addWidget(self.img_label, 1)

        nav = QHBoxLayout()
        nav.setContentsMargins(6, 4, 6, 4)
        self.prev_btn = QPushButton("← 上一张")
        self.prev_btn.clicked.connect(self._prev_img)
        self.counter_lbl = QLabel("1 / 1")
        self.counter_lbl.setStyleSheet("color: #DCE2EE; font-weight: 600;")
        self.next_btn = QPushButton("下一张 →")
        self.next_btn.clicked.connect(self._next_img)

        nav.addStretch()
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.counter_lbl)
        nav.addWidget(self.next_btn)
        nav.addStretch()
        parent_layout.addLayout(nav)

        self._render_current_image()

    def _render_current_image(self) -> None:
        if not self.files:
            self.img_label.setText("暂无可显示的图片")
            self.counter_lbl.setText("0 / 0")
            self.prev_btn.setEnabled(False)
            self.next_btn.setEnabled(False)
            return

        path = self.files[self._img_index]
        pix = QPixmap(path)
        if not pix.isNull():
            scaled = pix.scaled(
                max(600, self.width() - 80),
                max(400, self.height() - 210),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.img_label.setPixmap(scaled)
        else:
            self.img_label.setText("图片无法解码")

        total = len(self.files)
        self.counter_lbl.setText(f"{self._img_index + 1} / {total}")
        self.prev_btn.setEnabled(total > 1)
        self.next_btn.setEnabled(total > 1)

    def _prev_img(self) -> None:
        if len(self.files) > 1:
            self._img_index = (self._img_index - 1) % len(self.files)
            self._render_current_image()

    def _next_img(self) -> None:
        if len(self.files) > 1:
            self._img_index = (self._img_index + 1) % len(self.files)
            self._render_current_image()

    def keyPressEvent(self, event) -> None:
        if self.media_type != "video":
            if event.key() == Qt.Key.Key_Left:
                self._prev_img()
                return
            if event.key() == Qt.Key.Key_Right:
                self._next_img()
                return
        elif event.key() == Qt.Key.Key_Space:
            self._toggle_play()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.media_type != "video" and self.files:
            self._render_current_image()

    def _on_download_click(self) -> None:
        if self.on_download_requested:
            self.on_download_requested(self.item)

    def closeEvent(self, event) -> None:
        if self._player:
            self._player.stop()
        super().closeEvent(event)
