"""
登录对话框
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QPushButton, QMessageBox, QFrame)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QIcon, QPixmap, QPainter
from utils.resource_manager import get_menu_icon_path
import os


class HighDPILogoLabel(QLabel):
    """优化高DPI显示的Logo标签"""
    
    def __init__(self, png_path, max_width=420, max_height=90, parent=None):
        super().__init__(parent)
        self.original_pixmap = None
        self.max_width = max_width
        self.max_height = max_height
        self.load_png(png_path)
        
    def load_png(self, png_path):
        """加载PNG文件"""
        if os.path.exists(png_path):
            self.original_pixmap = QPixmap(png_path)
            if not self.original_pixmap.isNull():
                self.setFixedSize(self.max_width, self.max_height)
                self.setAlignment(Qt.AlignCenter)
            else:
                self.setText("PONA Logo")
                self.setStyleSheet("color: #666666; font-size: 14px;")
        else:
            self.setText("PONA Logo")
            self.setStyleSheet("color: #666666; font-size: 14px;")
    
    def paintEvent(self, event):
        """自定义绘制事件以获得最佳高DPI渲染效果"""
        if self.original_pixmap and not self.original_pixmap.isNull():
            painter = QPainter(self)
            
            # 启用所有高质量渲染选项
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            painter.setRenderHint(QPainter.HighQualityAntialiasing, True)
            
            # 获取当前设备的像素比率
            device_pixel_ratio = self.devicePixelRatio()
            
            # 计算目标尺寸（考虑设备像素比率）
            widget_rect = self.rect()
            target_width = widget_rect.width()
            target_height = widget_rect.height()
            
            # 计算实际渲染尺寸
            actual_width = int(target_width * device_pixel_ratio)
            actual_height = int(target_height * device_pixel_ratio)
            
            # 缩放原始像素图到实际尺寸
            scaled_pixmap = self.original_pixmap.scaled(
                actual_width, actual_height,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            
            # 设置设备像素比率
            scaled_pixmap.setDevicePixelRatio(device_pixel_ratio)
            
            # 计算居中位置
            pixmap_size = scaled_pixmap.size() / device_pixel_ratio
            x = (widget_rect.width() - pixmap_size.width()) / 2
            y = (widget_rect.height() - pixmap_size.height()) / 2
            
            # 绘制像素图
            painter.drawPixmap(int(x), int(y), scaled_pixmap)
            
        else:
            # 如果没有有效的PNG，调用父类的绘制方法显示文本
            super().paintEvent(event)


class LoginDialog(QDialog):
    """登录对话框"""
    
    loginSuccess = pyqtSignal(str)  # 登录成功信号，传递用户名
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('用户登录')
        self.setFixedSize(500, 580)  # 进一步增加窗口高度到580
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
        layout.setSpacing(25)  # 增加整体间距从20到25
        layout.setContentsMargins(40, 35, 40, 40)  # 增加上下边距
        
        # Logo显示 - 使用优化的高DPI Logo标签
        logo_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                'resources', 'icons', 'login_logo.png')
        
        logo_label = HighDPILogoLabel(logo_path, max_width=420, max_height=90)
        
        # 创建logo容器以居中显示
        logo_container = QHBoxLayout()
        logo_container.addStretch()
        logo_container.addWidget(logo_label)
        logo_container.addStretch()
        layout.addLayout(logo_container)
        
        # 标题区域 - 使用专门的容器确保不被遮挡
        title_container = QVBoxLayout()
        title_container.setSpacing(0)
        title_container.setContentsMargins(0, 25, 0, 25)  # 上下各留25像素
        
        title_label = QLabel('PONA分析系统')
        title_label.setAlignment(Qt.AlignCenter)
        title_font = QFont()
        title_font.setPointSize(30)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setMinimumHeight(50)  # 最小高度50像素
        title_label.setStyleSheet("""
            QLabel {
                color: #333333;
                background-color: transparent;
                border: none;
                qproperty-alignment: AlignCenter;
            }
        """)
        
        title_container.addWidget(title_label)
        layout.addLayout(title_container)
        
        # 用户名输入
        username_layout = QVBoxLayout()
        username_layout.setSpacing(10)
        username_label = QLabel('用户名')
        username_label.setFixedHeight(25)
        username_label.setStyleSheet("""
            color: #333333; 
            font-size: 14px;
            padding: 2px 0px;
            margin: 0px;
        """)
        self.username_input = QLineEdit()
        self.username_input.setFixedHeight(40)  # 稍微增加输入框高度
        self.username_input.setStyleSheet("""
            QLineEdit {
                padding: 10px 12px;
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
        layout.addSpacing(15)
        
        # 密码输入
        password_layout = QVBoxLayout()
        password_layout.setSpacing(10)
        password_label = QLabel('密码')
        password_label.setFixedHeight(25)
        password_label.setStyleSheet("""
            color: #333333; 
            font-size: 14px;
            padding: 2px 0px;
            margin: 0px;
        """)
        self.password_input = QLineEdit()
        self.password_input.setFixedHeight(40)  # 稍微增加输入框高度
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setStyleSheet("""
            QLineEdit {
                padding: 10px 12px;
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
        layout.addSpacing(20)
        
        # 按钮布局
        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)
        
        # 取消按钮
        self.cancel_button = QPushButton('取消')
        self.cancel_button.setFixedSize(90, 40)  # 稍微增加按钮大小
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
        self.login_button.setFixedSize(90, 40)  # 稍微增加按钮大小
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
        self.login_button.setDefault(True)
        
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