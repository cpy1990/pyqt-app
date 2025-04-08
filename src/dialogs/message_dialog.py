"""
Message dialog module.

This module provides static methods for displaying various message dialogs.
"""
from PyQt5.QtWidgets import QMessageBox
from PyQt5.QtCore import Qt

from src.utils.logger import get_logger

logger = get_logger(__name__)


class MessageDialog:
    """Static class for displaying message dialogs."""
    
    @staticmethod
    def _setup_style(msg_box, button_color="#0071e3", hover_color="#0077ed", pressed_color="#0068d1"):
        """设置消息框的通用样式"""
        # 设置基本属性
        msg_box.setWindowFlags(Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        msg_box.setAttribute(Qt.WA_DeleteOnClose)
        msg_box.setWindowModality(Qt.ApplicationModal)
        
        # 设置最小宽度，确保内容显示完整
        msg_box.setMinimumWidth(400)
        
        # 设置样式表
        msg_box.setStyleSheet(f"""
            QMessageBox {{
                background-color: #f5f5f7;
                font-size: 14px;
                padding: 15px;
            }}
            QLabel {{
                color: #1d1d1f;
                min-width: 300px;
                font-size: 14px;
                min-height: 30px;
                padding: 5px 0;
            }}
            QPushButton {{
                background-color: {button_color};
                color: white;
                border: none;
                padding: 4px 15px;
                border-radius: 4px;
                min-width: 80px;
                min-height: 24px;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_color};
            }}
        """)
        
        # 增加空间以提高可读性
        layout = msg_box.layout()
        if layout:
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item and item.widget():
                    widget = item.widget()
                    margins = widget.contentsMargins()
                    widget.setContentsMargins(margins.left() + 3, margins.top() + 3,
                                             margins.right() + 3, margins.bottom() + 3)
    
    @staticmethod
    def information(parent, title, message):
        """Display an information message dialog.
        
        Args:
            parent: Parent widget
            title: Dialog title
            message: Message to display
            
        Returns:
            int: QMessageBox.Ok if the user clicked OK
        """
        logger.debug(f"Showing information dialog: {title}")
        msg_box = QMessageBox(parent)
        msg_box.setIcon(QMessageBox.Information)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.Ok)
        
        # 使用蓝色按钮
        MessageDialog._setup_style(msg_box)
        
        return msg_box.exec_()
    
    @staticmethod
    def warning(parent, title, message):
        """Display a warning message dialog.
        
        Args:
            parent: Parent widget
            title: Dialog title
            message: Message to display
            
        Returns:
            int: QMessageBox.Ok if the user clicked OK
        """
        logger.debug(f"Showing warning dialog: {title}")
        msg_box = QMessageBox(parent)
        msg_box.setIcon(QMessageBox.Warning)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.Ok)
        
        # 使用橙色按钮
        MessageDialog._setup_style(msg_box, "#f39c12", "#e67e22", "#d35400")
        
        return msg_box.exec_()
    
    @staticmethod
    def error(parent, title, message):
        """Display an error message dialog.
        
        Args:
            parent: Parent widget
            title: Dialog title
            message: Message to display
            
        Returns:
            int: QMessageBox.Ok if the user clicked OK
        """
        logger.debug(f"Showing error dialog: {title}")
        msg_box = QMessageBox(parent)
        msg_box.setIcon(QMessageBox.Critical)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.Ok)
        
        # 使用红色按钮
        MessageDialog._setup_style(msg_box, "#e74c3c", "#d62c1a", "#c0392b")
        
        return msg_box.exec_()
    
    @staticmethod
    def success(parent, title, message):
        """Display a success message dialog.
        
        Args:
            parent: Parent widget
            title: Dialog title
            message: Message to display
            
        Returns:
            int: QMessageBox.Ok if the user clicked OK
        """
        logger.debug(f"Showing success dialog: {title}")
        msg_box = QMessageBox(parent)
        msg_box.setIcon(QMessageBox.Information)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.Ok)
        
        # 使用绿色按钮
        MessageDialog._setup_style(msg_box, "#2ecc71", "#27ae60", "#219a52")
        
        return msg_box.exec_()
    
    @staticmethod
    def question(parent, title, message, default_yes=True):
        """Display a question message dialog with Yes/No buttons.
        
        Args:
            parent: Parent widget
            title: Dialog title
            message: Message to display
            default_yes: If True, "Yes" is the default button
            
        Returns:
            bool: True if the user clicked Yes, False otherwise
        """
        logger.debug(f"Showing question dialog: {title}")
        msg_box = QMessageBox(parent)
        msg_box.setIcon(QMessageBox.Question)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        
        if default_yes:
            msg_box.setDefaultButton(QMessageBox.Yes)
        else:
            msg_box.setDefaultButton(QMessageBox.No)
        
        # 使用蓝色按钮
        MessageDialog._setup_style(msg_box)
        
        return msg_box.exec_() == QMessageBox.Yes 