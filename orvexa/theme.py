STYLE = """
QMainWindow { background:#080D16; }
QWidget { color:#F1F5FB;font-family:'Segoe UI';font-size:14px; }
QFrame#Sidebar { background:#0B121E;border-right:1px solid #243448; }
QFrame#Topbar { background:#0B121E;border-bottom:1px solid #243448; }
QFrame#Card { background:#101A29;border:1px solid #243448;border-radius:16px; }
QFrame#Metric { background:#101A29;border:1px solid #243448;border-radius:16px; }
QFrame#Metric:hover, QFrame#Metric:focus { border-color:#62DEDA;background:#152235; }
QFrame#AI { background:#101A29;border:1px solid #243448;border-radius:16px; }
QFrame#Notice { background:#211f23;border:1px solid #594d3b;border-radius:10px; }
QScrollArea { border:none;background:transparent; }
QScrollArea > QWidget > QWidget { background:#080D16; }
QPushButton { background:#19283A;border:1px solid #40536B;border-radius:10px;padding:8px 12px;font-size:14px;color:#F1F5FB;font-weight:500; }
QPushButton:hover { background:#24384a;border-color:#587181; }
QPushButton:focus { border:1px solid #82EAE6; }
QPushButton:pressed { background:#314759; }
QPushButton:disabled { color:#8494a2;background:#172231;border-color:#243448; }
QPushButton[kind="primary"] { background:#62DEDA;border-color:#62DEDA;color:#091c24;font-weight:600; }
QPushButton[kind="primary"]:hover { background:#82EAE6;border-color:#82EAE6; }
QPushButton[kind="primary"]:focus { border:2px solid #F1F5FB; }
QPushButton[kind="primary"]:disabled { background:#24484c;border-color:#34585d;color:#aac6c9; }
QPushButton[kind="secondary"] { background:transparent;border-color:#40536B;color:#aabdce; }
QPushButton[kind="secondary"]:hover { color:#62DEDA;background:#182a36; }
QPushButton#Nav { background:transparent;border:1px solid transparent;border-radius:10px;padding:10px 12px;text-align:left;color:#a9bacb;font-size:14px; }
QPushButton#Nav:hover { background:#1b2939;color:#eff8ff; }
QPushButton#Nav:checked { background:#192B40;border-color:transparent;border-left:3px solid #62DEDA;color:#82dce0;font-weight:600; }
QPushButton#Nav:focus { border-bottom:1px solid #82EAE6; }
QPushButton#Tab { padding:5px 8px;font-size:13px;background:#101a28;color:#a0b1c2;border:1px solid #304055;border-radius:6px; }
QPushButton#Tab:checked { background:#1b393f;color:#a7eff0;border-color:#4b8186; }
QPushButton#Tab:focus { border:1px solid #82EAE6; }
QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox,QTextEdit { background:#0C1522;border:1px solid #394b60;border-radius:10px;padding:9px 10px;color:#F1F5FB;selection-background-color:#37616a; }
QLineEdit:focus,QSpinBox:focus,QDoubleSpinBox:focus,QComboBox:focus,QTextEdit:focus { border:1px solid #82EAE6; }
QSpinBox,QDoubleSpinBox { min-height:20px;padding-right:25px; }
QSpinBox::up-button,QDoubleSpinBox::up-button { subcontrol-origin:border;subcontrol-position:top right;width:23px;background:#233648;border:1px solid #536a7c;border-top-right-radius:7px; }
QSpinBox::down-button,QDoubleSpinBox::down-button { subcontrol-origin:border;subcontrol-position:bottom right;width:23px;background:#233648;border:1px solid #536a7c;border-bottom-right-radius:7px; }
QSpinBox::up-button:hover,QSpinBox::down-button:hover,QDoubleSpinBox::up-button:hover,QDoubleSpinBox::down-button:hover { background:#3a6370; }
QSpinBox::up-button:disabled,QSpinBox::down-button:disabled,QDoubleSpinBox::up-button:disabled,QDoubleSpinBox::down-button:disabled { background:#1b2936; }
QComboBox QAbstractItemView { background:#19283A;color:#F1F5FB;selection-background-color:#345b61; }
QCheckBox { color:#b3c2d1;spacing:9px;font-size:14px; }
QCheckBox::indicator { width:16px;height:16px;border:1px solid #52687d;border-radius:3px;background:#0e1926; }
QCheckBox::indicator:checked { background:#62DEDA;border-color:#62DEDA; }
QCheckBox:focus { color:#8de2e4; }
QDialog,QMessageBox { background:#101a28; }
QTextBrowser { background:#0C1522;border:1px solid #304055;border-radius:10px;padding:16px;color:#c5d5e4; }
QTableWidget { background:#101A29;alternate-background-color:#172435;border:1px solid #304055;gridline-color:#243448;color:#d4e4f2;font-size:14px;selection-background-color:#284e57; }
QHeaderView::section { background:#1b2b3c;color:#b5c8da;border:0;border-bottom:1px solid #394b60;padding:10px;font-size:14px;font-weight:600; }
QTableCornerButton::section { background:#1b2b3c;border:0; }
QScrollBar:vertical { width:8px;background:#0C1522;margin:0; }
QScrollBar:horizontal { height:8px;background:#0C1522;margin:0; }
QScrollBar::handle { background:#3a4b60;border-radius:4px;min-height:30px;min-width:30px; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal { width:0; }
QToolTip { background:#1d3040;border:1px solid #527580;color:#F1F5FB;padding:8px; }
QStatusBar { background:#0B121E;color:#afbfce;font-size:11px;border-top:1px solid #243448; }
QFrame#Metric[selected="true"] { background:#192B40;border:1px solid #40536B; }
QTextEdit#Composer { background:#0C1522;border:1px solid #40536B;border-radius:10px;padding:8px; }
QTextBrowser#Instructions { background:#152235;border:0;padding:12px; }
QProgressBar { background:#243448;border:none;border-radius:4px;height:7px; }
QProgressBar::chunk { background:#62DEDA;border-radius:4px; }
"""

COLORS={"heart":"#F58DA5","spo2":"#60C9F5","temperature":"#F3BC76","sleep_hours":"#B19AF8"}
TEXT="#F1F5FB"
MUTED="#A5B4C8"
ACCENT="#62DEDA"
WARN="#F3BE68"
