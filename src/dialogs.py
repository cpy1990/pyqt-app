import traceback

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QLineEdit, QFileDialog, QMessageBox, QWidget, QGridLayout,
                             QComboBox, QDateEdit, QTimeEdit, QScrollArea, QFrame, QListWidget, QApplication,
                             QListWidgetItem, QTextEdit, QCheckBox)
from PyQt5.QtCore import Qt, QDateTime, pyqtSignal, QPoint, QRect, QObject
import os
import openpyxl




class AddLibraryDialog(QDialog):
    # Column names
    PEAK_COL = "峰"
    EN_NAME_COL = "英文名称"
    CN_NAME_COL = "中文名称"
    KOVATS_COL = "Kovats保留指数（35℃）"
    LINEAR_COL = "线性保留指数"
    RT_COL = "RT"
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.file_path = ""
        self.sheet_names = []
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle('新增标准库')
        self.setFixedSize(600, 220)  # 进一步增加宽度，以便显示完整路径
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
            QPushButton#cancel_button {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
            }
            QPushButton#cancel_button:hover {
                background-color: #e9ecef;
            }
            QPushButton#cancel_button:pressed {
                background-color: #dee2e6;
            }
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 14px;
                min-height: 25px;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(25, 30, 25, 25)
        layout.setSpacing(20)
        
        # 顶部标题
        title_label = QLabel('请选择要导入的标准库文件:')
        title_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title_label)
        
        # 文件选择区域 - 简化版本
        file_layout = QHBoxLayout()
        file_layout.setContentsMargins(0, 5, 0, 5)
        
        # 使用QLineEdit代替Label显示文件路径
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)  # 只读，不允许用户直接编辑
        self.file_path_edit.setPlaceholderText("未选择文件")
        self.file_path_edit.setMinimumWidth(400)  # 增加最小宽度以显示更多文本
        # 添加自动提示，当鼠标悬停时显示完整路径
        self.file_path_edit.setToolTip("")
        # 设置文本左对齐并添加内边距
        self.file_path_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 14px;
                min-height: 25px;
                text-align: left;
                color: black;
            }
            QToolTip {
                background-color: #ffffde;
                color: black;
                border: 1px solid #999;
                padding: 3px;
                opacity: 200;
            }
        """)

        browse_button = QPushButton('浏览...')
        browse_button.setFixedSize(80, 32)
        browse_button.clicked.connect(self.browse_file)

        file_layout.addWidget(self.file_path_edit)
        file_layout.addWidget(browse_button)

        layout.addLayout(file_layout)
        layout.addStretch()

        # 按钮区域
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(40, 0, 40, 0)
        buttons_layout.setSpacing(20)

        self.cancel_button = QPushButton('取消')
        self.cancel_button.setObjectName("cancel_button")
        self.ok_button = QPushButton('确定')

        self.cancel_button.clicked.connect(self.reject)
        self.ok_button.clicked.connect(self.accept)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_button)
        buttons_layout.addWidget(self.ok_button)
        buttons_layout.addStretch()

        layout.addLayout(buttons_layout)

        self.setLayout(layout)

    def browse_file(self):
        file_dialog = QFileDialog()
        file_path, _ = file_dialog.getOpenFileName(self, '选择标准库文件', '',
                                                   'Excel Files (*.xlsx *.xls);;All Files (*)')

        if file_path:
            self.file_path = file_path
            # 显示完整的文件路径
            self.file_path_edit.setText(file_path)
            # 设置成功选择文件后的样式，保留原有样式的同时修改文本颜色
            self.file_path_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #ddd;
                    border-radius: 4px;
                    padding: 5px 10px;
                    background-color: white;
                    font-size: 14px;
                    min-height: 25px;
                    text-align: left;
                    color: #28a745;
                    font-weight: bold;
                }
                QToolTip {
                    background-color: #ffffde;
                    color: black;
                    border: 1px solid #999;
                    padding: 3px;
                    opacity: 200;
                }
            """)
            
            # 设置工具提示，显示完整路径
            self.file_path_edit.setToolTip(file_path)
            
            # 确保光标位于末尾，以便在编辑框中看到文件名部分
            self.file_path_edit.setCursorPosition(len(file_path))
    
    def validate_excel_file_size(self):
        """Validate that the Excel file size is within limits."""
        try:
            file_size = os.path.getsize(self.file_path)
            max_size = 10 * 1024 * 1024  # 10MB in bytes
            if file_size > max_size:
                MessageDialog.error(self, '错误', f'Excel文件大小超过限制 (10MB)')
                return False
            return True
        except Exception as e:
            MessageDialog.error(self, '错误', f'检查文件大小时出错: {str(e)}')
            return False

    def validate_sheet_contents(self, sheet):
        """Validate the contents of a sheet according to the specified rules."""
        try:
            # Get column indices
            headers = [cell.value for cell in sheet[1]]
            peak_col_idx = headers.index(self.PEAK_COL) + 1
            en_name_col_idx = headers.index(self.EN_NAME_COL) + 1
            cn_name_col_idx = headers.index(self.CN_NAME_COL) + 1
            kovats_col_idx = headers.index(self.KOVATS_COL) + 1
            linear_col_idx = headers.index(self.LINEAR_COL) + 1
            rt_col_idx = headers.index(self.RT_COL) + 1
            
            # Initialize variables for validation
            prev_peak = 0
            kovats_values = []
            linear_values = []
            
            # Iterate through each row (starting from row 2 to skip header)
            for row_idx, row in enumerate(sheet.iter_rows(min_row=2), start=2):
                # Check if this is a completely empty row (all key cells are None or empty)
                peak_value = row[peak_col_idx-1].value
                en_name_value = row[en_name_col_idx-1].value
                cn_name_value = row[cn_name_col_idx-1].value
                rt_value = row[rt_col_idx-1].value
                
                # Skip completely empty rows
                is_empty_row = (
                    (peak_value is None or str(peak_value).strip() == "") and
                    (en_name_value is None or str(en_name_value).strip() == "") and
                    (cn_name_value is None or str(cn_name_value).strip() == "") and
                    (rt_value is None or str(rt_value).strip() == "")
                )
                
                if is_empty_row:
                    continue  # Skip this empty row
                
                # 1. Check peak number continuity (only for non-empty rows)
                if peak_value is not None:
                    try:
                        # Trim whitespace before converting to int
                        peak_num = int(str(peak_value).strip())
                        if peak_num != prev_peak + 1:
                            return False, f"第{row_idx}行，{self.PEAK_COL}列：可能存在信息缺失，请核对峰序号。"
                        prev_peak = peak_num
                    except ValueError:
                        return False, f"第{row_idx}行，{self.PEAK_COL}列：峰序号必须为数字。"
                
                # 2. Check English name (only for non-empty rows)
                if en_name_value is None or str(en_name_value).strip() == "":
                    return False, f"第{row_idx}行，{self.EN_NAME_COL}列：存在空白单元格，请检查。"
                
                # 3. Check Chinese name (only for non-empty rows)
                if cn_name_value is None or str(cn_name_value).strip() == "":
                    return False, f"第{row_idx}行，{self.CN_NAME_COL}列：存在空白单元格，请检查。"
                
                # 4 & 5. Collect Kovats and Linear values for sorting check
                kovats_value = row[kovats_col_idx-1].value
                linear_value = row[linear_col_idx-1].value
                
                # 6. Check RT and corresponding index values
                if rt_value is not None:
                    try:
                        # Trim whitespace before converting to float
                        rt_float = float(str(rt_value).strip())
                        if rt_float <= 20.000:
                            if kovats_value is None or str(kovats_value).strip() == "":
                                return False, f"第{row_idx}行：RT值小于等于20.000时，{self.KOVATS_COL}列必须有值。"
                            if linear_value is not None and str(linear_value).strip() != "":
                                return False, f"第{row_idx}行：RT值小于等于20.000时，{self.LINEAR_COL}列必须为空。"
                        else:
                            if linear_value is None or str(linear_value).strip() == "":
                                return False, f"第{row_idx}行：RT值大于20.000时，{self.LINEAR_COL}列必须有值。"
                            if kovats_value is not None and str(kovats_value).strip() != "":
                                return False, f"第{row_idx}行：RT值大于20.000时，{self.KOVATS_COL}列必须为空。"
                    except ValueError:
                        return False, f"第{row_idx}行，{self.RT_COL}列：RT值必须为数字。"
                
                # Add values to lists for sorting check (only for current sheet)
                if kovats_value is not None and str(kovats_value).strip() != "":
                    try:
                        kovats_values.append((float(str(kovats_value).strip()), row_idx))
                    except ValueError:
                        return False, f"第{row_idx}行，{self.KOVATS_COL}列：保留指数必须为数字。"
                
                if linear_value is not None and str(linear_value).strip() != "":
                    try:
                        linear_values.append((float(str(linear_value).strip()), row_idx))
                    except ValueError:
                        return False, f"第{row_idx}行，{self.LINEAR_COL}列：保留指数必须为数字。"
            
            # Check if Kovats values are sorted and unique (within current sheet only)
            if kovats_values:
                sorted_kovats = sorted(kovats_values, key=lambda x: x[0])
                if kovats_values != sorted_kovats:
                    # Find the first unsorted value
                    for i, (val, row) in enumerate(kovats_values):
                        if val != sorted_kovats[i][0]:
                            return False, f"第{row}行，{self.KOVATS_COL}列：保留指数未按从小到大排序。"
                
                # Check for duplicate values within current sheet
                seen = set()
                for val, row in kovats_values:
                    if val in seen:
                        return False, f"第{row}行，{self.KOVATS_COL}列：保留指数存在重复值。"
                    seen.add(val)
            
            # Check if Linear values are sorted and unique (within current sheet only)
            if linear_values:
                sorted_linear = sorted(linear_values, key=lambda x: x[0])
                if linear_values != sorted_linear:
                    # Find the first unsorted value
                    for i, (val, row) in enumerate(linear_values):
                        if val != sorted_linear[i][0]:
                            return False, f"第{row}行，{self.LINEAR_COL}列：保留指数未按从小到大排序。"
                
                # Check for duplicate values within current sheet
                seen = set()
                for val, row in linear_values:
                    if val in seen:
                        return False, f"第{row}行，{self.LINEAR_COL}列：保留指数存在重复值。"
                    seen.add(val)
            
            return True, ""
            
        except ValueError as e:
            return False, f"找不到必要的列：{str(e)}"
        except Exception as e:
            return False, f"验证表格内容时出错：{str(e)}"

    def parse_excel_sheets(self):
        """Extract sheet names from the Excel file and validate sheet contents"""
        try:
            # First validate file size
            if not self.validate_excel_file_size():
                return False

            wb = openpyxl.load_workbook(self.file_path, read_only=False)
            self.sheet_names = []

            # Validate each sheet
            for sheet_name in wb.sheetnames:
                if sheet_name == "导出摘要":
                    continue

                sheet = wb[sheet_name]

                # Check row count
                row_count = sheet.max_row
                if row_count > 5000:
                    MessageDialog.error(self, '错误', f'Sheet "{sheet_name}" 行数超过限制 (5000行)')
                    return False

                # Check column count (excluding empty columns)
                max_col = 0
                for row in sheet.iter_rows(min_row=1, max_row=1):
                    for cell in row:
                        if cell.value is not None:
                            max_col = max(max_col, cell.column)

                if max_col != 22:
                    MessageDialog.error(self, '错误', f'Sheet "{sheet_name}" 列数不符合要求 (22列)')
                    return False

                # Validate sheet contents
                is_valid, error_msg = self.validate_sheet_contents(sheet)
                if not is_valid:
                    MessageDialog.error(self, '错误', f'Sheet "{sheet_name}" {error_msg}')
                    return False

            self.sheet_names = wb.sheetnames
            return True
        except Exception as e:
            traceback.print_stack()
            MessageDialog.error(self, '错误', f'解析Excel文件失败: {str(e)}')
            return False

    def accept(self):
        if not self.file_path:
            MessageDialog.warning(self, '警告', '请选择标准库文件')
            return

        # Parse the Excel file to get sheet names
        if not self.parse_excel_sheets():
            return

        super().accept()


class ConfirmDialog(QDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(400, 200)
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
            QPushButton#no_button {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
            }
            QPushButton#no_button:hover {
                background-color: #e9ecef;
            }
            QPushButton#no_button:pressed {
                background-color: #dee2e6;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 30, 20, 20)
        layout.setSpacing(20)
        
        # Message container - 无背景色的容器
        msg_container = QWidget()
        msg_container.setStyleSheet("background-color: transparent;")
        msg_container_layout = QVBoxLayout(msg_container)
        msg_container_layout.setContentsMargins(10, 10, 10, 10)
        
        # Message
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setAlignment(Qt.AlignCenter)
        msg_label.setStyleSheet("font-size: 15px; background-color: transparent;")
        msg_container_layout.addWidget(msg_label)
        
        layout.addWidget(msg_container)
        layout.addStretch()
        
        # Buttons
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(40, 0, 40, 10)
        buttons_layout.setSpacing(20)
        
        self.yes_button = QPushButton('是')
        self.no_button = QPushButton('否')
        self.no_button.setObjectName("no_button")
        
        self.yes_button.clicked.connect(self.accept)
        self.no_button.clicked.connect(self.reject)
        
        buttons_layout.addWidget(self.no_button)
        buttons_layout.addWidget(self.yes_button)
        
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout)


class MessageDialog(QDialog):
    def __init__(self, title, message, parent=None, icon_type="info"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(400, 200)
        self.setStyleSheet("""
            QDialog {
                background-color: white;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
            }
            QLabel#icon_label {
                min-width: 48px;
                min-height: 48px;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # 消息区域容器 (图标 + 消息文本)
        msg_container = QWidget()
        msg_container.setStyleSheet("background-color: transparent;")
        msg_layout = QHBoxLayout(msg_container)
        msg_layout.setContentsMargins(10, 10, 10, 10)
        msg_layout.setSpacing(15)
        
        # 图标
        icon_label = QLabel()
        icon_label.setObjectName("icon_label")
        icon_label.setFixedSize(48, 48)
        # 根据消息类型设置不同图标
        icon_path = ""
        if icon_type == "success":
            icon_path = ":/icons/success.png"  # 成功图标路径
        elif icon_type == "warning":
            icon_path = ":/icons/warning.png"  # 警告图标路径
        elif icon_type == "error":
            icon_path = ":/icons/error.png"    # 错误图标路径
        else:  # 默认为信息图标
            icon_path = ":/icons/info.png"     # 信息图标路径
            
        # 如果没有资源文件，使用文本代替图标
        if not icon_path or icon_path.startswith(":"):
            if icon_type == "success":
                icon_label.setText("✓")
                icon_label.setStyleSheet("font-size: 30px; color: #28a745; font-weight: bold;")
            elif icon_type == "warning":
                icon_label.setText("⚠")
                icon_label.setStyleSheet("font-size: 30px; color: #ffc107; font-weight: bold;")
            elif icon_type == "error":
                icon_label.setText("✗")
                icon_label.setStyleSheet("font-size: 30px; color: #dc3545; font-weight: bold;")
            else:
                icon_label.setText("ℹ")
                icon_label.setStyleSheet("font-size: 30px; color: #17a2b8; font-weight: bold;")
        else:
            icon_label.setPixmap(icon_path)
            
        msg_layout.addWidget(icon_label)
        
        # 消息文本
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet("font-size: 15px;")
        msg_layout.addWidget(msg_label)
        
        layout.addWidget(msg_container)
        layout.addStretch()
        
        # 按钮区域
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(40, 0, 40, 10)
        
        # 添加确定按钮
        self.ok_button = QPushButton('确定')
        self.ok_button.clicked.connect(self.accept)
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.ok_button)
        buttons_layout.addStretch()
        
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout)
        
    @staticmethod
    def information(parent, title, message):
        """显示信息对话框"""
        dialog = MessageDialog(title, message, parent, "info")
        return dialog.exec_()
        
    @staticmethod
    def success(parent, title, message):
        """显示成功对话框"""
        dialog = MessageDialog(title, message, parent, "success")
        return dialog.exec_()
    
    @staticmethod
    def warning(parent, title, message):
        """显示警告对话框"""
        dialog = MessageDialog(title, message, parent, "warning")
        return dialog.exec_()
        
    @staticmethod
    def error(parent, title, message):
        """显示错误对话框"""
        dialog = MessageDialog(title, message, parent, "error")
        return dialog.exec_()


class SampleInfoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sample_info = {}
        self.file_path = ""
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle('样品信息填写')
        self.setFixedSize(1000, 650)
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f7fa;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
                margin: 0px;
                padding: 0px;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
            QPushButton#cancel_button {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
            }
            QPushButton#cancel_button:hover {
                background-color: #e9ecef;
            }
            QPushButton#cancel_button:pressed {
                background-color: #dee2e6;
            }
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 3px 8px;
                background-color: white;
                font-size: 14px;
                min-height: 22px;
                color: black;
            }
            QTextEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px;
                background-color: white !important;
                font-size: 14px;
                color: #333333;
            }
            QTextEdit:focus {
                border-color: #409eff;
            }
            QWidget {
                background-color: #f5f7fa;
            }
        """)
        
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 15, 30, 20)
        main_layout.setSpacing(10)
        
        # 文件选择区域
        file_container = QWidget()
        file_container.setFixedHeight(32)
        file_layout = QHBoxLayout(file_container)
        file_layout.setContentsMargins(0, 0, 0, 0)
        file_layout.setSpacing(5)
        
        file_label = QLabel('已选中文件:')
        file_layout.addWidget(file_label)
        
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        self.file_path_edit.setPlaceholderText("未选择文件")
        file_layout.addWidget(self.file_path_edit)
        
        main_layout.addWidget(file_container)
        
        # 指示文本
        instruction_container = QWidget()
        instruction_container.setFixedHeight(24)
        instruction_layout = QHBoxLayout(instruction_container)
        instruction_layout.setContentsMargins(0, 0, 0, 0)
        
        tip_label = QLabel('请按需补充样本信息，其中甲烷出峰时间必填（有效范围：0.000～12.000）')
        tip_label.setStyleSheet("color: #909399; font-size: 12px;")
        instruction_layout.addWidget(tip_label)
        
        main_layout.addWidget(instruction_container)
        
        # 创建滚动区域来容纳表单
        from PyQt5.QtWidgets import QScrollArea
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: #f5f7fa;
            }
            QScrollArea > QWidget > QWidget {
                background-color: #f5f7fa;
            }
            QScrollBar:vertical {
                background: #f0f0f0;
                width: 8px;
                border-radius: 4px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #c0c0c0;
                border-radius: 4px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: #a0a0a0;
            }
            QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        
        # 表单容器
        form_container = QWidget()
        form_container.setStyleSheet("QWidget { background-color: #f5f7fa; }")
        form_layout = QVBoxLayout(form_container)
        form_layout.setContentsMargins(10, 10, 10, 20)
        form_layout.setSpacing(10)
        
        # 第一行: 样品名称, 样品类型
        row1 = QWidget()
        row1_layout = QHBoxLayout(row1)
        row1_layout.setContentsMargins(0, 0, 0, 0)
        row1_layout.setSpacing(20)
        self.add_text_field(row1_layout, "样品名称:", "sample_name", required=True)
        self.add_combo_field(row1_layout, "样品类型:", "sample_type", 
                           ["", "石脑油", "粗油", "标样", "中间馏分", "其他"])
        form_layout.addWidget(row1)
        
        # 第二行: 接收日期, 送样人
        row2 = QWidget()
        row2_layout = QHBoxLayout(row2)
        row2_layout.setContentsMargins(0, 0, 0, 0)
        row2_layout.setSpacing(20)
        self.add_date_field(row2_layout, "接收日期:", "receive_date")
        self.add_text_field(row2_layout, "送样人:", "submitter")
        form_layout.addWidget(row2)
        
        # 第三行: 送样单位, 进样日期
        row3 = QWidget()
        row3_layout = QHBoxLayout(row3)
        row3_layout.setContentsMargins(0, 0, 0, 0)
        row3_layout.setSpacing(20)
        self.add_text_field(row3_layout, "送样单位:", "submitting_unit")
        self.add_date_field(row3_layout, "进样日期:", "injection_date")
        form_layout.addWidget(row3)
        
        # 第四行: 进样时间, 数据文件
        row4 = QWidget()
        row4_layout = QHBoxLayout(row4)
        row4_layout.setContentsMargins(0, 0, 0, 0)
        row4_layout.setSpacing(20)
        self.add_time_field(row4_layout, "进样时间:", "injection_time")
        self.add_readonly_field(row4_layout, "数据文件:", "data_file")
        form_layout.addWidget(row4)
        
        # 第五行: 分析仪器, 测试方法/标准
        row5 = QWidget()
        row5_layout = QHBoxLayout(row5)
        row5_layout.setContentsMargins(0, 0, 0, 0)
        row5_layout.setSpacing(20)
        self.add_combo_field(row5_layout, "分析仪器:", "instrument", 
                           ["", "GC-MS", "GC-FID"])
        self.add_text_field(row5_layout, "测试方法/标准:", "test_method")
        form_layout.addWidget(row5)
        
        # 第六行: 进样量, 色谱柱
        row6 = QWidget()
        row6_layout = QHBoxLayout(row6)
        row6_layout.setContentsMargins(0, 0, 0, 0)
        row6_layout.setSpacing(20)
        self.add_text_field(row6_layout, "进样量:", "injection_volume")
        self.add_combo_field(row6_layout, "色谱柱:", "column", 
                           ["", "Agilent L100 m, D0.20 mm, F0.5 μm, PONA 柱", 
                            "Agilent L100 m, D0.25 mm, F0.5 μm, PONA 柱",
                            "Agilent L50 m, D0.20 mm, F0.5 μm, PONA 柱",
                            "Agilent L50 m, D0.25 mm, F0.5 μm, PONA 柱"])
        form_layout.addWidget(row6)
        
        # 第七行: 检测器, 载气
        row7 = QWidget()
        row7_layout = QHBoxLayout(row7)
        row7_layout.setContentsMargins(0, 0, 0, 0)
        row7_layout.setSpacing(20)
        self.add_combo_field(row7_layout, "检测器:", "detector", 
                           ["", "GC8890 - MS5977", "GC2030 - FID", "GC8890"])
        self.add_combo_field(row7_layout, "载气:", "carrier_gas", 
                           ["", "氮气", "氦气"])
        form_layout.addWidget(row7)
        
        # 第八行: 甲烷出峰时间, 色谱处理软件
        row8 = QWidget()
        row8_layout = QHBoxLayout(row8)
        row8_layout.setContentsMargins(0, 0, 0, 0)
        row8_layout.setSpacing(20)
        self.add_text_field(row8_layout, "甲烷出峰时间(0.000～12.000):", "methane_time", required=True)
        self.add_combo_field(row8_layout, "色谱处理软件:", "chroma_software", 
                           ["", "Agilent MassHunter Workstation, V12.0", 
                            "Agilent Openlab CDS Chemstation Edition, C.01.10",
                            "Agilent Openlab CDS 2.8"])
        form_layout.addWidget(row8)
        
        # 第九行: 分析员, 审核人
        row9 = QWidget()
        row9_layout = QHBoxLayout(row9)
        row9_layout.setContentsMargins(0, 0, 0, 0)
        row9_layout.setSpacing(20)
        self.add_text_field(row9_layout, "分析员:", "analyst")
        self.add_text_field(row9_layout, "审核人:", "reviewer")
        form_layout.addWidget(row9)
        
        # 第十行: 批准人, 分析日期
        row10 = QWidget()
        row10_layout = QHBoxLayout(row10)
        row10_layout.setContentsMargins(0, 0, 0, 0)
        row10_layout.setSpacing(20)
        self.add_text_field(row10_layout, "批准人:", "approver")
        self.add_readonly_date_field(row10_layout, "分析日期:", "analysis_date")
        form_layout.addWidget(row10)
        
        # 设置数据文件和分析日期的初始值
        self.update_readonly_fields()
        
        scroll_area.setWidget(form_container)
        main_layout.addWidget(scroll_area)
        
        # 底部按钮
        footer_widget = QWidget()
        footer_widget.setFixedHeight(45)
        footer_layout = QHBoxLayout(footer_widget)
        footer_layout.setContentsMargins(0, 5, 0, 0)
        
        button_container = QWidget()
        button_layout = QHBoxLayout(button_container)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(20)
        
        self.cancel_button = QPushButton('取消')
        self.cancel_button.setObjectName("cancel_button")
        self.cancel_button.setFixedSize(120, 32)
        
        self.import_button = QPushButton('确认导入')
        self.import_button.setObjectName("import_button")
        self.import_button.setStyleSheet("""
            QPushButton#import_button {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton#import_button:hover {
                background-color: #3a76d8;
            }
            QPushButton#import_button:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        self.import_button.setFixedSize(120, 32)
        self.import_button.setEnabled(False)  # 初始状态为禁用
        
        self.cancel_button.clicked.connect(self.reject)
        self.import_button.clicked.connect(self.accept)
        
        button_layout.addStretch()
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.import_button)
        button_layout.addStretch()
        
        footer_layout.addWidget(button_container)
        main_layout.addWidget(footer_widget)
        
        # 添加样品名称和甲烷出峰时间字段的文本变化监听
        self.sample_name_edit.textChanged.connect(self.validate_required_fields)
        self.methane_time_edit.textChanged.connect(self.validate_required_fields)
    
    def add_text_field(self, layout, label_text, field_name, required=False):
        """创建文本输入字段"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 15)
        field_layout.setSpacing(8)
        
        # 标签
        label = QLabel(label_text)
        if required:
            label.setText(f"{label_text} *")
            label.setStyleSheet("color: #333333; font-weight: bold; font-size: 13px;")
        else:
            label.setStyleSheet("color: #333333; font-size: 13px;")
        field_layout.addWidget(label)
        
        # 输入框
        from PyQt5.QtWidgets import QLineEdit
        edit = QLineEdit()
        edit.setObjectName(field_name)
        edit.setFixedHeight(32)
        edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 13px;
                color: black;
                min-height: 16px;
            }
            QLineEdit:hover {
                border-color: #c0c4cc;
            }
            QLineEdit:focus {
                border: 1px solid #409eff;
            }
        """)
        field_layout.addWidget(edit)
        
        # 保存引用
        setattr(self, f"{field_name}_edit", edit)
        layout.addWidget(field_container)
    
    def add_combo_field(self, layout, label_text, field_name, options):
        """创建下拉选择字段"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 15)
        field_layout.setSpacing(8)
        
        # 标签
        label = QLabel(label_text)
        label.setStyleSheet("color: #333333; font-size: 13px;")
        field_layout.addWidget(label)
        
        # Create custom dropdown widget instead of QComboBox
        dropdown_widget = QWidget()
        dropdown_widget.setFixedHeight(32)
        dropdown_layout = QVBoxLayout(dropdown_widget)
        dropdown_layout.setContentsMargins(0, 0, 0, 0)
        dropdown_layout.setSpacing(0)
        
        # Create input field (read-only)
        input_field = QLineEdit()
        input_field.setReadOnly(True)
        input_field.setText("请选择...")
        input_field.setCursor(Qt.PointingHandCursor)
        input_field.setStyleSheet("""
            QLineEdit {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 13px;
                color: black;
                min-height: 16px;
            }
            QLineEdit:hover {
                border-color: #c0c4cc;
            }
            QLineEdit:focus {
                border: 1px solid #409eff;
            }
        """)
        dropdown_layout.addWidget(input_field)
        
        # Create popup window
        popup = QWidget(self)
        popup.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_ShowWithoutActivating)
        popup.setFocusPolicy(Qt.NoFocus)
        popup.setStyleSheet("""
            QWidget {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                background-color: white;
            }
        """)
        popup_layout = QVBoxLayout(popup)
        popup_layout.setContentsMargins(0, 0, 0, 0)
        popup_layout.setSpacing(0)
        
        # Create list widget
        list_widget = QListWidget()
        list_widget.setFocusPolicy(Qt.StrongFocus)
        list_widget.setFrameShape(QFrame.NoFrame)
        list_widget.setStyleSheet("""
            QListWidget {
                border: none;
                background-color: white;
                outline: none;
            }
            QListWidget::item {
                height: 28px;
                padding-left: 10px;
                color: black;
                background-color: white;
            }
            QListWidget::item:hover {
                background-color: #ecf5ff;
            }
            QListWidget::item:selected {
                background-color: #edf5ff;
                color: #409eff;
            }
            QScrollBar:vertical {
                border: none;
                background-color: #f0f0f0;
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
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        popup_layout.addWidget(list_widget)
        popup.hide()
        
        # Add options to list widget
        for option in options:
            if option.strip():  # 只添加非空的选项
                item = QListWidgetItem(option)
                list_widget.addItem(item)
        
        # Store references to prevent garbage collection (除了event_filter)
        dropdown_widget.input_field = input_field
        dropdown_widget.popup = popup
        dropdown_widget.list_widget = list_widget
        dropdown_widget._current_text = "请选择..."
        
        def update_list_items():
            """更新列表项，根据当前选择状态决定是否显示'清空选择'"""
            list_widget.clear()
            
            # 如果当前已选择了非默认项，则添加"清空选择"选项
            current_text = getattr(dropdown_widget, '_current_text', "请选择...")
            if current_text and current_text != "请选择...":
                clear_item = QListWidgetItem("清空选择")
                list_widget.addItem(clear_item)
            
            # 添加其他选项（过滤空字符串）
            for option in options:
                if option.strip():  # 只添加非空的选项
                    item = QListWidgetItem(option)
                    list_widget.addItem(item)
        
        def show_list():
            if len(options) == 0:
                return
            
            # 更新列表项
            update_list_items()
            
            if list_widget.count() == 0:
                return
            
            # Update popup position
            input_global_rect = QRect(
                input_field.mapToGlobal(QPoint(0, 0)),
                input_field.size()
            )
            
            popup_width = input_global_rect.width()
            item_count = min(list_widget.count(), 8)  # Show max 8 items
            item_count = max(item_count, 1)
            item_height = 28
            popup_height = item_count * item_height
            
            x = input_global_rect.x()
            y = input_global_rect.bottom() + 2
            
            popup.setGeometry(x, y, popup_width, popup_height)
            popup.show()
            popup.raise_()
            list_widget.setFocus()
        
        def hide_list():
            popup.hide()
        
        def on_item_selected(item):
            selected_text = item.text()
            if selected_text == "清空选择":
                input_field.setText("请选择...")
                dropdown_widget._current_text = "请选择..."
            else:
                input_field.setText(selected_text)
                dropdown_widget._current_text = selected_text
            hide_list()
        
        def toggle_list():
            if popup.isVisible():
                popup.hide()
            else:
                show_list()
        
        # Connect signals
        input_field.mousePressEvent = lambda event: toggle_list()
        list_widget.itemClicked.connect(on_item_selected)
        
        # Install event filter to handle clicks outside popup
        class PopupEventFilter(QObject):
            def __init__(self, popup_widget, input_widget):
                super().__init__()
                self.popup_widget = popup_widget
                self.input_widget = input_widget
            
            def eventFilter(self, obj, event):
                if event.type() == event.MouseButtonPress:
                    if self.popup_widget.isVisible():
                        global_pos = event.globalPos()
                        if not self.popup_widget.geometry().contains(global_pos) and \
                           not self.input_widget.geometry().contains(self.input_widget.mapFromGlobal(global_pos)):
                            self.popup_widget.hide()
                return False
        
        event_filter = PopupEventFilter(popup, input_field)
        self.installEventFilter(event_filter)
        
        # 现在设置event_filter引用
        dropdown_widget.event_filter = event_filter
        
        # Add currentText method to mimic QComboBox
        def currentText():
            return getattr(dropdown_widget, '_current_text', "请选择...")
        dropdown_widget.currentText = currentText
        
        field_layout.addWidget(dropdown_widget)
        
        # 保存引用
        setattr(self, f"{field_name}_combo", dropdown_widget)
        layout.addWidget(field_container)
    
    def add_date_field(self, layout, label_text, field_name):
        """创建日期选择字段"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 15)
        field_layout.setSpacing(8)
        
        # 标签
        label = QLabel(label_text)
        label.setStyleSheet("color: #333333; font-size: 13px;")
        field_layout.addWidget(label)
        
        # 日期输入框
        from PyQt5.QtWidgets import QLineEdit
        date_edit = QLineEdit()
        date_edit.setObjectName(field_name)
        date_edit.setPlaceholderText("请选择日期")
        date_edit.setReadOnly(True)
        date_edit.setFixedHeight(32)
        date_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 13px;
                color: black;
                min-height: 16px;
            }
            QLineEdit:hover {
                border-color: #c0c4cc;
            }
            QLineEdit:focus {
                border: 1px solid #409eff;
            }
        """)
        
        # 日期选择功能
        def show_date_picker():
            from PyQt5.QtWidgets import QCalendarWidget, QVBoxLayout, QDialog, QPushButton
            from PyQt5.QtCore import QDate
            
            dialog = QDialog(self)
            dialog.setWindowTitle("选择日期")
            dialog.setFixedSize(320, 280)
            dialog.setStyleSheet("""
                QDialog {
                    background-color: white;
                    border-radius: 8px;
                    color: black;
                }
                QCalendarWidget {
                    background-color: white;
                    selection-background-color: #409eff;
                    selection-color: white;
                    color: black;
                }
                QCalendarWidget QTableView {
                    border: none;
                    background-color: white;
                    color: black;
                    gridline-color: #e0e0e0;
                }
                QCalendarWidget QWidget {
                    alternate-background-color: white;
                    color: black;
                }
                QCalendarWidget QAbstractItemView:enabled {
                    background-color: white;
                    color: black;
                }
                QCalendarWidget QAbstractItemView::item {
                    color: black;
                    background-color: white;
                    border: none;
                    padding: 5px;
                }
                QCalendarWidget QAbstractItemView::item:selected {
                    background-color: #409eff;
                    color: white;
                }
                QCalendarWidget QAbstractItemView::item:hover {
                    background-color: #ecf5ff;
                    color: black;
                }
                QCalendarWidget QToolButton {
                    background-color: transparent;
                    border: none;
                    color: black;
                    font-size: 14px;
                    font-weight: bold;
                    padding: 4px;
                }
                QCalendarWidget QToolButton:hover {
                    background-color: #f0f0f0;
                    border-radius: 4px;
                    color: black;
                }
                QCalendarWidget QToolButton::menu-indicator {
                    image: none;
                    width: 0px;
                    height: 0px;
                }
                QCalendarWidget QToolButton::menu-arrow {
                    image: none;
                    width: 0px;
                    height: 0px;
                }
                QCalendarWidget QSpinBox {
                    background-color: white;
                    border: 1px solid #dcdfe6;
                    border-radius: 4px;
                    padding: 2px 5px;
                    font-size: 14px;
                    color: black;
                }
                QCalendarWidget QSpinBox::up-button {
                    width: 0px;
                    height: 0px;
                    border: none;
                }
                QCalendarWidget QSpinBox::down-button {
                    width: 0px;
                    height: 0px;
                    border: none;
                }
                QCalendarWidget QSpinBox::up-arrow {
                    image: none;
                    width: 0px;
                    height: 0px;
                }
                QCalendarWidget QSpinBox::down-arrow {
                    image: none;
                    width: 0px;
                    height: 0px;
                }
                QCalendarWidget QHeaderView::section {
                    background-color: #f5f5f5;
                    color: black;
                    border: 1px solid #e0e0e0;
                    padding: 3px;
                    font-weight: bold;
                }
                QPushButton {
                    background-color: #409eff;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    padding: 8px 16px;
                    font-size: 13px;
                }
                QPushButton:hover {
                    background-color: #66b3ff;
                }
            """)
            
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(10, 10, 10, 10)
            
            calendar = QCalendarWidget()
            calendar.setSelectedDate(QDate.currentDate())
            layout.addWidget(calendar)
            
            button_layout = QHBoxLayout()
            button_layout.addStretch()
            
            clear_btn = QPushButton("清空")
            clear_btn.setStyleSheet("""
                QPushButton {
                    background-color: #6c757d;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    padding: 8px 16px;
                    font-size: 13px;
                }
                QPushButton:hover {
                    background-color: #5a6268;
                }
            """)
            
            ok_btn = QPushButton("确定")
            
            button_layout.addWidget(clear_btn)
            button_layout.addWidget(ok_btn)
            layout.addLayout(button_layout)
            
            def clear_date():
                date_edit.clear()
                dialog.accept()
                
            def confirm_date():
                selected_date = calendar.selectedDate()
                date_edit.setText(selected_date.toString("yyyy-MM-dd"))
                dialog.accept()
            
            clear_btn.clicked.connect(clear_date)
            ok_btn.clicked.connect(confirm_date)
            
            dialog.exec_()
        
        # 点击输入框时显示日期选择器
        date_edit.mousePressEvent = lambda event: show_date_picker()
        
        field_layout.addWidget(date_edit)
        
        # 保存引用
        setattr(self, f"{field_name}_date", date_edit)
        layout.addWidget(field_container)
    
    def add_time_field(self, layout, label_text, field_name):
        """创建时间选择字段"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 15)
        field_layout.setSpacing(8)
        
        # 标签
        label = QLabel(label_text)
        label.setStyleSheet("color: #333333; font-size: 13px;")
        field_layout.addWidget(label)
        
        # 时间输入框
        from PyQt5.QtWidgets import QLineEdit
        time_edit = QLineEdit()
        time_edit.setObjectName(field_name)
        time_edit.setPlaceholderText("请选择时间")
        time_edit.setReadOnly(True)
        time_edit.setFixedHeight(32)
        time_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 13px;
                color: black;
                min-height: 16px;
            }
            QLineEdit:hover {
                border-color: #c0c4cc;
            }
            QLineEdit:focus {
                border: 1px solid #409eff;
            }
        """)
        
        # 时间选择功能
        def show_time_picker():
            from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QSpinBox, QLabel, QPushButton
            from PyQt5.QtCore import Qt
            
            dialog = QDialog(self)
            dialog.setWindowTitle("选择时间")
            dialog.setFixedSize(280, 260)
            dialog.setStyleSheet("""
                QDialog {
                    background-color: white;
                    border: 1px solid #dcdfe6;
                    border-radius: 12px;
                    color: black;
                }
                QLabel {
                    font-size: 18px;
                    font-weight: 500;
                    color: black;
                    margin: 10px 0;
                }
                QPushButton {
                    background-color: #409eff;
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 10px 20px;
                    font-size: 14px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #66b3ff;
                }
            """)
            
            layout = QVBoxLayout(dialog)
            layout.setContentsMargins(20, 15, 20, 20)
            layout.setSpacing(15)
            
            # 时间选择区域
            time_layout = QHBoxLayout()
            time_layout.setAlignment(Qt.AlignCenter)
            time_layout.setSpacing(25)
            
            # 小时列表
            from PyQt5.QtWidgets import QListWidget, QListWidgetItem
            from datetime import datetime
            current_time = datetime.now()
            
            hour_list = QListWidget()
            hour_list.setFixedSize(70, 150)
            for i in range(24):
                item = QListWidgetItem(f"{i:02d}")
                item.setTextAlignment(Qt.AlignCenter)
                hour_list.addItem(item)
            hour_list.setCurrentRow(current_time.hour)  # 默认选择当前小时
            hour_list.setStyleSheet("""
                QListWidget {
                    border: none;
                    border-radius: 8px;
                    background-color: white;
                    font-size: 14px;
                    font-weight: 500;
                    outline: none;
                    color: black;
                }
                QListWidget::item {
                    height: 15px;
                    padding: 5px;
                    border: none;
                    margin: 1px;
                    border-radius: 4px;
                    background-color: white;
                    color: black;
                }
                QListWidget::item:selected {
                    background-color: #409eff;
                    color: white;
                    border-radius: 6px;
                }
                QListWidget::item:hover:!selected {
                    background-color: #f0f0f0;
                    color: black;
                }
                QScrollBar:vertical {
                    border: none;
                    background: transparent;
                    width: 8px;
                    border-radius: 4px;
                }
                QScrollBar::handle:vertical {
                    background: #c0c0c0;
                    border-radius: 4px;
                    min-height: 20px;
                }
                QScrollBar::handle:vertical:hover {
                    background: #a0a0a0;
                }
                QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                    height: 0px;
                }
                QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                    background: transparent;
                }
            """)
            
            # 分钟列表
            minute_list = QListWidget()
            minute_list.setFixedSize(70, 150)
            for i in range(60):
                item = QListWidgetItem(f"{i:02d}")
                item.setTextAlignment(Qt.AlignCenter)
                minute_list.addItem(item)
            minute_list.setCurrentRow(current_time.minute)  # 默认选择当前分钟
            minute_list.setStyleSheet("""
                QListWidget {
                    border: none;
                    border-radius: 8px;
                    background-color: white;
                    font-size: 14px;
                    font-weight: 500;
                    outline: none;
                    color: black;
                }
                QListWidget::item {
                    height: 15px;
                    padding: 5px;
                    border: none;
                    margin: 1px;
                    border-radius: 4px;
                    background-color: white;
                    color: black;
                }
                QListWidget::item:selected {
                    background-color: #409eff;
                    color: white;
                    border-radius: 6px;
                }
                QListWidget::item:hover:!selected {
                    background-color: #f0f0f0;
                    color: black;
                }
                QScrollBar:vertical {
                    border: none;
                    background: transparent;
                    width: 8px;
                    border-radius: 4px;
                }
                QScrollBar::handle:vertical {
                    background: #c0c0c0;
                    border-radius: 4px;
                    min-height: 20px;
                }
                QScrollBar::handle:vertical:hover {
                    background: #a0a0a0;
                }
                QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                    height: 0px;
                }
                QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                    background: transparent;
                }
            """)
            
            time_layout.addWidget(hour_list)
            time_layout.addWidget(minute_list)
            
            layout.addLayout(time_layout)
            
            # 按钮区域
            button_layout = QHBoxLayout()
            button_layout.setSpacing(15)
            button_layout.setContentsMargins(0, 20, 0, 0)
            
            clear_btn = QPushButton("清空")
            clear_btn.setFixedSize(90, 36)
            clear_btn.setStyleSheet("""
                QPushButton {
                    background-color: white;
                    color: #6c757d;
                    border: 1px solid #dee2e6;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-size: 14px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #e9ecef;
                    border-color: #adb5bd;
                }
            """)
            
            ok_btn = QPushButton("确定")
            ok_btn.setFixedSize(90, 36)
            ok_btn.setStyleSheet("""
                QPushButton {
                    background-color: #409eff;
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-size: 14px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #66b3ff;
                }
            """)
            
            button_layout.addStretch()
            button_layout.addWidget(clear_btn)
            button_layout.addWidget(ok_btn)
            button_layout.addStretch()
            layout.addLayout(button_layout)
            
            def clear_time():
                time_edit.clear()
                dialog.accept()
                
            def confirm_time():
                hour = hour_list.currentRow()
                minute = minute_list.currentRow()
                time_str = f"{hour:02d}:{minute:02d}"
                time_edit.setText(time_str)
                dialog.accept()
            
            clear_btn.clicked.connect(clear_time)
            ok_btn.clicked.connect(confirm_time)
            
            dialog.exec_()
        
        # 点击输入框时显示时间选择器
        time_edit.mousePressEvent = lambda event: show_time_picker()
        
        field_layout.addWidget(time_edit)
        
        # 保存引用
        setattr(self, f"{field_name}_time", time_edit)
        layout.addWidget(field_container)
    
    def add_readonly_field(self, layout, label_text, field_name):
        """创建只读文本字段"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 15)
        field_layout.setSpacing(8)
        
        # 标签
        label = QLabel(label_text)
        label.setStyleSheet("color: #333333; font-size: 13px;")
        field_layout.addWidget(label)
        
        # 只读输入框
        from PyQt5.QtWidgets import QLineEdit
        edit = QLineEdit()
        edit.setObjectName(field_name)
        edit.setFixedHeight(32)
        edit.setReadOnly(True)
        
        # 特殊处理数据文件字段，优化长路径显示
        if field_name == "data_file":
            edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #dcdfe6;
                    border-radius: 4px;
                    padding: 5px 10px;
                    background-color: #f8f9fa;
                    font-size: 12px;
                    color: #555;
                    min-height: 16px;
                    text-align: left;
                }
            """)
            # 设置光标位置到末尾，以便显示文件名部分
            edit.setCursorPosition(0)
        else:
            edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #dcdfe6;
                    border-radius: 4px;
                    padding: 5px 10px;
                    background-color: #f8f9fa;
                    font-size: 13px;
                    color: #666;
                    min-height: 16px;
                }
            """)
        
        field_layout.addWidget(edit)
        
        # 保存引用
        setattr(self, f"{field_name}_edit", edit)
        layout.addWidget(field_container)
    
    def add_readonly_date_field(self, layout, label_text, field_name):
        """创建只读日期字段"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 15)
        field_layout.setSpacing(8)
        
        # 标签
        label = QLabel(label_text)
        label.setStyleSheet("color: #333333; font-size: 13px;")
        field_layout.addWidget(label)
        
        # 只读日期显示
        from PyQt5.QtWidgets import QLineEdit
        edit = QLineEdit()
        edit.setObjectName(field_name)
        edit.setFixedHeight(32)
        edit.setReadOnly(True)
        edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: #f8f9fa;
                font-size: 13px;
                color: #666;
                min-height: 16px;
            }
        """)
        field_layout.addWidget(edit)
        
        # 保存引用
        setattr(self, f"{field_name}_edit", edit)
        layout.addWidget(field_container)
    
    def update_readonly_fields(self):
        """更新只读字段的值"""
        # 数据文件：显示完整的文件路径
        if hasattr(self, 'file_path') and self.file_path:
            import os
            if os.path.isfile(self.file_path):
                # 显示完整文件路径
                self.data_file_edit.setText(self.file_path)
                # 设置工具提示显示完整路径
                self.data_file_edit.setToolTip(self.file_path)
                # 将光标定位到末尾，以便显示文件名部分
                self.data_file_edit.setCursorPosition(len(self.file_path))
            else:
                self.data_file_edit.setText(self.file_path)
                self.data_file_edit.setToolTip(self.file_path)
                # 将光标定位到末尾
                self.data_file_edit.setCursorPosition(len(self.file_path))
        
        # 分析日期：自动填写当前系统日期
        from datetime import datetime
        current_date = datetime.now().strftime("%Y-%m-%d")
        self.analysis_date_edit.setText(current_date)
    
    def set_file_path(self, file_path):
        """设置所选文件路径"""
        self.file_path = file_path
        if os.path.isfile(file_path):
            self.file_path_edit.setText(file_path)
            self.file_path_edit.setToolTip(file_path)
        else:
            # 如果是多文件选择的描述文本
            self.file_path_edit.setText(file_path)
            self.file_path_edit.setToolTip(file_path)
            
        self.file_path_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 13px;
                min-height: 25px;
                color: black;
            }
        """)
        
        # 更新只读字段
        self.update_readonly_fields()
    
    def validate_required_fields(self):
        """验证必填字段"""
        sample_name = self.sample_name_edit.text().strip()
        methane_time = self.methane_time_edit.text().strip()
        
        # 检查样品名称是否已填写
        sample_name_valid = len(sample_name) > 0
        
        # 检查甲烷出峰时间
        methane_time_valid = False
        if methane_time:
            try:
                methane_value = float(methane_time)
                # 检查甲烷出峰时间是否在0.000到12.000范围内
                methane_time_valid = 0.000 <= methane_value <= 12.000
                
                # 更新甲烷出峰时间输入框的样式
                if methane_time_valid:
                    self.methane_time_edit.setStyleSheet("""
                        QLineEdit {
                            border: 1px solid #dcdfe6;
                            border-radius: 4px;
                            padding: 5px 10px;
                            background-color: white;
                            font-size: 13px;
                            color: black;
                            min-height: 16px;
                        }
                        QLineEdit:hover {
                            border-color: #c0c4cc;
                        }
                        QLineEdit:focus {
                            border: 1px solid #409eff;
                        }
                    """)
                else:
                    self.methane_time_edit.setStyleSheet("""
                        QLineEdit {
                            border: 2px solid #f56c6c;
                            border-radius: 4px;
                            padding: 5px 10px;
                            background-color: #fef0f0;
                            font-size: 13px;
                            color: #333333;
                            min-height: 16px;
                        }
                    """)
            except ValueError:
                self.methane_time_edit.setStyleSheet("""
                    QLineEdit {
                        border: 2px solid #f56c6c;
                        border-radius: 4px;
                        padding: 5px 10px;
                        background-color: #fef0f0;
                        font-size: 13px;
                        color: #333333;
                        min-height: 16px;
                    }
                """)
        
        # 更新确认按钮状态
        all_valid = sample_name_valid and methane_time_valid
        self.import_button.setEnabled(all_valid)
    
    def accept(self):
        """验证表单并关闭对话框"""
        sample_name = self.sample_name_edit.text().strip()
        methane_time = self.methane_time_edit.text().strip()
        
        # 检查样品名称
        if not sample_name:
            MessageDialog.warning(self, '验证失败', '请输入样品名称')
            return
        
        # 检查甲烷出峰时间
        try:
            if not methane_time:
                MessageDialog.warning(self, '验证失败', '请输入甲烷出峰时间')
                return
                
            methane_value = float(methane_time)
            
            # 检查甲烷出峰时间是否在0.000到12.000范围内
            if not (0.000 <= methane_value <= 12.000):
                MessageDialog.warning(self, '验证失败', '请核对"甲烷出峰时间"，该值必须在0.000到12.000范围内')
                return
                
        except ValueError:
            MessageDialog.warning(self, '验证失败', '甲烷出峰时间必须是有效的数字')
            return
            
        # 验证通过，关闭对话框
        super().accept()
    
    def get_sample_info(self):
        """获取样品信息"""
        self.sample_info = {
            'sample_name': self.sample_name_edit.text().strip(),
            'sample_type': self.sample_type_combo.currentText().strip() if self.sample_type_combo.currentText() != "请选择..." else "",
            'receive_date': self.receive_date_date.text().strip(),
            'submitter': self.submitter_edit.text().strip(),
            'submitting_unit': self.submitting_unit_edit.text().strip(),
            'injection_date': self.injection_date_date.text().strip(),
            'injection_time': self.injection_time_time.text().strip(),
            'data_file': self.data_file_edit.text().strip(),
            'instrument': self.instrument_combo.currentText().strip() if self.instrument_combo.currentText() != "请选择..." else "",
            'test_method': self.test_method_edit.text().strip(),
            'injection_volume': self.injection_volume_edit.text().strip(),
            'column': self.column_combo.currentText().strip() if self.column_combo.currentText() != "请选择..." else "",
            'detector': self.detector_combo.currentText().strip() if self.detector_combo.currentText() != "请选择..." else "",
            'carrier_gas': self.carrier_gas_combo.currentText().strip() if self.carrier_gas_combo.currentText() != "请选择..." else "",
            'methane_time': self.methane_time_edit.text().strip(),
            'chroma_software': self.chroma_software_combo.currentText().strip() if self.chroma_software_combo.currentText() != "请选择..." else "",
            'analyst': self.analyst_edit.text().strip(),
            'reviewer': self.reviewer_edit.text().strip(),
            'approver': self.approver_edit.text().strip(),
            'analysis_date': self.analysis_date_edit.text().strip(),
        }
        return self.sample_info


class ReferenceLibraryInfoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.library_info = {}
        self.file_path = ""
        self.initUI()
        
    def initUI(self):
        self.setWindowTitle('参考峰校正库信息填写')
        self.setFixedSize(700, 580)
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f7fa;
                border-radius: 5px;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
                background-color: transparent;
                margin: 0px;
                padding: 0px;
            }
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:pressed {
                background-color: #2a66c8;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
            QPushButton#cancel_button {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
            }
            QPushButton#cancel_button:hover {
                background-color: #e9ecef;
            }
            QPushButton#cancel_button:pressed {
                background-color: #dee2e6;
            }
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 3px 8px;
                background-color: white !important;
                font-size: 14px;
                min-height: 22px;
                color: #333333;
            }
            QLineEdit:focus {
                border-color: #409eff;
            }
            QTextEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px;
                background-color: white !important;
                font-size: 14px;
                color: #333333;
            }
            QTextEdit:focus {
                border-color: #409eff;
            }
            QWidget {
                background-color: #f5f7fa;
            }
        """)
        
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 15, 30, 20)
        main_layout.setSpacing(0)
        
        # 文件选择区域
        file_container = QWidget()
        file_container.setFixedHeight(32)
        file_layout = QHBoxLayout(file_container)
        file_layout.setContentsMargins(0, 0, 0, 0)
        file_layout.setSpacing(5)
        
        file_label = QLabel('已选中文件:')
        file_layout.addWidget(file_label)
        
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        self.file_path_edit.setPlaceholderText("未选择文件")
        file_layout.addWidget(self.file_path_edit)
        
        main_layout.addWidget(file_container)
        
        # 指示文本
        instruction_container = QWidget()
        instruction_container.setFixedHeight(24)
        instruction_layout = QHBoxLayout(instruction_container)
        instruction_layout.setContentsMargins(0, 0, 0, 0)
        
        tip_label = QLabel('请按需补充参考峰校正库信息，其中库名称必填')
        tip_label.setStyleSheet("color: #666666; font-size: 13px;")
        instruction_layout.addWidget(tip_label)
        
        main_layout.addWidget(instruction_container)
        
        # 表单区域
        form_container = QWidget()
        form_container.setStyleSheet("QWidget { background-color: #f5f7fa; }")
        form_layout = QVBoxLayout(form_container)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(15)
        
        # 表单行 1
        row1 = QWidget()
        row1_layout = QHBoxLayout(row1)
        row1_layout.setContentsMargins(0, 0, 5, 5)
        row1_layout.setSpacing(20)
        self.add_form_field(row1_layout, "库名称:", "library_name", True)
        self.add_form_field(row1_layout, "版本:", "version")
        form_layout.addWidget(row1)
        
        # 表单行 2
        row2 = QWidget()
        row2_layout = QHBoxLayout(row2)
        row2_layout.setContentsMargins(0, 0, 5, 5)
        row2_layout.setSpacing(20)
        self.add_form_field(row2_layout, "创建者:", "creator")
        self.add_form_field(row2_layout, "适用仪器:", "applicable_instrument")
        form_layout.addWidget(row2)
        
        # 表单行 3
        row3 = QWidget()
        row3_layout = QHBoxLayout(row3)
        row3_layout.setContentsMargins(0, 0, 5, 5)
        row3_layout.setSpacing(20)
        self.add_form_field(row3_layout, "色谱柱类型:", "column_type")
        self.add_form_field(row3_layout, "载气:", "carrier_gas")
        form_layout.addWidget(row3)
        
        # 表单行 4 - 温度程序（占两列）
        row4 = QWidget()
        row4_layout = QHBoxLayout(row4)
        row4_layout.setContentsMargins(0, 0, 5, 5)
        row4_layout.setSpacing(20)
        self.add_form_field(row4_layout, "温度程序:", "temperature_program")
        # 添加一个空的占位widget以保持布局一致
        spacer_widget = QWidget()
        row4_layout.addWidget(spacer_widget)
        form_layout.addWidget(row4)
        
        # 表单行 5 - 描述和备注（占两列）
        row5 = QWidget()
        row5_layout = QVBoxLayout(row5)
        row5_layout.setContentsMargins(0, 0, 5, 5)
        row5_layout.setSpacing(10)
        
        # 描述字段
        desc_container = QWidget()
        desc_layout = QVBoxLayout(desc_container)
        desc_layout.setContentsMargins(0, 0, 0, 10)
        desc_layout.setSpacing(6)
        
        desc_label = QLabel("描述:")
        desc_layout.addWidget(desc_label)
        
        self.description_edit = QLineEdit()
        self.description_edit.setObjectName("description")
        self.description_edit.setFixedHeight(30)
        desc_layout.addWidget(self.description_edit)
        
        row5_layout.addWidget(desc_container)
        
        # 备注字段
        notes_container = QWidget()
        notes_layout = QVBoxLayout(notes_container)
        notes_layout.setContentsMargins(0, 0, 0, 10)
        notes_layout.setSpacing(6)
        
        notes_label = QLabel("备注:")
        notes_layout.addWidget(notes_label)
        
        self.notes_edit = QLineEdit()
        self.notes_edit.setObjectName("notes")
        self.notes_edit.setFixedHeight(30)
        notes_layout.addWidget(self.notes_edit)
        
        row5_layout.addWidget(notes_container)
        
        form_layout.addWidget(row5)
        
        main_layout.addWidget(form_container)
        main_layout.addStretch(1)
        
        # 底部按钮
        footer_widget = QWidget()
        footer_widget.setFixedHeight(45)
        footer_layout = QHBoxLayout(footer_widget)
        footer_layout.setContentsMargins(0, 5, 0, 0)
        
        button_container = QWidget()
        button_layout = QHBoxLayout(button_container)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(20)
        
        self.cancel_button = QPushButton('取消')
        self.cancel_button.setObjectName("cancel_button")
        self.cancel_button.setFixedSize(120, 32)
        
        self.import_button = QPushButton('确认导入')
        self.import_button.setObjectName("import_button")
        self.import_button.setStyleSheet("""
            QPushButton#import_button {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton#import_button:hover {
                background-color: #3a76d8;
            }
            QPushButton#import_button:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        self.import_button.setFixedSize(120, 32)
        self.import_button.setEnabled(False)  # 初始状态为禁用
        
        self.cancel_button.clicked.connect(self.reject)
        self.import_button.clicked.connect(self.accept)
        
        button_layout.addStretch()
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.import_button)
        button_layout.addStretch()
        
        footer_layout.addWidget(button_container)
        main_layout.addWidget(footer_widget)
        
        # 添加库名称字段的文本变化监听
        self.library_name_edit.textChanged.connect(self.validate_library_name)
    
    def add_form_field(self, layout, label_text, field_name, required=False):
        """创建单个表单字段并添加到布局中"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 10)
        field_layout.setSpacing(6)
        
        # 标签
        label = QLabel(label_text)
        if required:
            label.setText(f"{label_text} *")
            label.setStyleSheet("color: #333333; font-weight: bold;")
        field_layout.addWidget(label)
        
        # 输入框
        edit = QLineEdit()
        edit.setObjectName(field_name)
        edit.setFixedHeight(30)
        field_layout.addWidget(edit)
        
        # 保存引用以便后续访问
        setattr(self, f"{field_name}_edit", edit)
        
        # 添加到主布局
        layout.addWidget(field_container)
    
    def set_file_path(self, file_path):
        """设置所选文件路径"""
        self.file_path = file_path
        if os.path.isfile(file_path):
            self.file_path_edit.setText(file_path)
            self.file_path_edit.setToolTip(file_path)
        else:
            # 如果是多文件选择的描述文本
            self.file_path_edit.setText(file_path)
            self.file_path_edit.setToolTip(file_path)
            
        self.file_path_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 13px;
                min-height: 25px;
                color: #28a745;
            }
        """)
    
    def validate_library_name(self):
        """验证库名称是否已填写，更新确认按钮状态"""
        library_name = self.library_name_edit.text().strip()
        
        # 确保输入字段有值
        is_valid = len(library_name) > 0
            
        # 更新确认按钮状态
        self.import_button.setEnabled(is_valid)
    
    def accept(self):
        """验证表单并关闭对话框"""
        library_name = self.library_name_edit.text().strip()
        
        # 检查库名称是否已填写
        if not library_name:
            MessageDialog.warning(self, '验证失败', '请输入库名称')
            return
                
        # 验证通过，关闭对话框
        super().accept()
    
    def get_library_info(self):
        """获取参考峰校正库信息"""
        self.library_info = {
            'library_name': self.library_name_edit.text().strip(),
            'version': self.version_edit.text().strip(),
            'creator': self.creator_edit.text().strip(),
            'applicable_instrument': self.applicable_instrument_edit.text().strip(),
            'column_type': self.column_type_edit.text().strip(),
            'carrier_gas': self.carrier_gas_edit.text().strip(),
            'temperature_program': self.temperature_program_edit.text().strip(),
            'description': self.description_edit.text().strip(),
            'notes': self.notes_edit.text().strip(),
        }
        return self.library_info 


class ReportSelectionDialog(QDialog):
    """报告选择对话框 - 让用户选择需要生成哪些报告"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_reports = []
        self.format_checkboxes = {}
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle("选择报告类型")
        self.setFixedSize(450, 500)  # 增加高度以容纳格式选择
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        
        # 主布局
        layout = QVBoxLayout()
        layout.setContentsMargins(30, 20, 30, 20)
        layout.setSpacing(20)
        
        # 标题
        title_label = QLabel("请选择需要生成的报告类型：")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #333333;
                margin-bottom: 10px;
            }
        """)
        layout.addWidget(title_label)
        
        # 报告选项容器
        checkbox_container = QWidget()
        checkbox_layout = QVBoxLayout(checkbox_container)
        checkbox_layout.setContentsMargins(0, 0, 0, 0)
        checkbox_layout.setSpacing(18)
        
        # 报告选项
        self.checkboxes = {}
        
        reports = [
            ('single', '单体分析报告'),
            ('composition', '油品族组成和碳数分析报告'),
            ('ratio', '族类内各类化合物占比分析'),
            ('heteroatom_composition', '油品族组成和碳数分析报告（含杂原子族类）')
        ]
        
        for key, name in reports:
            checkbox = QCheckBox(name)
            checkbox.setStyleSheet("""
                QCheckBox {
                    font-size: 14px;
                    color: #333333;
                    padding: 8px 5px;
                    min-height: 20px;
                    spacing: 8px;
                }
                QCheckBox::indicator {
                    width: 18px;
                    height: 18px;
                }
            """)
            

            self.checkboxes[key] = checkbox
            checkbox_layout.addWidget(checkbox)
        
        layout.addWidget(checkbox_container)
        
        # 全选/取消全选按钮
        button_layout = QHBoxLayout()
        
        self.select_all_btn = QPushButton("全选")
        self.select_all_btn.clicked.connect(self.select_all)
        self.select_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #e9ecef;
            }
        """)
        
        self.clear_all_btn = QPushButton("取消全选")
        self.clear_all_btn.clicked.connect(self.clear_all)
        self.clear_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #e9ecef;
            }
        """)
        
        button_layout.addWidget(self.select_all_btn)
        button_layout.addWidget(self.clear_all_btn)
        button_layout.addStretch()
        
        layout.addLayout(button_layout)
        
        # 添加格式选择区域
        format_title = QLabel("选择报告格式：")
        format_title.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #333333;
                margin-top: 10px;
                margin-bottom: 10px;
            }
        """)
        layout.addWidget(format_title)
        
        # 格式选择容器
        format_container = QWidget()
        format_layout = QHBoxLayout(format_container)
        format_layout.setContentsMargins(0, 0, 0, 0)
        format_layout.setSpacing(20)
        
        # DOCX格式选择
        self.docx_checkbox = QCheckBox("DOCX格式")
        self.docx_checkbox.setChecked(True)  # 默认选中
        self.docx_checkbox.setStyleSheet("""
            QCheckBox {
                font-size: 14px;
                color: #333333;
                padding: 8px 5px;
                min-height: 20px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
        """)
        
        # PDF格式选择
        self.pdf_checkbox = QCheckBox("PDF格式")
        self.pdf_checkbox.setStyleSheet("""
            QCheckBox {
                font-size: 14px;
                color: #333333;
                padding: 8px 5px;
                min-height: 20px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
        """)
        
        format_layout.addWidget(self.docx_checkbox)
        format_layout.addWidget(self.pdf_checkbox)
        format_layout.addStretch()
        
        layout.addWidget(format_container)
        
        # 确认和取消按钮
        dialog_buttons = QHBoxLayout()
        
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #f5f7fa;
                color: #333333;
                border: 1px solid #dddddd;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #e9ecef;
            }
        """)
        
        self.ok_btn = QPushButton("确定")
        self.ok_btn.clicked.connect(self.accept)
        self.ok_btn.setStyleSheet("""
            QPushButton {
                background-color: #4a86e8;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 14px;
                min-width: 80px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3a76d8;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        
        dialog_buttons.addStretch()
        dialog_buttons.addWidget(self.cancel_btn)
        dialog_buttons.addWidget(self.ok_btn)
        
        layout.addLayout(dialog_buttons)
        
        # 设置对话框样式
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f7fa;
                border-radius: 5px;
            }
        """)
        
        self.setLayout(layout)
        
        # 监听复选框变化
        for checkbox in self.checkboxes.values():
            checkbox.stateChanged.connect(self.update_ok_button)
        
        # 监听格式复选框变化
        self.docx_checkbox.stateChanged.connect(self.update_ok_button)
        self.pdf_checkbox.stateChanged.connect(self.update_ok_button)
        
        # 初始状态
        self.update_ok_button()
        
    def select_all(self):
        """全选所有报告"""
        for checkbox in self.checkboxes.values():
            checkbox.setChecked(True)
    
    def clear_all(self):
        """取消全选"""
        for checkbox in self.checkboxes.values():
            checkbox.setChecked(False)
    
    def update_ok_button(self):
        """根据选择状态更新确定按钮"""
        has_report_selection = any(checkbox.isChecked() for checkbox in self.checkboxes.values())
        has_format_selection = self.docx_checkbox.isChecked() or self.pdf_checkbox.isChecked()
        self.ok_btn.setEnabled(has_report_selection and has_format_selection)
    
    def get_selected_reports(self):
        """获取选中的报告类型"""
        selected = []
        for key, checkbox in self.checkboxes.items():
            if checkbox.isChecked():
                selected.append(key)
        return selected
    
    def get_selected_formats(self):
        """获取选中的格式类型"""
        formats = []
        if self.docx_checkbox.isChecked():
            formats.append('docx')
        if self.pdf_checkbox.isChecked():
            formats.append('pdf')
        return formats