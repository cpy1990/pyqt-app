"""
Add library dialog module.

This module provides a dialog for adding new library sheets from Excel files.
"""
import os
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                           QPushButton, QLineEdit, QFileDialog, QMessageBox)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QFont

try:
    import pandas as pd
except ImportError:
    pd = None

from src.utils.logger import get_logger

logger = get_logger(__name__)


class AddLibraryDialog(QDialog):
    """Dialog for adding a new library from an Excel file."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.file_path = ""
        self.sheet_names = []
        
        # 设置窗口属性
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint | Qt.MSWindowsFixedSizeDialogHint)
        self.setWindowModality(Qt.ApplicationModal)
        
        # 设置窗口标题和图标
        self.setWindowTitle("添加标准库")
        
        # Setup UI
        self.setup_ui()
    
    def setup_ui(self):
        """Set up the dialog UI."""
        # 设置窗口大小，高度适当增加以确保内容显示完整
        self.setFixedSize(600, 280)
        
        # 设置窗口样式
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f7;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
            }
            QLabel#titleLabel {
                font-size: 20px;
                font-weight: bold;
                color: #1d1d1f;
                margin-bottom: 10px;
            }
            QLabel#noteLabel {
                font-size: 13px;
                color: #666666;
                font-style: italic;
                padding-top: 5px;
            }
            QLineEdit {
                padding: 8px;
                border: 1px solid #d2d2d7;
                border-radius: 4px;
                background-color: white;
                font-size: 14px;
            }
            QLineEdit:disabled {
                background-color: #f5f5f7;
                color: #86868b;
            }
            QPushButton {
                min-height: 24px;
                padding: 4px 15px;
                border-radius: 4px;
                font-size: 13px;
            }
            QPushButton#browse {
                background-color: #e8e8ed;
                border: 1px solid #d2d2d7;
                color: #1d1d1f;
            }
            QPushButton#browse:hover {
                background-color: #dedee3;
            }
            QPushButton#browse:pressed {
                background-color: #d1d1d6;
            }
            QPushButton#cancel {
                background-color: #e8e8ed;
                border: 1px solid #d2d2d7;
                color: #1d1d1f;
            }
            QPushButton#cancel:hover {
                background-color: #dedee3;
            }
            QPushButton#cancel:pressed {
                background-color: #d1d1d6;
            }
            QPushButton#ok {
                background-color: #0071e3;
                color: white;
                border: none;
            }
            QPushButton#ok:hover {
                background-color: #0077ed;
            }
            QPushButton#ok:pressed {
                background-color: #0068d1;
            }
            QPushButton#ok:disabled {
                background-color: #a0c0e8;
                color: rgba(255, 255, 255, 0.8);
            }
        """)
        
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(20)
        
        # Title
        title_label = QLabel("添加新的标准库")
        title_label.setObjectName("titleLabel")
        main_layout.addWidget(title_label)
        
        # File selection
        file_layout = QVBoxLayout()
        file_layout.setSpacing(8)
        
        file_label = QLabel("选择Excel文件:")
        file_layout.addWidget(file_label)
        
        file_input_layout = QHBoxLayout()
        file_input_layout.setSpacing(10)
        
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        self.file_path_edit.setPlaceholderText("请选择Excel文件...")
        
        browse_button = QPushButton("浏览...")
        browse_button.setObjectName("browse")
        browse_button.setFixedWidth(80)
        browse_button.clicked.connect(self.browse_file)
        
        file_input_layout.addWidget(self.file_path_edit)
        file_input_layout.addWidget(browse_button)
        file_layout.addLayout(file_input_layout)
        
        main_layout.addLayout(file_layout)
        
        # Note
        note_label = QLabel("注意: 系统将自动导入Excel文件中的所有sheet作为标准库。")
        note_label.setObjectName("noteLabel")
        main_layout.addWidget(note_label)
        
        # Add spacer
        main_layout.addStretch()
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)
        button_layout.addStretch()
        
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setObjectName("cancel")
        self.cancel_button.setFixedSize(80, 30)
        self.cancel_button.clicked.connect(self.reject)
        
        self.ok_button = QPushButton("确定")
        self.ok_button.setObjectName("ok")
        self.ok_button.setFixedSize(80, 30)
        self.ok_button.setEnabled(False)
        self.ok_button.clicked.connect(self.validate_and_accept)
        
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.ok_button)
        
        main_layout.addLayout(button_layout)
    
    def browse_file(self):
        """Open file dialog to select an Excel file."""
        options = QFileDialog.Options()
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "选择Excel文件", 
            "", 
            "Excel Files (*.xlsx *.xls);;All Files (*)", 
            options=options
        )
        
        if file_path:
            self.file_path = file_path
            self.file_path_edit.setText(file_path)
            
            # 尝试读取Excel文件中的sheet
            try:
                if pd is None:
                    raise ImportError("未安装pandas库。请安装pandas以使用Excel导入功能。")
                    
                self.sheet_names = self.get_excel_sheets(file_path)
                if not self.sheet_names:
                    QMessageBox.warning(self, "警告", "所选Excel文件中没有可用的sheet！")
                    self.ok_button.setEnabled(False)
                else:
                    sheet_count = len(self.sheet_names)
                    logger.info(f"Found {sheet_count} sheets in {file_path}")
                    self.ok_button.setEnabled(True)
            except ImportError as e:
                logger.error(f"Import error: {e}")
                QMessageBox.critical(self, "错误", str(e))
                self.ok_button.setEnabled(False)
            except Exception as e:
                logger.error(f"Error reading Excel file: {e}")
                QMessageBox.critical(self, "错误", f"无法读取Excel文件: {str(e)}")
                self.ok_button.setEnabled(False)
    
    def get_excel_sheets(self, file_path):
        """Get all sheet names from an Excel file."""
        try:
            # 使用pandas读取Excel文件的所有sheet
            xlsx = pd.ExcelFile(file_path)
            return xlsx.sheet_names
        except Exception as e:
            logger.error(f"Error reading Excel file sheets: {e}")
            raise
    
    def validate_and_accept(self):
        """Validate inputs and accept the dialog."""
        if not self.file_path:
            QMessageBox.warning(self, "警告", "请选择Excel文件！")
            return
        
        if not os.path.exists(self.file_path):
            QMessageBox.warning(self, "警告", "所选文件不存在！")
            return
        
        if not self.sheet_names:
            QMessageBox.warning(self, "警告", "所选Excel文件中没有可用的sheet！")
            return
        
        self.accept() 