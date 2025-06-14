from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont

from components.library_table import LibraryTableWidget


class LibraryPage(QWidget):
    """Page for displaying and managing library data."""
    
    addButtonClicked = pyqtSignal()
    downloadLibrary = pyqtSignal(int)
    deleteLibrary = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()
        
    def setup_ui(self):
        """Set up the UI elements for the library page."""
        # Set background style
        self.setStyleSheet("background-color: #f5f7fa;")
        
        # Create main layout
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(30, 30, 30, 30)
        
        # Create header section
        self.create_header()
        
        # Add spacing after header
        self.layout.addSpacing(20)
        
        # Create table
        self.table = LibraryTableWidget(self)
        self.table.downloadClicked.connect(self.on_download_clicked)
        self.table.deleteClicked.connect(self.on_delete_clicked)
        self.layout.addWidget(self.table)
        
        # Apply pagination style
        self.apply_pagination_style()
        
    def create_header(self):
        """Create the header section with title and add button."""
        header_layout = QHBoxLayout()
        
        # Add sub-title text
        sub_title = QLabel('当前系统内已有的标准库：')
        sub_title.setStyleSheet("font-size: 14px;")
        header_layout.addWidget(sub_title)
        
        # Add stretch to push button to the right
        header_layout.addStretch()
        
        # Add new library button
        self.add_button = QPushButton('新增标准库')
        self.add_button.setFixedSize(120, 32)
        self.add_button.setStyleSheet("""
            QPushButton {
                background-color: #4990e2;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 0px 15px;
                font-size: 13px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
        """)
        self.add_button.clicked.connect(self.on_add_button_clicked)
        
        header_layout.addWidget(self.add_button)
        self.layout.addLayout(header_layout)
        
    def apply_pagination_style(self):
        """Apply styling for the pagination controls."""
        self.setStyleSheet(self.styleSheet() + """
            QScrollBar:horizontal {
                border: none;
                background: transparent;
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
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: none;
            }
        """)
        
    def update_data(self, libraries):
        """Update the table with new data."""
        self.table.update_data(libraries)
        
    def on_add_button_clicked(self):
        """Handler for add button click."""
        self.addButtonClicked.emit()
        
    def on_download_clicked(self, row):
        """Handler for download button click."""
        self.downloadLibrary.emit(row)
        
    def on_delete_clicked(self, row):
        """Handler for delete button click."""
        self.deleteLibrary.emit(row) 