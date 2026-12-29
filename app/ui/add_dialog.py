from typing import Any, Dict, Optional

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.config import PLATFORMS


class AddCreatorDialog(QDialog):
    def __init__(self, parent=None, creator: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("编辑博主" if creator else "添加监控博主")
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 18)

        hint = QLabel("粘贴小红书或抖音博主的主页链接，程序会自动识别对应平台。")
        hint.setStyleSheet("color: #5E5E5E; font-size: 12px;")
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)

        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText(
            "例如 https://www.xiaohongshu.com/user/profile/... 或 https://www.douyin.com/user/..."
        )
        self.url_edit.textChanged.connect(self._auto_detect_platform)

        self.platform_combo = QComboBox()
        for key, info in PLATFORMS.items():
            self.platform_combo.addItem(info["label"], key)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("输入便于识别的博主昵称 / 备注")

        self.enabled_check = QCheckBox("启用后台定时监控")
        self.enabled_check.setChecked(True)

        form.addRow("主页链接：", self.url_edit)
        form.addRow("所属平台：", self.platform_combo)
        form.addRow("博主名称：", self.name_edit)
        form.addRow("", self.enabled_check)
        layout.addLayout(form)

        if creator:
            self.url_edit.setText(creator.get("profile_url", ""))
            idx = self.platform_combo.findData(creator.get("platform", "xiaohongshu"))
            if idx >= 0:
                self.platform_combo.setCurrentIndex(idx)
            self.name_edit.setText(creator.get("name", ""))
            self.enabled_check.setChecked(bool(creator.get("enabled", 1)))

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("保存")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _auto_detect_platform(self, text: str) -> None:
        lower = text.lower()
        for key, info in PLATFORMS.items():
            if any(hint in lower for hint in info["domain_hints"]):
                idx = self.platform_combo.findData(key)
                if idx >= 0:
                    self.platform_combo.setCurrentIndex(idx)
                break

    def _on_save(self) -> None:
        url = self.url_edit.text().strip()
        name = self.name_edit.text().strip()
        if not url.startswith(("http://", "https://")):
            QMessageBox.warning(self, "链接格式有误", "请输入以 http:// 或 https:// 开头的完整博主主页链接。")
            return
        if not name:
            QMessageBox.warning(self, "缺少名称", "请输入博主名称或备注。")
            return
        self.accept()

    def get_data(self) -> Dict[str, Any]:
        return {
            "platform": self.platform_combo.currentData(),
            "name": self.name_edit.text().strip(),
            "profile_url": self.url_edit.text().strip(),
            "enabled": self.enabled_check.isChecked(),
        }
