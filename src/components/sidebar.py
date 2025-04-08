from PyQt5.QtWidgets import QListWidget, QWidget, QVBoxLayout
from PyQt5.QtCore import Qt, pyqtSignal


class SidebarWidget(QWidget):
    """Widget for the sidebar navigation."""
    
    pageChanged = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(180)
        self.setup_ui()
        
    def setup_ui(self):
        """Set up the UI elements for the sidebar."""
        # Create layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Create and configure list widget
        self.list_widget = QListWidget(self)
        self.list_widget.addItem("导入标准库")
        self.list_widget.addItem("导入实验数据")
        self.list_widget.addItem("开始PONA分析")
        self.list_widget.addItem("报告管理")
        self.list_widget.setCurrentRow(0)
        self.list_widget.currentRowChanged.connect(self.on_row_changed)
        
        # Apply styling
        self.setStyleSheet("background-color: white;")
        self.list_widget.setStyleSheet("""
            QListWidget {
                background-color: white;
                border: none;
                font-size: 14px;
                outline: none;
                min-width: 180px;  /* Set minimum width instead of fixed width */
            }
            QListWidget::item {
                height: 50px;
                padding-left: 15px;
                border-bottom: 1px solid #eeeeee;
            }
            QListWidget::item:selected {
                background-color: #edf5ff;
                color: #4a86e8;
                font-weight: bold;
                border-left: 4px solid #4a86e8;
            }
            QListWidget::item:hover:!selected {
                background-color: #f6f9ff;
            }
        """)
        
        layout.addWidget(self.list_widget)
        
    def on_row_changed(self, index):
        """Handle row changes in the list widget."""
        self.pageChanged.emit(index)
        
    def select_page(self, index):
        """Select a specific page by index."""
        if 0 <= index < self.list_widget.count():
            self.list_widget.setCurrentRow(index) 