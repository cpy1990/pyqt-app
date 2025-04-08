from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont


class PlaceholderPage(QWidget):
    """Placeholder page for functionality that's under development."""
    
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.title = title
        self.setup_ui()
        
    def setup_ui(self):
        """Set up the UI elements for the placeholder page."""
        # Set background style
        self.setStyleSheet("background-color: #f5f7fa;")
        
        # Create main layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Add header
        header = QLabel(self.title)
        header.setFont(QFont('Arial', 16, QFont.Bold))
        layout.addWidget(header)
        
        # Add spacing
        layout.addSpacing(20)
        
        # Create content area with border
        content_area = QWidget()
        content_area.setStyleSheet("""
            background-color: white;
            border: 1px solid #e0e0e0;
            border-radius: 5px;
        """)
        
        # Create content layout
        content_layout = QVBoxLayout(content_area)
        
        # Add placeholder text
        placeholder = QLabel(f"{self.title}功能正在开发中...")
        placeholder.setAlignment(Qt.AlignCenter)
        placeholder.setStyleSheet("font-size: 16px; color: #888; padding: 40px;")
        content_layout.addWidget(placeholder)
        
        # Add content area to main layout
        layout.addWidget(content_area)
        layout.addStretch() 