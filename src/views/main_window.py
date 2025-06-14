import sys
from PyQt5.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QSplitter, QMessageBox
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont

from components.sidebar import SidebarWidget
from components.library_page import LibraryPage
from components.placeholder_page import PlaceholderPage
from views.reports_management_page import ReportsManagementPage
from views.sample_import_view import SampleImportView
from views.reference_library_view import ReferenceLibraryView
from views.pona_analysis_view import PONAAnalysisView
from views.user_management_page import UserManagementPage
from views.login_dialog import LoginDialog

from controllers.app_controller import AppController
from utils.logger import get_logger
from models.user_model import UserManager

logger = get_logger(__name__)


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        
        # Create the controller
        self.controller = AppController()
        
        # Create user manager
        self.user_manager = UserManager()
        
        # Set up UI
        self.setup_ui()
        
        # Update library page with data
        self.update_library_data()
        
        # 不在初始化时显示窗口，而是先显示登录对话框
        self.login_successful = False
        self.show_login_dialog()
    
    def setup_ui(self):
        """Set up the UI elements for the main window."""
        # Set window properties
        self.setWindowTitle('PONA分析系统')
        self.setGeometry(100, 100, 1100, 600)
        self.setStyleSheet("background-color: #f5f7fa;")

        # Create central widget
        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Create a splitter for resizable sections
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(1)
        self.splitter.setStyleSheet("QSplitter::handle{background: #e0e0e0;}")

        # Create sidebar
        self.sidebar = SidebarWidget()
        self.sidebar.pageChanged.connect(self.on_page_changed)

        # Create stacked widget for pages
        self.stacked_widget = QStackedWidget()

        # Create pages - 用户管理页面现在是索引0
        self.user_management_page = UserManagementPage(self.user_manager)
        self.library_page = LibraryPage()
        self.reference_library_page = ReferenceLibraryView()
        self.sample_import_page = SampleImportView()
        self.pona_analysis_page = PONAAnalysisView()
        self.reports_page = ReportsManagementPage()

        # Connect library page signals
        self.library_page.addButtonClicked.connect(self.on_add_library_clicked)
        self.library_page.downloadLibrary.connect(self.on_download_library)
        self.library_page.deleteLibrary.connect(self.on_delete_library)

        # 连接样品导入页面的信号
        self.sample_import_page.startPONAAnalysisRequested.connect(self.on_start_pona_analysis)
        self.sample_import_page.sampleDeleted.connect(self.on_sample_deleted)

        # 连接参考峰校正库页面的信号
        self.reference_library_page.libraryDeleted.connect(self.on_reference_library_deleted)

        # 连接PONA分析页面的报告生成信号到报告管理页面
        self.pona_analysis_page.reportGenerated.connect(self.on_report_generated)

        # 连接用户管理页面的登出信号
        self.user_management_page.logoutRequested.connect(self.handle_logout)

        # Add pages to stacked widget - 调整索引顺序
        self.stacked_widget.addWidget(self.user_management_page)    # 索引 0: 用户管理
        self.stacked_widget.addWidget(self.library_page)           # 索引 1: 导入标准库
        self.stacked_widget.addWidget(self.reference_library_page) # 索引 2: 导入参考峰校正库
        self.stacked_widget.addWidget(self.sample_import_page)     # 索引 3: 导入样品数据
        self.stacked_widget.addWidget(self.pona_analysis_page)     # 索引 4: 开始PONA分析
        self.stacked_widget.addWidget(self.reports_page)           # 索引 5: 报告管理

        # Add widgets to splitter
        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(self.stacked_widget)
        self.splitter.setCollapsible(0, False)  # Prevent sidebar from being collapsed

        # Set initial splitter sizes (18% for sidebar, 82% for content)
        width = self.width()
        self.splitter.setSizes([int(width * 0.18), int(width * 0.82)])

        # Add splitter to main layout
        main_layout.addWidget(self.splitter)

        # Set central widget
        self.setCentralWidget(central_widget)

    def show_login_dialog(self):
        """显示登录对话框"""
        login_dialog = LoginDialog()  # 不传递parent，让对话框独立显示
        login_dialog.loginSuccess.connect(self.handle_login)

        # 显示登录对话框，如果用户取消登录，退出应用
        result = login_dialog.exec_()
        if result != login_dialog.Accepted or not self.login_successful:
            logger.info("用户取消登录或登录失败，退出应用")
            sys.exit(0)  # 直接退出应用

    def handle_login(self, login_data):
        """处理登录"""
        try:
            username, password = login_data.split(':', 1)
            success, message = self.user_manager.login(username, password)

            if success:
                # 登录成功
                self.login_successful = True
                self.sidebar.set_login_status(True)
                self.update_window_title()

                # 显示成功消息并关闭登录对话框
                sender = self.sender()
                if sender:
                    sender.show_success(message)

                logger.info(f"用户 {username} 登录成功")

                # 登录成功后显示主窗口
                self.show()

            else:
                # 登录失败
                self.login_successful = False
                sender = self.sender()
                
                # 检查是否是用户失效的情况
                if "用户已经失效" in message:
                    # 用户失效时，显示提示后直接退出应用
                    if sender:
                        sender.show_error(message)
                    logger.warning(f"用户 {username} 已失效，退出应用")
                    # 立即关闭登录对话框并退出应用
                    if sender:
                        sender.accept()  # 关闭登录对话框
                    sys.exit(0)
                else:
                    # 其他登录失败情况，继续显示登录对话框
                    if sender:
                        sender.show_error(message)
                    logger.warning(f"用户 {username} 登录失败: {message}")

        except Exception as e:
            logger.error(f"登录处理异常: {e}")
            self.login_successful = False
            sender = self.sender()
            if sender:
                sender.show_error("登录处理异常，请重试")

    def update_window_title(self):
        """更新窗口标题显示当前用户"""
        current_user = self.user_manager.get_current_user()
        if current_user:
            self.setWindowTitle(f'PONA分析系统 - {current_user.username} ({current_user.role})')
        else:
            self.setWindowTitle('PONA分析系统')

    def on_page_changed(self, index):
        """Handle page changes from sidebar."""
        # 如果未登录且不是用户管理页面，不允许切换
        if not self.user_manager.is_logged_in() and index != 0:
            return

        self.stacked_widget.setCurrentIndex(index)

        # 如果切换到报告管理页面，刷新数据
        if index == 5 and hasattr(self, 'reports_page'):  # 报告管理页面索引为5
            logger.info("切换到报告管理页面，刷新数据")
            self.reports_page.refresh_data()

    def update_library_data(self):
        """Update the library page with current data."""
        self.library_page.update_data(self.controller.get_libraries())

    def on_add_library_clicked(self):
        """Handle add library button click."""
        success, _, _ = self.controller.show_add_library_dialog(self)
        if success:
            self.update_library_data()

    def on_download_library(self, row):
        """Handle download library button click."""
        self.controller.download_library(row, self)

    def on_delete_library(self, row):
        """Handle delete library button click."""
        if self.controller.delete_library(row, self):
            self.update_library_data()
            # 通知PONA分析页面更新标准库数据
            if hasattr(self, 'pona_analysis_page'):
                self.pona_analysis_page.load_libraries()

    def on_start_pona_analysis(self, sample_id):
        """处理来自样品导入页面的PONA分析请求"""
        # 切换到PONA分析页面
        self.stacked_widget.setCurrentIndex(4)  # PONA分析页面索引为4
        self.sidebar.set_selected(4)  # 更新侧边栏选中状态

        # 预设选择对应的样品，确保获取最新数据
        QTimer.singleShot(50, lambda: self.pona_analysis_page.preset_sample(sample_id))

    def on_sample_deleted(self):
        """当样品被删除时更新PONA分析页面"""
        # 确保PONA分析页面重新加载样品数据
        if hasattr(self, 'pona_analysis_page'):
            self.pona_analysis_page.load_samples()

    def on_reference_library_deleted(self):
        """当参考峰校正库被删除时的处理"""
        # 这里可以添加相关的处理逻辑，比如通知其他页面更新
        pass

    def on_report_generated(self, report_info):
        """处理报告生成完成的信号

        Args:
            report_info: 包含报告信息的字典
                - sample_name: 样品名称
                - library_name: 标准库名称
                - reference_library_name: 参考峰标准库名称
                - report_files: 报告文件路径列表
        """
        logger.info(f"收到报告生成完成信号: {report_info}")

        if hasattr(self, 'reports_page') and report_info:
            logger.info("开始添加报告记录到报告管理页面")

            sample_name = report_info.get("sample_name", "未知样品")
            library_name = report_info.get("library_name", "未知标准库")
            reference_library_name = report_info.get("reference_library_name", "未知参考峰标准库")
            report_files = report_info.get("report_files", [])

            logger.info(f"报告信息 - 样品: {sample_name}, 标准库: {library_name}, 参考峰库: {reference_library_name}, 文件数: {len(report_files)}")

            self.reports_page.add_report_record(
                sample_name=sample_name,
                library_name=library_name,
                reference_library_name=reference_library_name,
                report_files=report_files
            )
            logger.info(f"已添加报告记录到报告管理页面: {sample_name}")

            # 如果当前显示的是报告管理页面，强制刷新界面
            if self.stacked_widget.currentIndex() == 5:  # 报告管理页面索引为5
                logger.info("当前显示报告管理页面，强制刷新界面")
                self.reports_page.refresh_data()
        else:
            if not hasattr(self, 'reports_page'):
                logger.error("主窗口没有reports_page属性")
            if not report_info:
                logger.error("报告信息为空")
            logger.warning("无法添加报告记录")

    def handle_logout(self):
        """处理用户登出"""
        logger.info("用户登出")

        # 清除登录状态
        self.user_manager.logout()
        self.login_successful = False
        self.sidebar.set_login_status(False)
        self.update_window_title()

        # 隐藏主窗口
        self.hide()

        # 使用定时器延迟显示登录对话框，避免段错误
        QTimer.singleShot(100, self.show_login_dialog)

    def resizeEvent(self, event):
        """Handle window resize event."""
        super().resizeEvent(event)

        # Only adjust the splitter proportions after resize is complete
        if event.spontaneous():
            # Calculate new sizes based on current width
            total_width = self.width()
            left_width = int(total_width * 0.18)
            right_width = total_width - left_width

            # Only set sizes if they've changed significantly
            current_sizes = self.splitter.sizes()
            if abs(current_sizes[0] - left_width) > 10:
                self.splitter.setSizes([left_width, right_width])

    def closeEvent(self, event):
        """Save data when application is closed."""
        logger.info("Application closing, saving data...")
        self.controller.save_data()

        # 用户登出
        if self.user_manager.is_logged_in():
            self.user_manager.logout()

        super().closeEvent(event)