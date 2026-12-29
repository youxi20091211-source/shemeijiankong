"""Windows 11 Fluent-inspired QSS stylesheet for PySide6."""

WIN11_QSS = """
QMainWindow, QDialog {
    background-color: #F3F3F3;
    color: #1F1F1F;
}

QWidget#Sidebar {
    background-color: #EBEBEB;
    border-right: 1px solid #E0E0E0;
}

QLabel#AppTitle {
    font-size: 16px;
    font-weight: 600;
    color: #1A1A1A;
    padding: 8px 6px 2px 6px;
}

QLabel#AppSubtitle {
    font-size: 11px;
    color: #5E5E5E;
    padding: 0px 6px 12px 6px;
}

QListWidget#NavList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px 8px;
}

QListWidget#NavList::item {
    height: 38px;
    padding: 0 12px;
    margin: 2px 0;
    border-radius: 6px;
    color: #2B2B2B;
    font-size: 13px;
}

QListWidget#NavList::item:hover {
    background-color: #E2E2E2;
}

QListWidget#NavList::item:selected {
    background-color: #FFFFFF;
    color: #0067C0;
    font-weight: 600;
    border-left: 3px solid #0067C0;
}

QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E5E5E5;
    border-radius: 10px;
}

QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #D6D6D6;
    border-radius: 6px;
    padding: 6px 14px;
    color: #1F1F1F;
    font-size: 12px;
}

QPushButton:hover {
    background-color: #F9F9F9;
    border-color: #C2C2C2;
}

QPushButton:pressed {
    background-color: #EFEFEF;
}

QPushButton#PrimaryBtn {
    background-color: #0067C0;
    border: 1px solid #005FB8;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1975C5;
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
    border: 1px solid #D1D1D1;
    border-bottom: 2px solid #8A8A8A;
    border-radius: 5px;
    padding: 6px 10px;
    font-size: 13px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-bottom: 2px solid #0067C0;
}

QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E5E5E5;
    border-radius: 8px;
    gridline-color: #F0F0F0;
    selection-background-color: #EBF3FC;
    selection-color: #1A1A1A;
    outline: none;
}

QHeaderView::section {
    background-color: #FAFAFA;
    color: #555555;
    font-weight: 600;
    border: none;
    border-bottom: 1px solid #E5E5E5;
    padding: 8px 10px;
    text-align: left;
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
    background-color: #F3F3F3;
    color: #555555;
    border-top: 1px solid #E5E5E5;
}
"""
