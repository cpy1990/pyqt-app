from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                           QComboBox, QLabel, QFrame, QLineEdit, QListWidget, QListWidgetItem, QApplication,
                           QDesktopWidget, QTableWidget, QTableWidgetItem, QHeaderView, QSizePolicy, QMessageBox,
                           QDialog)
from PyQt5.QtCore import Qt, QPoint, pyqtSignal, QTimer, QRect
from src.models.sample_data import SampleData
from src.utils.data_manager import DataManager
import pandas as pd
import os

class CustomDropdown(QWidget):
    itemSelected = pyqtSignal(str, object)  # 信号：当选择改变时发出
    requestReloadData = pyqtSignal()  # 请求重新加载数据的信号

    def __init__(self, parent=None):
        super().__init__(parent)
        # 初始化属性
        self.isListVisible = False
        self.currentText = "请选择..."
        self.currentData = None
        self.parentWidget = parent
        # 初始化UI
        self.initUI()
        # 确保布局完成
        self.updateGeometry()

    def initUI(self):
        # 主布局
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        # 输入框容器
        self.inputContainer = QWidget(self)
        inputLayout = QVBoxLayout(self.inputContainer)
        inputLayout.setContentsMargins(0, 0, 0, 0)
        
        # 输入框
        self.input = QLineEdit(self.inputContainer)
        self.input.setReadOnly(True)
        self.input.setText(self.currentText)
        self.input.setCursor(Qt.PointingHandCursor)
        self.input.setStyleSheet("""
            QLineEdit {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                padding: 5px 10px;
                background-color: white;
                font-size: 13px;
                color: #333333;
            }
            QLineEdit:hover {
                border-color: #c0c4cc;
            }
        """)
        inputLayout.addWidget(self.input)
        self.layout.addWidget(self.inputContainer)

        # 连接信号
        self.input.mousePressEvent = self.toggleList
        
        # 创建一个弹出窗口来包含列表
        self.popup = QWidget(self.window())
        self.popup.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.popup.setAttribute(Qt.WA_ShowWithoutActivating)
        self.popup.setFocusPolicy(Qt.NoFocus)
        self.popup.setStyleSheet("""
            QWidget {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                background-color: white;
            }
        """)
        popupLayout = QVBoxLayout(self.popup)
        popupLayout.setContentsMargins(0, 0, 0, 0)
        popupLayout.setSpacing(0)
        
        # 下拉列表
        self.listWidget = QListWidget(self.popup)
        self.listWidget.setFocusPolicy(Qt.StrongFocus)  # 允许接收键盘焦点
        self.listWidget.setFrameShape(QFrame.NoFrame)
        self.listWidget.setStyleSheet("""
            QListWidget {
                border: none;
                background-color: white;
                outline: none;
            }
            QListWidget::item {
                height: 28px;
                padding-left: 10px;
                color: #333333;
            }
            QListWidget::item:hover {
                background: #ecf5ff;
            }
            QListWidget::item:selected {
                background: #edf5ff;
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
        popupLayout.addWidget(self.listWidget)
        
        self.listWidget.itemClicked.connect(self.onItemSelected)
        # 添加回车键支持
        self.listWidget.keyPressEvent = self.listKeyPressEvent
        self.listWidget.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 隐藏弹出窗口
        self.popup.hide()
        
        # 安装事件过滤器来处理失去焦点和点击外部区域
        qApp = QApplication.instance()
        qApp.installEventFilter(self)
        self.window().installEventFilter(self)

    def eventFilter(self, obj, event):
        # 处理窗口大小和位置变化
        if (obj == self.window() and event.type() == event.Resize) or \
           (obj == self.window() and event.type() == event.Move):
            if self.popup.isVisible():
                self.updatePopupGeometry()
                
        # 处理鼠标点击事件，当点击在弹出窗口外部时关闭弹出窗口
        if event.type() == event.MouseButtonPress:
            if self.popup.isVisible():
                # 检查点击是否在弹出窗口外部
                globalPos = event.globalPos()
                if not self.popup.geometry().contains(globalPos) and \
                   not self.input.geometry().contains(self.input.mapFromGlobal(globalPos)):
                    self.hideList()
                    
        return False

    def toggleList(self, event):
        if self.popup.isVisible():
            self.hideList()
        else:
            # 在显示列表前触发重新加载数据的请求
            self.requestReloadData.emit()
            self.showList()

    def showList(self):
        if self.listWidget.count() == 0:
            return
        
        # 更新弹出窗口的位置和大小
        self.updatePopupGeometry()
        
        # 选中第一项或之前选中的项
        if self.currentData is not None:
            for i in range(self.listWidget.count()):
                if self.listWidget.item(i).data(Qt.UserRole) == self.currentData:
                    self.listWidget.setCurrentRow(i)
                    break
        elif self.listWidget.count() > 0 and not self.listWidget.currentItem():
            self.listWidget.setCurrentRow(0)
        
        # 显示弹出窗口
        self.popup.show()
        self.popup.raise_()
        
        # 设置焦点到列表，以便接收键盘事件
        self.listWidget.setFocus()
    
    def updatePopupGeometry(self):
        # 获取输入框的全局位置和尺寸
        inputGlobalRect = QRect(
            self.input.mapToGlobal(QPoint(0, 0)),
            self.input.size()
        )
        
        # 设置弹出窗口的宽度与输入框完全一致
        popupWidth = inputGlobalRect.width()
        
        # 计算弹出窗口的高度
        # 如果选项少于12个，则显示所有选项；否则最多显示12个并显示滚动条
        itemCount = min(self.listWidget.count(), 12)
        # 确保至少显示一个项目
        itemCount = max(itemCount, 1)
        
        # 每项高度为28像素
        itemHeight = 28
        popupHeight = itemCount * itemHeight
        
        # 计算窗口的可见区域，确保下拉框不会超出屏幕底部
        screenGeometry = QApplication.desktop().availableGeometry(self)
        maxHeight = screenGeometry.height() - inputGlobalRect.bottom() - 10  # 预留10像素的边距
        
        # 如果下拉框会超出屏幕底部，则将其调整为可见范围内的最大高度
        if popupHeight > maxHeight:
            popupHeight = max(maxHeight, itemHeight * 3)  # 至少显示3个选项
            
        # 设置弹出窗口的位置和大小，确保与输入框左侧对齐
        x = inputGlobalRect.x()
        y = inputGlobalRect.bottom() + 2  # 在输入框下方留出2像素间隔
        
        # 设置弹出窗口的位置和大小
        self.popup.setGeometry(x, y, popupWidth, popupHeight)

    def hideList(self):
        self.popup.hide()

    def onItemSelected(self, item):
        self.currentText = item.text()
        self.currentData = item.data(Qt.UserRole)
        self.input.setText(self.currentText)
        self.hideList()
        self.itemSelected.emit(self.currentText, self.currentData)

    def addItem(self, text, userData=None):
        item = QListWidgetItem(text)
        if userData is not None:
            item.setData(Qt.UserRole, userData)
        self.listWidget.addItem(item)

    def clear(self):
        self.listWidget.clear()
        self.currentText = "请选择..."
        self.currentData = None
        self.input.setText(self.currentText)

    def listKeyPressEvent(self, event):
        """处理列表控件的键盘事件"""
        key = event.key()
        if key == Qt.Key_Return or key == Qt.Key_Enter:
            # 选择当前高亮的项目
            current_item = self.listWidget.currentItem()
            if current_item:
                self.onItemSelected(current_item)
        elif key == Qt.Key_Escape:
            # ESC键关闭下拉列表
            self.hideList()
        else:
            # 其他键默认处理（如上下键导航）
            super(QListWidget, self.listWidget).keyPressEvent(event)

class TableCellDropdown(CustomDropdown):
    """A custom dropdown for use in table cells"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)  # Adjust height to better fit table cell
        
        # Make sure the popup has the exact same style as the parent class
        self.popup.setStyleSheet("""
            QWidget {
                border: 1px solid #dcdfe6;
                border-radius: 4px;
                background-color: white;
            }
        """)
        
        # Ensure the list widget has exactly the same style as in the parent class
        self.listWidget.setStyleSheet("""
            QListWidget {
                border: none;
                background-color: white;
                outline: none;
            }
            QListWidget::item {
                height: 28px;
                padding-left: 10px;
                color: #333333;
            }
            QListWidget::item:hover {
                background: #ecf5ff;
            }
            QListWidget::item:selected {
                background: #edf5ff;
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
    
    def showList(self):
        """Override to adjust popup position for table cell usage"""
        if self.listWidget.count() == 0:
            return
        
        # Update popup position to open above the cell if near bottom of screen
        inputGlobalRect = QRect(
            self.input.mapToGlobal(QPoint(0, 0)),
            self.input.size()
        )
        
        # Position and show popup
        self.updatePopupGeometry()
        self.popup.show()
        self.popup.raise_()
        self.listWidget.setFocus()

class PONAAnalysisView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sample_data = SampleData()
        self.data_manager = DataManager()
        
        # Define reference peaks and their carbon numbers
        self.reference_peaks = [
            "正丙烷", "正丁烷", "正戊烷", "正己烷", "正庚烷", "正辛烷", "正壬烷", "正癸烷",
            "十一烷", "十二烷", "十三烷", "十四烷", "十五烷"
        ]
        self.carbon_numbers = {
            "正丙烷": 3, "正丁烷": 4, "正戊烷": 5, "正己烷": 6, "正庚烷": 7, "正辛烷": 8, 
            "正壬烷": 9, "正癸烷": 10, "十一烷": 11, "十二烷": 12, "十三烷": 13, 
            "十四烷": 14, "十五烷": 15
        }
        
        # Counter for selected reference peaks
        self.selected_peaks_count = 0
        
        self.init_ui()

    def init_ui(self):
        # Create main layout
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(10)  # Reduce overall spacing

        # Create horizontal layout for dropdowns
        dropdowns_layout = QHBoxLayout()
        dropdowns_layout.setSpacing(20)

        # Create left dropdown section (Sample)
        left_section = QVBoxLayout()
        left_section.setSpacing(10)
        sample_label = QLabel("选择样品")
        sample_label.setStyleSheet("""
            QLabel {
                color: #333333;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        self.sample_combo = CustomDropdown()
        # 连接重新加载数据信号
        self.sample_combo.requestReloadData.connect(self.load_samples)
        self.sample_combo.itemSelected.connect(self.check_button_state)  # Connect selection signal
        self.sample_combo.setFixedSize(400, 32)
        
        left_section.addWidget(sample_label)
        left_section.addWidget(self.sample_combo)
        left_section.addStretch()  # Restore the stretch
        
        # Create right dropdown section (Library)
        right_section = QVBoxLayout()
        right_section.setSpacing(10)
        library_label = QLabel("选择标准库")
        library_label.setStyleSheet("""
            QLabel {
                color: #333333;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        self.library_combo = CustomDropdown()
        # 连接重新加载数据信号
        self.library_combo.requestReloadData.connect(self.load_libraries)
        self.library_combo.itemSelected.connect(self.check_button_state)  # Connect selection signal
        self.library_combo.setFixedSize(400, 32)

        right_section.addWidget(library_label)
        right_section.addWidget(self.library_combo)
        right_section.addStretch()  # Restore the stretch

        # Add sections to dropdowns layout
        dropdowns_layout.addLayout(left_section)
        dropdowns_layout.addLayout(right_section)
        dropdowns_layout.addStretch()

        # Create dropdown container with fixed size policy
        dropdown_container = QWidget()
        dropdown_container.setLayout(dropdowns_layout)
        dropdown_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        main_layout.addWidget(dropdown_container)
        
        # Add analyze button right after the dropdowns with minimal spacing
        main_layout.addSpacing(15)  # Reduced spacing

        # Add analyze button
        self.analyze_btn = QPushButton("开始PONA分析")
        self.analyze_btn.setFixedSize(200, 40)
        self.analyze_btn.setEnabled(False)  # Initially disabled
        self.analyze_btn.clicked.connect(self.start_analysis)  # Connect click signal
        self.analyze_btn.setStyleSheet("""
            QPushButton {
                background-color: #4990e2;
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
            QPushButton:disabled {
                background-color: #cccccc;
                color: #888888;
            }
        """)

        # Create button container for center alignment with fixed size policy
        btn_container = QWidget()
        btn_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        btn_layout = QHBoxLayout(btn_container)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.addStretch()
        btn_layout.addWidget(self.analyze_btn)
        btn_layout.addStretch()

        main_layout.addWidget(btn_container)
        
        # Set widget background color
        self.setStyleSheet("""
            QWidget {
                background-color: #f5f7fa;
            }
        """)
        
        self.setLayout(main_layout)

        # Load data into combo boxes
        self.load_samples()
        self.load_libraries()

    def check_button_state(self, *args):
        """Enable the analyze button only when both dropdowns have selections"""
        if self.sample_combo.currentData is not None and self.library_combo.currentData is not None:
            self.analyze_btn.setEnabled(True)
        else:
            self.analyze_btn.setEnabled(False)

    def load_samples(self):
        """Load samples into the sample combo box"""
        # 保存当前选中的数据，以便在重新加载后尝试恢复选择
        current_data = self.sample_combo.currentData
        
        # 清空列表
        self.sample_combo.clear()
        
        # 从数据源获取最新样品数据（确保SampleData类会重新加载数据）
        samples = self.sample_data.get_samples(reload=True)
        
        # 将样品数据按导入时间倒序排序（最新的排在最前面）
        # 注意：这里假设import_date格式是一致的，可以直接比较字符串
        samples = sorted(samples, key=lambda x: x['import_date'], reverse=True)
        
        # 添加样品到下拉框
        for sample in samples:
            # Format: Sample Name (Import Date)
            display_text = f"{sample['name']} ({sample['import_date']})"
            self.sample_combo.addItem(display_text, sample['id'])
        
        # 设置一个标志，表示是否找到之前选中的项    
        found_previous_selection = False
            
        # 尝试恢复之前的选择
        if current_data is not None:
            for i in range(self.sample_combo.listWidget.count()):
                item = self.sample_combo.listWidget.item(i)
                if item.data(Qt.UserRole) == current_data:
                    self.sample_combo.currentText = item.text()
                    self.sample_combo.currentData = current_data
                    self.sample_combo.input.setText(item.text())
                    found_previous_selection = True
                    break
        
        # 如果没有找到之前选中的项，或者没有任何样品，则重置为初始状态
        if not found_previous_selection or len(samples) == 0:
            self.sample_combo.currentText = "请选择..."
            self.sample_combo.currentData = None
            self.sample_combo.input.setText("请选择...")

        # If the selection changed, check if we need to update the button state
        self.check_button_state()

    def load_libraries(self):
        """Load libraries into the library combo box"""
        # 保存当前选中的数据，以便在重新加载后尝试恢复选择
        current_data = self.library_combo.currentData
        
        # 清空列表
        self.library_combo.clear()
        
        # 从数据源获取最新库数据（确保DataManager类会重新加载数据）
        libraries = self.data_manager.get_libraries(reload=True)
        for i, library in enumerate(libraries):
            self.library_combo.addItem(library['name'], i)
        
        # 设置一个标志，表示是否找到之前选中的项
        found_previous_selection = False
            
        # 尝试恢复之前的选择
        if current_data is not None:
            for i in range(self.library_combo.listWidget.count()):
                item = self.library_combo.listWidget.item(i)
                if item.data(Qt.UserRole) == current_data:
                    self.library_combo.currentText = item.text()
                    self.library_combo.currentData = current_data
                    self.library_combo.input.setText(item.text())
                    found_previous_selection = True
                    break
        
        # 如果没有找到之前选中的项，或者没有任何标准库，则重置为初始状态
        if not found_previous_selection or len(libraries) == 0:
            self.library_combo.currentText = "请选择..."
            self.library_combo.currentData = None
            self.library_combo.input.setText("请选择...")

        # If the selection changed, check if we need to update the button state
        self.check_button_state()

    def preset_sample(self, sample_id):
        """预设选择特定样品ID"""
        # 先确保加载最新的样品数据
        self.load_samples()
        
        # 从样品数据中获取样品信息
        sample = self.sample_data.get_sample(sample_id)
        if not sample:
            return False
        
        # 从列表中找到对应样品，并设置为当前选中
        for i in range(self.sample_combo.listWidget.count()):
            item = self.sample_combo.listWidget.item(i)
            if item.data(Qt.UserRole) == sample_id:
                # 更新下拉框的当前值
                self.sample_combo.currentText = item.text()
                self.sample_combo.currentData = sample_id
                self.sample_combo.input.setText(item.text())
                # 更新按钮状态
                self.check_button_state()
                return True
                
        return False 

    def start_analysis(self):
        """Start PONA analysis using the selected sample and library"""
        if self.sample_combo.currentData is None or self.library_combo.currentData is None:
            return
        
        sample_id = self.sample_combo.currentData
        library_index = self.library_combo.currentData
        
        # Get selected sample
        all_samples = self.sample_data.get_samples(reload=False)
        selected_sample = None
        for sample in all_samples:
            if sample['id'] == sample_id:
                selected_sample = sample
                break
        
        if not selected_sample:
            return
        
        # Load integration results from the Excel file
        excel_path = selected_sample.get('file_path')
        if not excel_path or not os.path.exists(excel_path):
            return
        
        # Create and show the result dialog
        dialog = PONAResultDialog(
            parent=self,
            reference_peaks=self.reference_peaks,
            carbon_numbers=self.carbon_numbers,
            excel_path=excel_path
        )
        dialog.exec_()

class PONAResultDialog(QDialog):
    """Dialog for displaying PONA analysis results"""
    
    def __init__(self, parent=None, reference_peaks=None, carbon_numbers=None, excel_path=None):
        super().__init__(parent)
        self.setWindowTitle("PONA分析结果")
        self.resize(1300, 600)  # Increase width from 1000 to 1500 to accommodate all columns
        
        # Store references to data
        self.reference_peaks = reference_peaks or []
        self.carbon_numbers = carbon_numbers or {}
        self.excel_path = excel_path
        self.selected_peaks_count = 0
        
        # Initialize UI
        self.init_ui()
        
        # If excel path is provided, load the data
        if self.excel_path and os.path.exists(self.excel_path):
            self.display_integration_results(self.excel_path)
    
    def init_ui(self):
        # Create main layout
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)
        
        # Create results table
        self.results_table = QTableWidget()
        self.results_table.setVisible(False)  # Initially hidden
        self.results_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # Apply styling to the results table
        self.setup_results_table()
        
        # Add table to layout
        main_layout.addWidget(self.results_table, 1)
        
        # Add button container at the bottom
        button_container = QWidget()
        button_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        button_layout = QHBoxLayout(button_container)
        button_layout.setContentsMargins(0, 10, 0, 0)
        
        # Add complete button
        self.complete_btn = QPushButton("标记完成")
        self.complete_btn.setFixedSize(200, 40)
        self.complete_btn.setEnabled(False)  # Initially disabled
        self.complete_btn.clicked.connect(self.mark_as_completed)
        self.complete_btn.setStyleSheet("""
            QPushButton {
                background-color: #4990e2;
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
            QPushButton:disabled {
                background-color: #cccccc;
                color: #888888;
            }
        """)
        
        button_layout.addStretch()
        button_layout.addWidget(self.complete_btn)
        button_layout.addStretch()
        
        main_layout.addWidget(button_container)
        
        # Set widget background color
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f7fa;
            }
        """)
        
        self.setLayout(main_layout)
    
    def display_integration_results(self, excel_path):
        """Display integration results from the Excel file"""
        try:
            # Read the "积分结果" sheet
            df = pd.read_excel(excel_path, sheet_name="积分结果")
            
            # Read the "输入信息" sheet to get methane peak time
            input_df = pd.read_excel(excel_path, sheet_name="输入信息")
            
            # Find methane peak time
            methane_peak_time = None
            for i in range(len(input_df)):
                field_name = str(input_df.iloc[i, 1]).strip()  # B列
                if field_name == "甲烷出峰时间:":
                    methane_peak_time = input_df.iloc[i, 2]  # C列
                    break
                
            # If methane_peak_time is None or not a valid number, set to 0
            if methane_peak_time is None or not isinstance(methane_peak_time, (int, float)):
                methane_peak_time = 0
            
            # Clear existing data
            self.results_table.clear()
            self.results_table.setRowCount(0)
            
            # Reset selected peaks counter
            self.selected_peaks_count = 0
            
            # Find the retention time column index
            retention_time_col_idx = None
            for i, col in enumerate(df.columns):
                if "保留时间" in str(col):
                    retention_time_col_idx = i
                    break
            
            # Create a new DataFrame with the adjusted retention time column inserted after retention time
            if retention_time_col_idx is not None:
                # Get list of columns
                columns = list(df.columns)
                
                # Create a new column for adjusted retention time
                df_with_adjusted = df.copy()
                
                # Calculate adjusted retention time (retention time - methane peak time)
                adjusted_values = []
                for i, row in df.iterrows():
                    rt_value = row[retention_time_col_idx]
                    if isinstance(rt_value, (int, float)):
                        adjusted_rt = round(rt_value - methane_peak_time, 3)
                    else:
                        # If retention time is not a number, set adjusted time to empty
                        adjusted_rt = ""
                    adjusted_values.append(adjusted_rt)
                
                # Insert the new column after retention time column
                df_with_adjusted.insert(retention_time_col_idx + 1, "调整保留时间 (min)", adjusted_values)
                
                # Use the new DataFrame instead
                df = df_with_adjusted
            
            # Set up columns based on DataFrame plus our additional columns (reference peak, carbon number, retention index, match result, match status)
            num_columns = len(df.columns) + 5  # Add five columns
            self.results_table.setColumnCount(num_columns)
            
            # Set up headers
            headers = []
            for col in df.columns:
                headers.append(str(col))
            headers.extend(["参考峰", "碳数", "保留指数 (Retention Index)", "匹配结果", "匹配状态"])  # Add our new column headers
            self.results_table.setHorizontalHeaderLabels(headers)
            
            # Populate table with data
            for row_index, row_data in df.iterrows():
                row_position = self.results_table.rowCount()
                self.results_table.insertRow(row_position)
                
                # Fill data from DataFrame
                for col_index, value in enumerate(row_data):
                    # Convert peak number (first column) to integer if it has decimal point
                    if col_index == 0 and isinstance(value, (int, float)):
                        item = QTableWidgetItem(str(int(value)))
                    else:
                        item = QTableWidgetItem(str(value))
                    item.setTextAlignment(Qt.AlignCenter)  # Center align the text
                    self.results_table.setItem(row_position, col_index, item)
                
                # Add reference peak dropdown using CustomDropdown
                ref_peak_dropdown = TableCellDropdown(self.results_table)
                
                # Add items to the dropdown
                for peak in self.reference_peaks:
                    ref_peak_dropdown.addItem(peak, peak)
                
                # Store row position for updating carbon number
                ref_peak_dropdown.row = row_position
                
                # Connect signal to update carbon number
                ref_peak_dropdown.itemSelected.connect(
                    lambda text, data, row=row_position: self.update_carbon_number_from_dropdown(row, data)
                )
                
                # Create a container widget for the dropdown
                cell_widget = QWidget()
                cell_layout = QHBoxLayout(cell_widget)
                cell_layout.setContentsMargins(2, 4, 2, 4)  # Add some padding to prevent content clipping
                cell_layout.addWidget(ref_peak_dropdown)
                
                # Set the widget to the cell
                self.results_table.setCellWidget(row_position, len(df.columns), cell_widget)
                
                # Add carbon number cell (initially empty)
                carbon_item = QTableWidgetItem("")
                carbon_item.setTextAlignment(Qt.AlignCenter)
                carbon_item.setFlags(carbon_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
                self.results_table.setItem(row_position, len(df.columns) + 1, carbon_item)
                
                # Add retention index cell (initially empty)
                retention_index_item = QTableWidgetItem("")
                retention_index_item.setTextAlignment(Qt.AlignCenter)
                retention_index_item.setFlags(retention_index_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
                self.results_table.setItem(row_position, len(df.columns) + 2, retention_index_item)
                
                # Add match result cell (initially empty)
                match_result_item = QTableWidgetItem("")
                match_result_item.setTextAlignment(Qt.AlignCenter)
                match_result_item.setFlags(match_result_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
                self.results_table.setItem(row_position, len(df.columns) + 3, match_result_item)
                
                # Add match status cell (initially empty)
                match_status_item = QTableWidgetItem("")
                match_status_item.setTextAlignment(Qt.AlignCenter)
                match_status_item.setFlags(match_status_item.flags() & ~Qt.ItemIsEditable)  # Make read-only
                self.results_table.setItem(row_position, len(df.columns) + 4, match_status_item)
            
            # Set column widths based on content
            self.results_table.resizeColumnsToContents()
            
            # Ensure columns have reasonable widths
            ref_peak_col = len(df.columns)
            carbon_col = len(df.columns) + 1
            retention_index_col = len(df.columns) + 2
            match_result_col = len(df.columns) + 3
            match_status_col = len(df.columns) + 4
            
            self.results_table.setColumnWidth(ref_peak_col, 150)  # Wider for custom dropdown
            self.results_table.setColumnWidth(carbon_col, 60)     # Fixed width for carbon number
            self.results_table.setColumnWidth(retention_index_col, 200)  # Increased width for retention index
            self.results_table.setColumnWidth(match_result_col, 150)     # Fixed width for match result
            self.results_table.setColumnWidth(match_status_col, 100)     # Fixed width for match status
            
            # Set width for adjusted retention time column if it exists
            if retention_time_col_idx is not None:
                adjusted_rt_col = retention_time_col_idx + 1
                self.results_table.setColumnWidth(adjusted_rt_col, 150)  # Increased width for adjusted retention time
            
            # Make table visible
            self.results_table.setVisible(True)
            
            # Update complete button state
            self.update_complete_button_state()
            
        except Exception as e:
            print(f"Error loading integration results: {e}")
    
    def update_carbon_number_from_dropdown(self, row, peak_data):
        """Update the carbon number based on selected reference peak from CustomDropdown"""
        # Check if a valid peak was selected
        if peak_data is None:
            return
            
        # Get the column indices
        df_columns_count = self.results_table.columnCount() - 5  # Subtract the 5 added columns (reference peak, carbon number, retention index, match result, match status)
        carbon_col = df_columns_count + 1
        retention_index_col = df_columns_count + 2
        
        # Update carbon number cell
        carbon_cell = self.results_table.item(row, carbon_col)
        if carbon_cell:
            carbon_number = self.carbon_numbers.get(peak_data, "")
            carbon_cell.setText(str(carbon_number))
            
            # Update retention index cell based on carbon number
            retention_index_cell = self.results_table.item(row, retention_index_col)
            if retention_index_cell and carbon_number != "":
                try:
                    # Calculate retention index as 100 * carbon number
                    carbon_value = int(carbon_number)
                    retention_index = 100 * carbon_value
                    retention_index_cell.setText(str(retention_index))
                except (ValueError, TypeError):
                    # In case carbon number is not a valid integer
                    retention_index_cell.setText("")
            
            # Count the total number of filled reference peaks
            self.count_filled_reference_peaks()
    
    def count_filled_reference_peaks(self):
        """Count how many reference peaks have been selected"""
        count = 0
        df_columns_count = self.results_table.columnCount() - 5  # Subtract the 5 added columns
        carbon_col = df_columns_count + 1
        
        # Count all rows that have a non-empty carbon number
        for row in range(self.results_table.rowCount()):
            carbon_cell = self.results_table.item(row, carbon_col)
            if carbon_cell and carbon_cell.text() not in ["", "None"]:
                count += 1
        
        self.selected_peaks_count = count
        self.update_complete_button_state()
    
    def update_complete_button_state(self):
        """Update the state of the complete button based on selected peaks count"""
        # Enable the complete button only if at least 2 reference peaks have been selected
        if self.selected_peaks_count >= 2 and self.results_table.isVisible():
            self.complete_btn.setEnabled(True)
        else:
            self.complete_btn.setEnabled(False)
    
    def mark_as_completed(self):
        """Mark the current analysis as completed and calculate carbon numbers"""
        # Find all rows with reference peaks selected
        peak_rows = []
        carbon_values = []
        df_columns_count = self.results_table.columnCount() - 5  # Subtract the 5 added columns
        carbon_col = df_columns_count + 1
        retention_index_col = df_columns_count + 2
        
        # Collect all rows that have reference peaks and their carbon numbers
        for row in range(self.results_table.rowCount()):
            carbon_cell = self.results_table.item(row, carbon_col)
            if carbon_cell and carbon_cell.text() not in ["", "None"]:
                peak_rows.append(row)
                carbon_values.append(carbon_cell.text())
        
        # If no reference peaks, can't calculate
        if not peak_rows:
            return
            
        # Apply carbon number calculation logic
        
        # 1. From top to first reference peak: use first peak's carbon number
        first_carbon = carbon_values[0]
        for row in range(0, peak_rows[0]):
            carbon_cell = self.results_table.item(row, carbon_col)
            if carbon_cell:
                carbon_cell.setText(first_carbon)
                # Also update retention index
                self.update_retention_index(row, carbon_col, retention_index_col)
        
        # 2. Between reference peaks: use the preceding reference peak's carbon number
        for i in range(len(peak_rows) - 1):
            current_carbon = carbon_values[i]
            start_row = peak_rows[i] + 1  # Skip the peak row itself
            end_row = peak_rows[i + 1]
            
            for row in range(start_row, end_row):
                carbon_cell = self.results_table.item(row, carbon_col)
                if carbon_cell:
                    carbon_cell.setText(current_carbon)
                    # Also update retention index
                    self.update_retention_index(row, carbon_col, retention_index_col)
        
        # 3. From last reference peak to bottom: use the second-to-last peak's carbon number
        if len(peak_rows) >= 2:
            # Use second-to-last peak's carbon number
            last_carbon = carbon_values[-2]
        else:
            # If only one peak, use its carbon number
            last_carbon = carbon_values[0]
            
        # Apply to all rows after the last peak
        for row in range(peak_rows[-1] + 1, self.results_table.rowCount()):
            carbon_cell = self.results_table.item(row, carbon_col)
            if carbon_cell:
                carbon_cell.setText(last_carbon)
                # Also update retention index
                self.update_retention_index(row, carbon_col, retention_index_col)
        
        # Show verification message
        QMessageBox.information(self, "计算完成", "碳数自动计算完成，请核对")
        
        # Change button text to "核对完成" and keep it enabled
        self.complete_btn.setText("核对完成")
        self.complete_btn.clicked.disconnect(self.mark_as_completed)  # Disconnect the old signal
        self.complete_btn.clicked.connect(self.verification_completed)  # Connect to new method
    
    def update_retention_index(self, row, carbon_col, retention_index_col):
        """Update the retention index for a row based on its carbon number"""
        carbon_cell = self.results_table.item(row, carbon_col)
        retention_index_cell = self.results_table.item(row, retention_index_col)
        
        if carbon_cell and retention_index_cell:
            carbon_text = carbon_cell.text()
            if carbon_text not in ["", "None"]:
                try:
                    carbon_value = int(carbon_text)
                    retention_index = 100 * carbon_value
                    retention_index_cell.setText(str(retention_index))
                except (ValueError, TypeError):
                    # In case carbon number is not a valid integer
                    retention_index_cell.setText("")
            else:
                retention_index_cell.setText("")
    
    def verification_completed(self):
        """Handle the verification completion"""
        # Mark as completed and disable the button
        self.complete_btn.setText("已完成")
        self.complete_btn.setEnabled(False)
        
        # Here you would typically save the verified data
        # For example:
        # self.save_verified_data()
    
    def setup_results_table(self):
        """Set up styling and behavior for the results table"""
        # Set selection behavior
        self.results_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.results_table.setSelectionMode(QTableWidget.SingleSelection)
        
        # Set table properties
        self.results_table.setShowGrid(False)
        self.results_table.verticalHeader().setVisible(False)  # Hide row numbers
        self.results_table.verticalHeader().setDefaultSectionSize(50)  # Increase row height from 40 to 50
        
        # Make columns stretch to fill available width
        self.results_table.horizontalHeader().setStretchLastSection(True)
        
        # Style the horizontal header
        self.results_table.horizontalHeader().setStyleSheet("""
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
        self.results_table.setStyleSheet("""
            QTableWidget {
                border: none;
                background-color: #f5f7fa;
                selection-background-color: #f5f7fa;
                gridline-color: transparent;
                color: #333;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 8px 10px;
                border-bottom: 1px solid #eeeeee;
                height: 36px;  /* Ensure minimum height */
            }
            QTableWidget::item:selected {
                background-color: #edf5ff;
                color: #333;
            }
        """)
        
        # Setup scrollbars
        self.results_table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.results_table.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)
        
        # Style vertical scrollbar
        self.results_table.verticalScrollBar().setStyleSheet("""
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
        
        # Style horizontal scrollbar
        self.results_table.horizontalScrollBar().setStyleSheet("""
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