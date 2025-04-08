import sys
import os
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLabel, QPushButton, QTableWidget, 
                            QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox,
                            QListWidget, QStackedWidget, QSplitter, QToolButton, QLineEdit)
from PyQt5.QtCore import Qt, QDateTime
from PyQt5.QtGui import QFont, QColor

from dialogs import AddLibraryDialog, ConfirmDialog, MessageDialog


class StandardLibraryApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.libraries = []  # Will store library data
        self.data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'library_files')
        self.data_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'library_data.json')
        
        # Create the library files directory if it doesn't exist
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
        
        self.load_data()  # Load saved data
        self.initUI()
        
    def initUI(self):
        # Set up main window
        self.setWindowTitle('标准库管理系统')
        self.setGeometry(100, 100, 1100, 600)
        
        # Set background color for the main window
        self.setStyleSheet("background-color: #f5f7fa;")
        
        # Create central widget
        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Create a splitter for resizable sections
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setHandleWidth(1)  # Thin splitter handle
        self.splitter.setStyleSheet("QSplitter::handle{background: #e0e0e0;}")
        
        # Create the left sidebar for navigation
        left_panel = QWidget()
        left_panel.setStyleSheet("background-color: white;")
        left_panel.setMinimumWidth(180)  # Set minimum width
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        
        self.sidebar = QListWidget()
        # Remove fixed width to allow sidebar to resize with window
        # self.sidebar.setFixedWidth(180)
        self.sidebar.addItem("导入标准库")
        self.sidebar.addItem("导入实验数据")
        self.sidebar.addItem("开始PONA分析")
        self.sidebar.addItem("报告管理")
        self.sidebar.setCurrentRow(0)
        self.sidebar.currentRowChanged.connect(self.display_selected_page)
        
        # Style the sidebar
        self.sidebar.setStyleSheet("""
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
        
        left_layout.addWidget(self.sidebar)
        
        # Content area
        right_panel = QWidget()
        right_panel.setStyleSheet("background-color: #f5f7fa;")
        self.stacked_widget = QStackedWidget(right_panel)
        
        # Set layout for right panel
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(self.stacked_widget)
        
        # Create the library management page (first page)
        self.create_library_page()
        
        # Create placeholder pages for other tabs
        self.create_placeholder_page("导入实验数据")
        self.create_placeholder_page("开始PONA分析")
        self.create_placeholder_page("报告管理")
        
        # Add widgets to splitter
        self.splitter.addWidget(left_panel)
        self.splitter.addWidget(right_panel)
        self.splitter.setCollapsible(0, False)  # Prevent sidebar from being collapsed
        
        # Set initial splitter sizes (18% for sidebar, 82% for content)
        width = self.width()
        self.splitter.setSizes([int(width * 0.18), int(width * 0.82)])  
        
        # Add splitter to main layout
        main_layout.addWidget(self.splitter)
        
        # Set central widget
        self.setCentralWidget(central_widget)
        
    def create_library_page(self):
        # Create the library management page
        library_page = QWidget()
        library_page.setStyleSheet("background-color: #f5f7fa;")
        layout = QVBoxLayout(library_page)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Header section with title and add button - place title and button in the same row
        header_layout = QHBoxLayout()
        
        # Add sub-title text to the header layout instead of adding it separately later
        sub_title = QLabel('当前系统内已有的标准库：')
        sub_title.setStyleSheet("font-size: 14px;")
        header_layout.addWidget(sub_title)
        
        # Add stretch to push button to the right
        header_layout.addStretch()
        
        # Add new library button
        add_button = QPushButton('新增标准库')
        add_button.setFixedSize(120, 32)  # 缩小按钮尺寸
        add_button.setStyleSheet("""
            QPushButton {
                background-color: #4990e2;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 0px 15px;
                font-size: 13px;  /* 略微减小字体大小 */
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
        """)
        add_button.clicked.connect(self.show_add_library_dialog)
        header_layout.addWidget(add_button)
        
        layout.addLayout(header_layout)
        layout.addSpacing(20)
        
        # Create table widget for displaying libraries
        self.table = QTableWidget()
        self.table.setColumnCount(4)  # Increase column count to include the count column
        self.table.setHorizontalHeaderLabels(['序号', '名称', '导入日期', '操作'])  # Add count column header
        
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
        
        # Enable frame to help with appearance
        self.table.setFrameShape(QTableWidget.NoFrame)
        
        # Remove the right margin in the viewport to ensure scrollbar aligns with the edge
        self.table.setViewportMargins(0, 0, 0, 0)
        
        # Set column widths
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)  # Fixed width for count column
        self.table.setColumnWidth(0, 60)  # Set narrow width for count column
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 250)  # Set a fixed width for operation column
        
        # Improve header appearance
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionsClickable(False)
        self.table.horizontalHeader().setHighlightSections(False)
        
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)  # Make table read-only
        self.table.verticalHeader().setVisible(False)  # Hide row numbers
        self.table.setAlternatingRowColors(False)  # Turn off alternating colors for cleaner look
        self.table.setShowGrid(False)  # Remove grid lines for modern look
        
        # Set row height
        self.table.verticalHeader().setDefaultSectionSize(70)  # Increased row height
        
        # Style the horizontal header to ensure proper scrollbar alignment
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
            QHeaderView::section:horizontal:last {
                padding-right: 8px; /* Add padding equal to scrollbar width */
            }
        """)
        
        # Make sure the scrollbar doesn't extend to the header
        self.table.setStyleSheet("""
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
        
        # Add table directly to layout
        layout.addWidget(self.table)
        
        # Adjust the table viewport margins to align the scrollbar properly
        self.table.setContentsMargins(0, 0, 0, 0)
        
        # Update the table with loaded data
        self.update_table()
        
        # Add pagination controls styling
        # This targets the specific pagination widget that appears at the bottom of the table
        pagination_style = """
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
        """
        
        # Apply pagination style to the whole page
        library_page.setStyleSheet(pagination_style)
        
        # Add the page to the stacked widget
        self.stacked_widget.addWidget(library_page)
        
    def create_placeholder_page(self, title):
        # Create a placeholder page for future functionality
        page = QWidget()
        page.setStyleSheet("background-color: #f5f7fa;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Header
        header = QLabel(title)
        header.setFont(QFont('Arial', 16, QFont.Bold))
        layout.addWidget(header)
        layout.addSpacing(20)
        
        # Content area with border
        content_area = QWidget()
        content_area.setStyleSheet("""
            background-color: white;
            border: 1px solid #e0e0e0;
            border-radius: 5px;
        """)
        content_layout = QVBoxLayout(content_area)
        
        # Placeholder text
        placeholder = QLabel(f"{title}功能正在开发中...")
        placeholder.setAlignment(Qt.AlignCenter)
        placeholder.setStyleSheet("font-size: 16px; color: #888; padding: 40px;")
        content_layout.addWidget(placeholder)
        
        layout.addWidget(content_area)
        layout.addStretch()
        
        # Add the page to the stacked widget
        self.stacked_widget.addWidget(page)
        
    def display_selected_page(self, index):
        # Switch to the selected page
        self.stacked_widget.setCurrentIndex(index)
        
    def resizeEvent(self, event):
        """Handle window resize event to maintain splitter proportions"""
        super().resizeEvent(event)
        
        # Only adjust the splitter proportions once after resize is complete
        # to avoid recursion or performance issues
        if hasattr(self, 'splitter') and event.spontaneous():
            # Calculate new sizes based on current width
            total_width = self.width()
            left_width = int(total_width * 0.2)
            right_width = total_width - left_width
            
            # Only set sizes if they've changed significantly
            current_sizes = self.splitter.sizes()
            if abs(current_sizes[0] - left_width) > 10:
                self.splitter.setSizes([left_width, right_width])
        
    def closeEvent(self, event):
        """Save data when application is closed"""
        self.save_data()
        super().closeEvent(event)
        
    def load_data(self):
        """Load library data from JSON file"""
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    loaded_libraries = json.load(f)
                    
                    # Verify file paths exist for each entry
                    for library in loaded_libraries:
                        if 'file_path' in library and library['file_path']:
                            if not os.path.exists(library['file_path']):
                                print(f"警告: 文件 '{library['file_path']}' 不存在，无法下载该Sheet")
                                # Keep the entry but mark file path as invalid
                                library['file_path'] = ''
                    
                    self.libraries = loaded_libraries
                    print(f"Loaded {len(self.libraries)} library entries")
        except Exception as e:
            print(f"Error loading data: {e}")
            self.libraries = []
            
    def save_data(self):
        """Save library data to JSON file"""
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.libraries, f, ensure_ascii=False, indent=4)
            print(f"Saved {len(self.libraries)} library entries")
        except Exception as e:
            print(f"Error saving data: {e}")
        
    def update_table(self):
        # Clear and update the table with current library data
        self.table.setRowCount(0)
        
        for i, library in enumerate(self.libraries):
            row_position = self.table.rowCount()
            self.table.insertRow(row_position)
            
            # Add count
            count_item = QTableWidgetItem(str(i + 1))
            count_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            count_item.setFlags(count_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            count_font = count_item.font()
            count_font.setBold(True)  # Make count numbers bold
            count_item.setFont(count_font)
            self.table.setItem(row_position, 0, count_item)
            
            # Add name and date
            name_item = QTableWidgetItem(library['name'])
            name_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            font = name_item.font()
            # font.setPointSize(18)  # 增加字体大小至18点以匹配样式表
            name_item.setFont(font)
            self.table.setItem(row_position, 1, name_item)
            
            date_item = QTableWidgetItem(library['date'])
            date_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            date_item.setFlags(date_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            date_item.setFont(font)
            self.table.setItem(row_position, 2, date_item)
            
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
            download_button.clicked.connect(lambda checked, row=i: self.download_library(row))
            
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
            delete_button.clicked.connect(lambda checked, row=i: self.delete_library(row))
            
            operation_layout.addWidget(download_button)
            operation_layout.addWidget(delete_button)
            
            self.table.setCellWidget(row_position, 3, operation_cell)
        
        # Adjust row heights
        for row in range(self.table.rowCount()):
            self.table.setRowHeight(row, 70)  # Increased row height
            
        # Find and style any pagination controls that might be automatically generated
        all_widgets = self.findChildren(QWidget)
        for widget in all_widgets:
            if widget.objectName().startswith('qt_') and 'scroll' in widget.objectName().lower():
                widget.setStyleSheet("""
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
                    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                        width: 0px;
                    }
                    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                        background: none;
                    }
                """)
        
    def show_add_library_dialog(self):
        # Show dialog for adding a new library
        dialog = AddLibraryDialog(self)
        result = dialog.exec_()
        
        if result == dialog.Accepted:
            # Get the current timestamp for all sheets
            current_datetime = QDateTime.currentDateTime().toString("yyyy/MM/dd hh:mm:ss")
            
            if not dialog.sheet_names:
                MessageDialog.warning(self, '警告', '无法解析Excel文件中的sheet')
                return
            
            # Copy the Excel file to our application directory
            source_file_path = dialog.file_path
            file_name = os.path.basename(source_file_path)
            # Add timestamp to avoid overwriting files with the same name
            timestamp = QDateTime.currentDateTime().toString("yyyyMMdd_hhmmss")
            saved_file_name = f"{timestamp}_{file_name}"
            saved_file_path = os.path.join(self.data_dir, saved_file_name)
            
            try:
                # Copy the original file to our application directory
                import shutil
                shutil.copy2(source_file_path, saved_file_path)
            except Exception as e:
                MessageDialog.error(self, '错误', f'保存Excel文件时出错: {str(e)}')
                return
            
            # Keep track of new and updated sheets
            new_sheets_count = 0
            updated_sheets_count = 0
            
            # Add each sheet as a separate library entry or update existing ones
            for sheet_name in dialog.sheet_names:
                # Check if the sheet name already exists
                existing_sheet_index = -1
                for i, library in enumerate(self.libraries):
                    if library['name'] == sheet_name:
                        existing_sheet_index = i
                        break
                
                if existing_sheet_index >= 0:
                    # Update existing sheet's date and file path
                    self.libraries[existing_sheet_index]['date'] = current_datetime
                    self.libraries[existing_sheet_index]['file_path'] = saved_file_path
                    self.libraries[existing_sheet_index]['original_file_path'] = source_file_path
                    updated_sheets_count += 1
                else:
                    # Add new sheet entry
                    new_library = {
                        'name': sheet_name,
                        'date': current_datetime,
                        'file_path': saved_file_path,
                        'original_file_path': source_file_path
                    }
                    self.libraries.append(new_library)
                    new_sheets_count += 1
            
            self.update_table()
            
            # Display appropriate message based on what happened
            if new_sheets_count > 0 and updated_sheets_count > 0:
                MessageDialog.success(self, '成功', f'已成功添加 {new_sheets_count} 个新 sheet，更新 {updated_sheets_count} 个已有 sheet')
            elif new_sheets_count > 0:
                MessageDialog.success(self, '成功', f'已成功添加 {new_sheets_count} 个 sheet')
            else:
                MessageDialog.success(self, '成功', f'已成功更新 {updated_sheets_count} 个已有 sheet')
    
    def download_library(self, row):
        # Download the library file directly
        library = self.libraries[row]
        
        if not library['file_path']:
            MessageDialog.warning(self, '警告', '没有可用的源文件')
            return
        
        # Verify file still exists in our local storage
        if not os.path.exists(library['file_path']):
            MessageDialog.warning(self, '警告', '存储的文件不存在或已被删除')
            return
        
        # Open file dialog to select save location
        file_dialog = QFileDialog()
        # Use original file name without timestamp for better user experience
        if 'original_file_path' in library and library['original_file_path']:
            suggested_name = os.path.basename(library['original_file_path'])
        else:
            suggested_name = os.path.basename(library['file_path'])
        
        save_path, _ = file_dialog.getSaveFileName(self, '保存文件', suggested_name, 'Excel Files (*.xlsx *.xls);;All Files (*)')
        
        if save_path:
            try:
                # Copy the file to the destination
                import shutil
                shutil.copy2(library['file_path'], save_path)
                MessageDialog.success(self, '成功', f'文件已保存至 {save_path}')
            except Exception as e:
                MessageDialog.error(self, '错误', f'保存文件时出错: {str(e)}')
    
    def delete_library(self, row):
        # Delete the library after confirmation
        library = self.libraries[row]
        
        # Show confirmation dialog
        sheet_name = library["name"]
        confirm_dialog = ConfirmDialog('确认删除', f'确定要删除标准库中的 Sheet "{sheet_name}" 吗?', self)
        result = confirm_dialog.exec_()
        
        if result == confirm_dialog.Accepted:
            del self.libraries[row]
            self.update_table()
            MessageDialog.success(self, '成功', f'Sheet "{sheet_name}" 已成功删除')


if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    # Custom style for pagination controls
    pagination_style = """
        /* Style for horizontal scrollbar in pagination area */
        QScrollBar:horizontal {
            border: none;
            background: transparent;
            height: 8px;
            margin: 0px 0px 0px 0px;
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
            background: none;
            border: none;
        }
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
            background: none;
        }
        
        /* Navigation buttons */
        QToolButton {
            border: none;
            background-color: transparent;
            margin: 2px;
            padding: 2px;
            border-radius: 3px;
        }
        QToolButton:hover {
            background-color: #e6e6e6;
        }
        
        /* Page number field */
        QLineEdit {
            border: 1px solid #e0e0e0;
            background-color: white;
            padding: 2px 5px;
            border-radius: 3px;
        }
    """
    
    # Apply stylesheet to make the app look more modern
    app.setStyleSheet("""
        QMainWindow {
            background-color: #f5f7fa;
        }
        QDialog {
            background-color: white;
        }
        QMessageBox {
            background-color: white;
        }
        QLabel {
            color: #333;
        }
        QListWidget {
            outline: none;
        }
        QSplitter::handle {
            background-color: #e0e0e0;
        }
        
        /* Style for pagination controls */
        QAbstractSpinBox {
            border: none;
            background-color: transparent;
        }
        
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
            background-color: transparent;
            border: none;
            width: 20px;
            height: 20px;
            border-radius: 2px;
        }
        
        QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {
            background-color: #e0e0e0;
        }
        
        QAbstractSpinBox::up-arrow, QAbstractSpinBox::down-arrow {
            width: 8px;
            height: 8px;
        }
        
        /* Navigation buttons in pagination */
        QPushButton#qt_calendar_prevmonth, QPushButton#qt_calendar_nextmonth {
            border: none;
            background-color: transparent;
            color: #4a86e8;
        }
    """ + pagination_style)
    ex = StandardLibraryApp()
    ex.show()
    sys.exit(app.exec_()) 