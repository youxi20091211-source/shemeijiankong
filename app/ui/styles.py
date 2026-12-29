"""Windows 11 Fluent-inspired Light & Dark QSS stylesheets for PySide6."""

LIGHT_QSS = """
QMainWindow, QDialog {
    background-color: #F3F4F6;
    color: #1F2328;
}

QWidget#Sidebar {
    background-color: #ECEEF2;
    border-right: 1px solid #DCDEE3;
}

QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #14181F;
    padding: 6px 6px 0px 6px;
}

QLabel#AppSubtitle {
    font-size: 11px;
    color: #5C6470;
    padding: 0px 6px 10px 6px;
}

QListWidget#NavList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px 6px;
}

QListWidget#NavList::item {
    height: 40px;
    padding: 0 12px;
    margin: 2px 0;
    border-radius: 7px;
    color: #2B313A;
    font-size: 13px;
}

QListWidget#NavList::item:hover {
    background-color: #E2E5EB;
}

QListWidget#NavList::item:selected {
    background-color: #FFFFFF;
    color: #0067C0;
    font-weight: 600;
    border-left: 3px solid #0067C0;
}

QFrame#Card, QFrame#StatusCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E5EA;
    border-radius: 10px;
}

QFrame#PostCard {
    background-color: #FFFFFF;
    border: 1px solid #E3E6EC;
    border-radius: 12px;
}

QFrame#PostCard:hover {
    border-color: #8AB8E6;
    background-color: #FBFDFF;
}

QFrame#PostCardUnread {
    background-color: #FFFFFF;
    border: 1px solid #C5DCF5;
    border-left: 4px solid #0067C0;
    border-radius: 12px;
}

QFrame#PostCardUnread:hover {
    border-color: #70ACE6;
    border-left: 4px solid #0067C0;
    background-color: #F9FCFF;
}

QLabel#CardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #1A1F26;
}

QLabel#CardMeta {
    font-size: 12px;
    color: #5C6470;
}

QLabel#ThumbPlaceholder {
    background-color: #EEF1F5;
    border-radius: 8px;
    color: #7A828E;
    font-size: 12px;
}

QLabel#MutedText {
    color: #636B78;
    font-size: 11px;
}

QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #D2D6DC;
    border-radius: 7px;
    padding: 6px 13px;
    color: #1F2328;
    font-size: 12px;
}

QPushButton:hover {
    background-color: #F5F7FA;
    border-color: #BDC3CC;
}

QPushButton:pressed {
    background-color: #EAECEF;
}

QPushButton#PrimaryBtn {
    background-color: #0067C0;
    border: 1px solid #005FB8;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1575CC;
}

QPushButton#PrimaryBtn:pressed {
    background-color: #005A9E;
}

QPushButton#DangerBtn {
    color: #C42B1C;
    border-color: #F0C7C3;
}

QPushButton#DangerBtn:hover {
    background-color: #FDE7E9;
}

QLineEdit, QComboBox, QSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #CFD4DC;
    border-bottom: 2px solid #8A93A0;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    color: #1F2328;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-bottom: 2px solid #0067C0;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #1F2328;
    selection-background-color: #EBF3FC;
    selection-color: #0067C0;
}

QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E2E5EA;
    border-radius: 10px;
    gridline-color: #F0F2F5;
    selection-background-color: #EBF3FC;
    selection-color: #1A1A1A;
    alternate-background-color: #FAFBFD;
    outline: none;
}

QHeaderView::section {
    background-color: #F6F7F9;
    color: #4E5662;
    font-weight: 600;
    border: none;
    border-bottom: 1px solid #E2E5EA;
    padding: 8px 10px;
    text-align: left;
}

QScrollArea#FeedScroll {
    background-color: transparent;
    border: none;
}

QWidget#FeedContainer {
    background-color: transparent;
}

QPlainTextEdit {
    background-color: #1E1E1E;
    color: #E6E6E6;
    border: 1px solid #333333;
    border-radius: 8px;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
    padding: 8px;
}

QStatusBar {
    background-color: #F3F4F6;
    color: #555D69;
    border-top: 1px solid #E0E3E8;
}
"""

DARK_QSS = """
QMainWindow, QDialog {
    background-color: #181A1F;
    color: #EAECEF;
}

QWidget#Sidebar {
    background-color: #20232A;
    border-right: 1px solid #2E323C;
}

QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #F4F6F9;
    padding: 6px 6px 0px 6px;
}

QLabel#AppSubtitle {
    font-size: 11px;
    color: #9AA3B2;
    padding: 0px 6px 10px 6px;
}

QListWidget#NavList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px 6px;
}

QListWidget#NavList::item {
    height: 40px;
    padding: 0 12px;
    margin: 2px 0;
    border-radius: 7px;
    color: #D2D7E0;
    font-size: 13px;
}

QListWidget#NavList::item:hover {
    background-color: #2A2E38;
}

QListWidget#NavList::item:selected {
    background-color: #2C313C;
    color: #60B2FF;
    font-weight: 600;
    border-left: 3px solid #60B2FF;
}

QFrame#Card, QFrame#StatusCard {
    background-color: #23262E;
    border: 1px solid #323742;
    border-radius: 10px;
}

QFrame#PostCard {
    background-color: #23262E;
    border: 1px solid #303540;
    border-radius: 12px;
}

QFrame#PostCard:hover {
    border-color: #4D88C4;
    background-color: #272B35;
}

QFrame#PostCardUnread {
    background-color: #242936;
    border: 1px solid #395576;
    border-left: 4px solid #60B2FF;
    border-radius: 12px;
}

QFrame#PostCardUnread:hover {
    border-color: #5FA2E0;
    border-left: 4px solid #60B2FF;
    background-color: #282F3E;
}

QLabel#CardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #F2F4F8;
}

QLabel#CardMeta {
    font-size: 12px;
    color: #A0A8B8;
}

QLabel#ThumbPlaceholder {
    background-color: #2D323E;
    border-radius: 8px;
    color: #8E97A8;
    font-size: 12px;
}

QLabel#MutedText {
    color: #9AA3B2;
    font-size: 11px;
}

QLabel, QCheckBox {
    color: #E2E6ED;
}

QPushButton {
    background-color: #2A2E37;
    border: 1px solid #3C424F;
    border-radius: 7px;
    padding: 6px 13px;
    color: #EAECEF;
    font-size: 12px;
}

QPushButton:hover {
    background-color: #343945;
    border-color: #4A5160;
}

QPushButton:pressed {
    background-color: #242830;
}

QPushButton#PrimaryBtn {
    background-color: #0067C0;
    border: 1px solid #1C7BD0;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1A7AD0;
}

QPushButton#DangerBtn {
    color: #FF8A80;
    border-color: #5E3535;
}

QPushButton#DangerBtn:hover {
    background-color: #422626;
}

QLineEdit, QComboBox, QSpinBox {
    background-color: #1E2128;
    border: 1px solid #3A404D;
    border-bottom: 2px solid #5C6475;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    color: #F0F2F5;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-bottom: 2px solid #60B2FF;
}

QComboBox QAbstractItemView {
    background-color: #23262E;
    color: #EAECEF;
    selection-background-color: #324964;
    selection-color: #FFFFFF;
}

QTableWidget {
    background-color: #23262E;
    border: 1px solid #323742;
    border-radius: 10px;
    gridline-color: #2E333E;
    selection-background-color: #2D4057;
    selection-color: #FFFFFF;
    alternate-background-color: #20232B;
    color: #E5E8EE;
    outline: none;
}

QHeaderView::section {
    background-color: #1E2128;
    color: #A6AEBC;
    font-weight: 600;
    border: none;
    border-bottom: 1px solid #323742;
    padding: 8px 10px;
    text-align: left;
}

QScrollArea#FeedScroll {
    background-color: transparent;
    border: none;
}

QWidget#FeedContainer {
    background-color: transparent;
}

QPlainTextEdit {
    background-color: #14161A;
    color: #DDE1E8;
    border: 1px solid #2D313B;
    border-radius: 8px;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
    padding: 8px;
}

QStatusBar {
    background-color: #181A1F;
    color: #9AA3B2;
    border-top: 1px solid #2C3039;
}
"""


def get_qss(theme: str) -> str:
    return DARK_QSS if theme == "dark" else LIGHT_QSS
