from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                            QPushButton, QLineEdit, QFileDialog, QMessageBox, QWidget)
from PyQt5.QtCore import Qt, QDateTime
import os
import openpyxl


class AddLibraryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.file_path = ""
        self.sheet_names = []
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle('新增标准库')
        self.setFixedSize(600, 220)  # 进一步增加宽度，以便显示完整路径
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
            QPushButton#cancel_button {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
            }
            QPushButton#cancel_button:hover {
                background-color: #e9ecef;
            }
            QPushButton#cancel_button:pressed {
                background-color: #dee2e6;
            }
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 14px;
                min-height: 25px;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(25, 30, 25, 25)
        layout.setSpacing(20)
        
        # 顶部标题
        title_label = QLabel('请选择要导入的标准库文件:')
        title_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title_label)
        
        # 文件选择区域 - 简化版本
        file_layout = QHBoxLayout()
        file_layout.setContentsMargins(0, 5, 0, 5)
        
        # 使用QLineEdit代替Label显示文件路径
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)  # 只读，不允许用户直接编辑
        self.file_path_edit.setPlaceholderText("未选择文件")
        self.file_path_edit.setMinimumWidth(400)  # 增加最小宽度以显示更多文本
        # 添加自动提示，当鼠标悬停时显示完整路径
        self.file_path_edit.setToolTip("")
        # 设置文本左对齐并添加内边距
        self.file_path_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 14px;
                min-height: 25px;
                text-align: left;
            }
            QToolTip {
                background-color: #ffffde;
                color: black;
                border: 1px solid #999;
                padding: 3px;
                opacity: 200;
            }
        """)
        
        browse_button = QPushButton('浏览...')
        browse_button.setFixedSize(80, 32)
        browse_button.clicked.connect(self.browse_file)
        
        file_layout.addWidget(self.file_path_edit)
        file_layout.addWidget(browse_button)
        
        layout.addLayout(file_layout)
        layout.addStretch()
        
        # 按钮区域
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(40, 0, 40, 0)
        buttons_layout.setSpacing(20)
        
        self.cancel_button = QPushButton('取消')
        self.cancel_button.setObjectName("cancel_button")
        self.ok_button = QPushButton('确定')
        
        self.cancel_button.clicked.connect(self.reject)
        self.ok_button.clicked.connect(self.accept)
        
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_button)
        buttons_layout.addWidget(self.ok_button)
        buttons_layout.addStretch()
        
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout)
        
    def browse_file(self):
        file_dialog = QFileDialog()
        file_path, _ = file_dialog.getOpenFileName(self, '选择标准库文件', '', 'Excel Files (*.xlsx *.xls);;All Files (*)')
        
        if file_path:
            self.file_path = file_path
            # 显示完整的文件路径
            self.file_path_edit.setText(file_path)
            # 设置成功选择文件后的样式，保留原有样式的同时修改文本颜色
            self.file_path_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #ddd;
                    border-radius: 4px;
                    padding: 5px 10px;
                    background-color: white;
                    font-size: 14px;
                    min-height: 25px;
                    text-align: left;
                    color: #28a745;
                    font-weight: bold;
                }
                QToolTip {
                    background-color: #ffffde;
                    color: black;
                    border: 1px solid #999;
                    padding: 3px;
                    opacity: 200;
                }
            """)
            
            # 设置工具提示，显示完整路径
            self.file_path_edit.setToolTip(file_path)
            
            # 确保光标位于末尾，以便在编辑框中看到文件名部分
            self.file_path_edit.setCursorPosition(len(file_path))
    
    def parse_excel_sheets(self):
        """Extract sheet names from the Excel file"""
        try:
            wb = openpyxl.load_workbook(self.file_path, read_only=True)
            self.sheet_names = wb.sheetnames
            return True
        except Exception as e:
            MessageDialog.error(self, '错误', f'解析Excel文件失败: {str(e)}')
            return False
    
    def accept(self):
        if not self.file_path:
            MessageDialog.warning(self, '警告', '请选择标准库文件')
            return
        
        # Parse the Excel file to get sheet names
        if not self.parse_excel_sheets():
            return
            
        super().accept()


class ConfirmDialog(QDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(400, 200)
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
            QPushButton#no_button {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
            }
            QPushButton#no_button:hover {
                background-color: #e9ecef;
            }
            QPushButton#no_button:pressed {
                background-color: #dee2e6;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 30, 20, 20)
        layout.setSpacing(20)
        
        # Message container - 无背景色的容器
        msg_container = QWidget()
        msg_container.setStyleSheet("background-color: transparent;")
        msg_container_layout = QVBoxLayout(msg_container)
        msg_container_layout.setContentsMargins(10, 10, 10, 10)
        
        # Message
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setAlignment(Qt.AlignCenter)
        msg_label.setStyleSheet("font-size: 15px; background-color: transparent;")
        msg_container_layout.addWidget(msg_label)
        
        layout.addWidget(msg_container)
        layout.addStretch()
        
        # Buttons
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(40, 0, 40, 10)
        buttons_layout.setSpacing(20)
        
        self.yes_button = QPushButton('是')
        self.no_button = QPushButton('否')
        self.no_button.setObjectName("no_button")
        
        self.yes_button.clicked.connect(self.accept)
        self.no_button.clicked.connect(self.reject)
        
        buttons_layout.addWidget(self.no_button)
        buttons_layout.addWidget(self.yes_button)
        
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout)


class MessageDialog(QDialog):
    def __init__(self, title, message, parent=None, icon_type="info"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(400, 200)
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
            }
            QLabel#icon_label {
                min-width: 48px;
                min-height: 48px;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # 消息区域容器 (图标 + 消息文本)
        msg_container = QWidget()
        msg_container.setStyleSheet("background-color: transparent;")
        msg_layout = QHBoxLayout(msg_container)
        msg_layout.setContentsMargins(10, 10, 10, 10)
        msg_layout.setSpacing(15)
        
        # 图标
        icon_label = QLabel()
        icon_label.setObjectName("icon_label")
        icon_label.setFixedSize(48, 48)
        # 根据消息类型设置不同图标
        icon_path = ""
        if icon_type == "success":
            icon_path = ":/icons/success.png"  # 成功图标路径
        elif icon_type == "warning":
            icon_path = ":/icons/warning.png"  # 警告图标路径
        elif icon_type == "error":
            icon_path = ":/icons/error.png"    # 错误图标路径
        else:  # 默认为信息图标
            icon_path = ":/icons/info.png"     # 信息图标路径
            
        # 如果没有资源文件，使用文本代替图标
        if not icon_path or icon_path.startswith(":"):
            if icon_type == "success":
                icon_label.setText("✓")
                icon_label.setStyleSheet("font-size: 30px; color: #28a745; font-weight: bold;")
            elif icon_type == "warning":
                icon_label.setText("⚠")
                icon_label.setStyleSheet("font-size: 30px; color: #ffc107; font-weight: bold;")
            elif icon_type == "error":
                icon_label.setText("✗")
                icon_label.setStyleSheet("font-size: 30px; color: #dc3545; font-weight: bold;")
            else:
                icon_label.setText("ℹ")
                icon_label.setStyleSheet("font-size: 30px; color: #17a2b8; font-weight: bold;")
        else:
            icon_label.setPixmap(icon_path)
            
        msg_layout.addWidget(icon_label)
        
        # 消息文本
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet("font-size: 15px;")
        msg_layout.addWidget(msg_label)
        
        layout.addWidget(msg_container)
        layout.addStretch()
        
        # 按钮区域
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(40, 0, 40, 10)
        
        # 添加确定按钮
        self.ok_button = QPushButton('确定')
        self.ok_button.clicked.connect(self.accept)
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.ok_button)
        buttons_layout.addStretch()
        
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout)
        
    @staticmethod
    def information(parent, title, message):
        """显示信息对话框"""
        dialog = MessageDialog(title, message, parent, "info")
        return dialog.exec_()
        
    @staticmethod
    def success(parent, title, message):
        """显示成功对话框"""
        dialog = MessageDialog(title, message, parent, "success")
        return dialog.exec_()
    
    @staticmethod
    def warning(parent, title, message):
        """显示警告对话框"""
        dialog = MessageDialog(title, message, parent, "warning")
        return dialog.exec_()
        
    @staticmethod
    def error(parent, title, message):
        """显示错误对话框"""
        dialog = MessageDialog(title, message, parent, "error")
        return dialog.exec_() 