import sys
import os
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLabel, QPushButton, QTableWidget, 
                            QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox,
                            QListWidget, QStackedWidget, QSplitter)
from PyQt5.QtCore import Qt, QDateTime
from PyQt5.QtGui import QFont, QColor

from dialogs import AddLibraryDialog, ConfirmDialog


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
        self.setGeometry(100, 100, 1000, 600)
        
        # Set background color for the main window
        self.setStyleSheet("background-color: #f5f7fa;")
        
        # Create central widget
        central_widget = QWidget()
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Create a splitter for resizable sections
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)  # Thin splitter handle
        splitter.setStyleSheet("QSplitter::handle{background: #e0e0e0;}")
        
        # Create the left sidebar for navigation
        left_panel = QWidget()
        left_panel.setStyleSheet("background-color: white;")
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        
        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(180)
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
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setCollapsible(0, False)  # Prevent sidebar from being collapsed
        
        # Set initial splitter sizes (18% for sidebar, 82% for content)
        width = self.width()
        splitter.setSizes([int(width * 0.18), int(width * 0.82)])  
        
        # Add splitter to main layout
        main_layout.addWidget(splitter)
        
        # Set central widget
        self.setCentralWidget(central_widget)
        
    def create_library_page(self):
        # Create the library management page
        library_page = QWidget()
        library_page.setStyleSheet("background-color: #f5f7fa;")
        layout = QVBoxLayout(library_page)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Header section with title and add button
        header_layout = QHBoxLayout()
        
        # Title
        title_label = QLabel('导入标准库')
        title_label.setFont(QFont('Arial', 16, QFont.Bold))
        header_layout.addWidget(title_label)
        
        # Spacer
        header_layout.addStretch()
        
        # Add new library button
        add_button = QPushButton('新增标准库')
        add_button.setFixedSize(160, 40)
        add_button.setStyleSheet("""
            QPushButton {
                background-color: #4990e2;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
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
        
        # Sub-title text
        sub_title = QLabel('当前系统内已有的标准库：')
        sub_title.setStyleSheet("font-size: 14px; margin-bottom: 10px;")
        layout.addWidget(sub_title)
        layout.addSpacing(10)
        
        # Create table widget for displaying libraries
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(['名称', '导入日期', '操作'])
        
        # Set column widths
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.setColumnWidth(2, 250)  # Set a fixed width for operation column
        
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)  # Make table read-only
        self.table.verticalHeader().setVisible(False)  # Hide row numbers
        self.table.setAlternatingRowColors(False)  # Turn off alternating colors for cleaner look
        self.table.setShowGrid(False)  # Remove grid lines for modern look
        
        # Set row height
        self.table.verticalHeader().setDefaultSectionSize(66)  # Increased row height
        
        self.table.setStyleSheet("""
            QTableWidget {
                border: none;
                background-color: #f5f7fa;
                selection-background-color: #f2f8ff;
                color: #333;
                font-size: 15px;
            }
            QTableWidget::item {
                padding: 15px 8px;
                border-bottom: 1px solid #eeeeee;
                background-color: #f5f7fa;
            }
            QTableWidget::item:selected {
                background-color: #edf5ff;
                color: #333;
            }
            QHeaderView::section {
                background-color: #f5f7fa;
                padding: 15px 8px;
                border: none;
                border-bottom: 1px solid #eeeeee;
                font-weight: 500;
                color: #666;
                font-size: 15px;
            }
            QHeaderView {
                background-color: #f5f7fa;
            }
        """)
        
        # Add table directly to layout
        layout.addWidget(self.table)
        
        # Update the table with loaded data
        self.update_table()
        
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
            
            # Add name and date
            name_item = QTableWidgetItem(library['name'])
            name_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            font = name_item.font()
            font.setPointSize(11)  # Increased font size
            name_item.setFont(font)
            self.table.setItem(row_position, 0, name_item)
            
            date_item = QTableWidgetItem(library['date'])
            date_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            date_item.setFlags(date_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
            date_item.setFont(font)
            self.table.setItem(row_position, 1, date_item)
            
            # Add operation buttons without container background
            operation_cell = QWidget()
            operation_cell.setStyleSheet("background-color: transparent;")
            operation_layout = QHBoxLayout(operation_cell)
            operation_layout.setContentsMargins(0, 0, 0, 0)
            operation_layout.setSpacing(15)
            operation_layout.setAlignment(Qt.AlignCenter)
            
            # Create separate buttons for download and delete
            download_button = QPushButton("下载源文件")
            download_button.setFixedSize(110, 36)  # Slightly larger button
            download_button.setStyleSheet("""
                QPushButton {
                    background-color: #4a86e8;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    font-size: 14px;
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
            delete_button.setFixedSize(70, 36)  # Slightly larger button
            delete_button.setStyleSheet("""
                QPushButton {
                    background-color: #f44336;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    font-size: 14px;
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
            
            self.table.setCellWidget(row_position, 2, operation_cell)
        
        # Adjust row heights
        for row in range(self.table.rowCount()):
            self.table.setRowHeight(row, 66)  # Increased row height
    
    def show_add_library_dialog(self):
        # Show dialog for adding a new library
        dialog = AddLibraryDialog(self)
        result = dialog.exec_()
        
        if result == dialog.Accepted:
            # Get the current timestamp for all sheets
            current_datetime = QDateTime.currentDateTime().toString("yyyy/MM/dd hh:mm:ss")
            
            if not dialog.sheet_names:
                QMessageBox.warning(self, '警告', '无法解析Excel文件中的sheet')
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
                QMessageBox.critical(self, '错误', f'保存Excel文件时出错: {str(e)}')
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
                QMessageBox.information(self, '成功', f'已成功添加 {new_sheets_count} 个新 sheet，更新 {updated_sheets_count} 个已有 sheet')
            elif new_sheets_count > 0:
                QMessageBox.information(self, '成功', f'已成功添加 {new_sheets_count} 个 sheet')
            else:
                QMessageBox.information(self, '成功', f'已成功更新 {updated_sheets_count} 个已有 sheet')
    
    def download_library(self, row):
        # Download the library file directly
        library = self.libraries[row]
        
        if not library['file_path']:
            QMessageBox.warning(self, '警告', '没有可用的源文件')
            return
        
        # Verify file still exists in our local storage
        if not os.path.exists(library['file_path']):
            QMessageBox.warning(self, '警告', '存储的文件不存在或已被删除')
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
                QMessageBox.information(self, '成功', f'文件已保存至 {save_path}')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'保存文件时出错: {str(e)}')
    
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
            QMessageBox.information(self, '成功', f'Sheet "{sheet_name}" 已成功删除')


if __name__ == '__main__':
    app = QApplication(sys.argv)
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
    """)
    ex = StandardLibraryApp()
    ex.show()
    sys.exit(app.exec_()) 