from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QComboBox, QLabel, QFrame, QLineEdit, QListWidget, QListWidgetItem, QApplication,
                             QDesktopWidget, QTableWidget, QTableWidgetItem, QHeaderView, QSizePolicy, QMessageBox,
                             QDialog)
from PyQt5.QtCore import Qt, QPoint, pyqtSignal, QTimer, QRect, QSize
from PyQt5.QtGui import QMovie, QPainter, QPen, QColor, QPixmap
from PyQt5.QtCore import QFile
from src.models.sample_data import SampleData
from src.utils.data_manager import DataManager
import pandas as pd
import os
import math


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
        """Override to adjust popup position for table cell usage"""
        if self.listWidget.count() == 0:
            return

        # 在顶部添加"清空选择"选项，但仅当已有选择时
        # 首先移除之前可能存在的"清空选择"选项
        if self.listWidget.count() > 0:
            first_item = self.listWidget.item(0)
            if first_item and first_item.text() == "清空选择":
                self.listWidget.takeItem(0)
                
        # 仅当已有选择时添加"清空选择"选项
        if self.currentData is not None:
            # 在列表顶部添加"清空选择"选项
            clear_item = QListWidgetItem("清空选择")
            clear_item.setData(Qt.UserRole, None)  # 使用None作为数据值
            self.listWidget.insertItem(0, clear_item)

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
        # 检查项目是否被禁用
        if item.data(Qt.UserRole + 1) is not None and item.data(Qt.UserRole + 1) is False:
            # 项目被禁用，不处理选择
            return
            
        self.currentText = item.text()
        self.currentData = item.data(Qt.UserRole)
        
        # 处理"清空选择"选项
        if self.currentText == "清空选择":
            self.currentText = "请选择..."
            self.currentData = None
        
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
                # 检查项目是否被禁用
                if current_item.data(Qt.UserRole + 1) is not None and current_item.data(Qt.UserRole + 1) is False:
                    # 项目被禁用，不处理选择
                    return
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
        self.previous_data = None  # 存储前一次选择的数据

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
            QListWidget::item:disabled {
                color: #999999;
                text-decoration: line-through;
                background: transparent;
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

        # 在顶部添加"清空选择"选项，但仅当已有选择时
        # 首先移除之前可能存在的"清空选择"选项
        if self.listWidget.count() > 0:
            first_item = self.listWidget.item(0)
            if first_item and first_item.text() == "清空选择":
                self.listWidget.takeItem(0)
                
        # 仅当已有选择时添加"清空选择"选项
        if self.currentData is not None:
            # 在列表顶部添加"清空选择"选项
            clear_item = QListWidgetItem("清空选择")
            clear_item.setData(Qt.UserRole, None)  # 使用None作为数据值
            self.listWidget.insertItem(0, clear_item)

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
        
        # 存储已被选择的参考峰
        self.selected_reference_peaks = {}
        
        # Store dropdown selections for reverting
        self.stored_dropdown_selections = {}
        
        # Store button container reference
        self.button_container = None
        self.button_layout = None
        self.readjust_btn = None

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

        # Add loading overlay widget (initially hidden)
        self.loading_overlay = QWidget(self)
        self.loading_overlay.setVisible(False)
        self.loading_overlay.setStyleSheet("""
            background-color: rgba(255, 255, 255, 0.8);
            border-radius: 5px;
        """)
        self.loading_layout = QVBoxLayout(self.loading_overlay)
        self.loading_layout.setAlignment(Qt.AlignCenter)

        # Create loading spinner
        self.spinner_label = QLabel(self.loading_overlay)
        self.spinner_label.setAlignment(Qt.AlignCenter)
        self.spinner_label.setMinimumSize(80, 80)
        self.spinner_label.setMaximumSize(80, 80)

        # Set spinner animation
        self.spinner_movie = QMovie(self)
        # Use a basic spinning circle animation
        self.spinner_movie.setFileName("loading.gif")
        # If file not available, create a basic animation
        if not QFile.exists("loading.gif"):
            # Set fixed size
            self.spinner_movie.setScaledSize(QSize(60, 60))
            # Set background color (transparent)
            self.spinner_movie.setBackgroundColor(QColor(0, 0, 0, 0))
            # Create a series of frames
            frames = []
            for i in range(8):  # 8 frames for the spinner
                pixmap = QPixmap(60, 60)
                pixmap.fill(Qt.transparent)

                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.Antialiasing)

                # Draw a circle with a gap that rotates
                pen = QPen(QColor("#3498db"))
                pen.setWidth(5)
                painter.setPen(pen)

                # Draw arc (circle with a gap)
                start_angle = i * 45 * 16  # 45 degrees per frame, in 1/16th of a degree
                span_angle = 300 * 16  # 300 degrees span (leaves a 60 degree gap)
                painter.drawArc(5, 5, 50, 50, start_angle, span_angle)

                painter.end()
                frames.append(pixmap)

            for i, frame in enumerate(frames):
                self.spinner_movie.setCacheMode(QMovie.CacheAll)
                self.spinner_movie.setSpeed(100)
                self.spinner_movie.jumpToFrame(0)

        self.spinner_label.setMovie(self.spinner_movie)
        self.loading_layout.addWidget(self.spinner_label)

        # Add loading label
        self.loading_label = QLabel("正在计算中...", self.loading_overlay)
        self.loading_label.setStyleSheet("""
            color: #3498db;
            font-size: 18px;
            font-weight: bold;
            margin-top: 10px;
        """)
        self.loading_label.setAlignment(Qt.AlignCenter)
        self.loading_layout.addWidget(self.loading_label)

        # Add button container at the bottom
        self.button_container = QWidget()
        self.button_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.button_layout = QHBoxLayout(self.button_container)
        self.button_layout.setContentsMargins(0, 10, 0, 0)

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

        self.button_layout.addStretch()
        self.button_layout.addWidget(self.complete_btn)
        self.button_layout.addStretch()

        main_layout.addWidget(self.button_container)

        # Set widget background color
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f7fa;
            }
        """)

        self.setLayout(main_layout)

        # Timer for loading animation
        self.loading_timer = QTimer(self)
        self.loading_timer.timeout.connect(self.calculate_after_loading)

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
            headers.extend(
                ["参考峰", "碳数", "保留指数 (Retention Index)", "匹配结果", "匹配状态"])  # Add our new column headers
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
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)  # Make read-only
                    self.results_table.setItem(row_position, col_index, item)

                # Add reference peak dropdown using CustomDropdown
                ref_peak_dropdown = TableCellDropdown(self.results_table)
                ref_peak_dropdown.previous_data = None  # 初始化为None
                
                # Add items to the dropdown
                for peak in self.reference_peaks:
                    ref_peak_dropdown.addItem(peak, peak)

                # Store row position for updating carbon number
                ref_peak_dropdown.row = row_position

                # Connect signal to update carbon number
                ref_peak_dropdown.itemSelected.connect(
                    lambda text, data, row=row_position: self.update_carbon_number_from_dropdown(row, data)
                )
                
                # 连接请求重新加载数据的信号
                ref_peak_dropdown.requestReloadData.connect(
                    lambda row=row_position: self.reload_dropdown_items(row)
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
            self.results_table.setColumnWidth(carbon_col, 60)  # Fixed width for carbon number
            self.results_table.setColumnWidth(retention_index_col, 200)  # Increased width for retention index
            self.results_table.setColumnWidth(match_result_col, 150)  # Fixed width for match result
            self.results_table.setColumnWidth(match_status_col, 100)  # Fixed width for match status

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
        # Get the column indices
        df_columns_count = self.results_table.columnCount() - 5  # Subtract the 5 added columns (reference peak, carbon number, retention index, match result, match status)
        carbon_col = df_columns_count + 1
        ref_peak_col = df_columns_count
        retention_index_col = df_columns_count + 2

        # Get the cell widget
        cell_widget = self.results_table.cellWidget(row, ref_peak_col)
        if cell_widget:
            # Find the dropdown inside the container
            dropdown = None
            for child in cell_widget.children():
                if isinstance(child, TableCellDropdown):
                    dropdown = child
                    break
            
            if dropdown:
                # 处理前一次的选择
                previous_data = dropdown.previous_data
                if previous_data in self.selected_reference_peaks:
                    if self.selected_reference_peaks[previous_data] == row:
                        # 如果是当前行占用了这个峰，释放它
                        del self.selected_reference_peaks[previous_data]
                
                # 记录新的选择
                if peak_data is not None:
                    self.selected_reference_peaks[peak_data] = row
                
                # 更新dropdown的previous_data
                dropdown.previous_data = peak_data

        # Update carbon number cell
        carbon_cell = self.results_table.item(row, carbon_col)
        if carbon_cell:
            if peak_data is None:
                # 清空选择时，清空碳数
                carbon_cell.setText("")
                
                # 同时清空保留指数
                retention_index_cell = self.results_table.item(row, retention_index_col)
                if retention_index_cell:
                    retention_index_cell.setText("")
            else:
                carbon_number = self.carbon_numbers.get(peak_data, "")
                carbon_cell.setText(str(carbon_number))
                
                # 不在这里计算保留指数，等到"核对完成"按钮点击时再统一计算

        # Count the total number of filled reference peaks
        self.count_filled_reference_peaks()

    def get_available_peaks(self, row):
        """获取当前行可用的参考峰列表"""
        # 所有峰
        all_peaks = self.reference_peaks.copy()
        # 排除已被其他行选择的峰
        available_peaks = []
        
        for peak in all_peaks:
            # 如果峰没有被选择，或者是被当前行选择，则可用
            if peak not in self.selected_reference_peaks or self.selected_reference_peaks[peak] == row:
                available_peaks.append(peak)
                
        return available_peaks
            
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
        ref_peak_col = df_columns_count

        # Store dropdown selections and replace with static text
        self.stored_dropdown_selections = {}
        for row in range(self.results_table.rowCount()):
            # Get the cell widget (container with dropdown)
            cell_widget = self.results_table.cellWidget(row, ref_peak_col)
            if cell_widget:
                # Find the dropdown inside the container
                dropdown = None
                for child in cell_widget.children():
                    if isinstance(child, TableCellDropdown):
                        dropdown = child
                        break
                
                if dropdown:
                    # Store current selection
                    self.stored_dropdown_selections[row] = {
                        'text': dropdown.currentText,
                        'data': dropdown.currentData
                    }
                    
                    # Replace dropdown with static text
                    # Check if the text is the default "请选择..." and replace with empty string if so
                    display_text = "" if dropdown.currentText == "请选择..." else dropdown.currentText
                    text_item = QTableWidgetItem(display_text)
                    text_item.setTextAlignment(Qt.AlignCenter)
                    # Make the cell non-editable
                    text_item.setFlags(text_item.flags() & ~Qt.ItemIsEditable)
                    self.results_table.removeCellWidget(row, ref_peak_col)
                    self.results_table.setItem(row, ref_peak_col, text_item)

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
                # DO NOT update retention index here

        # 2. Between reference peaks: use the preceding reference peak's carbon number
        for i in range(len(peak_rows) - 1):
            current_carbon = carbon_values[i]
            start_row = peak_rows[i] + 1  # Skip the peak row itself
            end_row = peak_rows[i + 1]

            for row in range(start_row, end_row):
                carbon_cell = self.results_table.item(row, carbon_col)
                if carbon_cell:
                    carbon_cell.setText(current_carbon)
                    # DO NOT update retention index here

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
                # DO NOT update retention index here

        # Show verification message
        QMessageBox.information(self, "计算完成", "碳数自动计算完成，请核对")

        # Update button UI to show both verification and readjustment buttons
        self.setup_dual_buttons()

    def setup_dual_buttons(self):
        """Set up dual buttons for verification completion and readjustment"""
        # Clear existing buttons safely
        while self.button_layout.count():
            item = self.button_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Make sure references are cleared
        self.complete_btn = None
        
        # Create "核对完成" button
        self.verify_btn = QPushButton("核对完成")
        self.verify_btn.setFixedSize(200, 40)
        self.verify_btn.clicked.connect(self.verification_completed)
        self.verify_btn.setStyleSheet("""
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
        """)
        
        # Create "重新调整" button
        self.readjust_btn = QPushButton("重新调整")
        self.readjust_btn.setFixedSize(200, 40)
        self.readjust_btn.clicked.connect(self.restore_dropdowns)
        self.readjust_btn.setStyleSheet("""
            QPushButton {
                background-color: #e67e22;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #d35400;
            }
            QPushButton:pressed {
                background-color: #c0392b;
            }
        """)
        
        # Add buttons to layout with spacing
        self.button_layout.addStretch()
        self.button_layout.addWidget(self.readjust_btn)
        self.button_layout.addSpacing(20)
        self.button_layout.addWidget(self.verify_btn)
        self.button_layout.addStretch()

    def restore_dropdowns(self):
        """Restore dropdowns with their previous selections"""
        # 清空已选择的参考峰记录
        self.selected_reference_peaks = {}
        
        df_columns_count = self.results_table.columnCount() - 5
        ref_peak_col = df_columns_count
        carbon_col = df_columns_count + 1
        retention_index_col = df_columns_count + 2
        match_result_col = df_columns_count + 3
        match_status_col = df_columns_count + 4
        
        # First pass: collect all selected reference peaks
        for row in range(self.results_table.rowCount()):
            if row in self.stored_dropdown_selections:
                selection = self.stored_dropdown_selections[row]
                if selection['data'] is not None:
                    # Record this peak as selected by this row
                    self.selected_reference_peaks[selection['data']] = row
        
        # Restore dropdowns for each row
        for row in range(self.results_table.rowCount()):
            # Remove the static text item if it exists
            self.results_table.takeItem(row, ref_peak_col)
            
            # Create a new dropdown
            ref_peak_dropdown = TableCellDropdown(self.results_table)
            
            # Add items to the dropdown
            for peak in self.reference_peaks:
                ref_peak_dropdown.addItem(peak, peak)
                
                # Disable items that are already selected by other rows
                if peak in self.selected_reference_peaks and self.selected_reference_peaks[peak] != row:
                    # Find and disable the item
                    for i in range(ref_peak_dropdown.listWidget.count()):
                        item = ref_peak_dropdown.listWidget.item(i)
                        if item.data(Qt.UserRole) == peak:
                            item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
                            break
            
            # Store row position for updating carbon number
            ref_peak_dropdown.row = row
            
            # Connect signal to update carbon number
            ref_peak_dropdown.itemSelected.connect(
                lambda text, data, row=row: self.update_carbon_number_from_dropdown(row, data)
            )
            
            # Connect signal to reload dropdown items
            ref_peak_dropdown.requestReloadData.connect(
                lambda row=row: self.reload_dropdown_items(row)
            )
            
            # Check if a selection exists for this row
            has_selection = False
            if row in self.stored_dropdown_selections:
                selection = self.stored_dropdown_selections[row]
                for i in range(ref_peak_dropdown.listWidget.count()):
                    item = ref_peak_dropdown.listWidget.item(i)
                    if item.data(Qt.UserRole) == selection['data']:
                        ref_peak_dropdown.currentText = selection['text']
                        ref_peak_dropdown.currentData = selection['data']
                        ref_peak_dropdown.input.setText(selection['text'])
                        ref_peak_dropdown.previous_data = selection['data']  # Set previous_data to track changes
                        has_selection = selection['data'] is not None
                        break
            
            # Create a container widget for the dropdown
            cell_widget = QWidget()
            cell_layout = QHBoxLayout(cell_widget)
            cell_layout.setContentsMargins(2, 4, 2, 4)  # Add some padding to prevent content clipping
            cell_layout.addWidget(ref_peak_dropdown)
            
            # Set the widget to the cell
            self.results_table.setCellWidget(row, ref_peak_col, cell_widget)
            
            # Clear carbon number column only if no reference peak is selected
            if not has_selection:
                carbon_item = self.results_table.item(row, carbon_col)
                if carbon_item:
                    carbon_item.setText("")
            
            # Always clear retention index column - will be calculated on "核对完成"
            retention_index_item = self.results_table.item(row, retention_index_col)
            if retention_index_item:
                retention_index_item.setText("")
            
            # Clear match result column (as requested by the user)
            if self.results_table.cellWidget(row, match_result_col):
                self.results_table.removeCellWidget(row, match_result_col)
                
            empty_result = QTableWidgetItem("")
            empty_result.setTextAlignment(Qt.AlignCenter)
            self.results_table.setItem(row, match_result_col, empty_result)
            
            # Clear match status column (as requested by the user)
            match_status_item = self.results_table.item(row, match_status_col)
            if match_status_item:
                match_status_item.setText("")
                match_status_item.setBackground(QColor(0, 0, 0, 0))  # Transparent background
        
        # Clear existing buttons without accessing them directly after deleteLater
        while self.button_layout.count():
            item = self.button_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Clear references to avoid accessing deleted objects
        self.verify_btn = None
        self.readjust_btn = None
        self.reajust_btn = None
        self.finished_btn = None
        self.view_results_btn = None
        
        # Recreate original button
        self.complete_btn = QPushButton("标记完成")
        self.complete_btn.setFixedSize(200, 40)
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
        
        self.button_layout.addStretch()
        self.button_layout.addWidget(self.complete_btn)
        self.button_layout.addStretch()
        
        # Enable the button if at least 2 peaks are selected
        self.count_filled_reference_peaks()
        self.update_complete_button_state()

    def verification_completed(self):
        """Handle the verification completion"""
        # Show loading overlay
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_overlay.setVisible(True)

        # Start spinner animation
        self.spinner_movie.start()

        # Disable buttons during loading but don't remove them yet
        if hasattr(self, 'verify_btn') and self.verify_btn is not None:
            self.verify_btn.setEnabled(False)
        if hasattr(self, 'readjust_btn') and self.readjust_btn is not None:
            self.readjust_btn.setEnabled(False)

        # Start timer for 2 seconds
        self.loading_timer.start(2000)  # 2000 ms = 2 seconds

    def calculate_retention_indices(self):
        """共享方法：计算保留指数并寻找匹配结果"""
        # 获取列索引
        df_columns_count = self.results_table.columnCount() - 5
        ref_peak_col = df_columns_count
        carbon_col = df_columns_count + 1
        retention_index_col = df_columns_count + 2
        match_result_col = df_columns_count + 3
        match_status_col = df_columns_count + 4
        
        # 加载库数据
        library = None
        library_data = []
        reference_data = []
        
        if hasattr(self, 'parent') and self.parent():
            parent_view = self.parent()
            if hasattr(parent_view, 'library_combo') and parent_view.library_combo.currentData is not None:
                library_index = parent_view.library_combo.currentData
                data_manager = DataManager()
                library = data_manager.get_library(library_index)
        
        if library and library.get('file_path') and os.path.exists(library.get('file_path')):
            try:
                # 加载Excel文件
                library_excel_path = library.get('file_path')
                library_name = library.get('name')
                
                print(f"Loading library from: {library_excel_path}, sheet: {library_name}")
                
                # 读取与库同名的工作表
                import pandas as pd
                try:
                    lib_df = pd.read_excel(library_excel_path, sheet_name=library_name)
                    
                    # 打印列名（仅调试用）
                    print("Library columns found:")
                    for col in lib_df.columns:
                        print(f"  {col}")
                    
                    # 查找列名（不区分大小写）
                    rt_col = None
                    category_col = None
                    carbon_col_lib = None
                    chinese_name_col = None
                    kovats_index_col = None
                    linear_index_col = None
                    tol_index_col = None
                    
                    for col in lib_df.columns:
                        col_str = str(col).lower()
                        if 'rt' in col_str:
                            rt_col = col
                        elif '物质类别' in col_str or '二级分类' in col_str:
                            category_col = col
                        elif '碳' in col_str and '数' in col_str:
                            carbon_col_lib = col
                        elif '中文名称' in col_str:
                            chinese_name_col = col
                        elif 'kovats' in col_str and '35' in col_str:
                            kovats_index_col = col
                        elif '线性保留指数' in col_str:
                            linear_index_col = col
                        elif '参考保留指数' in col_str and '±' in col_str:
                            tol_index_col = col
                    
                    # 打印识别的列（仅调试用）
                    print(f"Identified columns:")
                    print(f"  RT column: {rt_col}")
                    print(f"  Category column: {category_col}")
                    print(f"  Carbon number column: {carbon_col_lib}")
                    print(f"  Chinese name column: {chinese_name_col}")
                    print(f"  Kovats index column: {kovats_index_col}")
                    print(f"  Linear index column: {linear_index_col}")
                    print(f"  Tolerance column: {tol_index_col}")
                    
                    # 提取正构烷烃的参考数据
                    if rt_col and category_col and carbon_col_lib:
                        for _, row in lib_df.iterrows():
                            category = str(row[category_col]).strip()
                            if '正构烷烃' in category:
                                try:
                                    carbon_num = int(row[carbon_col_lib])
                                    rt_value = float(row[rt_col])
                                    reference_data.append((carbon_num, rt_value))
                                except (ValueError, TypeError):
                                    continue
                    
                    # 按保留时间排序参考数据
                    reference_data.sort(key=lambda x: x[1])
                    
                    # 存储完整的库数据用于匹配
                    for _, row in lib_df.iterrows():
                        try:
                            item = {}
                            if chinese_name_col and pd.notna(row[chinese_name_col]):
                                item['name'] = str(row[chinese_name_col])
                            else:
                                item['name'] = "Unknown"
                                
                            if kovats_index_col and pd.notna(row[kovats_index_col]):
                                try:
                                    item['kovats_index'] = float(row[kovats_index_col])
                                except (ValueError, TypeError):
                                    item['kovats_index'] = None
                            else:
                                item['kovats_index'] = None
                                
                            if linear_index_col and pd.notna(row[linear_index_col]):
                                try:
                                    item['linear_index'] = float(row[linear_index_col])
                                except (ValueError, TypeError):
                                    item['linear_index'] = None
                            else:
                                item['linear_index'] = None
                                
                            if tol_index_col and pd.notna(row[tol_index_col]):
                                try:
                                    item['tolerance'] = float(row[tol_index_col])
                                except (ValueError, TypeError):
                                    item['tolerance'] = 5.0
                            else:
                                item['tolerance'] = 5.0  # 未指定时的默认容差
                                
                            if rt_col and pd.notna(row[rt_col]):
                                try:
                                    item['rt'] = float(row[rt_col])
                                except (ValueError, TypeError):
                                    item['rt'] = None
                            else:
                                item['rt'] = None
                            
                            # 只添加至少有一种保留指数的项目
                            if item['kovats_index'] is not None or item['linear_index'] is not None:
                                library_data.append(item)
                                
                        except Exception as e:
                            print(f"Error processing library row: {e}")
                            continue
                    
                    # 打印调试信息
                    print(f"Found {len(reference_data)} reference n-alkanes from library")
                    print(f"Loaded {len(library_data)} compounds with retention indices for matching")
                    
                    # 打印前几个化合物进行调试
                    for i, item in enumerate(library_data[:5]):
                        print(f"  Sample compound {i+1}: {item['name']}")
                        print(f"    Kovats index: {item['kovats_index']}")
                        print(f"    Linear index: {item['linear_index']}")
                        print(f"    Tolerance: {item['tolerance']}")
                    
                except Exception as e:
                    print(f"Error reading library sheet: {e}")
                    import traceback
                    traceback.print_exc()
            except Exception as e:
                print(f"Error loading library file: {e}")
                import traceback
                traceback.print_exc()
        
        # 对所有行清除现有结果并重新计算
        for row in range(self.results_table.rowCount()):
            # 获取参考峰信息
            ref_peak_item = self.results_table.item(row, ref_peak_col)
            is_reference_peak = ref_peak_item and ref_peak_item.text() and ref_peak_item.text() != "请选择..."
            
            # 清除当前匹配结果
            if self.results_table.cellWidget(row, match_result_col):
                self.results_table.removeCellWidget(row, match_result_col)
                
            # 清除当前匹配状态
            match_status_cell = self.results_table.item(row, match_status_col)
            if match_status_cell:
                match_status_cell.setText("")
                match_status_cell.setBackground(QColor(0, 0, 0, 0))  # 透明背景
            
            # 重新计算保留指数
            if is_reference_peak:
                # 对参考峰，保留指数=碳数*100
                carbon_cell = self.results_table.item(row, carbon_col)
                retention_index_cell = self.results_table.item(row, retention_index_col)
                
                if carbon_cell and carbon_cell.text() and retention_index_cell:
                    try:
                        carbon_number = int(carbon_cell.text())
                        retention_index = carbon_number * 100
                        retention_index_cell.setText(f"{retention_index:.4f}")
                    except (ValueError, TypeError):
                        retention_index_cell.setText("")
            else:
                # 对于非参考峰，使用正常的计算方法
                if reference_data and len(reference_data) >= 2:
                    self.update_retention_index_with_library(row, carbon_col, retention_index_col, reference_data)
                else:
                    self.update_retention_index(row, carbon_col, retention_index_col)
            
            # 对参考峰和非参考峰区别处理
            if is_reference_peak:
                # 对于参考峰, 设置匹配状态为"参考峰"
                if not match_status_cell:
                    match_status_cell = QTableWidgetItem("参考峰")
                    match_status_cell.setTextAlignment(Qt.AlignCenter)
                    self.results_table.setItem(row, match_status_col, match_status_cell)
                else:
                    match_status_cell.setText("参考峰")
                match_status_cell.setBackground(QColor("#d4edda"))  # Light green background

                # 设置匹配结果为参考峰的值，且不可修改
                text_item = QTableWidgetItem(ref_peak_item.text())
                text_item.setTextAlignment(Qt.AlignCenter)
                text_item.setFlags(text_item.flags() & ~Qt.ItemIsEditable)  # 不可编辑
                self.results_table.setItem(row, match_result_col, text_item)
            else:
                # 对于非参考峰，计算保留指数后查找匹配项
                if library_data:
                    self.find_matches(row, retention_index_col, match_result_col, match_status_col, library_data)
        
        # 返回数据供调用者使用
        return library_data, reference_data

    def calculate_after_loading(self):
        """处理加载动画后的计算"""
        # 停止计时器
        self.loading_timer.stop()
        
        # 首先，安全地移除旧按钮以避免任何重叠问题
        while self.button_layout.count():
            item = self.button_layout.takeAt(0)
            if item.widget():
                widget = item.widget()
                widget.setParent(None)
                widget.deleteLater()
        
        # 清除引用以避免访问已删除的按钮
        self.verify_btn = None
        self.readjust_btn = None
        self.complete_btn = None
        
        # 调用共享计算方法
        library_data, reference_data = self.calculate_retention_indices()
        
        # 设置按钮引用为None以确保不会访问已删除的按钮
        self.verify_btn = None
        self.readjust_btn = None
        
        # 停止旋转动画
        self.spinner_movie.stop()
        
        # 隐藏加载覆盖层
        self.loading_overlay.setVisible(False)
        
        # 创建三个带有标准样式的按钮
        # 1. "上一步"按钮
        self.reajust_btn = QPushButton("上一步")
        self.reajust_btn.setFixedSize(200, 40)
        self.reajust_btn.clicked.connect(self.restore_dropdowns)
        self.reajust_btn.setStyleSheet("""
            QPushButton {
                background-color: #e67e22;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #d35400;
            }
            QPushButton:pressed {
                background-color: #c0392b;
            }
        """)
        
        # 2. "重新匹配"按钮
        self.finished_btn = QPushButton("重新匹配")
        self.finished_btn.setFixedSize(200, 40)
        self.finished_btn.clicked.connect(self.rematch_compounds)
        self.finished_btn.setStyleSheet("""
            QPushButton {
                background-color: #bdc3c7;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #95a5a6;
            }
            QPushButton:pressed {
                background-color: #7f8c8d;
            }
        """)
        
        # 3. "查看匹配情况"按钮
        self.view_results_btn = QPushButton("查看匹配情况")
        self.view_results_btn.setFixedSize(200, 40)
        self.view_results_btn.clicked.connect(self.view_match_status)
        self.view_results_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QPushButton:pressed {
                background-color: #1a5276;
            }
        """)
        
        # 4. "生成报告"按钮
        self.generate_report_btn = QPushButton("生成报告")
        self.generate_report_btn.setFixedSize(200, 40)
        self.generate_report_btn.clicked.connect(self.generate_report)
        self.generate_report_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #219653;
            }
            QPushButton:pressed {
                background-color: #1e8449;
            }
        """)
        
        # 在布局中添加按钮并间隔
        self.button_layout.addStretch()
        self.button_layout.addWidget(self.reajust_btn)
        self.button_layout.addSpacing(20)
        self.button_layout.addWidget(self.finished_btn)
        self.button_layout.addSpacing(20)
        self.button_layout.addWidget(self.view_results_btn)
        self.button_layout.addSpacing(20)
        self.button_layout.addWidget(self.generate_report_btn)
        self.button_layout.addStretch()
        
        # 显示完成消息
        success_message = "保留指数计算和匹配已完成。"
        QMessageBox.information(self, "计算完成", success_message)

    def perform_rematch(self):
        """实际执行重新匹配，显示加载指示器后"""
        try:
            # 调用共享计算方法
            self.calculate_retention_indices()
            
            # 计算完成后完成重新匹配过程
            QTimer.singleShot(500, self.complete_rematch)
                
        except Exception as e:
            print(f"Error during rematching: {e}")
            import traceback
            traceback.print_exc()
            
            # 隐藏加载覆盖层
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            # 显示错误消息
            QMessageBox.critical(self, "匹配错误", f"重新匹配过程中发生错误: {str(e)}")

    def complete_rematch(self):
        """Complete the rematch process"""
        # Hide loading overlay
        self.spinner_movie.stop()
        self.loading_overlay.setVisible(False)
        
        # Show success message
        QMessageBox.information(self, "匹配完成", "化合物重新匹配完成。")

    def view_match_status(self):
        """View detailed matching status for all compounds with area percentage"""
        # Count different status types
        df_columns_count = self.results_table.columnCount() - 5
        match_status_col = df_columns_count + 4
        
        # Find peak area column
        area_col = None
        for i in range(df_columns_count):
            header = self.results_table.horizontalHeaderItem(i).text()
            if "面积" in header or "Area" in header:
                area_col = i
                break
        
        # Status counts
        success_count = 0
        completed_count = 0
        questionable_count = 0
        adjusted_count = 0
        needs_adjustment_count = 0
        error_count = 0
        
        # Area sums by status
        success_area = 0
        completed_area = 0
        questionable_area = 0
        adjusted_area = 0
        needs_adjustment_area = 0
        error_area = 0
        total_area = 0
        
        for row in range(self.results_table.rowCount()):
            status_cell = self.results_table.item(row, match_status_col)
            
            # Get peak area if available
            area_value = 0
            if area_col is not None:
                area_cell = self.results_table.item(row, area_col)
                if area_cell and area_cell.text():
                    try:
                        area_value = float(area_cell.text())
                        total_area += area_value
                    except (ValueError, TypeError):
                        pass
            
            if status_cell:
                status_text = status_cell.text()
                if status_text == "匹配成功":
                    success_count += 1
                    success_area += area_value
                elif status_text == "匹配完成":
                    completed_count += 1
                    completed_area += area_value
                elif status_text == "匹配存疑":
                    questionable_count += 1
                    questionable_area += area_value
                elif status_text == "校正匹配成功":
                    adjusted_count += 1
                    adjusted_area += area_value
                elif status_text == "需调整":
                    needs_adjustment_count += 1
                    needs_adjustment_area += area_value
                elif status_text == "错误":
                    error_count += 1
                    error_area += area_value
        
        total_compounds = self.results_table.rowCount()
        
        # Calculate success and failure counts
        successful_matches = success_count + completed_count + questionable_count + adjusted_count
        failed_matches = needs_adjustment_count + error_count
        
        # Calculate percentages
        match_success_rate = (successful_matches / total_compounds) * 100 if total_compounds > 0 else 0
        match_failure_rate = (failed_matches / total_compounds) * 100 if total_compounds > 0 else 0
        
        # Calculate area percentages
        success_area_percent = (success_area / total_area) * 100 if total_area > 0 else 0
        completed_area_percent = (completed_area / total_area) * 100 if total_area > 0 else 0
        questionable_area_percent = (questionable_area / total_area) * 100 if total_area > 0 else 0
        adjusted_area_percent = (adjusted_area / total_area) * 100 if total_area > 0 else 0
        needs_adjustment_area_percent = (needs_adjustment_area / total_area) * 100 if total_area > 0 else 0
        error_area_percent = (error_area / total_area) * 100 if total_area > 0 else 0
        
        # Calculate totals
        successful_area = success_area + completed_area + questionable_area + adjusted_area
        failed_area = needs_adjustment_area + error_area
        
        successful_area_percent = (successful_area / total_area) * 100 if total_area > 0 else 0
        failed_area_percent = (failed_area / total_area) * 100 if total_area > 0 else 0
        
        # Format message for the dialog
        status_message = (
            f"<b>匹配情况（数量及百分比）</b><br><br>"
            f"匹配成功：{successful_matches}/{total_compounds} ({match_success_rate:.1f}%)<br>"
            f"- 匹配成功: {success_count}<br>"
            f"- 匹配完成: {completed_count}<br>"
            f"- 匹配存疑: {questionable_count}<br>"
            f"- 校正匹配成功: {adjusted_count}<br><br>"
            f"匹配失败：{failed_matches}/{total_compounds} ({match_failure_rate:.1f}%)<br>"
            f"- 需调整: {needs_adjustment_count}<br><br>"
            
            f"<b>匹配情况（峰面积百分比）</b><br><br>"
            f"匹配成功：{successful_area_percent:.1f}%<br>"
            f"- 匹配成功: {success_area_percent:.1f}%<br>"
            f"- 匹配完成: {completed_area_percent:.1f}%<br>"
            f"- 匹配存疑: {questionable_area_percent:.1f}%<br>"
            f"- 校正匹配成功: {adjusted_area_percent:.1f}%<br><br>"
            f"匹配失败：{failed_area_percent:.1f}%<br>"
            f"- 需调整: {needs_adjustment_area_percent:.1f}%"
        )
        
        # Show message box with HTML formatting
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("匹配情况（数量及百分比）")
        msg_box.setText(status_message)
        msg_box.setTextFormat(Qt.RichText)
        msg_box.exec_()

    def update_retention_index_with_library(self, row, carbon_col, retention_index_col, reference_data):
        """Update the retention index for a row using reference data from the standard library"""
        df_columns_count = self.results_table.columnCount() - 5

        # Get retention time column index (assume it's the second column, index 1)
        retention_time_col = 1
        for i in range(df_columns_count):
            header = self.results_table.horizontalHeaderItem(i).text()
            if "保留时间" in header:
                retention_time_col = i
                break

        # Get the retention index cell
        retention_index_cell = self.results_table.item(row, retention_index_col)

        # Get retention time
        rt_cell = self.results_table.item(row, retention_time_col)

        # Check if we have valid cells
        if not (retention_index_cell and rt_cell):
            return

        # Try to get the retention time
        try:
            retention_time = float(rt_cell.text())

            # Find the bracketing reference points from the library
            lower_ref = None
            upper_ref = None

            # Sort reference data by retention time to ensure correct ordering
            sorted_ref_data = sorted(reference_data, key=lambda x: x[1])

            # Find n-alkanes that bracket the retention time
            for i in range(len(sorted_ref_data) - 1):
                if sorted_ref_data[i][1] <= retention_time <= sorted_ref_data[i + 1][1]:
                    lower_ref = sorted_ref_data[i]
                    upper_ref = sorted_ref_data[i + 1]
                    break

            # If we couldn't find bracketing points, use the closest pair
            if lower_ref is None or upper_ref is None:
                if retention_time < sorted_ref_data[0][1]:
                    # If retention time is before first reference point
                    # Use the first two reference points
                    lower_ref = sorted_ref_data[0]
                    upper_ref = sorted_ref_data[1]
                else:
                    # If retention time is after last reference point
                    # Use the last two reference points
                    lower_ref = sorted_ref_data[-2]
                    upper_ref = sorted_ref_data[-1]

            # Calculate retention index using the appropriate formula
            if retention_time <= 20.0:
                # Debug print
                print(
                    f"Row {row + 1}: RT={retention_time}, Lower Ref: C{lower_ref[0]} at {lower_ref[1]}, Upper Ref: C{upper_ref[0]} at {upper_ref[1]}")

                # Calculate retention index using Kovats formula with logarithms
                # Make sure n is the carbon number of the lower reference
                n = lower_ref[0]

                # Calculate the logarithms
                log_t_x = math.log10(retention_time)
                log_t_n = math.log10(lower_ref[1])
                log_t_n_plus_1 = math.log10(upper_ref[1])

                # Apply the formula
                retention_index = 100 * (n + (log_t_x - log_t_n) / (log_t_n_plus_1 - log_t_n))

                # Print debug info
                print(
                    f"Calculation: 100 * ({n} + ({log_t_x} - {log_t_n}) / ({log_t_n_plus_1} - {log_t_n})) = {retention_index}")
            else:
                # Linear formula (direct retention times)
                print(
                    f"Row {row + 1}: RT={retention_time}, Lower Ref: C{lower_ref[0]} at {lower_ref[1]}, Upper Ref: C{upper_ref[0]} at {upper_ref[1]}")
                n = lower_ref[0]
                t_x = retention_time
                t_n = lower_ref[1]
                t_n_plus_1 = upper_ref[1]

                retention_index = 100 * (n + (t_x - t_n) / (t_n_plus_1 - t_n))

                # Print debug info
                print(
                    f"Calculation: 100 * ({n} + ({t_x} - {t_n}) / ({t_n_plus_1} - {t_n})) = {retention_index}")

            # Make sure we don't have negative values (which would indicate an error)
            if retention_index < 0:
                print(f"Warning: Negative retention index calculated: {retention_index}")
                if n > 0:
                    # As a fallback, just use carbon number * 100
                    retention_index = n * 100
                    print(f"Fallback to basic index: {retention_index}")

            # Format to 4 decimal places and set the value
            retention_index_cell.setText(f"{retention_index:.4f}")

        except (ValueError, TypeError, ZeroDivisionError) as e:
            # In case of any error, clear the retention index
            print(f"Error calculating retention index with library data: {e}")
            retention_index_cell.setText("")

    def update_retention_index(self, row, carbon_col, retention_index_col):
        """Update the retention index based on carbon number and retention time"""
        df_columns_count = self.results_table.columnCount() - 5  # Subtract the 5 added columns

        # Get retention time column index (assume it's the second column, index 1)
        retention_time_col = 1
        for i in range(df_columns_count):
            header = self.results_table.horizontalHeaderItem(i).text()
            if "保留时间" in header:
                retention_time_col = i
                break

        # Also find adjusted retention time column if it exists
        adjusted_rt_col = None
        for i in range(df_columns_count):
            header = self.results_table.horizontalHeaderItem(i).text()
            if "调整保留时间" in header:
                adjusted_rt_col = i
                break

        # Get the carbon cell and retention index cell
        carbon_cell = self.results_table.item(row, carbon_col)
        retention_index_cell = self.results_table.item(row, retention_index_col)

        # Get retention time (use adjusted if available, otherwise use original)
        rt_cell = None
        if adjusted_rt_col is not None:
            rt_cell = self.results_table.item(row, adjusted_rt_col)

        if rt_cell is None or not rt_cell.text():
            rt_cell = self.results_table.item(row, retention_time_col)

        # Check if we have valid cells
        if not (carbon_cell and retention_index_cell and rt_cell):
            return

        carbon_text = carbon_cell.text()
        if carbon_text in ["", "None"]:
            retention_index_cell.setText("")
            return

        # Try to get the retention time and carbon number
        try:
            retention_time = float(rt_cell.text())
            carbon_number = int(carbon_text)

            # Collect all reference peaks with valid carbon numbers
            reference_data = []
            for r in range(self.results_table.rowCount()):
                r_carbon_cell = self.results_table.item(r, carbon_col)
                if r_carbon_cell and r_carbon_cell.text() not in ["", "None"]:
                    try:
                        r_carbon = int(r_carbon_cell.text())
                        r_rt_cell = None
                        if adjusted_rt_col is not None:
                            r_rt_cell = self.results_table.item(r, adjusted_rt_col)

                        if r_rt_cell is None or not r_rt_cell.text():
                            r_rt_cell = self.results_table.item(r, retention_time_col)

                        if r_rt_cell and r_rt_cell.text():
                            r_rt = float(r_rt_cell.text())
                            reference_data.append((r_carbon, r_rt))
                    except (ValueError, TypeError):
                        continue

            # Sort by carbon number
            reference_data.sort(key=lambda x: x[0])

            # If we don't have enough reference points, use simple calculation
            if len(reference_data) < 2:
                retention_index = 100 * carbon_number
                retention_index_cell.setText(f"{retention_index:.4f}")
                return

            # Find the bracketing reference points
            lower_ref = None
            upper_ref = None

            # Find reference points that bracket the retention time
            for i in range(len(reference_data) - 1):
                if reference_data[i][1] <= retention_time <= reference_data[i + 1][1]:
                    lower_ref = reference_data[i]
                    upper_ref = reference_data[i + 1]
                    break

            # If we couldn't find bracketing points, use the first two or last two
            if lower_ref is None or upper_ref is None:
                if retention_time < reference_data[0][1]:
                    lower_ref = reference_data[0]
                    upper_ref = reference_data[1]
                else:
                    lower_ref = reference_data[-2]
                    upper_ref = reference_data[-1]

            # Calculate retention index using the appropriate formula
            if retention_time <= 20.0:
                # Kovats formula with logarithms
                n = lower_ref[0]
                print(f"n: {n}")
                log_t_x = math.log10(retention_time)
                log_t_n = math.log10(lower_ref[1])
                log_t_n_plus_1 = math.log10(upper_ref[1])

                retention_index = 100 * (n + (log_t_x - log_t_n) / (log_t_n_plus_1 - log_t_n))
            else:
                # Linear formula (direct retention times)
                n = lower_ref[0]
                t_x = retention_time
                t_n = lower_ref[1]
                t_n_plus_1 = upper_ref[1]

                retention_index = 100 * (n + (t_x - t_n) / (t_n_plus_1 - t_n))

            # Format to 4 decimal places and set the value
            retention_index_cell.setText(f"{retention_index:.4f}")

        except (ValueError, TypeError, ZeroDivisionError) as e:
            # In case of any error, clear the retention index
            print(f"Error calculating retention index: {e}")
            retention_index_cell.setText("")

    def find_matches(self, row, retention_index_col, match_result_col, match_status_col, library_data):
        """Find matches between calculated retention index and library data"""
        df_columns_count = self.results_table.columnCount() - 5
        ref_peak_col = df_columns_count  # 参考峰列

        # Check if this row is a reference peak (has value in reference peak column)
        ref_peak_item = self.results_table.item(row, ref_peak_col)
        if ref_peak_item and ref_peak_item.text() and ref_peak_item.text() != "请选择...":
            # This is a reference peak - set match status to "参考峰"
            match_status_cell = self.results_table.item(row, match_status_col)
            if not match_status_cell:
                match_status_cell = QTableWidgetItem("参考峰")
                match_status_cell.setTextAlignment(Qt.AlignCenter)
                self.results_table.setItem(row, match_status_col, match_status_cell)
            else:
                match_status_cell.setText("参考峰")
            match_status_cell.setBackground(QColor("#d4edda"))  # Light green background

            # Set match result to the reference peak value and make it non-modifiable
            text_item = QTableWidgetItem(ref_peak_item.text())
            text_item.setTextAlignment(Qt.AlignCenter)
            text_item.setFlags(text_item.flags() & ~Qt.ItemIsEditable)  # Make it non-editable
            if self.results_table.cellWidget(row, match_result_col):
                self.results_table.removeCellWidget(row, match_result_col)
            self.results_table.setItem(row, match_result_col, text_item)
            
            return  # Skip the normal matching process for reference peaks
        
        # Get retention time to determine which index type to use (Kovats or Linear)
        retention_time_col = 1
        for i in range(df_columns_count):
            header = self.results_table.horizontalHeaderItem(i).text()
            if "保留时间" in header:
                retention_time_col = i
                break
                
        # Get retention time
        rt_cell = self.results_table.item(row, retention_time_col)
        if not rt_cell or not rt_cell.text():
            return
            
        try:
            retention_time = float(rt_cell.text())
            
            # Get the calculated retention index
            ri_cell = self.results_table.item(row, retention_index_col)
            if not ri_cell or not ri_cell.text():
                return
                
            retention_index = float(ri_cell.text())
            
            # Determine which type of retention index to use for comparison
            # STRICT RULE: RT <= 20 uses Kovats, RT > 20 uses Linear
            use_kovats = retention_time <= 20.0
            
            # Debug info
            index_type = "Kovats" if use_kovats else "线性"
            print(f"Row {row+1}: RT={retention_time:.3f}, RI={retention_index:.2f}, 使用{index_type}指数匹配")
            
            # Find all matches within tolerance
            matches = []
            
            # Debug counters
            total_compounds = 0
            has_kovats = 0
            has_linear = 0
            
            # Default tolerance (more flexible if no matches are found)
            default_tolerance = 10.0  # More forgiving default tolerance
            
            # Create sorted dropdown items list
            dropdown_items = []
            
            for item in library_data:
                # Count stats for debugging
                total_compounds += 1
                
                # Prepare dropdown item display and sorting data
                if use_kovats:
                    # Using Kovats index for RT <= 20
                    if item.get('kovats_index') is not None:
                        has_kovats += 1
                        reference_index = item['kovats_index']
                        display_text = f"{item['name']}/{reference_index:.1f}"
                        difference = abs(retention_index - reference_index)
                        dropdown_items.append({
                            'text': display_text,
                            'data': item,
                            'difference': difference,
                            'has_index': True,
                            'index_type': 'Kovats指数'
                        })
                        
                        tolerance = item.get('tolerance', default_tolerance)
                        if difference <= tolerance:
                            matches.append((item, difference, "Kovats指数"))
                            print(f"  匹配: {item['name']}, Kovats指数={reference_index:.2f}, 差值={difference:.2f}")
                    else:
                        # No Kovats index available
                        display_text = f"{item['name']}/NaN"
                        dropdown_items.append({
                            'text': display_text,
                            'data': item,
                            'difference': float('inf'),  # Sort to end
                            'has_index': False,
                            'index_type': 'Kovats指数'
                        })
                else:
                    # Using Linear index for RT > 20
                    if item.get('linear_index') is not None:
                        has_linear += 1
                        reference_index = item['linear_index']
                        display_text = f"{item['name']}/{reference_index:.1f}"
                        difference = abs(retention_index - reference_index)
                        dropdown_items.append({
                            'text': display_text,
                            'data': item,
                            'difference': difference,
                            'has_index': True,
                            'index_type': '线性指数'
                        })
                        
                        tolerance = item.get('tolerance', default_tolerance)
                        if difference <= tolerance:
                            matches.append((item, difference, "线性指数"))
                            print(f"  匹配: {item['name']}, 线性指数={reference_index:.2f}, 差值={difference:.2f}")
                    else:
                        # No Linear index available
                        display_text = f"{item['name']}/NaN"
                        dropdown_items.append({
                            'text': display_text,
                            'data': item,
                            'difference': float('inf'),  # Sort to end
                            'has_index': False,
                            'index_type': '线性指数'
                        })
            
            print(f"  标准库总计 {total_compounds} 个化合物, {has_kovats} 个有Kovats指数, {has_linear} 个有线性指数")
            print(f"  找到 {len(matches)} 个匹配项")
            
            # Sort dropdown items:
            # 1. Items with valid indices first, sorted by difference
            # 2. Items without indices at the end in original order
            dropdown_items.sort(key=lambda x: (not x['has_index'], x['difference']))
            
            # Create dropdown in match result cell
            match_result_dropdown = TableCellDropdown(self.results_table)
            
            # Add items to dropdown
            for item in dropdown_items:
                match_result_dropdown.addItem(item['text'], item['data'])
            
            # Connect signal to update match status when selection changes
            match_result_dropdown.itemSelected.connect(
                lambda text, data, row=row, col=match_status_col: self.update_match_status(row, col, data)
            )
            
            # Create container widget for dropdown
            cell_widget = QWidget()
            cell_layout = QHBoxLayout(cell_widget)
            cell_layout.setContentsMargins(2, 4, 2, 4)
            cell_layout.addWidget(match_result_dropdown)
            
            # Set the widget to the cell
            self.results_table.setCellWidget(row, match_result_col, cell_widget)
            
            # Handle match status cell
            match_status_cell = self.results_table.item(row, match_status_col)
            
            if not match_status_cell:
                match_status_cell = QTableWidgetItem("")
                match_status_cell.setTextAlignment(Qt.AlignCenter)
                self.results_table.setItem(row, match_status_col, match_status_cell)
            
            # Set initial match status
            if not matches:
                match_status_cell.setText("需调整")
                match_status_cell.setBackground(QColor("#d1ecf1"))  # Light blue
            else:
                # Select best match as initial value
                matches.sort(key=lambda x: x[1])  # Sort by difference
                best_match = matches[0]
                item, _, index_type_str = best_match
                
                # Find the item in dropdown matching the best match
                for i in range(match_result_dropdown.listWidget.count()):
                    dropdown_item = match_result_dropdown.listWidget.item(i)
                    if dropdown_item.data(Qt.UserRole) == item:
                        match_result_dropdown.currentText = dropdown_item.text()
                        match_result_dropdown.currentData = item
                        match_result_dropdown.input.setText(dropdown_item.text())
                        break
                
                # Set match status
                if len(matches) == 1:
                    match_status_cell.setText("匹配成功")
                    match_status_cell.setBackground(QColor("#d4edda"))  # Light green
                else:
                    min_difference = matches[0][1]
                    closest_matches = [m for m in matches if abs(m[1] - min_difference) < 0.001]
                    
                    if len(closest_matches) == 1:
                        match_status_cell.setText("匹配完成")
                        match_status_cell.setBackground(QColor("#fff3cd"))  # Light yellow
                    else:
                        match_status_cell.setText("匹配存疑")
                        match_status_cell.setBackground(QColor("#f8d7da"))  # Light red
                
        except (ValueError, TypeError) as e:
            print(f"Error finding matches: {e}")
            # If error occurs, set empty dropdown
            match_result_dropdown = TableCellDropdown(self.results_table)
            
            cell_widget = QWidget()
            cell_layout = QHBoxLayout(cell_widget)
            cell_layout.setContentsMargins(2, 4, 2, 4)
            cell_layout.addWidget(match_result_dropdown)
            
            self.results_table.setCellWidget(row, match_result_col, cell_widget)
            
            # Update status cell
            match_status_cell = self.results_table.item(row, match_status_col)
            if match_status_cell:
                match_status_cell.setText("错误")
            else:
                match_status_cell = QTableWidgetItem("错误")
                match_status_cell.setTextAlignment(Qt.AlignCenter)
                self.results_table.setItem(row, match_status_col, match_status_cell)
    
    def update_match_status(self, row, status_col, selected_data):
        """Update the match status when a dropdown selection changes"""
        if not selected_data:
            return
            
        # Get retention index column
        df_columns_count = self.results_table.columnCount() - 5
        retention_index_col = df_columns_count + 2
        
        # Get calculated retention index
        ri_cell = self.results_table.item(row, retention_index_col)
        if not ri_cell or not ri_cell.text():
            return
            
        try:
            # Get calculated retention index
            retention_index = float(ri_cell.text())
            
            # Determine which index to use based on retention time
            retention_time_col = 1
            for i in range(df_columns_count):
                header = self.results_table.horizontalHeaderItem(i).text()
                if "保留时间" in header:
                    retention_time_col = i
                    break
                    
            rt_cell = self.results_table.item(row, retention_time_col)
            if not rt_cell or not rt_cell.text():
                return
                
            retention_time = float(rt_cell.text())
            use_kovats = retention_time <= 20.0
            
            # Get reference index from selected data
            reference_index = None
            if use_kovats and selected_data.get('kovats_index') is not None:
                reference_index = selected_data['kovats_index']
            elif not use_kovats and selected_data.get('linear_index') is not None:
                reference_index = selected_data['linear_index']
                
            # Get match status cell
            match_status_cell = self.results_table.item(row, status_col)
            if not match_status_cell:
                match_status_cell = QTableWidgetItem("")
                match_status_cell.setTextAlignment(Qt.AlignCenter)
                self.results_table.setItem(row, status_col, match_status_cell)
                
            # If reference index is not available
            if reference_index is None:
                match_status_cell.setText("无参考值")
                match_status_cell.setBackground(QColor("#d1ecf1"))  # Light blue
                return
                
            # Calculate difference
            difference = abs(retention_index - reference_index)
            tolerance = selected_data.get('tolerance', 10.0)
            
            # Update match status based on the difference
            if difference <= tolerance / 2:  # Strict match
                match_status_cell.setText("匹配成功")
                match_status_cell.setBackground(QColor("#d4edda"))  # Light green
            elif difference <= tolerance:  # Within tolerance
                match_status_cell.setText("匹配完成")
                match_status_cell.setBackground(QColor("#fff3cd"))  # Light yellow
            else:  # Outside tolerance
                match_status_cell.setText("校正匹配成功")
                match_status_cell.setBackground(QColor("#f8d7da"))  # Light red
                
        except (ValueError, TypeError) as e:
            print(f"Error updating match status: {e}")
            
            # Set error status
            match_status_cell = self.results_table.item(row, status_col)
            if match_status_cell:
                match_status_cell.setText("错误")
                match_status_cell.setBackground(QColor("#f8d7da"))  # Light red

    def rematch_compounds(self):
        """重新匹配所有化合物，通过重新计算保留指数并在库中搜索"""
        # 获取选定的库信息
        library = None
        if hasattr(self, 'parent') and self.parent():
            parent_view = self.parent()
            if hasattr(parent_view, 'library_combo') and parent_view.library_combo.currentData is not None:
                library_index = parent_view.library_combo.currentData
                data_manager = DataManager()
                library = data_manager.get_library(library_index)
                
        if not library or not library.get('file_path') or not os.path.exists(library.get('file_path')):
            QMessageBox.warning(self, "匹配失败", "无法找到标准库文件，请重新选择标准库。")
            return
            
        # 显示加载覆盖层
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_overlay.setVisible(True)
        self.spinner_movie.start()
        
        # 使用QTimer给UI时间更新后再继续处理
        QTimer.singleShot(100, self.perform_rematch)

    def generate_report(self):
        """Generate a comprehensive report of PONA analysis results"""
        # Count different status types for the report
        df_columns_count = self.results_table.columnCount() - 5
        match_status_col = df_columns_count + 4
        
        success_count = 0
        completed_count = 0
        questionable_count = 0
        adjusted_count = 0
        needs_adjustment_count = 0
        error_count = 0
        
        for row in range(self.results_table.rowCount()):
            status_cell = self.results_table.item(row, match_status_col)
            if status_cell:
                status_text = status_cell.text()
                if status_text == "匹配成功":
                    success_count += 1
                elif status_text == "匹配完成":
                    completed_count += 1
                elif status_text == "匹配存疑":
                    questionable_count += 1
                elif status_text == "校正匹配成功":
                    adjusted_count += 1
                elif status_text == "需调整":
                    needs_adjustment_count += 1
                elif status_text == "错误":
                    error_count += 1
        
        total_compounds = self.results_table.rowCount()
        matched_compounds = success_count + completed_count + adjusted_count
        match_rate = (matched_compounds / total_compounds) * 100 if total_compounds > 0 else 0
        
        # Show a message for now - in real implementation would generate and save a report file
        report_message = (
            f"PONA分析报告生成功能\n\n"
            f"此功能将生成包含以下内容的详细报告:\n"
            f"- 样品信息和分析参数\n"
            f"- 匹配率统计: {match_rate:.1f}%\n"
            f"- 峰面积及碳分布详情\n"
            f"- 完整的匹配结果清单\n"
            f"- 可视化图表\n\n"
            f"报告将保存为Excel文件以便进一步分析和共享。"
        )
        
        QMessageBox.information(self, "生成报告", report_message)

    def reload_dropdown_items(self, row):
        """重新加载下拉列表项，显示所有参考峰，但标记已被选择的为禁用状态"""
        df_columns_count = self.results_table.columnCount() - 5
        ref_peak_col = df_columns_count
        
        # 获取当前行的下拉组件
        cell_widget = self.results_table.cellWidget(row, ref_peak_col)
        if not cell_widget:
            return
            
        # 查找下拉组件
        dropdown = None
        for child in cell_widget.children():
            if isinstance(child, TableCellDropdown):
                dropdown = child
                break
                
        if not dropdown:
            return
            
        # 保存当前选择
        current_text = dropdown.currentText
        current_data = dropdown.currentData
        
        # 清空并重新加载项目
        dropdown.listWidget.clear()
        
        # 添加清空选择选项，如果当前有选择
        if current_data is not None:
            clear_item = QListWidgetItem("清空选择")
            clear_item.setData(Qt.UserRole, None)
            dropdown.listWidget.addItem(clear_item)
        
        # 添加所有参考峰，标记已被选择的为禁用状态
        for peak in self.reference_peaks:
            item = QListWidgetItem(peak)
            item.setData(Qt.UserRole, peak)
            
            # 如果峰已被其他行选择，设置为禁用状态
            if peak in self.selected_reference_peaks and self.selected_reference_peaks[peak] != row:
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)  # 禁用该项
                item.setData(Qt.UserRole + 1, False)  # 标记为禁用
                # 用灰色和删除线显示已被选择的项
                item.setForeground(QColor("#999999"))
            else:
                item.setData(Qt.UserRole + 1, True)  # 标记为可用
                
            dropdown.listWidget.addItem(item)

