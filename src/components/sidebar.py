from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton
from PyQt5.QtCore import pyqtSignal


class SidebarWidget(QWidget):
    """Sidebar navigation widget."""
    
    # Signal emitted when page selection changes
    pageChanged = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
    
    def init_ui(self):
        """Initialize the UI."""
        # Set up layout
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Create navigation buttons
        self.buttons = [
            self.create_nav_button("导入标准库", 0),
            self.create_nav_button("导入参考峰校正库", 1),
            self.create_nav_button("导入样品数据", 2),
            self.create_nav_button("开始PONA分析", 3),
            self.create_nav_button("报告管理", 4),
        ]

        # Add buttons to layout
        for button in self.buttons:
            layout.addWidget(button)
        
        # Add stretch to push buttons to top
        layout.addStretch()
        
        # Set widget properties
        self.setLayout(layout)
        self.setFixedWidth(200)
        self.setStyleSheet("""
            QWidget {
                background-color: white;
                border-right: 1px solid #e0e0e0;
            }
        """)
        
        # Set initial selection
        self.set_selected(0)
    
    def create_nav_button(self, text, index):
        """Create a navigation button."""
        button = QPushButton(text)
        button.setFixedHeight(50)
        button.clicked.connect(lambda: self.on_button_clicked(index))
        button.setStyleSheet("""
            QPushButton {
                border: none;
                border-left: 4px solid transparent;
                text-align: left;
                padding-left: 20px;
                background: transparent;
                color: #666;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #f5f7fa;
                color: #333;
            }
            QPushButton[selected="true"] {
                background-color: #f0f7ff;
                border-left-color: #4990e2;
                color: #4990e2;
            }
        """)
        return button
    
    def set_selected(self, index):
        """Set the selected button."""
        for i, button in enumerate(self.buttons):
            button.setProperty("selected", i == index)
            button.style().unpolish(button)
            button.style().polish(button)
    
    def on_button_clicked(self, index):
        """Handle button clicks."""
        self.set_selected(index)
        self.pageChanged.emit(index) 