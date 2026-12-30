"""Polished Windows 11 Fluent Light & Dark QSS stylesheets (v3.0)."""

LIGHT_QSS = """
QMainWindow, QDialog {
    background-color: #F4F6FA;
    color: #181C24;
}

QWidget#Sidebar {
    background-color: #FFFFFF;
    border-right: 1px solid #E6E9F0;
}

QFrame#BrandHeader {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0067C0, stop:1 #2B88D8);
    border-radius: 12px;
}

QLabel#AppTitle {
    font-size: 15px;
    font-weight: 700;
    color: #FFFFFF;
}

QLabel#AppSubtitle {
    font-size: 11px;
    color: #DCEEFF;
}

QListWidget#NavList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px 2px;
}

QListWidget#NavList::item {
    height: 42px;
    padding: 0 14px;
    margin: 3px 0;
    border-radius: 9px;
    color: #363E4A;
    font-size: 13px;
    font-weight: 500;
}

QListWidget#NavList::item:hover {
    background-color: #F1F4F9;
}

QListWidget#NavList::item:selected {
    background-color: #EBF3FE;
    color: #0067C0;
    font-weight: 700;
}

QFrame#KpiCard {
    background-color: #FFFFFF;
    border: 1px solid #E7EAF1;
    border-radius: 12px;
}

QLabel#KpiValue {
    font-size: 22px;
    font-weight: 700;
    color: #151922;
}

QLabel#KpiLabel {
    font-size: 11px;
    color: #6B7280;
}

QFrame#Card, QFrame#StatusCard {
    background-color: #F8FAFC;
    border: 1px solid #E6E9F0;
    border-radius: 12px;
}

QFrame#PostCard {
    background-color: #FFFFFF;
    border: 1px solid #E6E9F0;
    border-radius: 14px;
}

QFrame#PostCard:hover {
    border-color: #9BC2EC;
    background-color: #FCFDFE;
}

QFrame#PostCardUnread {
    background-color: #FFFFFF;
    border: 1px solid #B5D4F4;
    border-top: 3px solid #0067C0;
    border-radius: 14px;
}

QFrame#PostCardUnread:hover {
    border-color: #6AA7E6;
    border-top: 3px solid #0067C0;
}

QLabel#CardTitle {
    font-size: 13px;
    font-weight: 600;
    color: #181C24;
    line-height: 1.35;
}

QLabel#CardMeta {
    font-size: 12px;
    color: #5C6470;
}

QLabel#ThumbPlaceholder {
    background-color: #ECEFF5;
    border-radius: 10px;
    color: #7E8796;
    font-size: 12px;
    font-weight: 600;
}

QLabel#MutedText {
    color: #6B7280;
    font-size: 11px;
}

QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #D5DAE3;
    border-radius: 8px;
    padding: 6px 14px;
    color: #1F242D;
    font-size: 12px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F4F6FA;
    border-color: #BFC7D4;
}

QPushButton:pressed {
    background-color: #E9EDF4;
}

QPushButton#PrimaryBtn {
    background-color: #0067C0;
    border: 1px solid #005FB8;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1676CC;
}

QPushButton#SuccessBtn {
    background-color: #ECFDF3;
    border: 1px solid #A6E9C3;
    color: #0F7A43;
    font-weight: 600;
}

QPushButton#SuccessBtn:hover {
    background-color: #DCFCE9;
}

QPushButton#DangerBtn {
    color: #C42B1C;
    border-color: #F3C6C2;
}

QPushButton#DangerBtn:hover {
    background-color: #FEECEB;
}

QLineEdit, QComboBox, QSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #D2D7E0;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    color: #181C24;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1.5px solid #0067C0;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #181C24;
    border: 1px solid #DCE0E8;
    selection-background-color: #EBF3FE;
    selection-color: #0067C0;
}

QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E6E9F0;
    border-radius: 12px;
    gridline-color: #F1F3F7;
    selection-background-color: #EBF3FE;
    selection-color: #181C24;
    alternate-background-color: #FAFBFE;
    outline: none;
}

QHeaderView::section {
    background-color: #F7F9FC;
    color: #525B69;
    font-weight: 600;
    font-size: 12px;
    border: none;
    border-bottom: 1px solid #E6E9F0;
    padding: 9px 10px;
    text-align: left;
}

QScrollArea#FeedScroll {
    background-color: transparent;
    border: none;
}

QWidget#FeedContainer {
    background-color: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #CBD2DE;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #A9B3C4;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QPlainTextEdit {
    background-color: #181B22;
    color: #E4E8F0;
    border: 1px solid #2C313E;
    border-radius: 10px;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
    padding: 10px;
}

QStatusBar {
    background-color: #FFFFFF;
    color: #555D69;
    border-top: 1px solid #E6E9F0;
}
"""

DARK_QSS = """
QMainWindow, QDialog {
    background-color: #13161C;
    color: #EDF0F6;
}

QWidget#Sidebar {
    background-color: #1A1E26;
    border-right: 1px solid #282D38;
}

QFrame#BrandHeader {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #145DA0, stop:1 #2A7FD4);
    border-radius: 12px;
}

QLabel#AppTitle {
    font-size: 15px;
    font-weight: 700;
    color: #FFFFFF;
}

QLabel#AppSubtitle {
    font-size: 11px;
    color: #D2E8FF;
}

QListWidget#NavList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px 2px;
}

QListWidget#NavList::item {
    height: 42px;
    padding: 0 14px;
    margin: 3px 0;
    border-radius: 9px;
    color: #C7CEDB;
    font-size: 13px;
    font-weight: 500;
}

QListWidget#NavList::item:hover {
    background-color: #232834;
}

QListWidget#NavList::item:selected {
    background-color: #233247;
    color: #6BB6FF;
    font-weight: 700;
}

QFrame#KpiCard {
    background-color: #1C2029;
    border: 1px solid #2A303D;
    border-radius: 12px;
}

QLabel#KpiValue {
    font-size: 22px;
    font-weight: 700;
    color: #F4F7FC;
}

QLabel#KpiLabel {
    font-size: 11px;
    color: #8F99AB;
}

QFrame#Card, QFrame#StatusCard {
    background-color: #1F242E;
    border: 1px solid #2C3240;
    border-radius: 12px;
}

QFrame#PostCard {
    background-color: #1C2029;
    border: 1px solid #2B313F;
    border-radius: 14px;
}

QFrame#PostCard:hover {
    border-color: #4D88C4;
    background-color: #212632;
}

QFrame#PostCardUnread {
    background-color: #1E2431;
    border: 1px solid #355070;
    border-top: 3px solid #60B2FF;
    border-radius: 14px;
}

QFrame#PostCardUnread:hover {
    border-color: #5FA2E0;
    border-top: 3px solid #60B2FF;
}

QLabel#CardTitle {
    font-size: 13px;
    font-weight: 600;
    color: #F1F4FA;
}

QLabel#CardMeta {
    font-size: 12px;
    color: #9AA3B5;
}

QLabel#ThumbPlaceholder {
    background-color: #262C38;
    border-radius: 10px;
    color: #8E97A8;
    font-size: 12px;
    font-weight: 600;
}

QLabel#MutedText {
    color: #8E97A8;
    font-size: 11px;
}

QLabel, QCheckBox {
    color: #E2E6EF;
}

QPushButton {
    background-color: #242934;
    border: 1px solid #363D4D;
    border-radius: 8px;
    padding: 6px 14px;
    color: #EAECEF;
    font-size: 12px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #2E3443;
    border-color: #485266;
}

QPushButton:pressed {
    background-color: #1E222B;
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

QPushButton#SuccessBtn {
    background-color: #183629;
    border: 1px solid #286448;
    color: #5CE09C;
    font-weight: 600;
}

QPushButton#SuccessBtn:hover {
    background-color: #1F4534;
}

QPushButton#DangerBtn {
    color: #FF8A80;
    border-color: #5E3535;
}

QPushButton#DangerBtn:hover {
    background-color: #422626;
}

QLineEdit, QComboBox, QSpinBox {
    background-color: #171A21;
    border: 1px solid #343B4A;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    color: #F0F2F5;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1.5px solid #60B2FF;
}

QComboBox QAbstractItemView {
    background-color: #1F242E;
    color: #EAECEF;
    border: 1px solid #343B4A;
    selection-background-color: #2A405C;
    selection-color: #FFFFFF;
}

QTableWidget {
    background-color: #1C2029;
    border: 1px solid #2B313F;
    border-radius: 12px;
    gridline-color: #262C38;
    selection-background-color: #283C54;
    selection-color: #FFFFFF;
    alternate-background-color: #191D25;
    color: #E5E8EE;
    outline: none;
}

QHeaderView::section {
    background-color: #181B22;
    color: #9AA3B5;
    font-weight: 600;
    font-size: 12px;
    border: none;
    border-bottom: 1px solid #2B313F;
    padding: 9px 10px;
    text-align: left;
}

QScrollArea#FeedScroll {
    background-color: transparent;
    border: none;
}

QWidget#FeedContainer {
    background-color: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #3A4252;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #525D73;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QPlainTextEdit {
    background-color: #101217;
    color: #DDE1E8;
    border: 1px solid #282D38;
    border-radius: 10px;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
    padding: 10px;
}

QStatusBar {
    background-color: #1A1E26;
    color: #9AA3B2;
    border-top: 1px solid #282D38;
}
"""


def get_qss(theme: str) -> str:
    return DARK_QSS if theme == "dark" else LIGHT_QSS
