"""Две темы: Fluent (Windows 11, основная) и Aero (Windows 7). Это таблицы стилей Qt."""

FLUENT = """
* { font-family: "Segoe UI Variable Text", "Segoe UI", "DejaVu Sans", sans-serif; font-size: 14px; color: #1b1b1b; }
QMainWindow, QWidget#root, QWidget#page { background: #f3f3f3; }
QFrame#card { background: #ffffff; border: 1px solid #e5e5e5; border-radius: 8px; }
QFrame#bookRow { background: #fafafa; border: 1px solid #e5e5e5; border-radius: 8px; }
QFrame#bookRow[current="true"] { background: #eef5fc; border: 1px solid #0067c0; }
QFrame#bookRow[done="true"] { background: #fafafa; }
QLabel#h1 { font-size: 28px; font-weight: 600; }
QLabel#h2 { font-size: 18px; font-weight: 600; }
QLabel#dim { color: #5d5d5d; font-size: 12px; }
QLabel#ok { color: #107c10; font-weight: 600; }
QLabel#bad { color: #c42b1c; font-weight: 600; }
QLabel#chipOzon { background: #e6eeff; color: #0b5cff; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: 12px; }
QLabel#chipWB { background: #f8e5f6; color: #9d1b92; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: 12px; }
QLabel#chipFlip { background: #fff0d0; color: #7a5200; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: 12px; }
QListWidget#nav { background: transparent; border: none; outline: none; }
QListWidget#nav::item { height: 34px; padding-left: 12px; border-radius: 5px; margin: 1px 6px; }
QListWidget#nav::item:selected { background: #e6e6e6; color: #1b1b1b; font-weight: 600; }
QListWidget#nav::item:hover { background: #ececec; }
QListWidget#orders { background: transparent; border: none; outline: none; }
QListWidget#orders::item { padding: 8px 10px; border-radius: 6px; border-left: 3px solid transparent; }
QListWidget#orders::item:selected { background: #eef5fc; border-left: 3px solid #0067c0; color: #1b1b1b; }
QPushButton { background: #ffffff; border: 1px solid #d1d1d1; border-radius: 5px; padding: 7px 16px; }
QPushButton:hover { background: #f6f6f6; }
QPushButton:disabled { color: #9a9a9a; background: #f0f0f0; border: 1px solid #e0e0e0; }
QPushButton#accent { background: #0067c0; color: #ffffff; border: 1px solid #0067c0; font-weight: 600; }
QPushButton#accent:hover { background: #1975c5; }
QPushButton#accent:disabled { background: #c8c8c8; border: 1px solid #c8c8c8; color: #f5f5f5; }
QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0; padding: 6px 4px; margin-right: 10px; }
QPushButton#tab:checked { border-bottom: 2px solid #0067c0; color: #0067c0; }
QLineEdit { background: #ffffff; border: 1px solid #d1d1d1; border-bottom: 2px solid #8a8a8a; border-radius: 5px; padding: 8px 10px; }
QLineEdit:focus { border-bottom: 2px solid #0067c0; }
QLineEdit#scan { font-size: 18px; padding: 10px 12px; }
QProgressBar { background: #e1e1e1; border: none; border-radius: 3px; height: 6px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #0067c0; border-radius: 3px; }
QTableWidget { background: #ffffff; border: 1px solid #e5e5e5; border-radius: 8px; gridline-color: #f0f0f0; selection-background-color: #eef5fc; selection-color: #1b1b1b; }
QHeaderView::section { background: #ffffff; border: none; border-bottom: 1px solid #e5e5e5; padding: 6px; color: #5d5d5d; }
QStatusBar { background: #f3f3f3; color: #5d5d5d; border-top: 1px solid #e5e5e5; }
QStatusBar QLabel { color: #5d5d5d; font-size: 12px; }
QRadioButton, QCheckBox { padding: 3px; }
QScrollArea { border: none; background: transparent; }
QWidget#rowsHost { background: transparent; }
"""

AERO = """
* { font-family: "Segoe UI", "DejaVu Sans", sans-serif; font-size: 13px; color: #1e395b; }
QMainWindow, QWidget#root { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #dbe7f5, stop:1 #c9daf0); }
QWidget#page { background: #f5f9ff; }
QFrame#card { background: #ffffff; border: 1px solid #a9bfd9; border-radius: 3px; }
QFrame#bookRow { background: #fbfdff; border: 1px solid #c3d4e8; border-radius: 3px; }
QFrame#bookRow[current="true"] { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f4f9ff, stop:1 #cfe3fb); border: 1px solid #7da2ce; }
QLabel#h1 { font-size: 22px; color: #1e395b; }
QLabel#h2 { font-size: 15px; font-weight: 600; }
QLabel#dim { color: #5a7090; font-size: 12px; }
QLabel#ok { color: #1a7a1a; font-weight: 600; }
QLabel#bad { color: #b02a1c; font-weight: 600; }
QLabel#chipOzon, QLabel#chipWB, QLabel#chipFlip { background: #e8f0fa; color: #1e395b; border: 1px solid #a9bfd9; border-radius: 2px; padding: 1px 6px; font-size: 12px; }
QListWidget#nav { background: #eef4fc; border: none; border-right: 1px solid #a9bfd9; outline: none; }
QListWidget#nav::item { height: 26px; padding-left: 8px; }
QListWidget#nav::item:selected { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ebf4fd, stop:1 #c1d9f4); border: 1px solid #7da2ce; color: #1e395b; }
QListWidget#orders { background: #ffffff; border: 1px solid #a9bfd9; outline: none; }
QListWidget#orders::item { padding: 5px 8px; }
QListWidget#orders::item:selected { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ebf4fd, stop:1 #c1d9f4); border: 1px solid #7da2ce; color: #1e395b; }
QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #f6f6f6, stop:0.48 #e4e4e4, stop:0.52 #d4d4d4, stop:1 #e8e8e8); border: 1px solid #707070; border-radius: 3px; padding: 4px 14px; color: #000; }
QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #eaf6fd, stop:0.48 #d9f0fc, stop:0.52 #bee6fd, stop:1 #a7d9f5); border: 1px solid #3c7fb1; }
QPushButton:disabled { color: #8a8a8a; background: #f4f4f4; border: 1px solid #adb2b5; }
QPushButton#accent { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #eaf6fd, stop:0.48 #d9f0fc, stop:0.52 #bee6fd, stop:1 #a7d9f5); border: 1px solid #3c7fb1; font-weight: 600; }
QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; padding: 3px 4px; margin-right: 8px; color: #1e395b; }
QPushButton#tab:checked { border-bottom: 2px solid #3c7fb1; color: #0b3f7a; }
QLineEdit { background: #ffffff; border: 1px solid #a9bfd9; padding: 4px 6px; border-radius: 2px; }
QLineEdit:focus { border: 1px solid #3c7fb1; }
QLineEdit#scan { font-size: 16px; padding: 6px 8px; }
QProgressBar { background: #eaeaea; border: 1px solid #a9a9a9; border-radius: 3px; height: 14px; text-align: center; color: transparent; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #7be37b, stop:0.5 #29c329, stop:1 #6fdc6f); border-radius: 2px; }
QTableWidget { background: #ffffff; border: 1px solid #a9bfd9; gridline-color: #e3ecf7; selection-background-color: #c1d9f4; selection-color: #1e395b; }
QHeaderView::section { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffffff, stop:1 #e5eefa); border: none; border-right: 1px solid #c3d4e8; border-bottom: 1px solid #a9bfd9; padding: 4px; }
QStatusBar { background: #dbe7f5; border-top: 1px solid #a9bfd9; }
QStatusBar QLabel { font-size: 12px; }
QScrollArea { border: none; background: transparent; }
QWidget#rowsHost { background: transparent; }
"""

THEMES = {"fluent": FLUENT, "aero": AERO}
