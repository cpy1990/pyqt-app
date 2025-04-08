import sys
from PyQt5.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QSplitter
from PyQt5.QtWidgets import QMenuBar, QMenu, QAction, QStatusBar
from PyQt5.QtCore import Qt

from src.components.sidebar import SidebarWidget
from src.components.library_page import LibraryPage
from src.components.placeholder_page import PlaceholderPage
from src.controllers.app_controller import AppController
from src.dialogs.settings_dialog import SettingsDialog
from src.utils.logger import get_logger

logger = get_logger(__name__)


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        
        # Create the controller
        self.controller = AppController()
        
        # Set up UI
        self.setup_ui()
        
        # Update library page with data
        self.update_library_data()
    
    def setup_ui(self):
        """Set up the UI elements for the main window."""
        # Set window properties
        self.setWindowTitle('标准库管理系统')
        self.setGeometry(100, 100, 1100, 600)
        self.setStyleSheet("background-color: #f5f7fa;")
        
        # Create menu bar
        self.setup_menu_bar()
        
        # Create status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("准备就绪")
        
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
        
        # Create pages
        self.library_page = LibraryPage()
        self.library_page.addButtonClicked.connect(self.on_add_library_clicked)
        self.library_page.downloadLibrary.connect(self.on_download_library)
        self.library_page.deleteLibrary.connect(self.on_delete_library)
        
        # Create placeholder pages
        self.experiment_page = PlaceholderPage("导入实验数据")
        self.analysis_page = PlaceholderPage("开始PONA分析")
        self.report_page = PlaceholderPage("报告管理")
        
        # Add pages to stacked widget
        self.stacked_widget.addWidget(self.library_page)
        self.stacked_widget.addWidget(self.experiment_page)
        self.stacked_widget.addWidget(self.analysis_page)
        self.stacked_widget.addWidget(self.report_page)
        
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
    
    def setup_menu_bar(self):
        """Set up the application menu bar."""
        menu_bar = QMenuBar()
        self.setMenuBar(menu_bar)
        
        # File menu
        file_menu = QMenu("文件(&F)", self)
        menu_bar.addMenu(file_menu)
        
        # Add file menu actions
        exit_action = QAction("退出(&Q)", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Tools menu
        tools_menu = QMenu("工具(&T)", self)
        menu_bar.addMenu(tools_menu)
        
        # Add tools menu actions
        settings_action = QAction("设置(&S)...", self)
        settings_action.triggered.connect(self.show_settings_dialog)
        tools_menu.addAction(settings_action)
        
        # Help menu
        help_menu = QMenu("帮助(&H)", self)
        menu_bar.addMenu(help_menu)
        
        # Add help menu actions
        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)
    
    def show_settings_dialog(self):
        """Show the settings dialog."""
        settings_dialog = SettingsDialog(self)
        settings_dialog.exec_()
    
    def show_about_dialog(self):
        """Show the about dialog."""
        from src.dialogs import MessageDialog
        MessageDialog.information(
            self,
            "关于",
            "标准库管理系统\n\n"
            "版本: 1.0.0\n\n"
            "该应用程序用于管理标准库文件。\n\n"
            "© 2023 KentWu@AweMinds"
        )
    
    def update_library_data(self):
        """Update the library page with current data."""
        self.library_page.update_data(self.controller.get_libraries())
    
    def on_page_changed(self, index):
        """Handle page changes from sidebar."""
        self.stacked_widget.setCurrentIndex(index)
    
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
        super().closeEvent(event) 