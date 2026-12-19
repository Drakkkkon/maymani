"""Две темы: Fluent (Windows 11, основная) и Aero (Windows 7). Таблицы стилей Qt; размер текста задаётся масштабом."""

FLUENT = """
* { font-family: "Segoe UI Variable Text", "Segoe UI", "DejaVu Sans", sans-serif; font-size: @13@px; color: #1b1b1b; }
QMainWindow, QWidget#root, QWidget#page, QWidget#content { background: #f3f3f3; }
QWidget#topbar { background: #f3f3f3; }
QWidget#side { background: #f3f3f3; }
QFrame#card { background: #ffffff; border: 1px solid #e5e5e5; border-radius: 8px; }
QFrame#stat { background: #ffffff; border: 1px solid #e5e5e5; border-radius: 8px; }
QFrame#bookRow { background: #fafafa; border: 1px solid #e5e5e5; border-radius: 8px; }
QFrame#bookRow[current="true"] { background: #eef5fc; border: 1px solid #0067c0; }
QFrame#line { background: #ececec; max-height: 1px; border: none; }
QLabel { background: transparent; }
QLabel#h1 { font-size: @26@px; font-weight: 600; }
QLabel#h2 { font-size: @17@px; font-weight: 600; }
QLabel#h3 { font-size: @14@px; font-weight: 600; }
QLabel#dim { color: #5d5d5d; font-size: @12@px; }
QLabel#statNum { font-size: @22@px; font-weight: 600; }
QLabel#ok { color: #107c10; font-weight: 600; }
QLabel#bad { color: #c42b1c; font-weight: 600; }
QLabel#warn { color: #9d5d00; font-weight: 600; }
QLabel#chipOzon { background: #e6eeff; color: #0b5cff; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: @12@px; }
QLabel#chipWB { background: #f8e5f6; color: #9d1b92; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: @12@px; }
QLabel#chipFlip { background: #fff0d0; color: #7a5200; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: @12@px; }
QLabel#chipShop { background: #e3f4e6; color: #0e6b1f; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: @12@px; }
QLabel#ai { background: #e6eeff; color: #0b5cff; border-radius: 4px; padding: 0px 6px; font-weight: 600; font-size: @11@px; }
QLabel#badge { background: #0067c0; color: #ffffff; border-radius: 9px; padding: 0px 6px; font-weight: 600; font-size: @12@px; }
QPushButton#navGroup { background: transparent; border: none; border-radius: 6px; text-align: left; padding: 8px 10px; font-weight: 600; }
QPushButton#navGroup:hover { background: #ececec; }
QPushButton#navItem { background: transparent; border: none; border-left: 3px solid transparent; border-radius: 6px; text-align: left; padding: 7px 10px 7px 36px; }
QPushButton#navItem:hover { background: #ececec; }
QPushButton#navItem:checked { background: #e6e6e6; border-left: 3px solid #0067c0; font-weight: 600; }
QPushButton#navBottom { background: transparent; border: none; border-left: 3px solid transparent; border-radius: 6px; text-align: left; padding: 8px 10px; }
QPushButton#navBottom:checked { background: #e6e6e6; border-left: 3px solid #0067c0; font-weight: 600; }
QPushButton#navBottom:hover { background: #ececec; }
QListWidget { background: transparent; border: none; outline: none; }
QListWidget#orders::item, QListWidget#plain::item { padding: 6px 8px; border-radius: 6px; border-left: 3px solid transparent; }
QListWidget#orders::item:selected, QListWidget#plain::item:selected { background: #eef5fc; border-left: 3px solid #0067c0; color: #1b1b1b; }
QListWidget#popup { background: #ffffff; border: 1px solid #d1d1d1; border-radius: 6px; }
QListWidget#popup::item { padding: 6px 10px; }
QListWidget#popup::item:selected { background: #eef5fc; color: #1b1b1b; }
QPushButton { background: #ffffff; border: 1px solid #d1d1d1; border-radius: 5px; padding: 7px 16px; }
QPushButton:hover { background: #f6f6f6; }
QPushButton:disabled { color: #9a9a9a; background: #f0f0f0; border: 1px solid #e0e0e0; }
QPushButton#accent { background: #0067c0; color: #ffffff; border: 1px solid #0067c0; font-weight: 600; }
QPushButton#accent:hover { background: #1975c5; }
QPushButton#accent:disabled { background: #c8c8c8; border: 1px solid #c8c8c8; color: #f5f5f5; }
QPushButton#danger { color: #c42b1c; }
QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0; padding: 6px 4px; margin-right: 10px; font-weight: 600; color: #5d5d5d; }
QPushButton#tab:checked { border-bottom: 2px solid #0067c0; color: #1b1b1b; }
QPushButton#themeCard { background: #ffffff; border: 2px solid #d1d1d1; border-radius: 8px; padding: 10px; text-align: left; }
QPushButton#themeCard:checked { border: 2px solid #0067c0; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit { background: #ffffff; border: 1px solid #d1d1d1; border-bottom: 2px solid #8a8a8a; border-radius: 5px; padding: 7px 10px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-bottom: 2px solid #0067c0; }
QComboBox::drop-down { border: none; width: 22px; }
QLineEdit#scan { font-size: @18@px; padding: 11px 12px; border-bottom: 2px solid #0067c0; }
QLineEdit#search { border-radius: 6px; padding: 7px 10px 7px 32px; background: #fbfbfb; }
QTextEdit, QPlainTextEdit { background: #ffffff; border: 1px solid #d1d1d1; border-bottom: 2px solid #8a8a8a; border-radius: 5px; padding: 6px; }
QProgressBar { background: #e1e1e1; border: none; border-radius: 3px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #0067c0; border-radius: 3px; }
QTableWidget, QTableView { background: #ffffff; border: 1px solid #e5e5e5; border-radius: 8px; gridline-color: #f0f0f0; selection-background-color: #eef5fc; selection-color: #1b1b1b; alternate-background-color: #fafafa; }
QHeaderView::section { background: #ffffff; border: none; border-bottom: 1px solid #e5e5e5; padding: 6px; color: #5d5d5d; }
QStatusBar { background: #f3f3f3; color: #5d5d5d; border-top: 1px solid #e5e5e5; }
QStatusBar QLabel { color: #5d5d5d; font-size: @12@px; }
QScrollArea { border: none; background: transparent; }
QWidget#rowsHost { background: transparent; }
QCheckBox, QRadioButton { padding: 3px; }
QToolTip { background: #ffffff; color: #1b1b1b; border: 1px solid #d1d1d1; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #c8c8c8; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
"""

AERO = """
* { font-family: "Segoe UI", "DejaVu Sans", sans-serif; font-size: @13@px; color: #1e395b; }
QMainWindow, QWidget#root { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #dbe7f5, stop:1 #c9daf0); }
QWidget#page, QWidget#content { background: #f5f9ff; }
QWidget#topbar { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f4f8fd, stop:1 #dbe7f5); border-bottom: 1px solid #a9bfd9; }
QWidget#side { background: #eef4fc; border-right: 1px solid #a9bfd9; }
QFrame#card, QFrame#stat { background: #ffffff; border: 1px solid #a9bfd9; border-radius: 3px; }
QFrame#bookRow { background: #fbfdff; border: 1px solid #c3d4e8; border-radius: 3px; }
QFrame#bookRow[current="true"] { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f4f9ff, stop:1 #cfe3fb); border: 1px solid #7da2ce; }
QFrame#line { background: #c3d4e8; max-height: 1px; border: none; }
QLabel { background: transparent; }
QLabel#h1 { font-size: @22@px; color: #1e395b; }
QLabel#h2 { font-size: @15@px; font-weight: 600; }
QLabel#h3 { font-size: @13@px; font-weight: 600; }
QLabel#dim { color: #5a7090; font-size: @12@px; }
QLabel#statNum { font-size: @20@px; }
QLabel#ok { color: #1a7a1a; font-weight: 600; }
QLabel#bad { color: #b02a1c; font-weight: 600; }
QLabel#warn { color: #9d5d00; font-weight: 600; }
QLabel#chipOzon, QLabel#chipWB, QLabel#chipFlip, QLabel#chipShop { background: #e8f0fa; color: #1e395b; border: 1px solid #a9bfd9; border-radius: 2px; padding: 1px 6px; font-size: @12@px; }
QLabel#ai { background: #e8f0fa; color: #0b3f7a; border: 1px solid #a9bfd9; border-radius: 2px; padding: 0px 4px; font-size: @11@px; }
QLabel#badge { background: #3c7fb1; color: #ffffff; border-radius: 8px; padding: 0px 6px; font-size: @12@px; }
QPushButton#navGroup { background: transparent; border: none; text-align: left; padding: 5px 6px; font-weight: 600; color: #0b3f7a; }
QPushButton#navGroup:hover { background: #dcebfb; }
QPushButton#navItem { background: transparent; border: 1px solid transparent; text-align: left; padding: 4px 8px 4px 30px; }
QPushButton#navItem:hover { background: #e3effc; border: 1px solid #b9d1ec; }
QPushButton#navItem:checked { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ebf4fd, stop:1 #c1d9f4); border: 1px solid #7da2ce; }
QPushButton#navBottom { background: transparent; border: 1px solid transparent; text-align: left; padding: 5px 8px; }
QPushButton#navBottom:checked { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ebf4fd, stop:1 #c1d9f4); border: 1px solid #7da2ce; }
QListWidget { background: #ffffff; border: 1px solid #a9bfd9; outline: none; }
QListWidget#orders::item, QListWidget#plain::item { padding: 5px 8px; }
QListWidget#orders::item:selected, QListWidget#plain::item:selected { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ebf4fd, stop:1 #c1d9f4); border: 1px solid #7da2ce; color: #1e395b; }
QListWidget#popup { background: #ffffff; border: 1px solid #7da2ce; }
QListWidget#popup::item { padding: 5px 8px; }
QListWidget#popup::item:selected { background: #c1d9f4; color: #1e395b; }
QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6f6f6, stop:0.48 #e4e4e4, stop:0.52 #d4d4d4, stop:1 #e8e8e8); border: 1px solid #707070; border-radius: 3px; padding: 4px 14px; color: #000; }
QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #eaf6fd, stop:0.48 #d9f0fc, stop:0.52 #bee6fd, stop:1 #a7d9f5); border: 1px solid #3c7fb1; }
QPushButton:disabled { color: #8a8a8a; background: #f4f4f4; border: 1px solid #adb2b5; }
QPushButton#accent { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #eaf6fd, stop:0.48 #d9f0fc, stop:0.52 #bee6fd, stop:1 #a7d9f5); border: 1px solid #3c7fb1; font-weight: 600; }
QPushButton#danger { color: #9b1c10; }
QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; padding: 3px 4px; font-weight: 600; margin-right: 8px; color: #1e395b; }
QPushButton#tab:checked { border-bottom: 2px solid #3c7fb1; color: #0b3f7a; }
QPushButton#themeCard { background: #ffffff; border: 2px solid #a9bfd9; border-radius: 3px; padding: 10px; text-align: left; }
QPushButton#themeCard:checked { border: 2px solid #3c7fb1; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit { background: #ffffff; border: 1px solid #a9bfd9; padding: 4px 6px; border-radius: 2px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #3c7fb1; }
QLineEdit#scan { font-size: @16@px; padding: 7px 8px; }
QLineEdit#search { padding: 4px 6px 4px 28px; }
QTextEdit, QPlainTextEdit { background: #ffffff; border: 1px solid #a9bfd9; border-radius: 2px; padding: 4px; }
QProgressBar { background: #eaeaea; border: 1px solid #a9a9a9; border-radius: 3px; height: 14px; text-align: center; color: transparent; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #7be37b, stop:0.5 #29c329, stop:1 #6fdc6f); border-radius: 2px; }
QTableWidget, QTableView { background: #ffffff; border: 1px solid #a9bfd9; gridline-color: #e3ecf7; selection-background-color: #c1d9f4; selection-color: #1e395b; alternate-background-color: #f5f9ff; }
QHeaderView::section { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffffff, stop:1 #e5eefa); border: none; border-right: 1px solid #c3d4e8; border-bottom: 1px solid #a9bfd9; padding: 4px; }
QStatusBar { background: #dbe7f5; border-top: 1px solid #a9bfd9; }
QStatusBar QLabel { font-size: @12@px; }
QScrollArea { border: none; background: transparent; }
QWidget#rowsHost { background: transparent; }
"""

THEMES = {"fluent": FLUENT, "aero": AERO}


def build(name, scale=100):
    """Готовая таблица стилей: @13@ — размер шрифта 13 px при 100 %."""
    import re
    css = THEMES.get(name, FLUENT)
    return re.sub(r"@(\d+)@", lambda m: str(round(int(m.group(1)) * scale / 100)), css)
