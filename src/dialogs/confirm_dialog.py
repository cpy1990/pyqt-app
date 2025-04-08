"""
Confirm dialog module.

This module provides a dialog for confirming user actions.
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                           QPushButton)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon, QPixmap, QFont

from src.utils.logger import get_logger

logger = get_logger(__name__)


class ConfirmDialog(QDialog):
    """Dialog for confirming user actions."""
    
    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.title = title
        self.message = message
        
        # 设置窗口属性
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint | Qt.MSWindowsFixedSizeDialogHint)
        self.setWindowModality(Qt.ApplicationModal)
        
        # Setup UI
        self.setup_ui()
    
    def setup_ui(self):
        """Set up the dialog UI."""
        # 设置窗口标题
        self.setWindowTitle(self.title)
        
        # 设置窗口大小
        self.setFixedWidth(450)
        self.setMinimumHeight(180)
        
        # 设置样式
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f7;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
            }
            QLabel#warningIcon {
                font-size: 28px;
                margin-right: 5px;
            }
            QLabel#messageLabel {
                font-size: 14px;
                margin-left: 5px;
                margin-right: 10px;
            }
            QPushButton {
                min-height: 24px;
                min-width: 80px;
                padding: 4px 15px;
                border-radius: 4px;
                font-size: 13px;
            }
            QPushButton#noButton {
                background-color: #e8e8ed;
                border: 1px solid #d2d2d7;
                color: #1d1d1f;
            }
            QPushButton#noButton:hover {
                background-color: #dedee3;
            }
            QPushButton#noButton:pressed {
                background-color: #d1d1d6;
            }
            QPushButton#yesButton {
                background-color: #0071e3;
                color: white;
                border: none;
            }
            QPushButton#yesButton:hover {
                background-color: #0077ed;
            }
            QPushButton#yesButton:pressed {
                background-color: #0068d1;
            }
        """)
        
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(25, 25, 25, 25)
        main_layout.setSpacing(15)
        
        # Message layout
        message_layout = QHBoxLayout()
        message_layout.setSpacing(10)
        
        # Icon label - 使用系统风格的警告图标
        icon_label = QLabel("⚠️")
        icon_label.setObjectName("warningIcon")
        message_layout.addWidget(icon_label, 0)
        
        # Message label
        message_label = QLabel(self.message)
        message_label.setObjectName("messageLabel")
        message_label.setWordWrap(True)
        message_label.setTextFormat(Qt.RichText)
        message_layout.addWidget(message_label, 1)
        
        main_layout.addLayout(message_layout)
        
        # Add spacer for better layout
        main_layout.addStretch()
        
        # Buttons layout
        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)
        button_layout.addStretch()
        
        # 取消按钮
        self.cancel_button = QPushButton("否")
        self.cancel_button.setObjectName("noButton")
        self.cancel_button.setFixedSize(80, 30)
        self.cancel_button.clicked.connect(self.reject)
        
        # 确认按钮
        self.ok_button = QPushButton("是")
        self.ok_button.setObjectName("yesButton")
        self.ok_button.setFixedSize(80, 30)
        self.ok_button.clicked.connect(self.accept)
        
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.ok_button)
        
        main_layout.addLayout(button_layout) 