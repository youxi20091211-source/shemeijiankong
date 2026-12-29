from typing import Any, Dict, List, Optional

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
    QSpinBox,
    QVBoxLayout,
)

from app.config import PLATFORMS, PRESET_GROUPS


class AddCreatorDialog(QDialog):
    def __init__(
        self,
        parent=None,
        creator: Optional[Dict[str, Any]] = None,
        existing_groups: Optional[List[str]] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("编辑博主" if creator else "添加监控博主")
        self.setMinimumWidth(500)

        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 18)

        hint = QLabel("粘贴小红书或抖音博主主页链接，自动识别平台；支持自定义分组与单独轮询间隔。")
        hint.setObjectName("CardMeta")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(11)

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

        self.group_combo = QComboBox()
        self.group_combo.setEditable(True)
        groups = list(dict.fromkeys(PRESET_GROUPS + (existing_groups or [])))
        self.group_combo.addItems(groups)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(0, 1440)
        self.interval_spin.setSpecialValueText("跟随全局设置")
        self.interval_spin.setSuffix(" 分钟")

        self.enabled_check = QCheckBox("启用后台定时监控")
        self.enabled_check.setChecked(True)

        form.addRow("主页链接：", self.url_edit)
        form.addRow("所属平台：", self.platform_combo)
        form.addRow("博主名称：", self.name_edit)
        form.addRow("所属分组：", self.group_combo)
        form.addRow("检查频率：", self.interval_spin)
        form.addRow("", self.enabled_check)
        layout.addLayout(form)

        if creator:
            self.url_edit.setText(creator.get("profile_url", ""))
            idx = self.platform_combo.findData(creator.get("platform", "xiaohongshu"))
            if idx >= 0:
                self.platform_combo.setCurrentIndex(idx)
            self.name_edit.setText(creator.get("name", ""))
            self.group_combo.setCurrentText(creator.get("group_name", "默认分组") or "默认分组")
            self.interval_spin.setValue(int(creator.get("check_interval_min") or 0))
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
            "group_name": self.group_combo.currentText().strip() or "默认分组",
            "check_interval_min": self.interval_spin.value(),
            "enabled": self.enabled_check.isChecked(),
        }
