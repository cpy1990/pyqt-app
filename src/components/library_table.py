from PyQt5.QtWidgets import (QTableWidget, QTableWidgetItem, QHeaderView, 
                           QWidget, QVBoxLayout, QHBoxLayout, QPushButton)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QColor

class LibraryTableWidget(QTableWidget):
    """TableWidget specifically for displaying library data."""
    
    downloadClicked = pyqtSignal(int)
    deleteClicked = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_table()
        self.setup_scrollbars()
        self.apply_styles()
        
    def setup_table(self):
        """Setup table basic properties."""
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(['序号', '名称', '导入日期', '操作'])
        
        # Configure column behavior
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.setColumnWidth(0, 60)  # Set narrow width for count column
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.setColumnWidth(3, 250)  # Set a fixed width for operation column
        
        # Improve header appearance
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionsClickable(False)
        self.horizontalHeader().setHighlightSections(False)
        
        # Other table properties
        self.setEditTriggers(QTableWidget.NoEditTriggers)  # Make table read-only
        self.verticalHeader().setVisible(False)  # Hide row numbers
        self.setAlternatingRowColors(False)  # Turn off alternating colors for cleaner look
        self.setShowGrid(False)  # Remove grid lines for modern look
        self.setFrameShape(QTableWidget.NoFrame)
        self.setViewportMargins(0, 0, 0, 0)
        
        # Set row height
        self.verticalHeader().setDefaultSectionSize(70)  # Increased row height
        
    def setup_scrollbars(self):
        """Configure scrollbar behavior and appearance."""
        # Ensure scrollbar doesn't extend to the header
        self.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)
        
        # Adjust scrollbar position
        self.verticalScrollBar().setStyleSheet("""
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
        self.horizontalScrollBar().setStyleSheet("""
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
        
    def apply_styles(self):
        """Apply CSS styles to the table and headers."""
        # Style the horizontal header to ensure proper scrollbar alignment
        self.horizontalHeader().setStyleSheet("""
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
            QHeaderView::section:horizontal:last {
                padding-right: 8px; /* Add padding equal to scrollbar width */
            }
        """)
        
        # Make sure the scrollbar doesn't extend to the header
        self.setStyleSheet("""
            QTableWidget {
                border: none;
                background-color: #f5f7fa;
                selection-background-color: #f5f7fa;
                gridline-color: transparent;
                color: #333;
                font-size: 13px;
                padding-right: 0px;  /* Remove right padding to align scrollbar */
            }
            QTableWidget::item {
                padding: 18px 12px;
                border-bottom: 1px solid #eeeeee;
                background-color: #f5f7fa;
            }
            QTableWidget::item:selected {
                background-color: #f5f7fa;
                color: #333;
            }
            QHeaderView::section {
                background-color: #f5f7fa;
                padding: 18px 12px;
                border: none;
                border-bottom: 1px solid #dddddd;
                font-weight: 500;
                color: #666;
                font-size: 14px;
            }
            QHeaderView {
                background-color: #f5f7fa;
                padding-right: 0px;  /* Remove right padding to align scrollbar */
            }
            QTableCornerButton::section {
                background-color: #f5f7fa;
                border: none;
            }
            /* Scrollbar Styling */
            QScrollBar:vertical:disabled {
                background: transparent;
                width: 0px;
            }
            QScrollBar:horizontal:disabled {
                background: transparent;
                height: 0px;
            }
        """)
        
    def update_data(self, libraries):
        """Populate the table with library data."""
        self.setRowCount(0)
        
        for i, library in enumerate(libraries):
            row_position = self.rowCount()
            self.insertRow(row_position)
            
            # Add count
            count_item = QTableWidgetItem(str(i + 1))
            count_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            count_item.setFlags(count_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            count_font = count_item.font()
            count_font.setBold(True)  # Make count numbers bold
            count_item.setFont(count_font)
            self.setItem(row_position, 0, count_item)
            
            # Add name and date
            name_item = QTableWidgetItem(library['name'])
            name_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            font = name_item.font()
            name_item.setFont(font)
            self.setItem(row_position, 1, name_item)
            
            date_item = QTableWidgetItem(library['date'])
            date_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            date_item.setFlags(date_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            date_item.setFont(font)
            self.setItem(row_position, 2, date_item)
            
            # Add operation buttons without container background
            operation_cell = QWidget()
            operation_cell.setStyleSheet("background-color: transparent;")
            operation_layout = QHBoxLayout(operation_cell)
            operation_layout.setContentsMargins(0, 0, 0, 0)
            operation_layout.setSpacing(15)
            operation_layout.setAlignment(Qt.AlignCenter)
            
            # Create separate buttons for download and delete
            download_button = QPushButton("下载源文件")
            download_button.setFixedSize(100, 32)  # 缩小按钮尺寸
            download_button.setStyleSheet("""
                QPushButton {
                    background-color: #4a86e8;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    font-size: 13px;  /* 减小字体大小 */
                    font-weight: normal;
                }
                QPushButton:hover {
                    background-color: #3a76d8;
                }
                QPushButton:pressed {
                    background-color: #2a66c8;
                }
            """)
            download_button.clicked.connect(lambda checked, row=i: self.downloadClicked.emit(row))
            
            delete_button = QPushButton("删除")
            delete_button.setFixedSize(60, 32)  # 缩小按钮尺寸
            delete_button.setStyleSheet("""
                QPushButton {
                    background-color: #f44336;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    font-size: 13px;  /* 减小字体大小 */
                    font-weight: normal;
                }
                QPushButton:hover {
                    background-color: #e53935;
                }
                QPushButton:pressed {
                    background-color: #d32f2f;
                }
            """)
            delete_button.clicked.connect(lambda checked, row=i: self.deleteClicked.emit(row))
            
            operation_layout.addWidget(download_button)
            operation_layout.addWidget(delete_button)
            
            self.setCellWidget(row_position, 3, operation_cell)
        
        # Adjust row heights
        for row in range(self.rowCount()):
            self.setRowHeight(row, 70)  # Increased row height 