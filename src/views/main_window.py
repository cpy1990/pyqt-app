import sys
from PyQt5.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QSplitter
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont

from components.sidebar import SidebarWidget
from components.library_page import LibraryPage
from components.placeholder_page import PlaceholderPage
from views.sample_import_view import SampleImportView
from views.reference_library_view import ReferenceLibraryView
from views.pona_analysis_view import PONAAnalysisView

from controllers.app_controller import AppController
from utils.logger import get_logger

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
        self.sample_import_page = SampleImportView()
        self.reference_library_page = ReferenceLibraryView()
        self.pona_analysis_page = PONAAnalysisView()
        self.reports_page = PlaceholderPage("报告管理")

        # Connect library page signals
        self.library_page.addButtonClicked.connect(self.on_add_library_clicked)
        self.library_page.downloadLibrary.connect(self.on_download_library)
        self.library_page.deleteLibrary.connect(self.on_delete_library)
        
        # 连接样品导入页面的信号
        self.sample_import_page.startPONAAnalysisRequested.connect(self.on_start_pona_analysis)
        self.sample_import_page.sampleDeleted.connect(self.on_sample_deleted)
        
        # 连接参考峰校正库页面的信号
        self.reference_library_page.libraryDeleted.connect(self.on_reference_library_deleted)
        
        # Add pages to stacked widget
        self.stacked_widget.addWidget(self.library_page)           # 索引 0: 导入标准库
        self.stacked_widget.addWidget(self.reference_library_page) # 索引 1: 导入参考峰校正库  
        self.stacked_widget.addWidget(self.sample_import_page)     # 索引 2: 导入样品数据
        self.stacked_widget.addWidget(self.pona_analysis_page)     # 索引 3: 开始PONA分析
        self.stacked_widget.addWidget(self.reports_page)           # 索引 4: 报告管理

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
    
    def on_page_changed(self, index):
        """Handle page changes from sidebar."""
        self.stacked_widget.setCurrentIndex(index)
    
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
        self.stacked_widget.setCurrentIndex(3)  # PONA分析页面索引为3
        self.sidebar.set_selected(3)  # 更新侧边栏选中状态
        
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