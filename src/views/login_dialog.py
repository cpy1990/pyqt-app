"""
登录对话框
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QPushButton, QMessageBox, QFrame)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QIcon
from ..utils.resource_manager import get_menu_icon_path


class LoginDialog(QDialog):
    """登录对话框"""
    
    loginSuccess = pyqtSignal(str)  # 登录成功信号，传递用户名
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('用户登录')
        self.setFixedSize(350, 300)  # 从270增加到300
        self.setWindowFlags(Qt.Dialog | Qt.WindowCloseButtonHint)
        self.setModal(True)
        
        # 设置图标
        icon_path = get_menu_icon_path('用户管理')
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        
        self.init_ui()
        
    def init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout()
        layout.setSpacing(25)  # 恢复到25，标题间距不变
        layout.setContentsMargins(30, 35, 30, 35)  # 恢复到35，边距不变
        
        # 标题
        title_label = QLabel('PONA分析系统')
        title_label.setAlignment(Qt.AlignCenter)
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setStyleSheet("color: #333333; margin-bottom: 15px;")  # 恢复到15px
        layout.addWidget(title_label)
        
        # 用户名输入
        username_layout = QVBoxLayout()
        username_layout.setSpacing(10)  # 保持10px
        username_label = QLabel('用户名')
        username_label.setFixedHeight(25)  # 设置固定高度确保文字显示完整
        username_label.setStyleSheet("""
            color: #333333; 
            font-size: 14px;
            padding: 2px 0px;
            margin: 0px;
        """)
        self.username_input = QLineEdit()
        self.username_input.setFixedHeight(35)
        self.username_input.setStyleSheet("""
            QLineEdit {
                padding: 8px 12px;
                border: 1px solid #cccccc;
                border-radius: 4px;
                font-size: 14px;
                background-color: white;
                color: #000000;
            }
            QLineEdit:focus {
                border-color: #4990e2;
                outline: none;
            }
        """)
        username_layout.addWidget(username_label)
        username_layout.addWidget(self.username_input)
        layout.addLayout(username_layout)
        
        # 在用户名和密码之间添加额外间距
        layout.addSpacing(20)  # 专门为用户名和密码之间添加20px间距
        
        # 密码输入
        password_layout = QVBoxLayout()
        password_layout.setSpacing(10)  # 保持10px
        password_label = QLabel('密码')
        password_label.setFixedHeight(25)  # 设置固定高度确保文字显示完整
        password_label.setStyleSheet("""
            color: #333333; 
            font-size: 14px;
            padding: 2px 0px;
            margin: 0px;
        """)
        self.password_input = QLineEdit()
        self.password_input.setFixedHeight(35)
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setStyleSheet("""
            QLineEdit {
                padding: 8px 12px;
                border: 1px solid #cccccc;
                border-radius: 4px;
                font-size: 14px;
                background-color: white;
                color: #000000;
            }
            QLineEdit:focus {
                border-color: #4990e2;
                outline: none;
            }
        """)
        password_layout.addWidget(password_label)
        password_layout.addWidget(self.password_input)
        layout.addLayout(password_layout)
        
        # 添加额外间距
        layout.addSpacing(10)  # 在按钮前添加额外间距
        
        # 按钮布局
        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)
        
        # 取消按钮
        self.cancel_button = QPushButton('取消')
        self.cancel_button.setFixedSize(80, 35)
        self.cancel_button.setStyleSheet("""
            QPushButton {
                background-color: #f5f5f5;
                color: #333333;
                border: 1px solid #cccccc;
                border-radius: 4px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #e8e8e8;
                border-color: #999999;
            }
            QPushButton:pressed {
                background-color: #d8d8d8;
            }
        """)
        self.cancel_button.clicked.connect(self.reject)
        
        # 登录按钮
        self.login_button = QPushButton('登录')
        self.login_button.setFixedSize(80, 35)
        self.login_button.setStyleSheet("""
            QPushButton {
                background-color: #4990e2;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
        """)
        self.login_button.clicked.connect(self.handle_login)
        self.login_button.setDefault(True)  # 设为默认按钮，可以用回车触发
        
        button_layout.addStretch()
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.login_button)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
        # 设置整体背景色
        self.setStyleSheet("""
            QDialog {
                background-color: #f8f9fa;
            }
        """)
        
        # 连接回车键事件
        self.username_input.returnPressed.connect(self.password_input.setFocus)
        self.password_input.returnPressed.connect(self.handle_login)
        
        # 设置初始焦点
        self.username_input.setFocus()
    
    def handle_login(self):
        """处理登录"""
        username = self.username_input.text().strip()
        password = self.password_input.text()
        
        if not username:
            QMessageBox.warning(self, '提示', '请输入用户名')
            self.username_input.setFocus()
            return
        
        if not password:
            QMessageBox.warning(self, '提示', '请输入密码')
            self.password_input.setFocus()
            return
        
        # 发送登录信号，让主窗口处理登录逻辑
        self.loginSuccess.emit(f"{username}:{password}")
    
    def show_error(self, message: str):
        """显示错误信息"""
        QMessageBox.critical(self, '登录失败', message)
        self.password_input.clear()
        self.password_input.setFocus()
    
    def show_success(self, message: str):
        """登录成功后直接关闭对话框，不显示确认框"""
        self.accept()