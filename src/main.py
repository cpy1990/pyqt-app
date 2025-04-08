"""
Main application module.

This module provides the entry point for the application when run directly from the src directory.
It initializes the main UI components and starts the application.
"""
import sys
import platform
import os
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

from src.views.main_window import MainWindow
from src.utils.constants import APP_NAME, APP_VERSION
from src.utils.logger import get_logger
from src.utils.config_manager import ConfigManager

logger = get_logger(__name__)
config_manager = ConfigManager()


def setup_high_dpi():
    """Configure high DPI scaling for the application."""
    # 从PyQt5引入所需的类
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import QSize
    
    # Enable high DPI scaling
    if hasattr(Qt, 'AA_EnableHighDpiScaling'):
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    
    # Enable high DPI pixmaps
    if hasattr(Qt, 'AA_UseHighDpiPixmaps'):
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    
    # Get scale factor from configuration or set default
    os_name = platform.system()
    scale_factor = config_manager.get("display", "scale_factor", 1.0)
    auto_scale = config_manager.get("display", "auto_scale", True)
    
    # 检查是否直接从run.py启动（环境变量已设置）
    env_scale_factor = os.environ.get("QT_SCALE_FACTOR")
    
    # 如果是自动缩放模式，检测屏幕分辨率设置合适的缩放比例
    if auto_scale and scale_factor == 1.0:
        try:
            # 需要创建临时QApplication实例来获取屏幕信息
            if not QApplication.instance():
                temp_app = QApplication([])
                
            # 获取主屏幕
            screen = QApplication.primaryScreen()
            if screen:
                # 获取逻辑DPI和物理DPI
                dpi = screen.logicalDotsPerInch()
                physical_dpi = screen.physicalDotsPerInch()
                
                # 获取屏幕分辨率
                resolution = screen.size()
                
                # 获取物理尺寸，直接使用毫米值
                physical_width = screen.physicalSize().width()
                physical_height = screen.physicalSize().height()
                
                logger.info(f"Screen resolution: {resolution.width()}x{resolution.height()}")
                logger.info(f"Screen physical size: {physical_width}x{physical_height} mm")
                logger.info(f"Screen DPI: logical={dpi}, physical={physical_dpi}")
                
                # 根据分辨率设置合适的缩放因子
                if resolution.height() >= 2160:  # 4K 屏幕或更高
                    scale_factor = 1.5
                    logger.info(f"4K or higher resolution detected, setting scale factor to {scale_factor}")
                elif resolution.height() >= 1440:  # 2K 屏幕
                    scale_factor = 1.25
                    logger.info(f"2K resolution detected, setting scale factor to {scale_factor}")
                    
                # 更新配置
                if scale_factor != 1.0:
                    config_manager.set("display", "scale_factor", scale_factor)
                    config_manager.save_config()
                
        except Exception as e:
            logger.error(f"Error detecting screen resolution: {e}")
    
    # 如果环境变量已设置且配置未修改过，使用环境变量值
    if env_scale_factor and scale_factor == 1.0 and not auto_scale:
        try:
            scale_factor = float(env_scale_factor)
            # 更新配置以保持一致性
            config_manager.set("display", "scale_factor", scale_factor)
            config_manager.save_config()
            logger.info(f"Updated scale factor from environment: {scale_factor}")
        except ValueError:
            pass
    elif os_name == "Windows" and scale_factor != 1.0:
        # 如果配置已修改，覆盖环境变量设置
        os.environ["QT_SCALE_FACTOR"] = str(scale_factor)
        logger.info(f"Setting QT_SCALE_FACTOR to {scale_factor}")
    
    logger.info(f"High DPI setup complete. OS: {os_name}, Scale factor: {scale_factor}")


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
    # Configure high DPI support
    setup_high_dpi()
    
    # Initialize QApplication
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    
    # Set up application style
    app.setStyleSheet(setup_application_style())
    
    # 获取当前设置的缩放因子
    scale_factor = config_manager.get("display", "scale_factor", 1.0)
    
    # Set font size based on configuration and scale factor
    font = app.font()
    font_size = config_manager.get("display", "font_size", 0)
    
    # 如果字体大小未设置，根据缩放因子自动设置
    if font_size <= 0:
        # 默认字体大小为11，根据缩放因子适当增加
        base_size = 11
        if scale_factor > 1.3:
            # 4K屏幕等高分辨率下，设置更大的字体
            font_size = int(base_size * scale_factor * 0.9)  # 乘以0.9防止字体过大
        elif scale_factor > 1.0:
            # 稍高分辨率，适当增加字体大小
            font_size = int(base_size * scale_factor * 0.95)
        else:
            # 标准分辨率，使用默认字体大小
            font_size = base_size
            
        # 更新配置
        config_manager.set("display", "font_size", font_size)
        config_manager.save_config()
        
    # 应用字体大小设置
    if font_size > 0:
        font.setPointSize(font_size)
        app.setFont(font)
        logger.info(f"Setting global font size to {font_size} (scale factor: {scale_factor})")
    
    # Create main window
    logger.info(f"Starting {APP_NAME} v{APP_VERSION}")
    window = MainWindow()
    window.show()
    
    # Run application
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main()) 