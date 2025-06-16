"""
Main application module.

This module provides the entry point for the application when run directly from the src directory.
It initializes the main UI components and starts the application.
"""
import sys
import os
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon

from views.main_window import MainWindow
from utils.constants import APP_NAME, APP_VERSION
from utils.logger import get_logger
from utils.resource_manager import get_icon_path


logger = get_logger(__name__)


def setup_application_style():
    """Configure the global application style."""
    # Basic application style
    base_style = """
        QMainWindow {
            background-color: #f5f7fa;
        }
        QDialog {
            background-color: white;
        }
        QMessageBox {
            background-color: white;
        }
        QLabel {
            color: #333;
        }
        QListWidget {
            outline: none;
        }
    """
    
    # Style for pagination controls
    pagination_style = """
        /* Style for horizontal scrollbar in pagination area */
        QScrollBar:horizontal {
            border: none;
            background: transparent;
            height: 8px;
            margin: 0px 0px 0px 0px;
        }
        QScrollBar::handle:horizontal {
            background-color: #c0c0c0;
            min-width: 30px;
            border-radius: 4px;
        }
        QScrollBar::handle:horizontal:hover {
            background-color: #a0a0a0;
        }
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
            width: 0px;
            background: none;
            border: none;
        }
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
            background: none;
        }
        
        /* Navigation buttons */
        QToolButton {
            border: none;
            background-color: transparent;
            margin: 2px;
            padding: 2px;
            border-radius: 3px;
        }
        QToolButton:hover {
            background-color: #e6e6e6;
        }
        
        /* Page number field */
        QLineEdit {
            border: 1px solid #e0e0e0;
            background-color: white;
            padding: 2px 5px;
            border-radius: 3px;
        }
        
        /* Style for spinbox controls */
        QAbstractSpinBox {
            border: none;
            background-color: transparent;
        }
        
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
            background-color: transparent;
            border: none;
            width: 20px;
            height: 20px;
            border-radius: 2px;
        }
        
        QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {
            background-color: #e0e0e0;
        }
        
        QAbstractSpinBox::up-arrow, QAbstractSpinBox::down-arrow {
            width: 8px;
            height: 8px;
        }
        
        /* Navigation buttons in pagination */
        QPushButton#qt_calendar_prevmonth, QPushButton#qt_calendar_nextmonth {
            border: none;
            background-color: transparent;
            color: #4a86e8;
        }
    """
    
    return base_style + pagination_style


def main():
    """Entry point for the application."""
    # 启用高DPI缩放，解决Windows分辨率下字体过小问题
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    
    # 设置应用程序图标
    try:
        icon_path = get_icon_path('PONA-Logo.ico')
        app.setWindowIcon(QIcon(icon_path))
        logger.info(f"应用程序图标设置成功: {icon_path}")
    except Exception as e:
        logger.warning(f"设置应用程序图标失败: {e}")
    
    # Set up application style
    app.setStyleSheet(setup_application_style())
    
    # Create main window
    logger.info(f"Starting {APP_NAME} v{APP_VERSION}")
    window = MainWindow()
    # 不在这里显示窗口，让MainWindow自己控制何时显示
    # window.show()  # 注释掉这行
    
    # Run application
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main()) 