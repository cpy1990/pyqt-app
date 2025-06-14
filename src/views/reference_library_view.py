from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
                             QMessageBox, QLabel)
from PyQt5.QtCore import Qt, pyqtSignal
from datetime import datetime
from ..models.reference_library import ReferenceLibrary
import os
import shutil
import json

from ..dialogs import MessageDialog


class ReferenceLibraryView(QWidget):
    # 添加用于通知库删除成功的信号
    libraryDeleted = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.reference_library = ReferenceLibrary()
        self.init_ui()
        self.load_libraries()

    def init_ui(self):
        # Create main layout
        layout = QVBoxLayout()
        layout.setContentsMargins(30, 30, 30, 30)  # 调整边距与标准库页面一致
        layout.setSpacing(20)
        
        # Create header section
        header_layout = QHBoxLayout()
        
        # Add title label
        title_label = QLabel("当前系统内已有的参考峰校正库：")
        title_label.setStyleSheet("color: #333333; font-size: 14px;")
        header_layout.addWidget(title_label)
        
        # Add stretch to push button to right
        header_layout.addStretch()
        
        # Create import button
        import_btn = QPushButton("导入")
        import_btn.setFixedSize(120, 32)  # 调整按钮大小
        import_btn.setStyleSheet("""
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
        header_layout.addWidget(import_btn)
        
        layout.addLayout(header_layout)
        
        # Create table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["序号", "库名称", "导入日期", "操作"])
        
        # Set table properties
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        
        self.table.setColumnWidth(0, 60)  # ID列宽
        self.table.setColumnWidth(2, 200)  # 日期列宽
        self.table.setColumnWidth(3, 280)  # 操作列宽，减少宽度
        
        # Remove grid lines and set row height
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(70)  # 设置行高
        self.table.verticalHeader().setVisible(False)  # 隐藏行号
        
        # Set selection behavior
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        
        # Apply styles
        self.apply_styles()
        self.setup_scrollbars()
        
        layout.addWidget(self.table)
        self.setLayout(layout)
        
        # Connect signals
        import_btn.clicked.connect(self.import_libraries)

    def load_libraries(self):
        """加载已保存的参考峰校正库数据"""
        self.table.setRowCount(0)
        # 确保每次都从文件系统获取最新数据
        libraries = self.reference_library.get_libraries(reload=True)
        
        # 将库数据按导入时间倒序排序（最新的排在最前面）
        libraries = sorted(libraries, key=lambda x: x['import_date'], reverse=True)
        
        # 添加库到表格，手动设置序号
        for index, library in enumerate(libraries, 1):
            self.add_library_row(library, index)

    def import_libraries(self):
        # 显示文件选择对话框
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.ExistingFiles)
        file_dialog.setNameFilter("Excel Files (*.xlsx *.xls);;CSV Files (*.csv);;All Files (*.*)")
        file_dialog.selectNameFilter("Excel Files (*.xlsx *.xls)")

        if not file_dialog.exec_():
            return  # 用户取消了文件选择
            
        filenames = file_dialog.selectedFiles()
        if not filenames:
            return  # 没有选择任何文件
        
        # 直接导入选择的文件，不显示信息填写对话框
        imported_count = 0
        last_imported_library = None
        
        for filename in filenames:
            # 不传递额外的库信息，使用默认值
            library, error_message = self.reference_library.add_library(filename, None)
            if error_message:
                MessageDialog.error(self, '错误', error_message)
            elif library:
                imported_count += 1
                last_imported_library = library

        if imported_count > 0:
            # 强制从文件系统重新加载库数据
            libraries = self.reference_library.get_libraries(reload=True)
            
            # 清空表格并重新加载所有数据
            self.load_libraries()
            
            MessageDialog.information(self, "导入成功", f"成功导入 {imported_count} 个参考峰校正库文件")
        else:
            MessageDialog.warning(self, "导入失败", "没有成功导入任何文件")

    def add_library_row(self, library, display_index=None):
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        # 显示序号（手动传入的序号，而不是唯一ID）
        if display_index is None:
            display_index = row + 1  # 如果没有传入序号，就使用行号+1作为序号
            
        id_item = QTableWidgetItem(str(display_index))
        id_item.setTextAlignment(Qt.AlignCenter)
        id_item.setFlags(id_item.flags() & ~Qt.ItemIsEditable)
        font = id_item.font()
        font.setBold(True)
        id_item.setFont(font)
        self.table.setItem(row, 0, id_item)
        
        # Library name
        name_item = QTableWidgetItem(library["name"])
        name_item.setTextAlignment(Qt.AlignCenter)
        name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, 1, name_item)
        
        # Import date
        date_item = QTableWidgetItem(library["import_date"])
        date_item.setTextAlignment(Qt.AlignCenter)
        date_item.setFlags(date_item.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, 2, date_item)
        
        # Operation buttons
        operation_cell = QWidget()
        operation_cell.setFixedWidth(280)  # 减少宽度，因为少了一个按钮
        
        # Create horizontal layout
        layout = QHBoxLayout(operation_cell)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(25)
        layout.setAlignment(Qt.AlignVCenter)  # 垂直居中
        
        # Create buttons - 只保留下载和删除按钮
        download_btn = QPushButton("下载源文件")
        download_btn.setFixedSize(110, 32)
        download_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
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
        
        delete_btn = QPushButton("删除")
        delete_btn.setFixedSize(70, 32)
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 13px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #e53935;
            }
            QPushButton:pressed {
                background-color: #d32f2f;
            }
        """)
        
        # Add buttons to layout
        layout.addWidget(download_btn)
        layout.addWidget(delete_btn)
        layout.addStretch()
        
        # 存储库ID而不是显示序号
        # 我们仍需要使用library["id"]，因为所有后台操作都基于此ID
        operation_cell.library_id = library["id"]
        
        # Connect button signals - 移除查看详情的连接
        download_btn.clicked.connect(lambda: self.download_library(operation_cell.library_id))
        delete_btn.clicked.connect(lambda: self.delete_library(operation_cell.library_id))
        
        self.table.setCellWidget(row, 3, operation_cell)
        
        # Set row height
        self.table.setRowHeight(row, 70)

    def download_library(self, library_id):
        file_path = self.reference_library.get_library_file_path(library_id)
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "下载失败", "找不到源文件")
            return

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存文件",
            os.path.basename(file_path),
            "Excel Files (*.xlsx *.xls);;CSV Files (*.csv);;All Files (*.*)"
        )

        if save_path:
            try:
                shutil.copy2(file_path, save_path)
                QMessageBox.information(self, "下载成功", "文件已成功下载")
            except Exception as e:
                QMessageBox.warning(self, "下载失败", f"保存文件时出错：{str(e)}")

    def delete_library(self, library_id):
        reply = QMessageBox.question(
            self,
            "确认删除",
            "确定要删除这个参考峰校正库吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            if self.reference_library.delete_library(library_id):
                # 重新加载表格数据
                self.load_libraries()
                # 发出库删除成功的信号
                self.libraryDeleted.emit()
            else:
                QMessageBox.warning(self, "删除失败", "删除参考峰校正库时出错")

    def setup_scrollbars(self):
        """Configure scrollbar behavior and appearance."""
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

    def apply_styles(self):
        """Apply CSS styles to the table and headers."""
        # Style the horizontal header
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
        """)
        
        # Style the table
        self.table.setStyleSheet("""
            QTableWidget {
                border: none;
                background-color: #f5f7fa;
                selection-background-color: #f5f7fa;
                gridline-color: transparent;
                color: #333;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 18px 12px;
                border-bottom: 1px solid #eeeeee;
            }
            QTableWidget::item:selected {
                background-color: #f5f7fa;
                color: #333;
            }
        """)
        
        # Set widget background
        self.setStyleSheet("background-color: #f5f7fa;") 