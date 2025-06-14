"""
用户管理页面
"""
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QTableWidget, QTableWidgetItem, QPushButton, 
                             QHeaderView, QMessageBox, QDialog, QLineEdit,
                             QComboBox, QSpinBox, QCheckBox, QFrame, QGroupBox)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QIcon, QShowEvent
from datetime import datetime
from ..models.user_model import UserManager
from ..utils.resource_manager import get_menu_icon_path
from ..utils.logger import get_logger

logger = get_logger(__name__)


class AddUserDialog(QDialog):
    """添加用户对话框"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('添加用户')
        self.setFixedSize(400, 350)
        self.setModal(True)
        self.init_ui()
    
    def init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 用户名
        username_layout = QHBoxLayout()
        username_layout.addWidget(QLabel('用户名:'))
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText('请输入用户名')
        username_layout.addWidget(self.username_input)
        layout.addLayout(username_layout)
        
        # 密码
        password_layout = QHBoxLayout()
        password_layout.addWidget(QLabel('密码:'))
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText('请输入密码')
        password_layout.addWidget(self.password_input)
        layout.addLayout(password_layout)
        
        # 角色
        role_layout = QHBoxLayout()
        role_layout.addWidget(QLabel('角色:'))
        self.role_combo = QComboBox()
        self.role_combo.addItems(['operator', 'admin'])
        role_layout.addWidget(self.role_combo)
        layout.addLayout(role_layout)
        
        # 有效期
        validity_layout = QHBoxLayout()
        validity_layout.addWidget(QLabel('有效期(月):'))
        self.validity_spin = QSpinBox()
        self.validity_spin.setRange(1, 24)
        self.validity_spin.setValue(4)
        validity_layout.addWidget(self.validity_spin)
        layout.addLayout(validity_layout)
        
        # 按钮
        button_layout = QHBoxLayout()
        self.cancel_button = QPushButton('取消')
        self.ok_button = QPushButton('确定')
        self.cancel_button.clicked.connect(self.reject)
        self.ok_button.clicked.connect(self.accept)
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.ok_button)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def get_user_data(self):
        """获取用户数据"""
        return {
            'username': self.username_input.text().strip(),
            'password': self.password_input.text(),
            'role': self.role_combo.currentText(),
            'valid_months': self.validity_spin.value()
        }


class EditUserDialog(QDialog):
    """编辑用户对话框"""
    
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle(f'编辑用户 - {user.username}')
        self.setFixedSize(400, 400)
        self.setModal(True)
        self.init_ui()
        self.load_user_data()
    
    def init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 用户名（只读）
        username_layout = QHBoxLayout()
        username_layout.addWidget(QLabel('用户名:'))
        self.username_label = QLabel()
        self.username_label.setStyleSheet("font-weight: bold; color: #2c3e50;")
        username_layout.addWidget(self.username_label)
        layout.addLayout(username_layout)
        
        # 新密码
        password_layout = QHBoxLayout()
        password_layout.addWidget(QLabel('新密码:'))
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText('留空则不修改密码')
        password_layout.addWidget(self.password_input)
        layout.addLayout(password_layout)
        
        # 角色
        role_layout = QHBoxLayout()
        role_layout.addWidget(QLabel('角色:'))
        self.role_combo = QComboBox()
        self.role_combo.addItems(['operator', 'admin'])
        role_layout.addWidget(self.role_combo)
        layout.addLayout(role_layout)
        
        # 有效期
        validity_layout = QHBoxLayout()
        validity_layout.addWidget(QLabel('有效期(月):'))
        self.validity_spin = QSpinBox()
        self.validity_spin.setRange(1, 24)
        validity_layout.addWidget(self.validity_spin)
        layout.addLayout(validity_layout)
        
        # 状态
        self.active_checkbox = QCheckBox('账号激活')
        layout.addWidget(self.active_checkbox)
        
        # 按钮
        button_layout = QHBoxLayout()
        self.cancel_button = QPushButton('取消')
        self.ok_button = QPushButton('确定')
        self.cancel_button.clicked.connect(self.reject)
        self.ok_button.clicked.connect(self.accept)
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.ok_button)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def load_user_data(self):
        """加载用户数据"""
        self.username_label.setText(self.user.username)
        self.role_combo.setCurrentText(self.user.role)
        self.validity_spin.setValue(self.user.valid_months)
        self.active_checkbox.setChecked(self.user.is_active)
    
    def get_user_data(self):
        """获取用户数据"""
        data = {
            'role': self.role_combo.currentText(),
            'valid_months': self.validity_spin.value(),
            'is_active': self.active_checkbox.isChecked()
        }
        
        # 只有输入了新密码才更新
        if self.password_input.text().strip():
            data['password'] = self.password_input.text()
        
        return data


class UserManagementPage(QWidget):
    """用户管理页面"""
    
    # 添加登出信号
    logoutRequested = pyqtSignal()
    
    def __init__(self, user_manager: UserManager, parent=None):
        super().__init__(parent)
        self.user_manager = user_manager
        self.init_ui()
        # 不在初始化时刷新数据，等用户登录后再刷新
        # self.refresh_data()
    
    def init_ui(self):
        """初始化UI"""
        # Create main layout
        layout = QVBoxLayout()
        layout.setContentsMargins(30, 30, 30, 30)  # 与样品导入页面一致的边距
        layout.setSpacing(20)
        
        # Create header section
        header_layout = QHBoxLayout()
        
        # Add title label
        title_label = QLabel("用户管理")
        title_label.setStyleSheet("color: #333333; font-size: 14px;")  # 与样品导入页面一致的样式
        header_layout.addWidget(title_label)
        
        # Add stretch to push button to right
        header_layout.addStretch()
        
        # Create logout button (替换原来的添加用户按钮)
        logout_btn = QPushButton("登出")
        logout_btn.setFixedSize(120, 32)  # 与样品导入页面一致的按钮大小
        logout_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 0px 15px;
                font-size: 13px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #e53935;
            }
            QPushButton:pressed {
                background-color: #d32f2f;
            }
        """)
        header_layout.addWidget(logout_btn)
        
        layout.addLayout(header_layout)
        
        # Create table
        self.table = QTableWidget()
        self.table.setColumnCount(4)  # 减少到4列
        self.table.setHorizontalHeaderLabels([
            '用户名', '角色', '首次登录时间', '状态'
        ])
        
        # Set table properties - 参考样品导入页面的设置
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)  # 用户名
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)  # 角色
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)  # 首次登录时间
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)  # 状态
        
        self.table.setColumnWidth(0, 120)  # 用户名
        self.table.setColumnWidth(1, 120)   # 角色 - 增加宽度以显示完整信息
        self.table.setColumnWidth(3, 80)   # 状态
        
        # Remove grid lines and set row height - 参考样品导入页面
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(70)  # 设置行高
        self.table.verticalHeader().setVisible(False)  # 隐藏行号
        
        # Set selection behavior
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        
        # Apply styles - 参考样品导入页面的样式
        self.apply_styles()
        self.setup_scrollbars()
        
        layout.addWidget(self.table)
        self.setLayout(layout)
        
        # Connect signals
        logout_btn.clicked.connect(self.handle_logout)
    
    def apply_styles(self):
        """Apply CSS styles to the table and headers - 参考样品导入页面"""
        # Style the horizontal header
        self.table.horizontalHeader().setStyleSheet("""
            QHeaderView::section:horizontal {
                background-color: #f5f7fa;
                padding: 18px 12px;
                border: none;
                border-bottom: 1px solid #dddddd;
                font-weight: 500;
                color: #666;
                font-size: 14px;
            }
            QHeaderView::section:horizontal:first {
                font-weight: bold;
            }
        """)
        
        # Style the table
        self.table.setStyleSheet("""
            QTableWidget {
                border: none;
                background-color: #f5f7fa;
                selection-background-color: #f5f7fa;
                gridline-color: transparent;
                color: #333;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 18px 12px;
                border-bottom: 1px solid #eeeeee;
            }
            QTableWidget::item:selected {
                background-color: #f5f7fa;
                color: #333;
            }
        """)
        
        # Set widget background
        self.setStyleSheet("background-color: #f5f7fa;")
    
    def setup_scrollbars(self):
        """Configure scrollbar behavior and appearance - 参考样品导入页面"""
        # Ensure scrollbar doesn't extend to the header
        self.table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)

        # Adjust scrollbar position
        self.table.verticalScrollBar().setStyleSheet("""
            QScrollBar:vertical {
                border: none;
                background-color: transparent;
                width: 8px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background-color: #c0c0c0;
                min-height: 30px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #a0a0a0;
            }
            QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)

        # Style the horizontal scrollbar to match vertical scrollbar
        self.table.horizontalScrollBar().setStyleSheet("""
            QScrollBar:horizontal {
                border: none;
                background-color: transparent;
                height: 8px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background-color: #c0c0c0;
                min-width: 30px;
                border-radius: 4px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #a0a0a0;
            }
            QScrollBar::sub-line:horizontal, QScrollBar::add-line:horizontal {
                width: 0px;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: none;
            }
        """)
    
    def refresh_data(self):
        """刷新用户数据 - 只显示当前登录用户"""
        try:
            current_user = self.user_manager.get_current_user()
            
            if not current_user:
                logger.warning("没有当前登录用户")
                self.table.setRowCount(0)
                return
            
            logger.info(f"显示当前登录用户信息: {current_user.username}")
            
            # 只显示一行数据（当前用户）
            self.table.setRowCount(1)
            
            # 用户名
            username_text = current_user.username
            username_item = QTableWidgetItem(username_text)
            username_item.setTextAlignment(Qt.AlignCenter)
            username_item.setFlags(username_item.flags() & ~Qt.ItemIsEditable)
            
            # # 设置当前用户的特殊样式
            # font = username_item.font()
            # font.setBold(True)
            # username_item.setFont(font)
            # username_item.setForeground(Qt.blue)
            
            self.table.setItem(0, 0, username_item)
            
            # 角色
            role_item = QTableWidgetItem(current_user.role)
            role_item.setTextAlignment(Qt.AlignCenter)
            role_item.setFlags(role_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(0, 1, role_item)
            
            # 首次登录时间
            first_login = '未登录'
            if current_user.first_login_at:
                first_login = datetime.fromisoformat(current_user.first_login_at).strftime('%Y-%m-%d %H:%M')
            first_login_item = QTableWidgetItem(first_login)
            first_login_item.setTextAlignment(Qt.AlignCenter)
            first_login_item.setFlags(first_login_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(0, 2, first_login_item)
            
            # 状态
            status = '正常' if current_user.is_valid() else '已失效'
            status_item = QTableWidgetItem(status)
            status_item.setTextAlignment(Qt.AlignCenter)
            status_item.setFlags(status_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(0, 3, status_item)
            
            # Set row height
            self.table.setRowHeight(0, 70)
            
            logger.info(f"显示用户信息: {current_user.username}, 角色: {current_user.role}, 状态: {status}")
                
        except Exception as e:
            logger.error(f"刷新用户数据时出错: {e}")
            import traceback
            traceback.print_exc()
    
    def handle_logout(self):
        """处理登出"""
        reply = QMessageBox.question(
            self, '确认登出', 
            '确定要登出当前用户吗？\n登出后将返回登录界面。',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # 发出登出信号，让主窗口处理登出逻辑
            self.logoutRequested.emit()
    
    def showEvent(self, event):
        """页面显示时自动刷新数据"""
        super().showEvent(event)
        self.refresh_data()
    
    def apply_styles(self):
        """Apply CSS styles to the table and headers - 参考样品导入页面"""
        # Style the horizontal header
        self.table.horizontalHeader().setStyleSheet("""
            QHeaderView::section:horizontal {
                background-color: #f5f7fa;
                padding: 18px 12px;
                border: none;
                border-bottom: 1px solid #dddddd;
                font-weight: 500;
                color: #666;
                font-size: 14px;
            }
            QHeaderView::section:horizontal:first {
                font-weight: bold;
            }
        """)
        
        # Style the table
        self.table.setStyleSheet("""
            QTableWidget {
                border: none;
                background-color: #f5f7fa;
                selection-background-color: #f5f7fa;
                gridline-color: transparent;
                color: #333;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 18px 12px;
                border-bottom: 1px solid #eeeeee;
            }
            QTableWidget::item:selected {
                background-color: #f5f7fa;
                color: #333;
            }
        """)
        
        # Set widget background
        self.setStyleSheet("background-color: #f5f7fa;")
    
    def setup_scrollbars(self):
        """Configure scrollbar behavior and appearance - 参考样品导入页面"""
        # Ensure scrollbar doesn't extend to the header
        self.table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)

        # Adjust scrollbar position
        self.table.verticalScrollBar().setStyleSheet("""
            QScrollBar:vertical {
                border: none;
                background-color: transparent;
                width: 8px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background-color: #c0c0c0;
                min-height: 30px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #a0a0a0;
            }
            QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)

        # Style the horizontal scrollbar to match vertical scrollbar
        self.table.horizontalScrollBar().setStyleSheet("""
            QScrollBar:horizontal {
                border: none;
                background-color: transparent;
                height: 8px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background-color: #c0c0c0;
                min-width: 30px;
                border-radius: 4px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #a0a0a0;
            }
            QScrollBar::sub-line:horizontal, QScrollBar::add-line:horizontal {
                width: 0px;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: none;
            }
        """) 