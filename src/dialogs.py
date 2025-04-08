from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                            QPushButton, QLineEdit, QFileDialog, QMessageBox)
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
        self.setFixedSize(400, 200)
        
        layout = QVBoxLayout()
        
        # File selection
        file_layout = QHBoxLayout()
        file_label = QLabel('选择文件:')
        self.file_path_label = QLabel('未选择文件')
        browse_button = QPushButton('浏览...')
        browse_button.clicked.connect(self.browse_file)
        file_layout.addWidget(file_label)
        file_layout.addWidget(self.file_path_label)
        file_layout.addWidget(browse_button)
        layout.addLayout(file_layout)
        
        # Buttons
        buttons_layout = QHBoxLayout()
        self.ok_button = QPushButton('确定')
        self.cancel_button = QPushButton('取消')
        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        buttons_layout.addWidget(self.ok_button)
        buttons_layout.addWidget(self.cancel_button)
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout)
        
    def browse_file(self):
        file_dialog = QFileDialog()
        file_path, _ = file_dialog.getOpenFileName(self, '选择标准库文件', '', 'Excel Files (*.xlsx *.xls);;All Files (*)')
        
        if file_path:
            self.file_path = file_path
            # Display only the filename
            self.file_path_label.setText(os.path.basename(file_path))
    
    def parse_excel_sheets(self):
        """Extract sheet names from the Excel file"""
        try:
            wb = openpyxl.load_workbook(self.file_path, read_only=True)
            self.sheet_names = wb.sheetnames
            return True
        except Exception as e:
            QMessageBox.critical(self, '错误', f'解析Excel文件失败: {str(e)}')
            return False
    
    def accept(self):
        if not self.file_path:
            QMessageBox.warning(self, '警告', '请选择标准库文件')
            return
        
        # Parse the Excel file to get sheet names
        if not self.parse_excel_sheets():
            return
            
        super().accept()


class ConfirmDialog(QDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(300, 150)
        
        layout = QVBoxLayout()
        
        # Message
        msg_label = QLabel(message)
        msg_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(msg_label)
        
        # Buttons
        buttons_layout = QHBoxLayout()
        self.yes_button = QPushButton('是')
        self.no_button = QPushButton('否')
        self.yes_button.clicked.connect(self.accept)
        self.no_button.clicked.connect(self.reject)
        buttons_layout.addWidget(self.yes_button)
        buttons_layout.addWidget(self.no_button)
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout) 