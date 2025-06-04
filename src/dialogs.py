import traceback

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QLineEdit, QFileDialog, QMessageBox, QWidget, QGridLayout)
from PyQt5.QtCore import Qt, QDateTime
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
        self.setFixedSize(700, 620)
        self.setStyleSheet("""
            QDialog {
                background-color: #f8f9fa;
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
            }
            QWidget {
                background-color: #f8f9fa;
            }
        """)
        
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 15, 30, 20)  # 增加上边距
        main_layout.setSpacing(0)
        
        # 文件选择区域
        file_container = QWidget()
        file_container.setFixedHeight(32)  # 略微增加高度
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
        instruction_container.setFixedHeight(24)  # 增加高度
        instruction_layout = QHBoxLayout(instruction_container)
        instruction_layout.setContentsMargins(0, 0, 0, 0)
        
        tip_label = QLabel('请按需补充样本信息，其中甲烷出峰时间必填（有效范围：8.000～12.000）')
        tip_label.setStyleSheet("color: #666666; font-size: 13px;")
        instruction_layout.addWidget(tip_label)
        
        main_layout.addWidget(instruction_container)
        
        # 表单区域
        form_container = QWidget()
        form_layout = QVBoxLayout(form_container)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(15)  # 增加表单行之间的间距
        
        # 表单行 1
        row1 = QWidget()
        row1_layout = QHBoxLayout(row1)
        row1_layout.setContentsMargins(0, 0, 5, 5)
        row1_layout.setSpacing(20)
        self.add_form_field(row1_layout, "样品名称:", "sample_name")
        self.add_form_field(row1_layout, "分析仪器:", "instrument")
        form_layout.addWidget(row1)
        
        # 表单行 2
        row2 = QWidget()
        row2_layout = QHBoxLayout(row2)
        row2_layout.setContentsMargins(0, 0, 5, 5)
        row2_layout.setSpacing(20)
        self.add_form_field(row2_layout, "样品类型:", "sample_type")
        self.add_form_field(row2_layout, "测试方法/标准:", "test_method")
        form_layout.addWidget(row2)
        
        # 表单行 3
        row3 = QWidget()
        row3_layout = QHBoxLayout(row3)
        row3_layout.setContentsMargins(0, 0, 5, 5)
        row3_layout.setSpacing(20)
        self.add_form_field(row3_layout, "送样单位:", "submitting_unit")
        self.add_form_field(row3_layout, "进样量:", "injection_volume")
        form_layout.addWidget(row3)
        
        # 表单行 4
        row4 = QWidget()
        row4_layout = QHBoxLayout(row4)
        row4_layout.setContentsMargins(0, 0, 5, 5)
        row4_layout.setSpacing(20)
        self.add_form_field(row4_layout, "送样人:", "submitter")
        self.add_form_field(row4_layout, "色谱柱:", "column")
        form_layout.addWidget(row4)
        
        # 表单行 5
        row5 = QWidget()
        row5_layout = QHBoxLayout(row5)
        row5_layout.setContentsMargins(0, 0, 5, 5)
        row5_layout.setSpacing(20)
        self.add_form_field(row5_layout, "检测器:", "detector")
        self.add_form_field(row5_layout, "载气:", "carrier_gas")
        form_layout.addWidget(row5)
        
        # 表单行 6
        # ow6 = QWidget()
        row6 = QWidget()
        row6_layout = QHBoxLayout(row6)
        row6_layout.setContentsMargins(0, 0, 5, 5)
        row6_layout.setSpacing(20)
        self.add_form_field(row6_layout, "甲烷出峰时间(8.000～12.000):", "methane_time", True)
        self.add_form_field(row6_layout, "色谱处理软件:", "chroma_software")
        form_layout.addWidget(row6)
        
        main_layout.addWidget(form_container)
        main_layout.addStretch(1)
        
        # 底部按钮
        footer_widget = QWidget()
        footer_widget.setFixedHeight(45)  # 增加按钮区域高度
        footer_layout = QHBoxLayout(footer_widget)
        footer_layout.setContentsMargins(0, 5, 0, 0)  # 增加上边距
        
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
        
        # 添加甲烷出峰时间字段的文本变化监听
        self.methane_time_edit.textChanged.connect(self.validate_methane_time)
    
    def add_form_field(self, layout, label_text, field_name, required=False):
        """创建单个表单字段并添加到布局中"""
        field_container = QWidget()
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 10)  # 添加底部边距
        field_layout.setSpacing(6)  # 适度增加标签和输入框之间的间距
        
        # 标签
        label = QLabel(label_text)
        if required:
            label.setText(f"{label_text} *")
            label.setStyleSheet("color: #333333; font-weight: bold;")
        field_layout.addWidget(label)
        
        # 输入框
        edit = QLineEdit()
        edit.setObjectName(field_name)
        edit.setFixedHeight(30)  # 增加输入框高度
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
    
    def validate_methane_time(self):
        """验证甲烷出峰时间是否已填写，更新确认按钮状态"""
        methane_time = self.methane_time_edit.text().strip()
        
        # 确保输入字段有值
        is_valid = len(methane_time) > 0
        
        # 检查值是否在有效范围内
        try:
            if methane_time:
                methane_value = float(methane_time)
                # 检查甲烷出峰时间是否在8.000到12.000范围内
                is_within_range = 8.000 <= methane_value <= 12.000
                is_valid = is_valid and is_within_range
                
                # 如果不在范围内且有输入值，显示红色提示
                if not is_within_range and methane_time:
                    self.methane_time_edit.setStyleSheet("""
                        QLineEdit {
                            border: 1px solid #f44336;
                            border-radius: 4px;
                            padding: 3px 8px;
                            background-color: #ffebee;
                            font-size: 14px;
                            min-height: 22px;
                        }
                    """)
                else:
                    self.methane_time_edit.setStyleSheet("""
                        QLineEdit {
                            border: 1px solid #ddd;
                            border-radius: 4px;
                            padding: 3px 8px;
                            background-color: white;
                            font-size: 14px;
                            min-height: 22px;
                        }
                    """)
        except ValueError:
            # 如果不是有效的数字，则验证失败
            is_valid = False
            self.methane_time_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #f44336;
                    border-radius: 4px;
                    padding: 3px 8px;
                    background-color: #ffebee;
                    font-size: 14px;
                    min-height: 22px;
                }
            """)
            
        # 更新确认按钮状态
        self.import_button.setEnabled(is_valid)
    
    def accept(self):
        """验证表单并关闭对话框"""
        methane_time = self.methane_time_edit.text().strip()
        
        try:
            # 检查甲烷出峰时间是否为有效数字
            if not methane_time:
                MessageDialog.warning(self, '验证失败', '请输入甲烷出峰时间')
                return
                
            methane_value = float(methane_time)
            
            # 检查甲烷出峰时间是否在8.000到12.000范围内
            if not (8.000 <= methane_value <= 12.000):
                MessageDialog.warning(self, '验证失败', '请核对"甲烷出峰时间"，该值必须在8.000到12.000范围内')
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
            'instrument': self.instrument_edit.text().strip(),
            'sample_type': self.sample_type_edit.text().strip(),
            'test_method': self.test_method_edit.text().strip(),
            'submitting_unit': self.submitting_unit_edit.text().strip(),
            'injection_volume': self.injection_volume_edit.text().strip(),
            'submitter': self.submitter_edit.text().strip(),
            'column': self.column_edit.text().strip(),
            'detector': self.detector_edit.text().strip(),
            'carrier_gas': self.carrier_gas_edit.text().strip(),
            'methane_time': self.methane_time_edit.text().strip(),
            'chroma_software': self.chroma_software_edit.text().strip(),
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
                background-color: #f8f9fa;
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
            }
            QWidget {
                background-color: #f8f9fa;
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