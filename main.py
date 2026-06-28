# main.py
import sys
from PyQt6.QtWidgets import QApplication
from gui.main_window import MainWindow
from controllers.app_controller import AppController

THEME_CYBER_BLUE = """
    QWidget {
        background-color: #101012; color: #d1d5db;
        font-family: 'DIN', 'Segoe UI', 'Arial', sans-serif; font-size: 12px;
    }
    QGroupBox {
        border: 1px solid #26262b; border-radius: 4px; margin-top: 15px;
        font-weight: bold; font-size: 11px; color: #3b82f6; letter-spacing: 1px;
    }
    QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 5px; background-color: #101012; }
    QLabel { background-color: transparent; color: #9ca3af; }
    QComboBox, QListWidget, QTableWidget, QDoubleSpinBox {
        background-color: #151518; border: 1px solid #26262b; border-radius: 4px; padding: 5px; color: #f3f4f6;
    }
    QComboBox:disabled, QListWidget:disabled, QDoubleSpinBox:disabled {
        color: #4b5563; border-color: #1c1c21; background-color: #0d0d0f;
    }
    QComboBox::drop-down { border: none; width: 20px; }
    QAbstractItemView {
        background-color: #151518; border: 1px solid #26262b;
        selection-background-color: #1e3a8a; selection-color: #3b82f6;
    }
    QPushButton {
        background-color: #151518; border: 1px solid #26262b; border-radius: 4px;
        color: #9ca3af; padding: 7px 15px; font-weight: bold; letter-spacing: 0.5px;
    }
    QPushButton:hover { border-color: #3b82f6; color: #3b82f6; background-color: #1c1c22; }
    QPushButton:pressed { background-color: #1d4ed8; color: #ffffff; }
    QPushButton:disabled { background-color: #0d0d0f; border-color: #1c1c21; color: #4b5563; }
    QPushButton#BotonMaestro {
        background-color: #1d4ed8; color: #ffffff; font-size: 13px; font-weight: bold;
        padding: 12px; border: none; border-radius: 4px; letter-spacing: 1px;
    }
    QPushButton#BotonMaestro:hover { background-color: #2563eb; }
    QPushButton#BotonMaestro:disabled { background-color: #151518; color: #4b5563; border: 1px solid #26262b; }
    QCheckBox { spacing: 8px; color: #d1d5db; }
    QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #26262b; border-radius: 2px; background-color: #151518; }
    QCheckBox::indicator:hover { border-color: #3b82f6; }
    QCheckBox::indicator:checked { background-color: #3b82f6; border-color: #3b82f6; image: none; }
    QTabWidget::pane { border: 1px solid #26262b; background-color: #101012; }
    QTabBar::tab {
        background-color: #0d0d0f; border: 1px solid #26262b; border-bottom-color: transparent;
        padding: 8px 18px; color: #6b7280; font-weight: bold; letter-spacing: 0.5px;
    }
    QTabBar::tab:hover { color: #3b82f6; }
    QTabBar::tab:selected { background-color: #151518; color: #3b82f6; border-bottom-color: #151518; }
    QHeaderView::section { background-color: #0d0d0f; color: #8a99ad; padding: 6px; border: 1px solid #1c1c21; font-weight: bold; }
    QTableWidget QTableCornerButton::section { background-color: #0d0d0f; border: 1px solid #1c1c21; }
    QScrollBar:vertical { border: none; background: #101012; width: 8px; margin: 0px; }
    QScrollBar::handle:vertical { background: #26262b; min-height: 20px; border-radius: 4px; }
    QScrollBar::handle:vertical:hover { background: #3b82f6; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { border: none; background: none; }
"""

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(THEME_CYBER_BLUE)
    vista = MainWindow()
    controlador = AppController(vista)
    vista.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()