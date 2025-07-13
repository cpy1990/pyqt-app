import logging
import math
import os

import pandas as pd
from PyQt5.QtCore import QFile
from PyQt5.QtCore import Qt, QPoint, pyqtSignal, QTimer, QRect, QSize
from PyQt5.QtGui import QMovie, QPainter, QPen, QColor, QPixmap, QBrush, QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                             QLabel, QFrame, QLineEdit, QListWidget, QListWidgetItem, QApplication,
                             QTableWidget, QTableWidgetItem, QSizePolicy, QMessageBox,
                             QDialog, QInputDialog, QProgressBar)
from models.reference_library import ReferenceLibrary
from models.sample_data import SampleData
from utils.data_manager import DataManager
from utils.logger import get_logger  # 添加logger导入
from utils.resource_manager import get_resource_path

logger = get_logger(__name__)  # 创建logger实例
logger.setLevel(logging.DEBUG)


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
    """PONA Analysis View with integrated result display functionality."""
    
    # 添加报告生成完成的信号
    reportGenerated = pyqtSignal(dict)  # 信号：报告生成完成，传递报告信息字典
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sample_data = SampleData()
        self.data_manager = DataManager()
        self.reference_library = ReferenceLibrary()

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

        # Create horizontal layout for all three dropdowns in one row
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
        self.sample_combo.setFixedSize(350, 32)  # 调整宽度以适应三列布局

        left_section.addWidget(sample_label)
        left_section.addWidget(self.sample_combo)
        left_section.addStretch()

        # Create middle dropdown section (Library)
        middle_section = QVBoxLayout()
        middle_section.setSpacing(10)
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
        self.library_combo.setFixedSize(350, 32)  # 调整宽度以适应三列布局

        middle_section.addWidget(library_label)
        middle_section.addWidget(self.library_combo)
        middle_section.addStretch()

        # Create right dropdown section (Reference Library)
        right_section = QVBoxLayout()
        right_section.setSpacing(10)
        ref_library_label = QLabel("选择参考峰标准库")
        ref_library_label.setStyleSheet("""
            QLabel {
                color: #333333;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        self.ref_library_combo = CustomDropdown()
        # 连接重新加载数据信号
        self.ref_library_combo.requestReloadData.connect(self.load_reference_libraries)
        self.ref_library_combo.itemSelected.connect(self.check_button_state)  # Connect selection signal
        self.ref_library_combo.setFixedSize(350, 32)  # 调整宽度以适应三列布局

        right_section.addWidget(ref_library_label)
        right_section.addWidget(self.ref_library_combo)
        right_section.addStretch()

        # Add all three sections to dropdowns layout
        dropdowns_layout.addLayout(left_section)
        dropdowns_layout.addLayout(middle_section)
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
        self.load_reference_libraries()

    def check_button_state(self, *args):
        """Enable the analyze button only when all three dropdowns have selections"""
        if (self.sample_combo.currentData is not None and 
            self.library_combo.currentData is not None and 
            self.ref_library_combo.currentData is not None):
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
            # 使用unique_id作为数据，以确保在报告生成时能正确识别样品
            unique_id = sample.get('unique_id', sample['id'])
            self.sample_combo.addItem(display_text, unique_id)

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

    def load_reference_libraries(self):
        """Load reference libraries into the reference library combo box"""
        # 保存当前选中的数据，以便在重新加载后尝试恢复选择
        current_data = self.ref_library_combo.currentData

        # 清空列表
        self.ref_library_combo.clear()

        # 从数据源获取最新参考峰校正库数据
        reference_libraries = self.reference_library.get_libraries(reload=True)
        
        # 将参考峰校正库数据按导入时间倒序排序（最新的排在最前面）
        reference_libraries = sorted(reference_libraries, key=lambda x: x['import_date'], reverse=True)

        # 添加参考峰校正库到下拉框
        for ref_lib in reference_libraries:
            # Format: Library Name (Import Date)
            display_text = f"{ref_lib['name']} ({ref_lib['import_date']})"
            self.ref_library_combo.addItem(display_text, ref_lib['id'])

        # 设置一个标志，表示是否找到之前选中的项    
        found_previous_selection = False

        # 尝试恢复之前的选择
        if current_data is not None:
            for i in range(self.ref_library_combo.listWidget.count()):
                item = self.ref_library_combo.listWidget.item(i)
                if item.data(Qt.UserRole) == current_data:
                    self.ref_library_combo.currentText = item.text()
                    self.ref_library_combo.currentData = current_data
                    self.ref_library_combo.input.setText(item.text())
                    found_previous_selection = True
                    break

        # 如果没有找到之前选中的项，或者没有任何参考峰校正库，则重置为初始状态
        if not found_previous_selection or len(reference_libraries) == 0:
            self.ref_library_combo.currentText = "请选择..."
            self.ref_library_combo.currentData = None
            self.ref_library_combo.input.setText("请选择...")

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
        # 注意：现在combo box中存储的是unique_id，所以需要匹配unique_id
        target_unique_id = sample.get('unique_id', sample_id)
        for i in range(self.sample_combo.listWidget.count()):
            item = self.sample_combo.listWidget.item(i)
            if item.data(Qt.UserRole) == target_unique_id:
                # 更新下拉框的当前值
                self.sample_combo.currentText = item.text()
                self.sample_combo.currentData = target_unique_id
                self.sample_combo.input.setText(item.text())
                # 更新按钮状态
                self.check_button_state()
                return True

        return False

    def start_analysis(self):
        """Start PONA analysis using the selected sample and library"""
        print("Starting PONA analysis...")
        if self.sample_combo.currentData is None or self.library_combo.currentData is None:
            print("No sample or library selected!")
            return

        sample_id = self.sample_combo.currentData
        library_index = self.library_combo.currentData
        print(f"Selected sample ID: {sample_id}, library index: {library_index}")

        # Get selected sample using the new get_sample method that supports both unique_id and display_id
        selected_sample = self.sample_data.get_sample(sample_id)

        if not selected_sample:
            print(f"Could not find selected sample with ID: {sample_id}")
            return

        # Load integration results from the Excel file
        excel_path = selected_sample.get('file_path')
        print(f"Sample file path: {excel_path}")
        if not excel_path or not os.path.exists(excel_path):
            print(f"Excel file does not exist: {excel_path}")
            QMessageBox.critical(self, "文件错误", f"无法找到样品文件: {excel_path}")
            return

        # Get the methane peak time that was saved when the sample was imported
        methane_time = 0.0  # Default value
        if "methane_time" in selected_sample and selected_sample["methane_time"]:
            try:
                # Try to convert the methane time to float
                methane_time = float(selected_sample["methane_time"])
                print(f"Using saved methane time: {methane_time}")
            except (ValueError, TypeError):
                print(f"Error converting saved methane time: {selected_sample['methane_time']}")
        
        # If methane time is not available or invalid, ask the user
        if methane_time <= 0:
            methane_time, ok = QInputDialog.getDouble(
                self,
                "甲烷出峰时间",
                "请输入本次实验的甲烷出峰时间 (min):",
                0.0, 0.0, 12.0, 3
            )
            
            if not ok:
                print("User cancelled methane time dialog")
                return  # User cancelled the dialog

        print(f"Creating result dialog with methane peak time: {methane_time}")
        # Create and show the result dialog
        try:
            dialog = PONAResultDialog(
                parent=self,
                reference_peaks=self.reference_peaks,
                carbon_numbers=self.carbon_numbers,
                excel_path=excel_path,
                methane_peak_time=methane_time
            )
            print("Dialog created successfully")
            result = dialog.exec_()
            print(f"Dialog closed with result: {result}")
        except Exception as e:
            print(f"Error creating or showing dialog: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "错误", f"打开分析结果对话框时出错: {str(e)}")


class PONAResultDialog(QDialog):
    """Dialog for displaying PONA analysis results"""

    def __init__(self, parent=None, reference_peaks=None, carbon_numbers=None, excel_path=None, methane_peak_time=None):
        super().__init__(parent)
        self.setWindowTitle("PONA分析结果")
        self.resize(1300, 600)  # Increase width from 1000 to 1500 to accommodate all columns

        # Store references to data
        self.reference_peaks = reference_peaks or []
        self.carbon_numbers = carbon_numbers or {}
        self.excel_path = excel_path
        self.methane_peak_time = methane_peak_time
        self.selected_peaks_count = 0
        
        # 存储已被选择的参考峰
        self.selected_reference_peaks = {}
        
        # Store dropdown selections for reverting
        self.stored_dropdown_selections = {}
        
        # Store button container reference
        self.button_container = None
        self.button_layout = None
        self.readjust_btn = None
        
        # 初始化完成按钮引用，确保其不为None
        self.complete_btn = None
        self.verify_btn = None
        self.reajust_btn = None
        self.finished_btn = None
        self.view_results_btn = None
        self.generate_report_btn = None
        
        # 下拉菜单对象池
        self.dropdown_pool = []
        self.initialized_dropdown_template = None
        
        # 原始数据存储
        self.df = None
        
        # 表格延迟加载相关变量
        self.is_loading_data = False
        self.cell_widgets_created = set()  # 记录已创建下拉菜单的单元格
        
        # 加载进度指示器
        self.progress_bar = None
        
        # 重新匹配操作标志
        self.is_rematch_operation = False

        # Initialize UI
        self.init_ui()

        # If excel path is provided, load the data
        if self.excel_path and os.path.exists(self.excel_path):
            self.display_integration_results(self.excel_path)
            
    # 创建可重用的下拉菜单模板
    def create_dropdown_template(self):
        """创建一个可复用的下拉菜单模板，只初始化一次参考峰数据"""
        if self.initialized_dropdown_template is None:
            dropdown = TableCellDropdown()
            dropdown.previous_data = None
            
            # 只添加一次参考峰到模板
            for peak in self.reference_peaks:
                dropdown.addItem(peak, peak)
                
            self.initialized_dropdown_template = dropdown
            
        return self.initialized_dropdown_template
    
    # 从池中获取或创建下拉菜单
    def get_dropdown_from_pool(self, row):
        """从池中获取一个下拉菜单，如果池为空则创建新的"""
        if self.dropdown_pool:
            dropdown = self.dropdown_pool.pop()
        else:
            # 创建新的下拉菜单，复用模板里的项目
            template = self.create_dropdown_template()
            dropdown = TableCellDropdown(self.results_table)
            dropdown.previous_data = None
            
            # 从模板复制项目而不是重新添加
            for i in range(template.listWidget.count()):
                item = template.listWidget.item(i)
                text = item.text()
                data = item.data(Qt.UserRole)
                dropdown.addItem(text, data)
                
        # 更新行号
        dropdown.row = row
        return dropdown
    
    # 将不再使用的下拉菜单放回池中
    def return_dropdown_to_pool(self, dropdown):
        """将下拉菜单放回池中以便重用"""
        if dropdown:
            # 重置状态
            dropdown.currentText = "请选择..."
            dropdown.currentData = None
            dropdown.input.setText("请选择...")
            dropdown.previous_data = None
            
            # 放回池中
            self.dropdown_pool.append(dropdown)

    def init_ui(self):
        # Create main layout
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # Create results table
        self.results_table = QTableWidget()
        self.results_table.setVisible(False)  # Initially hidden
        self.results_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # 添加表格滚动事件监听，用于延迟加载
        self.results_table.verticalScrollBar().valueChanged.connect(self.on_table_scroll)
        
        # 添加单元格点击事件处理，用于延迟创建下拉菜单
        self.results_table.cellClicked.connect(self.on_cell_clicked)

        # Apply styling to the results table
        self.setup_results_table()
        
        # 添加进度条，用于显示大型数据集加载进度
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)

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
                /* background-color: #f5f7fa; */
                selection-background-color: #f5f7fa;
                gridline-color: transparent;
                color: #333;
                font-size: 13px;
            }
            QTableWidget::item:selected {
                background-color: #edf5ff;
                color: #333;
            }
        """)
        
        # 禁用表格样式自动应用，允许单元格背景色显示
        self.results_table.setAlternatingRowColors(False)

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

    def on_table_scroll(self, value):
        """滚动表格时检查并创建可见范围内的单元格部件"""
        if self.is_loading_data or not self.df is not None:
            return
            
        # 获取表格当前可见区域的行范围
        rect = self.results_table.viewport().rect()
        first_row = self.results_table.rowAt(rect.top())
        last_row = self.results_table.rowAt(rect.bottom())
        
        # 调整可见范围，提前加载几行
        if first_row == -1:
            first_row = 0
        last_row = last_row if last_row != -1 else self.results_table.rowCount() - 1
        
        # 为可见行创建下拉菜单
        self.create_visible_dropdowns(first_row, last_row)
    
    def on_cell_clicked(self, row, column):
        """当单元格被点击时，确保该单元格的下拉菜单已创建"""
        if self.is_loading_data or self.df is None:
            return
            
        # 检查是否是参考峰列（考虑序号列的偏移）
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1  # +1因为序号列
        
        if column == ref_peak_col:
            # 检查是否已创建下拉菜单
            cell_key = f"{row}:{column}"
            if cell_key not in self.cell_widgets_created:
                self.create_dropdown_for_cell(row, column)
    
    def create_visible_dropdowns(self, first_row, last_row):
        """为可见区域内的行创建下拉菜单"""
        if self.df is None:
            return
            
        # 限制一次加载的行数，避免卡顿
        visible_range = last_row - first_row + 1
        max_rows_per_batch = 10
        
        if visible_range > max_rows_per_batch:
            # 如果可见行数过多，优先处理中间区域
            middle = (first_row + last_row) // 2
            half_range = max_rows_per_batch // 2
            first_row = max(0, middle - half_range)
            last_row = min(self.results_table.rowCount() - 1, middle + half_range)
        
        # 获取参考峰列索引（考虑序号列的偏移）
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1  # +1因为序号列
        
        # 为可见区域内的行创建下拉菜单
        for row in range(first_row, last_row + 1):
            cell_key = f"{row}:{ref_peak_col}"
            if cell_key not in self.cell_widgets_created:
                self.create_dropdown_for_cell(row, ref_peak_col)
    
    def create_dropdown_for_cell(self, row, column):
        """为指定单元格创建下拉菜单"""
        # 检查边界
        if row < 0 or row >= self.results_table.rowCount() or column < 0 or column >= self.results_table.columnCount():
            return
            
        # 标记该单元格已创建下拉菜单
        cell_key = f"{row}:{column}"
        self.cell_widgets_created.add(cell_key)
        
        # 从池中获取下拉菜单
        ref_peak_dropdown = self.get_dropdown_from_pool(row)
        
        # 断开可能存在的旧连接
        try:
            ref_peak_dropdown.itemSelected.disconnect()
        except:
            pass
        
        # 连接信号
        ref_peak_dropdown.itemSelected.connect(
            lambda text, data, row=row: self.update_carbon_number_from_dropdown(row, data)
        )
        
        # 断开可能存在的旧连接
        try:
            ref_peak_dropdown.requestReloadData.disconnect()
        except:
            pass
        
        # 连接数据重载信号
        ref_peak_dropdown.requestReloadData.connect(
            lambda row=row: self.reload_dropdown_items(row)
        )
        
        # 为该下拉菜单更新可用/禁用状态
        for i in range(ref_peak_dropdown.listWidget.count()):
            item = ref_peak_dropdown.listWidget.item(i)
            peak = item.data(Qt.UserRole)
            if peak in self.selected_reference_peaks and self.selected_reference_peaks[peak] != row:
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
                item.setData(Qt.UserRole + 1, False)
            else:
                item.setFlags(item.flags() | Qt.ItemIsEnabled)
                item.setData(Qt.UserRole + 1, True)
        
        # 检查是否有已保存的选择
        if row in self.stored_dropdown_selections:
            selection = self.stored_dropdown_selections[row]
            ref_peak_dropdown.currentText = selection['text']
            ref_peak_dropdown.currentData = selection['data']
            ref_peak_dropdown.input.setText(selection['text'])
            ref_peak_dropdown.previous_data = selection['data']
        
        # 创建容器并添加下拉菜单
        cell_widget = QWidget()
        cell_layout = QHBoxLayout(cell_widget)
        cell_layout.setContentsMargins(2, 4, 2, 4)
        cell_layout.addWidget(ref_peak_dropdown)
        
        # 设置到表格中
        self.results_table.setCellWidget(row, column, cell_widget)

    def display_integration_results(self, excel_path):
        """Display integration results from the Excel file"""
        try:
            print(f"Loading data from: {excel_path}")
            
            # 显示进度条
            self.progress_bar.setVisible(True)
            self.progress_bar.setValue(0)
            
            # 标记开始加载数据
            self.is_loading_data = True
            self.cell_widgets_created.clear()
            
            # Initialize flag to track if we successfully loaded data
            data_loaded = False
            
            # 使用QTimer分批加载数据，避免UI卡死
            QTimer.singleShot(100, lambda: self.load_excel_data(excel_path))
            
        except Exception as e:
            error_msg = f"Error loading integration results: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "加载错误", error_msg)
            self.is_loading_data = False
            self.progress_bar.setVisible(False)
    
    def load_excel_data(self, excel_path):
        """分步加载Excel数据"""
        try:
            # 更新进度
            self.progress_bar.setValue(10)
            
            # Start with Excel format (most common)
            data_loaded = False
            try:
                self.df = pd.read_excel(excel_path, sheet_name=0)
                print(f"Successfully read Excel file with {len(self.df)} rows")
                data_loaded = True
            except Exception as read_error:
                print(f"Error reading Excel file: {str(read_error)}")
            
            # Try reading Excel without headers if standard reading failed
            if not data_loaded:
                try:
                    df_no_header = pd.read_excel(excel_path, sheet_name=0, header=None)
                    print(f"Read file without headers: {len(df_no_header)} rows, columns: {list(df_no_header.columns)}")
                    
                    # Check if the data looks like retention times and areas
                    if len(df_no_header) > 0 and len(df_no_header.columns) >= 2:
                        first_row = df_no_header.iloc[0]
                        if isinstance(first_row[0], (int, float)) and 0 < first_row[0] < 100 and isinstance(first_row[1], (int, float)) and first_row[1] > 0:
                            print("Detected table with no headers - first row contains data")
                            # Rename columns
                            df_no_header.columns = ["保留时间 (min)", "峰面积 (signal*min)"] + [f"Column_{i+3}" for i in range(len(df_no_header.columns)-2)]
                            self.df = df_no_header
                            data_loaded = True
                except Exception as e:
                    print(f"Error reading without headers: {e}")
            
            # Try CSV format with different encodings and delimiters
            if not data_loaded:
                try:
                    # Try multiple encodings
                    encodings = ['utf-8', 'gbk', 'gb2312', 'latin1']
                    for encoding in encodings:
                        if data_loaded:
                            break
                        for delimiter in [',', '\t', ';']:
                            try:
                                df_csv = pd.read_csv(excel_path, delimiter=delimiter, encoding=encoding)
                                if len(df_csv) > 0 and len(df_csv.columns) >= 2:
                                    print(f"Successfully read as CSV with delimiter '{delimiter}' and encoding '{encoding}': {len(df_csv)} rows")
                                    # Check if first column looks like retention times
                                    if df_csv.iloc[:, 0].dtype in [float, int] and df_csv.iloc[:, 0].max() < 100 and df_csv.iloc[:, 0].min() > 0:
                                        df_csv.columns = ["保留时间 (min)", "峰面积 (signal*min)"] + [f"Column_{i+3}" for i in range(len(df_csv.columns)-2)]
                                        self.df = df_csv
                                        data_loaded = True
                                        break
                            except Exception as e:
                                print(f"Failed to read with delimiter '{delimiter}' and encoding '{encoding}': {str(e)}")
                except Exception as csv_error:
                    print(f"Error in CSV format handler: {str(csv_error)}")
            
            # Try plain text parsing as last resort
            if not data_loaded:
                try:
                    # Try multiple encodings
                    text_encodings = ['utf-8', 'gbk', 'gb2312', 'latin1', 'windows-1252', 'iso-8859-1']
                    for text_encoding in text_encodings:
                        try:
                            with open(excel_path, 'r', encoding=text_encoding) as f:
                                lines = f.readlines()
                            
                            print(f"Read {len(lines)} lines from file as text with encoding {text_encoding}")
                            
                            # Look for lines with two numbers
                            rt_values = []
                            area_values = []
                            
                            for line in lines:
                                line = line.strip()
                                if not line:
                                    continue
                                
                                # Try to split on common delimiters
                                parts = None
                                for delimiter in ['\t', ',', ';', ' ']:
                                    if delimiter in line:
                                        parts = [p.strip() for p in line.split(delimiter) if p.strip()]
                                        if len(parts) >= 2:
                                            break
                                
                                # If we couldn't split, try to find numbers directly
                                if not parts or len(parts) < 2:
                                    import re
                                    numbers = re.findall(r'\d+\.\d+|\d+', line)
                                    if len(numbers) >= 2:
                                        parts = numbers[:2]
                                
                                # Try to parse as retention time and area
                                if parts and len(parts) >= 2:
                                    try:
                                        rt = float(parts[0])
                                        area = float(parts[1])
                                        # Check if values are in a reasonable range
                                        if 0 < rt < 100 and area > 0:
                                            rt_values.append(rt)
                                            area_values.append(area)
                                    except ValueError:
                                        continue
                            
                            # If we found enough values, create a DataFrame
                            if len(rt_values) > 0 and len(area_values) > 0:
                                print(f"Parsed {len(rt_values)} rows directly from file text with encoding {text_encoding}")
                                self.df = pd.DataFrame({
                                    "保留时间 (min)": rt_values,
                                    "峰面积 (signal*min)": area_values
                                })
                                data_loaded = True
                                break  # 成功读取后跳出编码循环
                        except Exception as encoding_error:
                            print(f"Error with encoding {text_encoding}: {str(encoding_error)}")
                            continue  # 尝试下一种编码
                except Exception as direct_error:
                    print(f"Error in direct format handler: {str(direct_error)}")
            
            # 处理特殊格式
            if data_loaded:
                print(f"Columns found in Excel file: {list(self.df.columns)}")
                print(f"First few rows of data: \n{self.df.head()}")
                
                # Special handling for the format in the image - alternate format with FID signal and retention time/area
                # Check if it's the format with "信号:" column
                signal_col = None
                rt_col = None
                area_col = None
                
                for i, col in enumerate(self.df.columns):
                    col_str = str(col).lower()
                    if '信号' in col_str:
                        signal_col = i
                    elif '保留时间' in col_str and '分钟' in col_str:
                        rt_col = i
                    elif '峰面积' in col_str:
                        area_col = i
                
                # If we identified these columns, use them directly
                if signal_col is not None and rt_col is not None and area_col is not None:
                    print(f"Detected standard format with signal, retention time, and area columns")
                    # Ensure DataFrame has good column names
                    new_columns = list(self.df.columns)
                    new_columns[rt_col] = "保留时间 (min)"
                    new_columns[area_col] = "峰面积 (signal*min)"
                    self.df.columns = new_columns
                
                # Special handling for the format in the image
                # This format has just two columns for retention time and peak area
                elif len(self.df.columns) == 2:
                    col1 = str(self.df.columns[0]).strip()
                    col2 = str(self.df.columns[1]).strip()
                    
                    print(f"Found 2 columns: '{col1}' and '{col2}'")
                    
                    # Check if columns match the expected format
                    if ("信号" in col1 and "FID" in col1) and ("保留时间" in col2 or "峰面积" in col2):
                        print("Detected special 2-column format with signal/value pairs")
                        
                        # This appears to be a format where each row alternates between retention time and area
                        # Create a new DataFrame with proper columns
                        rt_values = []
                        area_values = []
                        
                        for i in range(0, len(self.df), 2):
                            if i+1 < len(self.df):  # Make sure we have both time and area
                                try:
                                    rt = float(self.df.iloc[i, 1])
                                    area = float(self.df.iloc[i+1, 1])
                                    rt_values.append(rt)
                                    area_values.append(area)
                                except (ValueError, TypeError) as e:
                                    print(f"Error converting row {i}: {e}")
                        
                        # Create new DataFrame
                        new_df = pd.DataFrame({
                            "保留时间 (min)": rt_values,
                            "峰面积 (signal*min)": area_values
                        })
                        
                        print(f"Created new DataFrame with {len(new_df)} rows")
                        self.df = new_df
                    else:
                        # If the two columns don't have special headers, assume they are retention time and area
                        print("Assuming two columns are retention time and area")
                        new_columns = ["保留时间 (min)", "峰面积 (signal*min)"]
                        self.df.columns = new_columns
                
                # Find required columns
                retention_time_col = None
                peak_area_col = None
                
                for i, col in enumerate(self.df.columns):
                    col_str = str(col).lower()
                    print(f"Checking column {i}: '{col_str}'")
                    if ('保留时间' in col_str or 'retention time' in col_str or 'rt' in col_str) and ('分钟' in col_str or 'min' in col_str):
                        retention_time_col = i
                        print(f"Found retention time column at index {i}: '{col}'")
                    elif '峰面积' in col_str or 'area' in col_str:
                        peak_area_col = i
                        print(f"Found peak area column at index {i}: '{col}'")
                
                if retention_time_col is None:
                    print("Retention time column not found. Trying fallback approach...")
                    # Fallback: look for any column that might contain time data
                    for i, col in enumerate(self.df.columns):
                        if i > 0:  # Skip first column (usually an index)
                            # Check if column has numeric values that look like retention times
                            try:
                                if self.df[col].dtype in [float, int] and self.df[col].max() < 100 and self.df[col].min() > 0:
                                    retention_time_col = i
                                    print(f"Using column {i} as retention time: '{col}'")
                                    break
                            except:
                                continue
                
                if peak_area_col is None:
                    print("Peak area column not found. Trying fallback approach...")
                    # Fallback: look for any column with large numbers that could be areas
                    for i, col in enumerate(self.df.columns):
                        if i != retention_time_col:  # Skip retention time column
                            try:
                                if self.df[col].dtype in [float, int] and self.df[col].max() > 1000:
                                    peak_area_col = i
                                    print(f"Using column {i} as peak area: '{col}'")
                                    break
                            except:
                                continue
            
            # 更新进度
            self.progress_bar.setValue(30)
            
            # 检查是否成功加载了数据
            if self.df is None or len(self.df) == 0:
                error_msg = "无法读取文件数据。请确保文件格式正确。"
                QMessageBox.critical(self, "文件读取错误", error_msg)
                self.is_loading_data = False
                self.progress_bar.setVisible(False)
                return
                
            # 继续处理数据
            QTimer.singleShot(100, self.process_dataframe)
            
        except Exception as e:
            error_msg = f"Error loading Excel data: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "加载错误", error_msg)
            self.is_loading_data = False
            self.progress_bar.setVisible(False)
    
    def process_dataframe(self):
        """处理DataFrame并准备表格数据"""
        try:
            # 更新进度
            self.progress_bar.setValue(50)
            
            # 使用methane peak time进行调整
            methane_peak_time = self.methane_peak_time if self.methane_peak_time is not None else 0
            
            # 查找列索引
            columns = list(self.df.columns)
            retention_time_col = None
            peak_area_col = None
            
            for i, col in enumerate(self.df.columns):
                col_str = str(col).lower()
                if ('保留时间' in col_str or 'retention time' in col_str) and ('分钟' in col_str or 'min' in col_str):
                    retention_time_col = i
                elif '峰面积' in col_str or 'area' in col_str:
                    peak_area_col = i
            
            # 如果没找到，使用默认值
            if retention_time_col is None:
                retention_time_col = 1  # 默认第二列
            
            # 创建调整后的保留时间列
            df_with_adjusted = self.df.copy()
            
            # 计算调整后的保留时间
            adjusted_values = []
            for i, row in self.df.iterrows():
                rt_value = row[columns[retention_time_col]]
                if isinstance(rt_value, (int, float)):
                    # 计算调整后的值并保留三位小数，确保显示时保留尾随零
                    adjusted_rt = round(rt_value - methane_peak_time, 3)
                    # 在这里不需要格式化为字符串，因为DataFrame会保留数值类型
                    # 在显示时会通过load_table_batch方法格式化为带有尾随零的三位小数
                else:
                    adjusted_rt = ""
                adjusted_values.append(adjusted_rt)
            
            # 插入新列
            df_with_adjusted.insert(retention_time_col + 1, "调整保留时间 (min)", adjusted_values)
            self.df = df_with_adjusted
            
            # 更新进度
            self.progress_bar.setValue(70)
            
            # 准备表格
            QTimer.singleShot(100, self.prepare_table)
            
        except Exception as e:
            error_msg = f"Error processing data: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "数据处理错误", error_msg)
            self.is_loading_data = False
            self.progress_bar.setVisible(False)
    
    def prepare_table(self):
        """准备表格结构并加载数据"""
        try:
            # 更新进度
            self.progress_bar.setValue(80)
            
            # 计算列数
            num_columns = len(self.df.columns) + 6  # 添加6个额外列（包括序号列）
            
            # 设置表格列数
            self.results_table.setColumnCount(num_columns)
            
            # 设置表头
            headers = ["序号"]  # 第一列是序号
            for col in self.df.columns:
                headers.append(str(col))
            headers.extend(
                ["参考峰 (正烷烃)", "碳数（RI）", "保留指数 (RI)", "匹配结果", "匹配状态"])
            self.results_table.setHorizontalHeaderLabels(headers)
            
            # 为匹配状态列设置特殊样式
            match_status_col = num_columns - 1  # 最后一列是匹配状态列
            self.results_table.horizontalHeaderItem(match_status_col).setBackground(QBrush(QColor("#f0f0f0")))
            self.results_table.horizontalHeaderItem(match_status_col).setFont(QFont("Arial", 10, QFont.Bold))
            
            # 创建下拉菜单模板
            self.create_dropdown_template()
            
            # 清空下拉菜单池
            self.dropdown_pool = []
            
            # 更新进度
            self.progress_bar.setValue(90)
            
            # 分批加载数据行
            self.results_table.setRowCount(len(self.df))
            
            # 使用分批加载提升性能
            batch_size = 50  # 每批加载的行数
            self.load_table_batch(0, min(batch_size, len(self.df)))
            
        except Exception as e:
            error_msg = f"Error preparing table: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "表格准备错误", error_msg)
            self.is_loading_data = False
            self.progress_bar.setVisible(False)
    
    def load_table_batch(self, start_row, end_row):
        """分批加载表格数据"""
        try:
            if start_row >= len(self.df):
                # 所有批次都已加载完成
                self.finish_loading()
                return
                
            batch_size = 50
            df_columns_count = len(self.df.columns)
            
            # 查找保留时间列索引和峰面积列索引
            retention_time_cols = []
            area_col = None
            for i, col in enumerate(self.df.columns):
                col_str = str(col).lower()
                if ('保留时间' in col_str or 'retention time' in col_str) and ('分钟' in col_str or 'min' in col_str):
                    retention_time_cols.append(i)
                elif '调整保留时间' in str(col):
                    retention_time_cols.append(i)
                elif '峰面积' in str(col) or '面积' in col_str or 'area' in col_str:
                    area_col = i
            
            # 加载当前批次
            for row_index in range(start_row, min(end_row, len(self.df))):
                row_data = self.df.iloc[row_index]
                
                # 添加序号列（第0列）
                seq_item = QTableWidgetItem(str(row_index + 1))
                seq_item.setTextAlignment(Qt.AlignCenter)
                seq_item.setFlags(seq_item.flags() & ~Qt.ItemIsEditable)
                self.results_table.setItem(row_index, 0, seq_item)
                
                # 填充DataFrame数据（从第1列开始）
                for col_index, value in enumerate(row_data):
                    # 特殊处理保留时间列，确保显示三位小数且保留尾随的零
                    if col_index in retention_time_cols and isinstance(value, (int, float)):
                        item = QTableWidgetItem(f"{value:.3f}")
                    # 特殊处理峰面积列，确保显示四位小数且保留尾随的零
                    elif col_index == area_col and isinstance(value, (int, float)):
                        item = QTableWidgetItem(f"{value:.4f}")
                    else:
                        item = QTableWidgetItem(str(value))
                    
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    self.results_table.setItem(row_index, col_index + 1, item)  # +1因为序号列占了第0列
                
                # 为额外列创建空单元格（考虑序号列的偏移）
                carbon_item = QTableWidgetItem("")
                carbon_item.setTextAlignment(Qt.AlignCenter)
                carbon_item.setFlags(carbon_item.flags() & ~Qt.ItemIsEditable)
                self.results_table.setItem(row_index, df_columns_count + 2, carbon_item)  # +2因为序号列
                
                retention_index_item = QTableWidgetItem("")
                retention_index_item.setTextAlignment(Qt.AlignCenter)
                retention_index_item.setFlags(retention_index_item.flags() & ~Qt.ItemIsEditable)
                self.results_table.setItem(row_index, df_columns_count + 3, retention_index_item)  # +3因为序号列
                
                match_result_item = QTableWidgetItem("")
                match_result_item.setTextAlignment(Qt.AlignCenter)
                match_result_item.setFlags(match_result_item.flags() & ~Qt.ItemIsEditable)
                self.results_table.setItem(row_index, df_columns_count + 4, match_result_item)  # +4因为序号列
                
                match_status_item = QTableWidgetItem("")
                match_status_item.setTextAlignment(Qt.AlignCenter)
                match_status_item.setFlags(match_status_item.flags() & ~Qt.ItemIsEditable)
                self.results_table.setItem(row_index, df_columns_count + 5, match_status_item)  # +5因为序号列
            
            # 更新进度
            progress = int(min(95, 90 + (end_row / len(self.df)) * 5))
            self.progress_bar.setValue(progress)
            
            # 安排加载下一批
            next_start = end_row
            next_end = min(next_start + batch_size, len(self.df))
            QTimer.singleShot(10, lambda: self.load_table_batch(next_start, next_end))
            
        except Exception as e:
            error_msg = f"Error loading batch rows {start_row}-{end_row}: {str(e)}"
            print(error_msg)
            self.is_loading_data = False
            self.progress_bar.setVisible(False)
    
    def finish_loading(self):
        """完成数据加载，设置列宽并显示表格"""
        try:
            # 设置列宽（考虑序号列的偏移）
            df_columns_count = len(self.df.columns)
            seq_col = 0  # 序号列
            ref_peak_col = df_columns_count + 1  # +1因为序号列
            carbon_col = df_columns_count + 2    # +2因为序号列
            retention_index_col = df_columns_count + 3  # +3因为序号列
            match_result_col = df_columns_count + 4     # +4因为序号列
            match_status_col = df_columns_count + 5     # +5因为序号列
            
            self.results_table.resizeColumnsToContents()
            
            # 设置特定列的固定宽度
            self.results_table.setColumnWidth(seq_col, 60)  # 序号列宽度
            self.results_table.setColumnWidth(ref_peak_col, 150)
            self.results_table.setColumnWidth(carbon_col, 90)
            self.results_table.setColumnWidth(retention_index_col, 200)
            self.results_table.setColumnWidth(match_result_col, 150)
            self.results_table.setColumnWidth(match_status_col, 100)
            
            # 查找调整保留时间列并设置宽度（考虑序号列的偏移）
            for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
                header = self.results_table.horizontalHeaderItem(i).text()
                if "调整保留时间" in header:
                    self.results_table.setColumnWidth(i, 150)
                    break
            
            # 完成加载
            self.progress_bar.setValue(100)
            
            # 隐藏进度条，显示表格
            QTimer.singleShot(200, lambda: self.progress_bar.setVisible(False))
            self.results_table.setVisible(True)
            
            # 确保按钮已创建 - 只创建标记完成按钮
            if not hasattr(self, 'complete_btn') or self.complete_btn is None:
                if hasattr(self, 'button_layout') and self.button_layout is not None:
                    # 清除现有的按钮（如果有）
                    while self.button_layout.count():
                        item = self.button_layout.takeAt(0)
                        if item.widget():
                            item.widget().deleteLater()
                    
                    # 创建"标记完成"按钮
                    self.complete_btn = QPushButton("标记完成")
                    self.complete_btn.setFixedSize(200, 40)
                    self.complete_btn.setEnabled(False)  # 初始禁用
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
                    
                    # 添加到布局
                    self.button_layout.addStretch()
                    self.button_layout.addWidget(self.complete_btn)
                    self.button_layout.addStretch()
            
            # 更新按钮状态
            self.update_complete_button_state()
            
            # 标记数据加载完成
            self.is_loading_data = False
            
            # 加载初始可见区域的下拉菜单
            rect = self.results_table.viewport().rect()
            first_row = self.results_table.rowAt(rect.top())
            last_row = self.results_table.rowAt(rect.bottom())
            
            if first_row == -1:
                first_row = 0
            last_row = last_row if last_row != -1 else min(20, self.results_table.rowCount() - 1)
            
            QTimer.singleShot(100, lambda: self.create_visible_dropdowns(first_row, last_row))
            
            # ===== 自动执行参考峰匹配 =====
            # 在数据加载完成后自动进行参考峰匹配
            QTimer.singleShot(500, self.auto_match_reference_peaks)
            
        except Exception as e:
            error_msg = f"Error finishing loading: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            self.is_loading_data = False
            self.progress_bar.setVisible(False)
    
    def auto_match_reference_peaks(self):
        """自动进行参考峰匹配的主方法"""
        print("\n=== 开始自动参考峰匹配 ===")
        
        # 显示加载指示器
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_label.setText("正在自动匹配参考峰...")
        self.loading_overlay.setVisible(True)
        self.spinner_movie.start()
        
        # 延迟执行以确保UI更新
        QTimer.singleShot(200, self.perform_auto_matching)
    
    def perform_auto_matching(self):
        """执行自动匹配的具体逻辑"""
        try:
            # 跳过调试检查，直接开始参考峰匹配
            print("🤖 开始参考峰自动匹配...")
            
            # 检查是否选择了参考峰标准库
            if not (hasattr(self, 'parent') and self.parent() and 
                    hasattr(self.parent(), 'ref_library_combo') and 
                    self.parent().ref_library_combo.currentData is not None):
                print("❌ 未选择参考峰标准库")
                # 隐藏加载指示器
                self.spinner_movie.stop()
                self.loading_overlay.setVisible(False)
                
                QMessageBox.warning(self, "自动匹配失败", 
                                  "未选择参考峰标准库。\n\n"
                                  "请在PONA分析页面选择参考峰标准库后重新开始分析。")
                return
            
            # 加载参考峰数据
            reference_peak_data = self.load_reference_peak_data()
            
            if not reference_peak_data:
                print("❌ 未能加载参考峰数据")
                # 隐藏加载指示器
                self.spinner_movie.stop()
                self.loading_overlay.setVisible(False)
                
                error_msg = ("未能从参考峰标准库中加载正构烷烃数据。\n\n"
                            "常见问题：\n"
                            "• 文件格式不正确\n"
                            "• 缺少必需的列\n"
                            "• 正构烷烃名称不匹配")
                
                QMessageBox.warning(self, "自动匹配失败", error_msg)
                return
            
            print(f"✓ 成功加载 {len(reference_peak_data)} 个参考峰数据")
            
            # 执行自动选择参考峰
            success = self.execute_auto_selection(reference_peak_data)
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            if success:
                # 如果自动选择成功，自动执行标记完成操作来计算碳数
                selected_count = len(self.selected_reference_peaks)
                if selected_count >= 2:
                    # 按碳数排序显示选择的参考峰
                    sorted_peaks = sorted(self.selected_reference_peaks.keys(), 
                                        key=lambda x: self.carbon_numbers.get(x, 0))
                    
                    print(f"✓ 成功自动选择了 {selected_count} 个参考峰：{', '.join(sorted_peaks)}")
                    print("🤖 现在自动执行标记完成操作...")
                    
                    # 自动执行标记完成操作（带加载效果）
                    QTimer.singleShot(1000, self.auto_mark_completed_with_loading)
                else:
                    QMessageBox.information(self, "参考峰自动匹配完成", 
                                          f"成功自动选择了 {selected_count} 个参考峰，但需要至少2个参考峰才能进行分析。\n\n"
                                          f"请手动添加更多参考峰或调整参考峰标准库。")
            else:
                QMessageBox.warning(self, "自动匹配结果", 
                                  "未能自动选择足够的参考峰。\n\n"
                                  "可能的原因：\n"
                                  "• 参考峰标准库的保留时间与样品数据不匹配\n"
                                  "• 误差范围设置过小\n\n"
                                  "建议：\n"
                                  "• 检查参考峰标准库是否适用于当前样品\n"
                                  "• 考虑手动选择参考峰")
                
        except Exception as e:
            print(f"Error during auto matching: {e}")
            import traceback
            traceback.print_exc()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            QMessageBox.critical(self, "自动匹配错误", f"自动匹配过程中发生错误：{str(e)}")
    
    def execute_auto_selection(self, reference_peak_data):
        """执行自动选择参考峰的核心逻辑，返回是否成功"""
        if self.is_loading_data or self.df is None:
            return False
        
        print(f"开始执行自动选择，参考峰数据: {len(reference_peak_data)} 个")
        
        # 按碳数排序参考峰数据，确保靠前的正构烷烃优先选择
        reference_peak_data.sort(key=lambda x: x['carbon_number'])
        
        # 获取表格列索引（考虑序号列的偏移）
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1  # +1因为序号列
        carbon_col = df_columns_count + 2    # +2因为序号列
        
        # 找到保留时间列（从第1列开始，因为第0列是序号）
        retention_time_col = 2  # 默认第2列（考虑序号列偏移）
        
        # 查找原始保留时间列（不包含"调整"的）
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
            header = self.results_table.horizontalHeaderItem(i).text()
            if "保留时间" in header and "调整" not in header:
                retention_time_col = i
                print(f"使用原始保留时间列 index {i}: '{header}'")
                break
        
        # 清除现有的参考峰选择
        self.selected_reference_peaks = {}
        
        # 收集所有样品数据的保留时间
        sample_data = []
        for row in range(self.results_table.rowCount()):
            rt_cell = self.results_table.item(row, retention_time_col)
            if rt_cell and rt_cell.text():
                try:
                    sample_rt = float(rt_cell.text())
                    sample_data.append({
                        'row': row,
                        'rt': sample_rt
                    })
                except (ValueError, TypeError):
                    continue
        
        print(f"找到 {len(sample_data)} 个有效样品保留时间")
        if len(sample_data) > 0:
            rt_range = [min(s['rt'] for s in sample_data), max(s['rt'] for s in sample_data)]
            print(f"样品RT范围: {rt_range[0]:.3f} - {rt_range[1]:.3f} min")
        
        # 记录已选择的参考峰，避免重复
        selected_peaks = set()
        selections = []  # 记录所有可能的选择
        
        # 为每个样品找到所有可能匹配的参考峰
        total_matches = 0
        for sample in sample_data:
            sample_rt = sample['rt']
            row = sample['row']
            
            # 找到所有在误差范围内的参考峰
            possible_matches = []
            
            for ref_peak in reference_peak_data:
                ref_rt = ref_peak['rt']
                tolerance = ref_peak['tolerance']
                difference = abs(sample_rt - ref_rt)
                
                # 检查是否在误差范围内
                if difference <= tolerance:
                    possible_matches.append({
                        'peak': ref_peak,
                        'difference': difference,
                        'row': row,
                        'sample_rt': sample_rt
                    })
                    logger.debug(f"✓ 匹配: Row {row+1} (RT={sample_rt:.3f}) <-> {ref_peak['name']} (RT={ref_rt:.3f}, diff={difference:.3f})")
            
            if possible_matches:
                total_matches += len(possible_matches)
                # 按差值排序，优先选择最接近的
                possible_matches.sort(key=lambda x: x['difference'])
                selections.extend(possible_matches)
        
        print(f"总计找到 {total_matches} 个潜在匹配")
        
        if not selections:
            print("❌ 未找到任何匹配的参考峰")
            return False
        
        # 按照优先级进行选择：
        # 1. 先按参考峰的碳数排序（靠前的优先）
        # 2. 然后按差值排序（最接近的优先）
        selections.sort(key=lambda x: (x['peak']['carbon_number'], x['difference']))
        
        # 逐个处理选择，避免重复
        final_selections = {}
        
        for selection in selections:
            peak_name = selection['peak']['name']
            row = selection['row']
            
            # 如果这个参考峰还没有被选择，且这一行还没有分配参考峰
            if peak_name not in selected_peaks and row not in final_selections:
                final_selections[row] = selection
                selected_peaks.add(peak_name)
        
        # 应用最终选择
        for row, selection in final_selections.items():
            peak_name = selection['peak']['name']
            
            # 确保该行有下拉菜单组件
            cell_key = f"{row}:{ref_peak_col}"
            if cell_key not in self.cell_widgets_created:
                self.create_dropdown_for_cell(row, ref_peak_col)
            
            # 获取下拉菜单组件
            cell_widget = self.results_table.cellWidget(row, ref_peak_col)
            if cell_widget:
                dropdown = None
                for child in cell_widget.children():
                    if isinstance(child, TableCellDropdown):
                        dropdown = child
                        break
                
                if dropdown:
                    # 设置选择
                    dropdown.currentText = peak_name
                    dropdown.currentData = peak_name
                    dropdown.input.setText(peak_name)
                    dropdown.previous_data = peak_name
                    
                    # 更新碳数
                    carbon_cell = self.results_table.item(row, carbon_col)
                    if carbon_cell:
                        carbon_number = self.carbon_numbers.get(peak_name, "")
                        carbon_cell.setText(str(carbon_number))
                    
                    # 记录选择
                    self.selected_reference_peaks[peak_name] = row

                    logger.debug(f"自动选择: {peak_name} -> Row {row+1} (RT: {selection['sample_rt']:.3f}, 差值: {selection['difference']:.3f})")
        
        # 更新所有下拉菜单的可用状态
        for row in range(self.results_table.rowCount()):
            cell_key = f"{row}:{ref_peak_col}"
            if cell_key in self.cell_widgets_created:
                cell_widget = self.results_table.cellWidget(row, ref_peak_col)
                if cell_widget:
                    dropdown = None
                    for child in cell_widget.children():
                        if isinstance(child, TableCellDropdown):
                            dropdown = child
                            break
                    
                    if dropdown:
                        # 更新可用/禁用状态
                        for i in range(dropdown.listWidget.count()):
                            item = dropdown.listWidget.item(i)
                            peak = item.data(Qt.UserRole)
                            if peak in self.selected_reference_peaks and self.selected_reference_peaks[peak] != row:
                                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
                                item.setData(Qt.UserRole + 1, False)
                            else:
                                item.setFlags(item.flags() | Qt.ItemIsEnabled)
                                item.setData(Qt.UserRole + 1, True)
        
        # 更新计数和按钮状态
        self.count_filled_reference_peaks()
        
        selected_count = len(selected_peaks)
        print(f"✓ 成功自动选择了 {selected_count} 个参考峰")
        
        return selected_count > 0
    
    def auto_complete_analysis(self):
        """自动完成完整的分析流程"""
        print("\n=== 开始自动完成分析流程 ===")
        
        # 显示加载指示器
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_label.setText("正在自动计算碳数和匹配化合物...")
        self.loading_overlay.setVisible(True)
        self.spinner_movie.start()
        
        # 延迟执行以确保UI更新
        QTimer.singleShot(500, self.perform_auto_complete_analysis)
    
    def perform_auto_complete_analysis(self):
        """执行自动完成分析的具体逻辑"""
        try:
            # 1. 自动标记完成（碳数计算）
            print("步骤1: 执行碳数自动计算...")
            self.perform_mark_completed()
            
            # 2. 延迟执行保留指数计算和化合物匹配
            print("步骤2: 准备执行保留指数计算和化合物匹配...")
            QTimer.singleShot(1000, self.auto_verification_and_matching)
            
        except Exception as e:
            print(f"Error during auto complete analysis: {e}")
            import traceback
            traceback.print_exc()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            QMessageBox.critical(self, "自动分析错误", f"自动分析过程中发生错误：{str(e)}")
    
    def auto_verification_and_matching(self):
        """自动执行核对完成和化合物匹配"""
        try:
            print("步骤3: 执行保留指数计算和化合物匹配...")
            
            # 调用共享计算方法
            library_data, reference_data = self.calculate_retention_indices()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            # 创建最终的按钮组合
            self.setup_final_buttons()
            
            print("✅ PONA分析已完成 - 参考峰自动选择、碳数自动计算、保留指数计算、化合物自动匹配")
            
        except Exception as e:
            print(f"Error during auto verification and matching: {e}")
            import traceback
            traceback.print_exc()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            QMessageBox.critical(self, "自动分析错误", f"保留指数计算和化合物匹配过程中发生错误：{str(e)}")
    
    def setup_final_buttons(self):
        """设置最终的按钮组合"""
        # 清除现有按钮
        if hasattr(self, 'button_layout') and self.button_layout is not None:
            while self.button_layout.count():
                item = self.button_layout.takeAt(0)
                if item.widget():
                    widget = item.widget()
                    widget.setParent(None)
                    widget.deleteLater()
        
        # 重置按钮引用
        self.verify_btn = None
        self.readjust_btn = None
        self.reajust_btn = None
        self.complete_btn = None
        
        # 创建最终的按钮组合
        # 1. "上一步"按钮
        self.reajust_btn = QPushButton("重新调整")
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

    def restore_dropdowns(self):
        """恢复下拉菜单以进行调整"""
        # 设置loading标记，防止重复操作
        self.is_loading_data = True
        
        # 显示加载覆盖层
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_label.setText("正在重置数据...")
        self.loading_overlay.setVisible(True)
        
        # 启动加载动画
        self.spinner_movie.start()
        
        # 清空下拉菜单池
        self.dropdown_pool = []
        
        # 重置已创建标记
        self.cell_widgets_created.clear()
        
        # 重置已选择的参考峰记录
        self.selected_reference_peaks = {}
        
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1      # +1因为序号列
        carbon_col = df_columns_count + 2        # +2因为序号列
        retention_index_col = df_columns_count + 3  # +3因为序号列
        match_result_col = df_columns_count + 4     # +4因为序号列
        match_status_col = df_columns_count + 5     # +5因为序号列
        
        # 收集选中的参考峰
        for row in range(self.results_table.rowCount()):
            if row in self.stored_dropdown_selections:
                selection = self.stored_dropdown_selections[row]
                if selection['data'] is not None:
                    self.selected_reference_peaks[selection['data']] = row
        
        # 使用延时加载处理行，避免UI卡死
        # 将恢复过程分为多个步骤
        self.restore_batch_index = 0
        self.restore_total_rows = self.results_table.rowCount()
        self.restore_batch_size = 20  # 每批处理的行数
        
        # 启动批处理
        QTimer.singleShot(100, self.process_restore_batch)
    
    def process_restore_batch(self):
        """分批处理下拉菜单恢复"""
        if not hasattr(self, 'restore_batch_index') or self.restore_batch_index >= self.restore_total_rows:
            # 所有批次处理完成
            self.complete_restore_process()
            return
        
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1      # +1因为序号列
        carbon_col = df_columns_count + 2        # +2因为序号列
        retention_index_col = df_columns_count + 3  # +3因为序号列
        match_result_col = df_columns_count + 4     # +4因为序号列
        match_status_col = df_columns_count + 5     # +5因为序号列
        
        # 计算当前批次的范围
        batch_start = self.restore_batch_index
        batch_end = min(batch_start + self.restore_batch_size, self.restore_total_rows)
        
        # 处理当前批次的行
        for row in range(batch_start, batch_end):
            # 移除现有单元格内容
            self.results_table.takeItem(row, ref_peak_col)
            
            # 创建下拉菜单
            self.create_dropdown_for_cell(row, ref_peak_col)
            
            # 检查是否是参考峰行
            is_reference_peak = row in self.stored_dropdown_selections and self.stored_dropdown_selections[row]['data'] is not None
            
            # 处理碳数列：只有参考峰行保留原始碳数，其他行全部清空
            carbon_item = self.results_table.item(row, carbon_col)
            if carbon_item:
                if not is_reference_peak:
                    carbon_item.setText("")
            
            # 清除保留指数列
            retention_index_item = self.results_table.item(row, retention_index_col)
            if retention_index_item:
                retention_index_item.setText("")
            
            # 清除匹配结果列
            if self.results_table.cellWidget(row, match_result_col):
                self.results_table.removeCellWidget(row, match_result_col)
                
            empty_result = QTableWidgetItem("")
            empty_result.setTextAlignment(Qt.AlignCenter)
            self.results_table.setItem(row, match_result_col, empty_result)
            
            # 清除匹配状态列
            match_status_item = self.results_table.item(row, match_status_col)
            if match_status_item:
                match_status_item.setText("")
                match_status_item.setBackground(QBrush(QColor(0, 0, 0, 0)))  # 透明背景
        
        # 更新进度信息
        progress_percent = int((batch_end / self.restore_total_rows) * 100)
        self.loading_label.setText(f"正在重置数据... {progress_percent}%")
        
        # 更新批次索引
        self.restore_batch_index = batch_end
        
        # 处理下一批
        QTimer.singleShot(10, self.process_restore_batch)
    
    def complete_restore_process(self):
        """完成恢复处理过程"""
        # 清除现有按钮，重新创建完成按钮
        if hasattr(self, 'button_layout') and self.button_layout is not None:
            # 清除现有按钮
            while self.button_layout.count():
                item = self.button_layout.takeAt(0)
                if item.widget():
                    widget = item.widget()
                    widget.setParent(None)
                    widget.deleteLater()
            
            # 重置按钮引用
            self.verify_btn = None
            self.readjust_btn = None
            self.reajust_btn = None
            self.finished_btn = None
            self.view_results_btn = None
            self.generate_report_btn = None
            self.auto_select_btn = None
            self.debug_ref_lib_btn = None
            
            # 创建新的完成按钮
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
            
            # 添加到布局
            self.button_layout.addStretch()
            self.button_layout.addWidget(self.complete_btn)
            self.button_layout.addStretch()
        
        # 更新按钮状态
        self.count_filled_reference_peaks()
        self.update_complete_button_state()
        
        # 停止加载动画
        self.spinner_movie.stop()
        
        # 隐藏加载覆盖层
        self.loading_overlay.setVisible(False)
        
        # 清除 loading 标记
        self.is_loading_data = False
        
        # 清除批处理相关属性
        if hasattr(self, 'restore_batch_index'):
            delattr(self, 'restore_batch_index')
        if hasattr(self, 'restore_total_rows'):
            delattr(self, 'restore_total_rows')
        if hasattr(self, 'restore_batch_size'):
            delattr(self, 'restore_batch_size')

    def update_carbon_number_from_dropdown(self, row, peak_data):
        """Update the carbon number based on selected reference peak from CustomDropdown"""
        # Get the column indices
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        carbon_col = df_columns_count + 2        # +2因为序号列
        ref_peak_col = df_columns_count + 1      # +1因为序号列
        retention_index_col = df_columns_count + 3  # +3因为序号列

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
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        carbon_col = df_columns_count + 2        # +2因为序号列

        # Count all rows that have a non-empty carbon number
        for row in range(self.results_table.rowCount()):
            carbon_cell = self.results_table.item(row, carbon_col)
            if carbon_cell and carbon_cell.text() not in ["", "None"]:
                count += 1

        self.selected_peaks_count = count
        self.update_complete_button_state()

    def update_complete_button_state(self):
        """Update the state of the complete button based on selected peaks count"""
        # 检查按钮是否存在
        if not hasattr(self, 'complete_btn') or self.complete_btn is None:
            # 按钮还未创建，初始化一个新的
            if hasattr(self, 'button_layout') and self.button_layout is not None:
                # 清空现有布局
                while self.button_layout.count():
                    item = self.button_layout.takeAt(0)
                    if item.widget():
                        item.widget().deleteLater()
                
                # 创建新的完成按钮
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
                
                # 添加到布局
                self.button_layout.addStretch()
                self.button_layout.addWidget(self.complete_btn)
                self.button_layout.addStretch()
            return

        # Enable the complete button only if at least 2 reference peaks have been selected
        if self.selected_peaks_count >= 2 and self.results_table.isVisible():
            self.complete_btn.setEnabled(True)
        else:
            self.complete_btn.setEnabled(False)

    def mark_as_completed(self):
        """Mark the current analysis as completed and calculate carbon numbers"""
        # Show loading overlay
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        # Set appropriate message for calculation
        self.loading_label.setText("碳数计算中...")
        self.loading_overlay.setVisible(True)

        # Start spinner animation
        self.spinner_movie.start()

        # Disable button during calculation
        self.complete_btn.setEnabled(False)
        
        # Start timer to delay calculation to ensure UI updates
        QTimer.singleShot(500, self.perform_mark_completed)
    
    def perform_mark_completed(self):
        """Perform the actual mark as completed calculations with progress updates"""
        # 初始化进度状态
        self.progress_step = 0
        self.total_rows = self.results_table.rowCount()
        
        # 开始第一步：准备数据
        self.loading_label.setText("正在准备数据... 0%")
        QTimer.singleShot(100, self.perform_mark_completed_step1)
    
    def perform_mark_completed_step1(self):
        """步骤1：准备数据和查找参考峰"""
        try:
            print("步骤1: 准备数据和查找参考峰")
            self.loading_label.setText("正在查找参考峰... 5%")
            
            # Find all rows with reference peaks selected
            self.peak_rows = []
            self.carbon_values = []
            df_columns_count = self.results_table.columnCount() - 6
            self.carbon_col = df_columns_count + 2
            self.ref_peak_col = df_columns_count + 1

            # Collect all rows that have reference peaks and their carbon numbers
            for row in range(self.results_table.rowCount()):
                carbon_cell = self.results_table.item(row, self.carbon_col)
                if carbon_cell and carbon_cell.text() not in ["", "None"]:
                    self.peak_rows.append(row)
                    self.carbon_values.append(carbon_cell.text())

            # If no reference peaks, can't calculate
            if not self.peak_rows:
                self.spinner_movie.stop()
                self.loading_overlay.setVisible(False)
                QMessageBox.warning(self, "警告", "未找到参考峰，无法计算碳数")
                return

            print(f"找到 {len(self.peak_rows)} 个参考峰")
            
            # 继续下一步
            QTimer.singleShot(200, self.perform_mark_completed_step2)
            
        except Exception as e:
            print(f"步骤1错误: {e}")
            self.finish_calculation_with_error(str(e))
    
    def perform_mark_completed_step2(self):
        """步骤2：创建和处理下拉菜单"""
        try:
            print("步骤2: 处理下拉菜单")
            self.loading_label.setText("正在处理界面元素... 15%")
            
            # First, ensure all dropdowns are created for all rows
            self.dropdown_creation_row = 0
            self.process_dropdown_creation()
            
        except Exception as e:
            print(f"步骤2错误: {e}")
            self.finish_calculation_with_error(str(e))
    
    def process_dropdown_creation(self):
        """分批创建下拉菜单以显示进度"""
        batch_size = 15  # 每批处理15行
        end_row = min(self.dropdown_creation_row + batch_size, self.total_rows)
        
        # 更新进度显示 - 参考重新调整按钮的方式
        base_progress = 15
        step_progress = int((self.dropdown_creation_row / max(self.total_rows, 1)) * 20)  # 界面处理占20%
        progress_percent = base_progress + step_progress
        self.loading_label.setText(f"正在处理界面元素... {progress_percent}%")
        
        # 处理当前批次
        for row in range(self.dropdown_creation_row, end_row):
            cell_key = f"{row}:{self.ref_peak_col}"
            if cell_key not in self.cell_widgets_created:
                self.create_dropdown_for_cell(row, self.ref_peak_col)
        
        self.dropdown_creation_row = end_row
        
        # 检查是否完成
        if self.dropdown_creation_row >= self.total_rows:
            # 继续下一步
            QTimer.singleShot(100, self.perform_mark_completed_step3)
        else:
            # 继续处理下一批
            QTimer.singleShot(30, self.process_dropdown_creation)
    
    def perform_mark_completed_step3(self):
        """步骤3：存储下拉菜单选择并替换为静态文本"""
        try:
            print("步骤3: 存储下拉菜单选择")
            self.loading_label.setText("正在保存选择项... 35%")
            
            # Store dropdown selections and replace with static text
            self.stored_dropdown_selections = {}
            self.dropdown_processing_row = 0
            self.process_dropdown_storage()
            
        except Exception as e:
            print(f"步骤3错误: {e}")
            self.finish_calculation_with_error(str(e))
    
    def process_dropdown_storage(self):
        """分批处理下拉菜单存储以显示进度"""
        batch_size = 20  # 每批处理20行
        end_row = min(self.dropdown_processing_row + batch_size, self.total_rows)
        
        # 更新进度显示 - 参考重新调整按钮的方式
        base_progress = 35
        step_progress = int((self.dropdown_processing_row / max(self.total_rows, 1)) * 15)  # 保存选择项占15%
        progress_percent = base_progress + step_progress
        self.loading_label.setText(f"正在保存选择项... {progress_percent}%")
        
        # 处理当前批次
        for row in range(self.dropdown_processing_row, end_row):
            # Get the cell widget (container with dropdown)
            cell_widget = self.results_table.cellWidget(row, self.ref_peak_col)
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
                    display_text = "" if dropdown.currentText == "请选择..." else dropdown.currentText
                    text_item = QTableWidgetItem(display_text)
                    text_item.setTextAlignment(Qt.AlignCenter)
                    text_item.setFlags(text_item.flags() & ~Qt.ItemIsEditable)
                    self.results_table.removeCellWidget(row, self.ref_peak_col)
                    self.results_table.setItem(row, self.ref_peak_col, text_item)
            else:
                # If there's no cell widget but we already have a QTableWidgetItem,
                # make sure it's non-editable
                item = self.results_table.item(row, self.ref_peak_col)
                if item:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                else:
                    # Create an empty non-editable item if nothing exists
                    text_item = QTableWidgetItem("")
                    text_item.setTextAlignment(Qt.AlignCenter)
                    text_item.setFlags(text_item.flags() & ~Qt.ItemIsEditable)
                    self.results_table.setItem(row, self.ref_peak_col, text_item)
                    
                # Store empty selection for this row
                self.stored_dropdown_selections[row] = {
                    'text': "请选择...",
                    'data': None
                }
        
        self.dropdown_processing_row = end_row
        
        # 检查是否完成
        if self.dropdown_processing_row >= self.total_rows:
            # 继续下一步
            QTimer.singleShot(100, self.perform_mark_completed_step4)
        else:
            # 继续处理下一批
            QTimer.singleShot(20, self.process_dropdown_storage)
    
    def perform_mark_completed_step4(self):
        """步骤4：计算碳数"""
        try:
            print("步骤4: 计算碳数")
            self.loading_label.setText("正在计算碳数... 50%")
            
            # Apply carbon number calculation logic
            self.calculation_step = 0  # 0: 顶部到第一个峰, 1: 峰之间, 2: 最后一个峰到底部
            self.calculation_row = 0
            self.process_carbon_calculation()
            
        except Exception as e:
            print(f"步骤4错误: {e}")
            self.finish_calculation_with_error(str(e))
    
    def process_carbon_calculation(self):
        """分步骤处理碳数计算"""
        if self.calculation_step == 0:
            # 1. From top to first reference peak: use first peak's carbon number
            if len(self.peak_rows) > 0:
                first_carbon = self.carbon_values[0]
                end_row = self.peak_rows[0]
                
                # 分批处理
                batch_size = 20
                current_end = min(self.calculation_row + batch_size, end_row)
                
                base_progress = 50
                step_progress = int((self.calculation_row / max(end_row, 1)) * 15)  # 第一阶段占15%
                progress_percent = base_progress + step_progress
                self.loading_label.setText(f"正在计算碳数... {progress_percent}%")
                
                for row in range(self.calculation_row, current_end):
                    carbon_cell = self.results_table.item(row, self.carbon_col)
                    if carbon_cell:
                        carbon_cell.setText(first_carbon)
                
                self.calculation_row = current_end
                
                if self.calculation_row >= end_row:
                    # 进入下一个计算步骤
                    self.calculation_step = 1
                    self.calculation_row = 0
                    self.peak_index = 0
                
                QTimer.singleShot(30, self.process_carbon_calculation)
            else:
                self.finish_calculation()
                
        elif self.calculation_step == 1:
            # 2. Between reference peaks: use the preceding reference peak's carbon number
            if self.peak_index < len(self.peak_rows) - 1:
                current_carbon = self.carbon_values[self.peak_index]
                start_row = self.peak_rows[self.peak_index] + 1
                end_row = self.peak_rows[self.peak_index + 1]
                
                if start_row < end_row:
                    # 分批处理
                    batch_size = 20
                    actual_start = start_row + self.calculation_row
                    current_end = min(actual_start + batch_size, end_row)
                    
                    total_in_section = end_row - start_row
                    base_progress = 65
                    step_progress = int((self.calculation_row / max(total_in_section, 1)) * 20)  # 第二阶段占20%
                    progress_percent = base_progress + step_progress
                    self.loading_label.setText(f"正在计算碳数... {progress_percent}%")
                    
                    for row in range(actual_start, current_end):
                        carbon_cell = self.results_table.item(row, self.carbon_col)
                        if carbon_cell:
                            carbon_cell.setText(current_carbon)
                    
                    self.calculation_row += (current_end - actual_start)
                    
                    if current_end >= end_row:
                        # 进入下一对峰
                        self.peak_index += 1
                        self.calculation_row = 0
                else:
                    # 这对峰之间没有行，直接进入下一对
                    self.peak_index += 1
                    self.calculation_row = 0
                
                if self.peak_index >= len(self.peak_rows) - 1:
                    # 所有峰对都处理完了，进入最后阶段
                    self.calculation_step = 2
                    self.calculation_row = 0
                
                QTimer.singleShot(30, self.process_carbon_calculation)
            else:
                # 进入最后阶段
                self.calculation_step = 2
                self.calculation_row = 0
                QTimer.singleShot(30, self.process_carbon_calculation)
                
        elif self.calculation_step == 2:
            # 3. From last reference peak to bottom
            if len(self.peak_rows) >= 2:
                last_carbon = self.carbon_values[-2]  # Use second-to-last peak's carbon number
            else:
                last_carbon = self.carbon_values[0]  # If only one peak, use its carbon number
            
            start_row = self.peak_rows[-1] + 1
            
            if start_row < self.total_rows:
                # 分批处理
                batch_size = 20
                actual_start = start_row + self.calculation_row
                current_end = min(actual_start + batch_size, self.total_rows)
                
                total_in_section = self.total_rows - start_row
                base_progress = 85
                step_progress = int((self.calculation_row / max(total_in_section, 1)) * 10)  # 第三阶段占10%
                progress_percent = base_progress + step_progress
                self.loading_label.setText(f"正在计算碳数... {progress_percent}%")
                
                for row in range(actual_start, current_end):
                    carbon_cell = self.results_table.item(row, self.carbon_col)
                    if carbon_cell:
                        carbon_cell.setText(last_carbon)
                
                self.calculation_row += (current_end - actual_start)
                
                if current_end >= self.total_rows:
                    # 计算完成
                    self.finish_calculation()
                else:
                    QTimer.singleShot(30, self.process_carbon_calculation)
            else:
                # 最后一个峰后面没有行了
                self.finish_calculation()
    
    def finish_calculation(self):
        """完成计算并清理"""
        try:
            print("完成碳数计算")
            self.loading_label.setText("正在完成... 95%")
            
            # Final check to ensure all cells in reference peak column are non-editable
            for row in range(self.results_table.rowCount()):
                item = self.results_table.item(row, self.ref_peak_col)
                if item:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                
                # Also make sure no dropdowns remain
                if self.results_table.cellWidget(row, self.ref_peak_col):
                    cell_widget = self.results_table.cellWidget(row, self.ref_peak_col)
                    display_text = ""
                    for child in cell_widget.children():
                        if isinstance(child, TableCellDropdown):
                            display_text = "" if child.currentText == "请选择..." else child.currentText
                            break
                    
                    text_item = QTableWidgetItem(display_text)
                    text_item.setTextAlignment(Qt.AlignCenter)
                    text_item.setFlags(text_item.flags() & ~Qt.ItemIsEditable)
                    self.results_table.removeCellWidget(row, self.ref_peak_col)
                    self.results_table.setItem(row, self.ref_peak_col, text_item)

            # Hide loading overlay
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)

            # Show completion message
            selected_reference_count = len(self.selected_reference_peaks) if hasattr(self, 'selected_reference_peaks') else len(self.peak_rows)
            QMessageBox.information(self, "计算完成", f"参考峰已自动标记{selected_reference_count}个，碳数计算完成，请核对参考峰以及碳数")

            # Update button UI to show both verification and readjustment buttons
            self.setup_dual_buttons()
            
        except Exception as e:
            print(f"完成计算时出错: {e}")
            self.finish_calculation_with_error(str(e))
    
    def finish_calculation_with_error(self, error_message):
        """出错时的清理工作"""
        print(f"计算出错: {error_message}")
        
        # Hide loading overlay
        self.spinner_movie.stop()
        self.loading_overlay.setVisible(False)
        
        # Show error message
        QMessageBox.critical(self, "计算错误", f"碳数计算过程中发生错误：{error_message}")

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

    def verification_completed(self):
        """Handle the verification completion - directly calculate retention indices"""
        print("🤖 用户确认完成，开始自动计算保留指数...")
        
        # 清除现有按钮
        while self.button_layout.count():
            item = self.button_layout.takeAt(0)
            if item.widget():
                widget = item.widget()
                widget.setParent(None)
                widget.deleteLater()
        
        # 清除引用
        self.verify_btn = None
        self.readjust_btn = None
        self.complete_btn = None
        
        # 显示加载覆盖层
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_label.setText("正在准备计算... 0%")
        self.loading_overlay.setVisible(True)
        
        # 启动加载动画
        self.spinner_movie.start()
        
        # 延迟执行计算，让用户看到加载效果
        QTimer.singleShot(500, self.auto_calculate_and_match)
    
    def auto_calculate_and_match(self):
        """自动执行保留指数计算和化合物匹配"""
        try:
            print("🔄 执行保留指数计算和化合物匹配...")
            
            # 初始化批处理变量
            self.retention_calculation_row = 0
            self.retention_total_rows = self.results_table.rowCount()
            self.is_rematch_operation = False  # 标记这不是重新匹配操作
            
            # 开始分步计算
            self.loading_label.setText("正在加载库数据... 5%")
            QTimer.singleShot(100, self.start_retention_calculation)
            
        except Exception as e:
            print(f"Error during auto calculation and matching: {e}")
            import traceback
            traceback.print_exc()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            QMessageBox.critical(self, "自动分析错误", f"保留指数计算和化合物匹配过程中发生错误：{str(e)}")
    
    def setup_final_action_buttons(self):
        """设置最终的操作按钮组合"""
        # 清除现有按钮
        if hasattr(self, 'button_layout') and self.button_layout is not None:
            while self.button_layout.count():
                item = self.button_layout.takeAt(0)
                if item.widget():
                    widget = item.widget()
                    widget.setParent(None)
                    widget.deleteLater()
        
        # 重置按钮引用
        self.verify_btn = None
        self.readjust_btn = None
        self.reajust_btn = None
        self.complete_btn = None
        
        # 创建最终的按钮组合
        # 1. "重新调整"按钮
        self.reajust_btn = QPushButton("重新调整")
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

    def calculate_retention_indices(self):
        """共享方法：计算保留指数并寻找匹配结果"""
        # 获取列索引（考虑序号列的偏移）
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1      # +1因为序号列
        carbon_col = df_columns_count + 2        # +2因为序号列
        retention_index_col = df_columns_count + 3  # +3因为序号列
        match_result_col = df_columns_count + 4     # +4因为序号列
        match_status_col = df_columns_count + 5     # +5因为序号列
        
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
                                    # 尝试转换为浮点数，并检查是否为有效数值
                                    kovats_value = float(row[kovats_index_col])
                                    # 检查是否为NaN或无穷大
                                    if math.isnan(kovats_value) or math.isinf(kovats_value):
                                        item['kovats_index'] = None
                                    else:
                                        item['kovats_index'] = kovats_value
                                except (ValueError, TypeError):
                                    item['kovats_index'] = None
                            else:
                                item['kovats_index'] = None
                                
                            if linear_index_col and pd.notna(row[linear_index_col]):
                                try:
                                    # 尝试转换为浮点数，并检查是否为有效数值
                                    linear_value = float(row[linear_index_col])
                                    # 检查是否为NaN或无穷大
                                    if math.isnan(linear_value) or math.isinf(linear_value):
                                        item['linear_index'] = None
                                    else:
                                        item['linear_index'] = linear_value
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
                match_status_cell.setBackground(QBrush(QColor(0, 0, 0, 0)))  # 透明背景
            
            # 重新计算保留指数
            if is_reference_peak:
                # 对参考峰，保留指数=碳数*100
                carbon_cell = self.results_table.item(row, carbon_col)
                retention_index_cell = self.results_table.item(row, retention_index_col)
                
                if carbon_cell and carbon_cell.text() and retention_index_cell:
                    try:
                        carbon_number = int(carbon_cell.text())
                        retention_index = carbon_number * 100
                        retention_index_cell.setText(f"{retention_index:.3f}")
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
                match_status_cell.setBackground(QBrush(QColor("#a7e9af")))  # 浅绿色背景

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
        # 这个方法已被新的分步方法替代，保留以防兼容性问题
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
        # Count different status types（考虑序号列的偏移）
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        match_status_col = df_columns_count + 5     # +5因为序号列
        
        # Find peak area column（从第1列开始，因为第0列是序号）
        area_col = None
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
            header = self.results_table.horizontalHeaderItem(i).text()
            if "面积" in header or "Area" in header:
                area_col = i
                break
        
        # Status counts
        success_count = 0
        completed_count = 0
        questionable_count = 0
        adjusted_count = 0
        reference_peak_count = 0  # 新增：参考峰计数
        needs_adjustment_count = 0
        error_count = 0
        unprocessed_count = 0  # 新增：未处理的行数
        
        # Area sums by status
        success_area = 0
        completed_area = 0
        questionable_area = 0
        adjusted_area = 0
        reference_peak_area = 0  # 新增：参考峰面积
        needs_adjustment_area = 0
        error_area = 0
        unprocessed_area = 0  # 新增：未处理的面积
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
            
            # 获取状态文本，如果为空则归类为"未处理"
            status_text = ""
            if status_cell and status_cell.text():
                status_text = status_cell.text().strip()
            
            # 根据状态分类计数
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
            elif status_text == "参考峰":
                reference_peak_count += 1
                reference_peak_area += area_value
            elif status_text == "需调整":
                needs_adjustment_count += 1
                needs_adjustment_area += area_value
            elif status_text == "错误":
                error_count += 1
                error_area += area_value
            else:
                # 空状态或其他未知状态都归类为"未处理"
                unprocessed_count += 1
                unprocessed_area += area_value
        
        total_compounds = self.results_table.rowCount()
        
        # Calculate success and failure counts - 参考峰也算作匹配成功
        successful_matches = success_count + completed_count + questionable_count + adjusted_count + reference_peak_count
        failed_matches = needs_adjustment_count + error_count + unprocessed_count
        unprocessed_matches = unprocessed_count
        
        # Calculate percentages - 确保所有行都被计入
        match_success_rate = (successful_matches / total_compounds) * 100 if total_compounds > 0 else 0
        match_failure_rate = (failed_matches / total_compounds) * 100 if total_compounds > 0 else 0
        unprocessed_rate = (unprocessed_matches / total_compounds) * 100 if total_compounds > 0 else 0
        
        # Calculate area percentages
        success_area_percent = (success_area / total_area) * 100 if total_area > 0 else 0
        completed_area_percent = (completed_area / total_area) * 100 if total_area > 0 else 0
        questionable_area_percent = (questionable_area / total_area) * 100 if total_area > 0 else 0
        adjusted_area_percent = (adjusted_area / total_area) * 100 if total_area > 0 else 0
        reference_peak_area_percent = (reference_peak_area / total_area) * 100 if total_area > 0 else 0
        needs_adjustment_area_percent = (needs_adjustment_area / total_area) * 100 if total_area > 0 else 0
        error_area_percent = (error_area / total_area) * 100 if total_area > 0 else 0
        unprocessed_area_percent = (unprocessed_area / total_area) * 100 if total_area > 0 else 0
        
        # Calculate totals - 参考峰也算作成功匹配
        successful_area = success_area + completed_area + questionable_area + adjusted_area + reference_peak_area
        failed_area = needs_adjustment_area + error_area + unprocessed_area_percent
        
        successful_area_percent = (successful_area / total_area) * 100 if total_area > 0 else 0
        failed_area_percent = (failed_area / total_area) * 100 if total_area > 0 else 0
        
        # 验证总计是否为100%
        total_count_percent = match_success_rate + match_failure_rate + unprocessed_rate
        total_area_percent_check = successful_area_percent + failed_area_percent + unprocessed_area_percent
        
        # Format message for the dialog
        status_message = (
            f"<b>匹配情况（数量及百分比）</b><br><br>"
            f"匹配成功：{successful_matches}/{total_compounds} ({match_success_rate:.1f}%)<br>"
            f"- 参考峰: {reference_peak_count}<br>"
            f"- 匹配成功: {success_count}<br>"
            f"- 匹配完成: {completed_count}<br>"
            f"- 匹配存疑: {questionable_count}<br>"
            f"- 校正匹配成功: {adjusted_count}<br><br>"
            f"匹配失败：{failed_matches}/{total_compounds} ({match_failure_rate:.1f}%)<br>"
            f"- 需调整: {needs_adjustment_count}<br>"
            f"- 错误: {error_count}<br>"
            f"- 未处理：{unprocessed_matches}<br>"
            
            f"<b>匹配情况（峰面积百分比）</b><br><br>"
            f"匹配成功：{successful_area_percent:.1f}%<br>"
            f"- 参考峰: {reference_peak_area_percent:.1f}%<br>"
            f"- 匹配成功: {success_area_percent:.1f}%<br>"
            f"- 匹配完成: {completed_area_percent:.1f}%<br>"
            f"- 匹配存疑: {questionable_area_percent:.1f}%<br>"
            f"- 校正匹配成功: {adjusted_area_percent:.1f}%<br><br?"
            f"匹配失败：{failed_area_percent:.1f}%<br>"
            f"- 需调整: {needs_adjustment_area_percent:.1f}%<br>"
            f"- 错误: {error_area_percent:.1f}%<br>"
            f"- 未处理：{unprocessed_area_percent:.1f}%<br><br>"
        )
        
        # Show message box with HTML formatting
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("匹配情况（数量及百分比）")
        msg_box.setText(status_message)
        msg_box.setTextFormat(Qt.RichText)
        msg_box.exec_()

    def update_retention_index_with_library(self, row, carbon_col, retention_index_col, reference_data):
        """Update the retention index for a row using reference data from the standard library"""
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）

        # Get adjusted retention time column index（从第1列开始，因为第0列是序号）
        adjusted_retention_time_col = None
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
            header = self.results_table.horizontalHeaderItem(i).text()
            if "调整保留时间" in header:
                adjusted_retention_time_col = i
                break

        # If we can't find adjusted retention time column, show error
        if adjusted_retention_time_col is None:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.critical(self, "错误", "找不到'调整保留时间'列，无法计算保留指数！")
            return

        # Get original retention time column index for threshold comparison
        original_retention_time_col = None
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
            header = self.results_table.horizontalHeaderItem(i).text()
            if "保留时间" in header and "调整" not in header:
                original_retention_time_col = i
                break

        # If we can't find original retention time column, show error
        if original_retention_time_col is None:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.critical(self, "错误", "找不到'保留时间'列，无法判断计算公式！")
            return

        # Get the retention index cell
        retention_index_cell = self.results_table.item(row, retention_index_col)

        # Get adjusted retention time
        adjusted_rt_cell = self.results_table.item(row, adjusted_retention_time_col)
        
        # Get original retention time
        original_rt_cell = self.results_table.item(row, original_retention_time_col)

        # Check if we have valid cells
        if not (retention_index_cell and adjusted_rt_cell and original_rt_cell):
            return

        # Try to get the retention times
        try:
            adjusted_retention_time = float(adjusted_rt_cell.text())
            original_retention_time = float(original_rt_cell.text())

            # Find the bracketing reference points from the library
            lower_ref = None
            upper_ref = None

            # Sort reference data by retention time to ensure correct ordering
            sorted_ref_data = sorted(reference_data, key=lambda x: x[1])

            # Find n-alkanes that bracket the adjusted retention time
            for i in range(len(sorted_ref_data) - 1):
                if sorted_ref_data[i][1] <= adjusted_retention_time <= sorted_ref_data[i + 1][1]:
                    lower_ref = sorted_ref_data[i]
                    upper_ref = sorted_ref_data[i + 1]
                    break

            # If we couldn't find bracketing points, use the closest pair
            if lower_ref is None or upper_ref is None:
                if adjusted_retention_time < sorted_ref_data[0][1]:
                    # If adjusted retention time is before first reference point
                    # Use the first two reference points
                    lower_ref = sorted_ref_data[0]
                    upper_ref = sorted_ref_data[1]
                else:
                    # If adjusted retention time is after last reference point
                    # Use the last two reference points
                    lower_ref = sorted_ref_data[-2]
                    upper_ref = sorted_ref_data[-1]

            # Calculate retention index using the appropriate formula
            # Use original retention time for threshold comparison
            if original_retention_time <= 20.0:
                # Debug print
                logger.debug(
                    f"Row {row + 1}: Original RT={original_retention_time}, Adjusted RT={adjusted_retention_time}, Lower Ref: C{lower_ref[0]} at {lower_ref[1]}, Upper Ref: C{upper_ref[0]} at {upper_ref[1]}")

                # Calculate retention index using Kovats formula with logarithms
                # Make sure n is the carbon number of the lower reference
                n = lower_ref[0]

                # Calculate the logarithms using adjusted retention time
                log_t_x = math.log10(adjusted_retention_time)
                log_t_n = math.log10(lower_ref[1])
                log_t_n_plus_1 = math.log10(upper_ref[1])

                # Apply the formula
                retention_index = 100 * (n + (log_t_x - log_t_n) / (log_t_n_plus_1 - log_t_n))

                # Print debug info
                logger.debug(
                    f"Calculation: 100 * ({n} + ({log_t_x} - {log_t_n}) / ({log_t_n_plus_1} - {log_t_n})) = {retention_index}")
            else:
                # Linear formula (direct retention times)
                n = lower_ref[0]
                logger.debug(
                    f"Row {row + 1}: Original RT={original_retention_time}, Adjusted RT={adjusted_retention_time}, Lower Ref: C{lower_ref[0]} at {lower_ref[1]}, Upper Ref: C{upper_ref[0]} at {upper_ref[1]}")
                t_x = adjusted_retention_time
                t_n = lower_ref[1]
                t_n_plus_1 = upper_ref[1]

                retention_index = 100 * (n + (t_x - t_n) / (t_n_plus_1 - t_n))

                # Print debug info
                logger.debug(
                    f"Calculation: 100 * ({n} + ({t_x} - {t_n}) / ({t_n_plus_1} - {t_n})) = {retention_index}")

            # Make sure we don't have negative values (which would indicate an error)
            if retention_index < 0:
                logger.debug(f"Warning: Negative retention index calculated: {retention_index}")
                if n > 0:
                    # As a fallback, just use carbon number * 100
                    retention_index = n * 100
                    logger.debug(f"Fallback to basic index: {retention_index}")

            # Format to 3 decimal places and set the value, ensuring trailing zeros are preserved
            retention_index_cell.setText(f"{retention_index:.3f}")

        except (ValueError, TypeError, ZeroDivisionError) as e:
            # In case of any error, clear the retention index
            logger.error(f"Error calculating retention index with library data: {e}")
            retention_index_cell.setText("")

    def update_retention_index(self, row, carbon_col, retention_index_col):
        """Update the retention index based on carbon number and retention time"""
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）

        # Get original retention time column index（从第1列开始，因为第0列是序号）
        retention_time_col = 2  # 默认第2列（考虑序号列偏移）
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
            header = self.results_table.horizontalHeaderItem(i).text()
            if "保留时间" in header and "调整" not in header:
                retention_time_col = i
                break

        # Also find adjusted retention time column if it exists
        adjusted_rt_col = None
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
            header = self.results_table.horizontalHeaderItem(i).text()
            if "调整保留时间" in header:
                adjusted_rt_col = i
                break

        # Get the carbon cell and retention index cell
        carbon_cell = self.results_table.item(row, carbon_col)
        retention_index_cell = self.results_table.item(row, retention_index_col)

        # Get original retention time for threshold comparison
        original_rt_cell = self.results_table.item(row, retention_time_col)

        # Get retention time for calculation (use adjusted if available, otherwise use original)
        calc_rt_cell = None
        if adjusted_rt_col is not None:
            calc_rt_cell = self.results_table.item(row, adjusted_rt_col)

        if calc_rt_cell is None or not calc_rt_cell.text():
            calc_rt_cell = self.results_table.item(row, retention_time_col)

        # Check if we have valid cells
        if not (carbon_cell and retention_index_cell and calc_rt_cell and original_rt_cell):
            return

        carbon_text = carbon_cell.text()
        if carbon_text in ["", "None"]:
            retention_index_cell.setText("")
            return

        # Try to get the retention times and carbon number
        try:
            calc_retention_time = float(calc_rt_cell.text())  # For calculation
            original_retention_time = float(original_rt_cell.text())  # For threshold comparison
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
                # Ensure trailing zeros are preserved by using the .3f format
                retention_index_cell.setText(f"{retention_index:.3f}")
                return

            # Find the bracketing reference points
            lower_ref = None
            upper_ref = None

            # Find reference points that bracket the calculation retention time
            for i in range(len(reference_data) - 1):
                if reference_data[i][1] <= calc_retention_time <= reference_data[i + 1][1]:
                    lower_ref = reference_data[i]
                    upper_ref = reference_data[i + 1]
                    break

            # If we couldn't find bracketing points, use the first two or last two
            if lower_ref is None or upper_ref is None:
                if calc_retention_time < reference_data[0][1]:
                    lower_ref = reference_data[0]
                    upper_ref = reference_data[1]
                else:
                    lower_ref = reference_data[-2]
                    upper_ref = reference_data[-1]

            # Calculate retention index using the appropriate formula
            # Use original retention time for threshold comparison
            if original_retention_time <= 20.0:
                # Kovats formula with logarithms
                n = lower_ref[0]
                logger.debug(f"n: {n}")
                log_t_x = math.log10(calc_retention_time)
                log_t_n = math.log10(lower_ref[1])
                log_t_n_plus_1 = math.log10(upper_ref[1])

                retention_index = 100 * (n + (log_t_x - log_t_n) / (log_t_n_plus_1 - log_t_n))
            else:
                # Linear formula (direct retention times)
                n = lower_ref[0]
                t_x = calc_retention_time
                t_n = lower_ref[1]
                t_n_plus_1 = upper_ref[1]

                retention_index = 100 * (n + (t_x - t_n) / (t_n_plus_1 - t_n))

            # Format to 3 decimal places and set the value, ensuring trailing zeros are preserved
            retention_index_cell.setText(f"{retention_index:.3f}")

        except (ValueError, TypeError, ZeroDivisionError) as e:
            # In case of any error, clear the retention index
            logger.error(f"Error calculating retention index: {e}")
            retention_index_cell.setText("")

    def find_matches(self, row, retention_index_col, match_result_col, match_status_col, library_data):
        """Find matches between calculated retention index and library data"""
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1  # +1因为序号列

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
        retention_time_col = 2  # 默认第2列（考虑序号列偏移）
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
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
            logger.debug(f"Row {row+1}: RT={retention_time:.3f}, RI={retention_index:.2f}, 使用{index_type}指数匹配")
            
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
                
                # 实现优先级逻辑：优先使用Kovats指数，如果没有则使用线性指数
                reference_index = None
                index_type_used = None
                
                # 第一优先级：使用Kovats指数
                if item.get('kovats_index') is not None:
                    reference_index = item['kovats_index']
                    index_type_used = 'Kovats指数'
                    has_kovats += 1
                # 第二优先级：如果Kovats指数为空，使用线性指数
                elif item.get('linear_index') is not None:
                    reference_index = item['linear_index']
                    index_type_used = '线性指数'
                    has_linear += 1
                
                # 根据是否有有效指数来处理
                if reference_index is not None:
                    # 有有效的保留指数
                    display_text = f"{item['name']}/{reference_index:.1f}"
                    difference = abs(retention_index - reference_index)
                    dropdown_items.append({
                        'text': display_text,
                        'data': item,
                        'difference': difference,
                        'has_index': True,
                        'index_type': index_type_used
                    })
                    
                    tolerance = item.get('tolerance', default_tolerance)
                    if difference <= tolerance:
                        matches.append((item, difference, index_type_used))
                        logger.debug(f"  匹配: {item['name']}, {index_type_used}={reference_index:.2f}, 差值={difference:.2f}")
                else:
                    # 没有有效的保留指数，显示NaN
                    display_text = f"{item['name']}/NaN"
                    dropdown_items.append({
                        'text': display_text,
                        'data': item,
                        'difference': float('inf'),  # Sort to end
                        'has_index': False,
                        'index_type': '无指数'
                    })

            logger.debug(f"  标准库总计 {total_compounds} 个化合物, {has_kovats} 个有Kovats指数, {has_linear} 个有线性指数")
            logger.debug(f"  找到 {len(matches)} 个匹配项")
            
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
                match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景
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
                    match_status_cell.setBackground(QBrush(QColor("#2ecc71")))  # 深绿色背景
                else:
                    min_difference = matches[0][1]
                    closest_matches = [m for m in matches if abs(m[1] - min_difference) < 0.001]
                    
                    if len(closest_matches) == 1:
                        match_status_cell.setText("匹配完成")
                        match_status_cell.setBackground(QBrush(QColor("#a7e9af")))  # 浅绿色背景
                    else:
                        match_status_cell.setText("匹配存疑")
                        match_status_cell.setBackground(QBrush(QColor("#ffe066")))  # 黄色背景
                
        except (ValueError, TypeError) as e:
            logger.error(f"Error finding matches: {e}")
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
                match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景
            else:
                match_status_cell = QTableWidgetItem("错误")
                match_status_cell.setTextAlignment(Qt.AlignCenter)
                match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景
                self.results_table.setItem(row, match_status_col, match_status_cell)
    
    def update_match_status(self, row, status_col, selected_data):
        """Update the match status when a dropdown selection changes"""
        # Get match status cell
        match_status_cell = self.results_table.item(row, status_col)
        if not match_status_cell:
            match_status_cell = QTableWidgetItem("")
            match_status_cell.setTextAlignment(Qt.AlignCenter)
            self.results_table.setItem(row, status_col, match_status_cell)
        
        # Handle case when user selects "请选择..." (clears selection)
        if not selected_data:
            match_status_cell.setText("需调整")
            match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景
            return
            
        # Get retention index column（考虑序号列的偏移）
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        retention_index_col = df_columns_count + 3  # +3因为序号列
        
        # Get calculated retention index
        ri_cell = self.results_table.item(row, retention_index_col)
        if not ri_cell or not ri_cell.text():
            match_status_cell.setText("需调整")
            match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景
            return
            
        try:
            # Get calculated retention index
            retention_index = float(ri_cell.text())
            
            # 获取保留时间用于调试（但不再用于决定使用哪个指数）
            retention_time_col = 2  # 默认第2列（考虑序号列偏移）
            for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
                header = self.results_table.horizontalHeaderItem(i).text()
                if "保留时间" in header:
                    retention_time_col = i
                    break
                    
            rt_cell = self.results_table.item(row, retention_time_col)
            if not rt_cell or not rt_cell.text():
                match_status_cell.setText("需调整")
                match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景
                return
                
            retention_time = float(rt_cell.text())
            
            # 使用优先级逻辑：优先使用Kovats指数，如果没有则使用线性指数
            reference_index = None
            index_type_used = None
            if selected_data.get('kovats_index') is not None:
                reference_index = selected_data['kovats_index']
                index_type_used = 'Kovats指数'
            elif selected_data.get('linear_index') is not None:
                reference_index = selected_data['linear_index']
                index_type_used = '线性指数'
                
            # If reference index is not available
            if reference_index is None:
                match_status_cell.setText("无参考值")
                match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景
                return
                
            # Calculate difference
            difference = abs(retention_index - reference_index)
            tolerance = selected_data.get('tolerance', 10.0)
            
            # Update match status based on the difference
            if difference <= tolerance / 2:  # Strict match
                match_status_cell.setText("匹配成功")
                match_status_cell.setBackground(QBrush(QColor("#2ecc71")))  # 深绿色背景
            elif difference <= tolerance:  # Within tolerance
                match_status_cell.setText("匹配完成")
                match_status_cell.setBackground(QBrush(QColor("#a7e9af")))  # 浅绿色背景
            else:  # Outside tolerance
                match_status_cell.setText("校正匹配成功")
                match_status_cell.setBackground(QBrush(QColor("#2ecc71")))  # 深绿色背景
                
        except (ValueError, TypeError) as e:
            print(f"Error updating match status: {e}")
            
            # Set error status
            match_status_cell.setText("错误")
            match_status_cell.setBackground(QBrush(QColor("#ffcccc")))  # 淡红色背景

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
        self.loading_label.setText("正在准备重新匹配... 0%")
        self.loading_overlay.setVisible(True)
        self.spinner_movie.start()
        
        # 初始化批处理变量
        self.retention_calculation_row = 0
        self.retention_total_rows = self.results_table.rowCount()
        self.is_rematch_operation = True  # 标记这是重新匹配操作
        
        # 使用QTimer给UI时间更新后再继续处理
        QTimer.singleShot(100, self.start_retention_calculation)

    def generate_report(self):
        """Generate selected PONA analysis reports - 让用户选择要生成的报告类型"""
        try:
            from datetime import datetime
            from PyQt5.QtWidgets import QFileDialog
            from dialogs import ReportSelectionDialog
            import shutil
            
            # 第一步：让用户选择要生成的报告类型
            report_dialog = ReportSelectionDialog(self)
            if report_dialog.exec_() != QDialog.Accepted:
                print("用户取消了报告类型选择")
                return
            
            selected_report_types = report_dialog.get_selected_reports()
            if not selected_report_types:
                QMessageBox.information(self, "提示", "未选择任何报告类型")
                return
            
            print(f"用户选择的报告类型: {selected_report_types}")
            
            # 第二步：让用户选择报告保存路径
            user_selected_path = QFileDialog.getExistingDirectory(
                self, 
                "选择报告保存目录", 
                "",  # 起始路径为空，使用系统默认
                QFileDialog.ShowDirsOnly
            )
            
            # 只有用户选择了路径才生成报告
            if user_selected_path:
                print(f"用户选择了保存路径: {user_selected_path}")
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                # 生成选定的报告到默认路径，同时复制到用户选择的路径
                self._generate_selected_reports(selected_report_types, timestamp, user_selected_path)
            else:
                print("用户取消了路径选择")
                return  # 用户取消，不生成报告
            
        except Exception as e:
            error_msg = f"生成报告时发生错误: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "报告生成错误", error_msg)

    def _generate_selected_reports(self, selected_report_types, timestamp, user_selected_path=None):
        """生成用户选择的报告类型"""
        try:
            # 导入多报告生成管理器
            from utils.multi_report_generator import MultiReportGenerator
            
            # 获取化合物标准库路径
            library_file_path = None
            sample_id = None
            if hasattr(self, 'parent') and self.parent():
                parent_view = self.parent()
                if hasattr(parent_view, 'library_combo') and parent_view.library_combo.currentData is not None:
                    # 从化合物标准库获取文件路径
                    if hasattr(parent_view, 'data_manager'):
                        libraries = parent_view.data_manager.get_libraries()
                        lib_index = parent_view.library_combo.currentData
                        
                        if 0 <= lib_index < len(libraries):
                            library_file_path = libraries[lib_index].get('file_path')
                    else:
                        # 备用方案：使用DataManager的新实例
                        from utils.data_manager import DataManager
                        data_manager = DataManager()
                        libraries = data_manager.get_libraries()
                        lib_index = parent_view.library_combo.currentData
                        
                        if 0 <= lib_index < len(libraries):
                            library_file_path = libraries[lib_index].get('file_path')
                
                # 获取当前样品ID
                if hasattr(parent_view, 'sample_combo') and parent_view.sample_combo.currentData is not None:
                    sample_id = parent_view.sample_combo.currentData
                    print(f"当前选中的样品ID: {sample_id}")
            
            # 如果没有找到化合物标准库，使用默认的石脑油标准库
            if not library_file_path or not os.path.exists(library_file_path):
                default_library_path = get_resource_path("石脑油标准库V1.4.xlsx")
                if os.path.exists(default_library_path):
                    library_file_path = default_library_path
                else:
                    QMessageBox.warning(self, "生成报告", 
                                      "未找到化合物标准库文件。\n\n"
                                      "请确保：\n"
                                      "1. 在主界面选择了化合物标准库\n"
                                      "2. 标准库文件存在且可访问")
                    return
            
            # 创建多报告生成管理器
            multi_generator = MultiReportGenerator(self)
            
            # 设置当前样品ID
            if sample_id is not None:
                multi_generator.set_current_sample_id(sample_id)
            
            # 设置默认报告保存路径（保持现有的存储逻辑）
            # 使用默认的用户数据路径的reports文件夹
            from utils.constants import USER_DATA_DIR
            from utils.file_utils import ensure_dir
            reports_dir = os.path.join(USER_DATA_DIR, "reports")
            ensure_dir(reports_dir)
            base_output_path = os.path.join(reports_dir, f"PONA分析报告_{timestamp}")
            
            # 连接信号
            def show_progress(percentage, message):
                print(f"🔄 接收到进度更新: {percentage}% - {message}")  # 调试信息
                if hasattr(self, 'loading_label'):
                    self.loading_label.setText(f"{message} ({percentage}%)")
                    # 强制刷新UI
                    self.loading_label.repaint()
                    from PyQt5.QtWidgets import QApplication
                    QApplication.processEvents()
                    print(f"✅ 已更新UI显示: {message} ({percentage}%)")  # 调试信息
            
            def show_completed(report_paths):
                if isinstance(report_paths, list) and len(report_paths) > 0:
                    # 如果用户选择了额外的保存路径，复制报告到用户选择的路径
                    user_copy_paths = []
                    if user_selected_path:
                        try:
                            import shutil
                            for original_path in report_paths:
                                filename = os.path.basename(original_path)
                                user_copy_path = os.path.join(user_selected_path, filename)
                                shutil.copy2(original_path, user_copy_path)
                                user_copy_paths.append(user_copy_path)
                            print(f"✅ 成功将 {len(user_copy_paths)} 份报告复制到用户选择的路径: {user_selected_path}")
                        except Exception as copy_error:
                            print(f"❌ 复制报告到用户路径时出错: {copy_error}")
                            QMessageBox.warning(self, "复制报告", f"将报告复制到选择路径时出错：\n{str(copy_error)}")
                    
                    message = f"PONA分析报告已成功生成！\n\n共生成 {len(report_paths)} 份报告：\n\n"
                    for i, path in enumerate(report_paths, 1):
                        filename = os.path.basename(path)
                        message += f"{i}. {filename}\n"
                    
                    # message += f"\n默认保存目录：\n{os.path.dirname(report_paths[0])}"
                    
                    # 如果有用户选择的路径，添加到消息中
                    # if user_selected_path and user_copy_paths:
                        # message += f"\n\n用户选择保存目录：\n{user_selected_path}"
                    
                    # 收集报告信息并发射信号到报告管理页面
                    try:
                        # 获取样品信息
                        sample_name = "未知样品"
                        library_name = "未知标准库"
                        reference_library_name = "未知参考峰标准库"
                        
                        # 获取当前选择的样品名称
                        if hasattr(self, 'parent') and self.parent():
                            parent_view = self.parent()
                            
                            # 获取样品名称 - 直接从显示文本获取，保留完整格式（包含日期）
                            if hasattr(parent_view, 'sample_combo') and parent_view.sample_combo.currentText:
                                display_text = parent_view.sample_combo.currentText
                                if display_text and display_text != "请选择...":
                                    sample_name = display_text  # 直接使用显示文本，保留完整格式
                                else:
                                    sample_name = "未知样品"
                            else:
                                sample_name = "未知样品"
                            
                            # 获取标准库名称 - 直接从显示文本获取
                            if hasattr(parent_view, 'library_combo') and parent_view.library_combo.currentText:
                                library_name = parent_view.library_combo.currentText
                                if library_name == "请选择...":
                                    library_name = "未知标准库"
                            
                            # 获取参考峰标准库名称 - 直接从显示文本获取
                            if hasattr(parent_view, 'ref_library_combo') and parent_view.ref_library_combo.currentText:
                                reference_library_name = parent_view.ref_library_combo.currentText
                                if reference_library_name == "请选择...":
                                    reference_library_name = "未知参考峰标准库"
                        
                        # 发射报告生成完成信号
                        report_info = {
                            "sample_name": sample_name,
                            "library_name": library_name,
                            "reference_library_name": reference_library_name,
                            "report_files": report_paths,
                            "user_copy_files": user_copy_paths if user_selected_path and user_copy_paths else []
                        }
                        
                        # 通过父视图（PONAAnalysisView）发射信号
                        try:
                            logger.info("开始发射报告生成信号...")
                            logger.info(f"检查self.parent()存在性: {hasattr(self, 'parent')}")
                            
                            if hasattr(self, 'parent') and self.parent():
                                parent_view = self.parent()
                                logger.info(f"获取到父视图: {type(parent_view)}")
                                logger.info(f"检查reportGenerated信号存在性: {hasattr(parent_view, 'reportGenerated')}")
                                
                                if hasattr(parent_view, 'reportGenerated'):
                                    logger.info("准备发射信号...")
                                    parent_view.reportGenerated.emit(report_info)
                                    logger.info(f"发射报告生成完成信号: 样品={sample_name}, 标准库={library_name}, 参考峰库={reference_library_name}")
                                else:
                                    logger.error("父视图没有reportGenerated信号")
                            else:
                                logger.error("无法获取父视图")
                        except Exception as e:
                            logger.error(f"发射报告生成信号时出错: {e}")
                            import traceback
                            logger.error(f"错误堆栈: {traceback.format_exc()}")
                        
                    except Exception as e:
                        logger.error(f"发射报告生成信号时出错: {e}")
                        import traceback
                        logger.error(f"错误堆栈: {traceback.format_exc()}")
                    
                    QMessageBox.information(self, "报告生成完成", message)
                else:
                    QMessageBox.warning(self, "报告生成失败", "没有成功生成任何报告")
            
            def show_error(error_message):
                QMessageBox.critical(self, "报告生成失败", f"生成报告时发生错误：\n\n{error_message}")
            
            multi_generator.progress_updated.connect(show_progress)
            multi_generator.report_completed.connect(show_completed)
            multi_generator.error_occurred.connect(show_error)
            
            # 显示加载指示器
            if hasattr(self, 'loading_overlay'):
                self.loading_overlay.setGeometry(self.rect())
                self.loading_overlay.raise_()
                self.loading_label.setText("报告生成中... (0%)")
                self.loading_overlay.setVisible(True)
                if hasattr(self, 'spinner_movie'):
                    self.spinner_movie.start()
            
            # 使用QTimer异步执行报告生成
            def generate_selected_reports_async():
                try:
                    # 生成选定的报告到默认路径
                    report_paths = multi_generator.generate_selected_reports(
                        self.results_table, 
                        library_file_path,
                        selected_report_types,
                        base_output_path
                    )
                    
                    if report_paths and len(report_paths) > 0:
                        print(f"✅ 成功生成 {len(report_paths)} 份选定报告")
                        for path in report_paths:
                            print(f"   - {path}")
                    else:
                        print("❌ 选定报告生成失败或被用户取消")
                        
                except Exception as e:
                    error_msg = f"生成选定报告时发生错误: {str(e)}"
                    print(error_msg)
                    import traceback
                    traceback.print_exc()
                    # 发送错误信号
                    multi_generator.error_occurred.emit(error_msg)
                finally:
                    # 隐藏加载指示器
                    if hasattr(self, 'loading_overlay'):
                        if hasattr(self, 'spinner_movie'):
                            self.spinner_movie.stop()
                        self.loading_overlay.setVisible(False)
            
            # 使用QTimer延迟执行，让UI有时间更新
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(100, generate_selected_reports_async)
            
        except Exception as e:
            error_msg = f"初始化多报告生成器时发生错误: {str(e)}"
            print(error_msg)
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "报告生成错误", error_msg)
            
            # 隐藏加载指示器
            if hasattr(self, 'loading_overlay'):
                if hasattr(self, 'spinner_movie'):
                    self.spinner_movie.stop()
                self.loading_overlay.setVisible(False)

    def reload_dropdown_items(self, row):
        """重新加载下拉列表项，显示所有参考峰，但标记已被选择的为禁用状态"""
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1  # +1因为序号列
        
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

    def load_reference_peak_data(self):
        """从参考峰标准库中加载正构烷烃数据"""
        reference_peak_data = []
        
        # 获取选中的参考峰标准库
        if hasattr(self, 'parent') and self.parent():
            parent_view = self.parent()
            if hasattr(parent_view, 'ref_library_combo') and parent_view.ref_library_combo.currentData is not None:
                ref_lib_id = parent_view.ref_library_combo.currentData
                reference_library = ReferenceLibrary()
                ref_lib = reference_library.get_library(ref_lib_id)
                
                if ref_lib and ref_lib.get('file_path') and os.path.exists(ref_lib.get('file_path')):
                    try:
                        ref_lib_path = ref_lib.get('file_path')
                        print(f"Loading reference peak data from: {ref_lib_path}")
                        
                        # 读取参考峰标准库Excel文件
                        import pandas as pd
                        try:
                            # 尝试读取Excel文件，指定引擎
                            df = None
                            try:
                                df = pd.read_excel(ref_lib_path, sheet_name=0, engine='openpyxl')
                                logger.debug(f"Successfully loaded Excel file with openpyxl engine: {len(df)} rows and {len(df.columns)} columns")
                            except Exception as e1:
                                logger.debug(f"Failed to read with openpyxl: {e1}")
                                try:
                                    df = pd.read_excel(ref_lib_path, sheet_name=0, engine='xlrd')
                                    logger.debug(f"Successfully loaded Excel file with xlrd engine: {len(df)} rows and {len(df.columns)} columns")
                                except Exception as e2:
                                    logger.debug(f"Failed to read with xlrd: {e2}")
                                    # 尝试作为CSV读取
                                    try:
                                        df = pd.read_csv(ref_lib_path, encoding='utf-8')
                                        logger.debug(f"Successfully loaded as CSV file: {len(df)} rows and {len(df.columns)} columns")
                                    except Exception as e3:
                                        logger.debug(f"Failed to read as CSV with UTF-8: {e3}")
                                        try:
                                            df = pd.read_csv(ref_lib_path, encoding='gbk')
                                            logger.debug(f"Successfully loaded as CSV file with GBK encoding: {len(df)} rows and {len(df.columns)} columns")
                                        except Exception as e4:
                                            logger.debug(f"Failed to read as CSV with GBK: {e4}")
                                            raise Exception("Unable to read file with any supported format")
                            
                            if df is None or len(df) == 0:
                                print("❌ Failed to load file or file is empty")
                                return reference_peak_data
                            
                            # 打印所有列名进行调试
                            logger.debug("Available columns in reference library:")
                            for i, col in enumerate(df.columns):
                                logger.debug(f"  Column {i}: '{col}'")
                            
                            # 检查文件是否是样品数据而不是参考峰标准库
                            # 样品数据通常只有保留时间和峰面积两列
                            if len(df.columns) == 2:
                                col1_str = str(df.columns[0]).lower()
                                col2_str = str(df.columns[1]).lower()
                                if (('保留时间' in col1_str or 'rt' in col1_str) and 
                                    ('面积' in col2_str or 'area' in col2_str)):
                                    print("❌ 检测到这是样品数据文件，不是参考峰标准库！")
                                    print("  样品数据文件通常只包含保留时间和峰面积两列")
                                    print("  参考峰标准库应该包含：保留时间、化合物名称、误差范围等列")
                                    print("  请选择正确的参考峰标准库文件")
                                    return reference_peak_data
                            
                            # 查找相关列
                            rt_col = None
                            name_col = None
                            tolerance_col = None
                            
                            for col in df.columns:
                                col_str = str(col).lower()
                                if '保留时间' in col_str or 'rt' in col_str or '时间' in col_str:
                                    rt_col = col
                                    logger.debug(f"Found retention time column: '{col}'")
                                elif '正构烷烃' in col_str or '化合物' in col_str or '名称' in col_str or 'compound' in col_str or 'name' in col_str:
                                    name_col = col
                                    logger.debug(f"Found compound name column: '{col}'")
                                elif '误差' in col_str or 'tolerance' in col_str or '±' in col_str or '偏差' in col_str:
                                    tolerance_col = col
                                    logger.debug(f"Found tolerance column: '{col}'")

                            logger.debug(f"Column mapping - RT: {rt_col}, Name: {name_col}, Tolerance: {tolerance_col}")
                            
                            if not rt_col:
                                logger.debug("❌ Warning: No retention time column found!")
                                logger.debug("Expected column names containing: '保留时间', 'RT', '时间', 'retention time'")
                            
                            if not name_col:
                                logger.debug("❌ Warning: No compound name column found!")
                                logger.debug("Expected column names containing: '正构烷烃', '化合物', '名称', 'compound', 'name'")
                                logger.debug("❌ 这可能不是有效的参考峰标准库文件")
                                return reference_peak_data
                            
                            # 打印前几行数据进行调试
                            logger.debug("First 3 rows of data:")
                            for i in range(min(3, len(df))):
                                logger.debug(f"  Row {i}: {dict(df.iloc[i])}")
                            
                            # 打印支持的正构烷烃名称
                            logger.debug("Supported reference peaks:")
                            for peak in self.reference_peaks:
                                logger.debug(f"  '{peak}'")
                            
                            # 提取正构烷烃数据
                            processed_rows = 0
                            matched_rows = 0
                            
                            for idx, row in df.iterrows():
                                processed_rows += 1
                                try:
                                    # 检查化合物名称是否包含正构烷烃
                                    if name_col and pd.notna(row[name_col]):
                                        compound_name = str(row[name_col]).strip()
                                        logger.debug(f"Processing row {idx}: compound = '{compound_name}'")
                                        
                                        # 检查是否是正构烷烃
                                        found_alkane = None
                                        for peak_name in self.reference_peaks:
                                            if peak_name in compound_name:
                                                found_alkane = peak_name
                                                logger.debug(f"  Matched '{compound_name}' to reference peak '{peak_name}'")
                                                break
                                        
                                        if not found_alkane:
                                            logger.debug(f"  No match found for '{compound_name}'")
                                        
                                        if found_alkane and rt_col and pd.notna(row[rt_col]):
                                            try:
                                                rt_value = float(row[rt_col])
                                                logger.debug(f"  RT value: {rt_value}")
                                                
                                                # 获取误差范围，如果没有则使用默认值
                                                tolerance = 0.5  # 默认误差范围
                                                if tolerance_col and pd.notna(row[tolerance_col]):
                                                    try:
                                                        tolerance = float(row[tolerance_col])
                                                        logger.debug(f"  Custom tolerance: {tolerance}")
                                                    except (ValueError, TypeError):
                                                        logger.error(f"  Failed to parse tolerance, using default: {tolerance}")
                                                else:
                                                    logger.debug(f"  No tolerance column or value, using default: {tolerance}")
                                                
                                                reference_peak_data.append({
                                                    'name': found_alkane,
                                                    'rt': rt_value,
                                                    'tolerance': tolerance,
                                                    'carbon_number': self.carbon_numbers.get(found_alkane, 0)
                                                })
                                                
                                                matched_rows += 1
                                                logger.debug(f"  ✓ Added reference peak: {found_alkane}, RT: {rt_value}, Tolerance: ±{tolerance}")
                                                
                                            except (ValueError, TypeError) as e:
                                                print(f"  Error parsing RT value: {e}")
                                        else:
                                            if not found_alkane:
                                                logger.debug(f"  Skipped: compound name doesn't match any reference peak")
                                            elif not rt_col:
                                                logger.debug(f"  Skipped: no retention time column found")
                                            elif pd.isna(row[rt_col]):
                                                logger.debug(f"  Skipped: retention time value is empty")
                                    else:
                                        logger.debug(f"Row {idx}: No compound name or empty compound name")
                                            
                                except (ValueError, TypeError) as e:
                                    logger.error(f"Error processing row {idx}: {e}")
                                    continue
                            
                            print(f"Processing summary: {processed_rows} rows processed, {matched_rows} reference peaks found")
                                    
                        except Exception as e:
                            print(f"Error reading reference peak library: {e}")
                            import traceback
                            traceback.print_exc()
                            
                    except Exception as e:
                        print(f"Error loading reference peak library file: {e}")
                        import traceback
                        traceback.print_exc()
                else:
                    print("Reference library file not found or invalid")
                    if not ref_lib:
                        print("  ref_lib is None")
                    elif not ref_lib.get('file_path'):
                        print("  file_path is missing")
                    elif not os.path.exists(ref_lib.get('file_path')):
                        print(f"  file does not exist: {ref_lib.get('file_path')}")
            else:
                print("Reference library combo not found or no data selected")
        else:
            print("Parent view not found")
        
        print(f"Final result: {len(reference_peak_data)} reference peaks loaded")
        return reference_peak_data

    def debug_reference_library(self):
        """调试参考峰标准库，打印详细信息帮助用户诊断问题"""
        print("\n=== 参考峰标准库调试信息 ===")
        
        # 检查是否选择了参考峰标准库
        if not (hasattr(self, 'parent') and self.parent() and 
                hasattr(self.parent(), 'ref_library_combo') and 
                self.parent().ref_library_combo.currentData is not None):
            print("❌ 未选择参考峰标准库")
            return False
        
        # 获取参考峰标准库信息
        parent_view = self.parent()
        ref_lib_id = parent_view.ref_library_combo.currentData
        reference_library = ReferenceLibrary()
        ref_lib = reference_library.get_library(ref_lib_id)
        
        if not ref_lib:
            print("❌ 无法获取参考峰标准库信息")
            return False
        
        print(f"✓ 参考峰标准库: {ref_lib.get('name', 'Unknown')}")
        print(f"✓ 文件路径: {ref_lib.get('file_path', 'Unknown')}")
        
        # 检查文件是否存在
        if not ref_lib.get('file_path') or not os.path.exists(ref_lib.get('file_path')):
            print("❌ 参考峰标准库文件不存在")
            return False
        
        print("✓ 文件存在")
        
        # 尝试读取文件
        try:
            import pandas as pd
            df = pd.read_excel(ref_lib.get('file_path'), sheet_name=0)
            print(f"✓ 成功读取文件: {len(df)} 行, {len(df.columns)} 列")
            
            # 检查是否误选了样品数据文件
            print(f"\n🔍 文件内容类型检查:")
            if len(df.columns) == 2:
                col1_str = str(df.columns[0]).lower()
                col2_str = str(df.columns[1]).lower()
                if (('保留时间' in col1_str or 'rt' in col1_str) and 
                    ('面积' in col2_str or 'area' in col2_str)):
                    print("❌ 检测到这是样品数据文件，不是参考峰标准库！")
                    print("  📄 样品数据文件特征: 只有保留时间和峰面积两列")
                    print("  📋 参考峰标准库应包含: 保留时间、化合物名称、误差范围等列")
                    print("  💡 请重新选择正确的参考峰标准库文件")
                    return False
            
            print(f"✓ 文件包含{len(df.columns)}列，看起来像参考峰标准库文件")
            
            # 检查列名
            print("\n📋 列名检查:")
            found_rt = False
            found_name = False
            found_tolerance = False
            
            for i, col in enumerate(df.columns):
                col_str = str(col).lower()
                is_rt = '保留时间' in col_str or 'rt' in col_str or '时间' in col_str
                is_name = '正构烷烃' in col_str or '化合物' in col_str or '名称' in col_str or 'compound' in col_str or 'name' in col_str
                is_tolerance = '误差' in col_str or 'tolerance' in col_str or '±' in col_str or '偏差' in col_str
                
                status = ""
                if is_rt:
                    status += "🕒保留时间 "
                    found_rt = True
                if is_name:
                    status += "📝化合物名称 "
                    found_name = True
                if is_tolerance:
                    status += "📏误差范围 "
                    found_tolerance = True

                logger.debug(f"  列 {i}: '{col}' {status}")
            
            print(f"\n📊 必需列检查:")
            print(f"  保留时间列: {'✓' if found_rt else '❌'}")
            print(f"  化合物名称列: {'✓' if found_name else '❌'}")
            print(f"  误差范围列: {'✓' if found_tolerance else '⚠️ (可选，将使用默认值0.5)'}")
            
            # 检查数据内容
            print(f"\n🔍 数据内容检查:")
            supported_peaks = set(self.reference_peaks)
            found_peaks = set()
            
            for idx, row in df.iterrows():
                for col in df.columns:
                    if pd.notna(row[col]):
                        value = str(row[col]).strip()
                        for peak in supported_peaks:
                            if peak in value:
                                found_peaks.add(peak)
                                break
            
            print(f"  支持的正构烷烃总数: {len(supported_peaks)}")
            print(f"  文件中找到的正构烷烃: {len(found_peaks)}")
            
            if found_peaks:
                print("  ✓ 找到的正构烷烃:")
                for peak in sorted(found_peaks, key=lambda x: self.carbon_numbers.get(x, 0)):
                    print(f"    - {peak}")
            
            missing_peaks = supported_peaks - found_peaks
            if missing_peaks:
                print("  ⚠️ 未找到的正构烷烃:")
                for peak in sorted(missing_peaks, key=lambda x: self.carbon_numbers.get(x, 0)):
                    print(f"    - {peak}")
            
            # 如果没有找到基本要求，给出建议
            if not found_rt or not found_name:
                print(f"\n❌ 文件格式不符合要求:")
                if not found_rt:
                    print("  - 缺少保留时间列，列名应包含：'保留时间'、'RT'、'时间'")
                if not found_name:
                    print("  - 缺少化合物名称列，列名应包含：'正构烷烃'、'化合物'、'名称'")
                print("  请参考《参考峰标准库格式说明》文档修正文件格式")
                return False
            
            if len(found_peaks) == 0:
                print(f"\n❌ 文件中未找到任何支持的正构烷烃")
                print("  支持的正构烷烃名称:")
                for peak in sorted(supported_peaks, key=lambda x: self.carbon_numbers.get(x, 0)):
                    print(f"    - {peak}")
                print("  请确保化合物名称列中包含这些名称")
                return False
            
            print(f"\n✅ 参考峰标准库格式检查通过!")
            return True
            
        except Exception as e:
            print(f"❌ 读取文件时出错: {e}")
            import traceback
            traceback.print_exc()
            return False

    def auto_select_reference_peaks(self):
        """根据参考峰标准库自动选择参考峰"""
        if self.is_loading_data or self.df is None:
            return
        
        print("\n=== 开始自动选择参考峰 ===")
        
        # 首先运行调试检查
        if not self.debug_reference_library():
            print("❌ 参考峰标准库调试检查失败，无法继续自动选择")
            return
        
        # 检查是否选择了参考峰标准库
        if not (hasattr(self, 'parent') and self.parent() and 
                hasattr(self.parent(), 'ref_library_combo') and 
                self.parent().ref_library_combo.currentData is not None):
            QMessageBox.warning(self, "未选择参考峰标准库", 
                              "请先在PONA分析页面选择一个参考峰标准库，然后重新开始分析。")
            return
        
        # 加载参考峰数据
        reference_peak_data = self.load_reference_peak_data()
        
        if not reference_peak_data:
            print("No reference peak data available for auto-selection")
            # 显示更详细的错误信息
            error_msg = ("未能从参考峰标准库中加载正构烷烃数据。\n\n"
                        "常见问题和解决方法：\n\n"
                        "1. 文件格式错误\n"
                        "   - 确保选择的是参考峰标准库文件，不是样品数据文件\n"
                        "   - 样品数据文件通常只有保留时间和峰面积两列\n"
                        "   - 参考峰标准库需要包含化合物名称列\n\n"
                        "2. 缺少必需的列\n"
                        "   - 保留时间列：列名应包含'保留时间'、'RT'、'时间'\n"
                        "   - 化合物名称列：列名应包含'正构烷烃'、'化合物'、'名称'\n\n"
                        "3. 正构烷烃名称不匹配\n"
                        "   - 化合物名称必须包含：正丙烷、正丁烷、正戊烷等\n\n"
                        "建议：\n"
                        "- 点击'调试参考峰库'按钮查看详细诊断信息\n"
                        "- 参考《参考峰标准库格式说明》文档\n"
                        "- 使用提供的示例文件作为模板")
            
            QMessageBox.warning(self, "自动选择失败", error_msg)
            return
        
        print(f"Loaded {len(reference_peak_data)} reference peaks for auto-selection")
        
        # 按碳数排序参考峰数据，确保靠前的正构烷烃优先选择
        reference_peak_data.sort(key=lambda x: x['carbon_number'])
        
        # 获取表格列索引（考虑序号列的偏移）
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1  # +1因为序号列
        carbon_col = df_columns_count + 2    # +2因为序号列
        
        # 找到保留时间列（从第1列开始，因为第0列是序号）
        retention_time_col = 2  # 默认第2列（考虑序号列偏移）
        adjusted_rt_col = None
        
        # 查找原始保留时间列（不包含"调整"的）
        for i in range(1, df_columns_count + 1):  # 从1开始，因为0是序号列
            header = self.results_table.horizontalHeaderItem(i).text()
            if "保留时间" in header and "调整" not in header:
                retention_time_col = i
                print(f"Using original retention time column at index {i}: '{header}'")
                break
        
        # 清除现有的参考峰选择
        self.selected_reference_peaks = {}
        
        # 收集所有样品数据的保留时间
        sample_data = []
        for row in range(self.results_table.rowCount()):
            rt_cell = self.results_table.item(row, retention_time_col)
            if rt_cell and rt_cell.text():
                try:
                    sample_rt = float(rt_cell.text())
                    sample_data.append({
                        'row': row,
                        'rt': sample_rt
                    })
                    print(f"Sample Row {row+1}: RT = {sample_rt:.3f}")
                except (ValueError, TypeError):
                    continue
        
        print(f"Found {len(sample_data)} valid sample retention times")
        if len(sample_data) > 0:
            rt_range = [min(s['rt'] for s in sample_data), max(s['rt'] for s in sample_data)]
            print(f"Sample RT range: {rt_range[0]:.3f} - {rt_range[1]:.3f} min")
        
        # 显示参考峰标准库数据
        print(f"Reference peak library data:")
        for ref_peak in reference_peak_data:
            print(f"  {ref_peak['name']}: RT = {ref_peak['rt']:.3f}, Tolerance = ±{ref_peak['tolerance']:.3f}")
        
        # 记录已选择的参考峰，避免重复
        selected_peaks = set()
        selections = []  # 记录所有可能的选择
        
        # 为每个样品找到所有可能匹配的参考峰
        total_matches = 0
        for sample in sample_data:
            sample_rt = sample['rt']
            row = sample['row']
            
            print(f"\nChecking matches for Row {row+1} (RT={sample_rt:.3f}):")
            
            # 找到所有在误差范围内的参考峰
            possible_matches = []
            
            for ref_peak in reference_peak_data:
                ref_rt = ref_peak['rt']
                tolerance = ref_peak['tolerance']
                difference = abs(sample_rt - ref_rt)
                
                print(f"  {ref_peak['name']}: Ref RT={ref_rt:.3f}, Diff={difference:.3f}, Tolerance=±{tolerance:.3f}")
                
                # 检查是否在误差范围内
                if difference <= tolerance:
                    possible_matches.append({
                        'peak': ref_peak,
                        'difference': difference,
                        'row': row,
                        'sample_rt': sample_rt
                    })
                    print(f"    ✓ MATCH! Row {row+1} (RT={sample_rt:.3f}) matches {ref_peak['name']} (RT={ref_rt:.3f}, tolerance=±{tolerance:.3f}, diff={difference:.3f})")
                else:
                    print(f"    ✗ No match (difference {difference:.3f} > tolerance {tolerance:.3f})")
            
            if possible_matches:
                total_matches += len(possible_matches)
                # 按差值排序，优先选择最接近的
                possible_matches.sort(key=lambda x: x['difference'])
                selections.extend(possible_matches)
            else:
                print(f"    No matches found for Row {row+1}")
        
        print(f"\nTotal potential matches found: {total_matches}")
        
        if not selections:
            print("No matches found between sample data and reference peaks")
            print("Possible reasons:")
            print("1. Retention time ranges don't overlap")
            print("2. Tolerance values are too small")
            print("3. Reference peak data is incorrect")
            print("4. Sample data may need different reference library")
            
            # 显示详细的不匹配分析
            print("\nDetailed mismatch analysis:")
            if len(sample_data) > 0 and len(reference_peak_data) > 0:
                min_sample_rt = min(s['rt'] for s in sample_data)
                max_sample_rt = max(s['rt'] for s in sample_data)
                min_ref_rt = min(r['rt'] for r in reference_peak_data)
                max_ref_rt = max(r['rt'] for r in reference_peak_data)
                
                print(f"Sample RT range: {min_sample_rt:.3f} - {max_sample_rt:.3f}")
                print(f"Reference RT range: {min_ref_rt:.3f} - {max_ref_rt:.3f}")
                
                if max_sample_rt < min_ref_rt:
                    print("⚠️ All sample RTs are lower than reference RTs")
                elif min_sample_rt > max_ref_rt:
                    print("⚠️ All sample RTs are higher than reference RTs")
                else:
                    print("⚠️ Ranges overlap but tolerance values may be too strict")
            
            QMessageBox.warning(self, "自动选择结果", 
                              "未能自动选择任何参考峰。\n\n可能的原因：\n"
                              "1. 参考峰标准库的保留时间与样品数据不匹配\n"
                              "2. 误差范围设置过小\n"
                              "3. 需要使用不同的参考峰标准库\n\n"
                              "建议：\n"
                              "- 检查控制台输出的详细匹配信息\n"
                              "- 确认参考峰标准库是否适用于当前样品\n"
                              "- 考虑手动选择参考峰")
            return
        
        # 按照优先级进行选择：
        # 1. 先按参考峰的碳数排序（靠前的优先）
        # 2. 然后按差值排序（最接近的优先）
        selections.sort(key=lambda x: (x['peak']['carbon_number'], x['difference']))
        
        # 逐个处理选择，避免重复
        final_selections = {}
        
        for selection in selections:
            peak_name = selection['peak']['name']
            row = selection['row']
            
            # 如果这个参考峰还没有被选择，且这一行还没有分配参考峰
            if peak_name not in selected_peaks and row not in final_selections:
                final_selections[row] = selection
                selected_peaks.add(peak_name)
        
        # 应用最终选择
        for row, selection in final_selections.items():
            peak_name = selection['peak']['name']
            
            # 确保该行有下拉菜单组件
            cell_key = f"{row}:{ref_peak_col}"
            if cell_key not in self.cell_widgets_created:
                self.create_dropdown_for_cell(row, ref_peak_col)
            
            # 获取下拉菜单组件
            cell_widget = self.results_table.cellWidget(row, ref_peak_col)
            if cell_widget:
                dropdown = None
                for child in cell_widget.children():
                    if isinstance(child, TableCellDropdown):
                        dropdown = child
                        break
                
                if dropdown:
                    # 设置选择
                    dropdown.currentText = peak_name
                    dropdown.currentData = peak_name
                    dropdown.input.setText(peak_name)
                    dropdown.previous_data = peak_name
                    
                    # 更新碳数
                    carbon_cell = self.results_table.item(row, carbon_col)
                    if carbon_cell:
                        carbon_number = self.carbon_numbers.get(peak_name, "")
                        carbon_cell.setText(str(carbon_number))
                    
                    # 记录选择
                    self.selected_reference_peaks[peak_name] = row
                    
                    print(f"Auto-selected {peak_name} for row {row+1} (RT: {selection['sample_rt']:.3f}, Ref RT: {selection['peak']['rt']:.3f}, Diff: {selection['difference']:.3f})")
        
        # 更新所有下拉菜单的可用状态
        for row in range(self.results_table.rowCount()):
            cell_key = f"{row}:{ref_peak_col}"
            if cell_key in self.cell_widgets_created:
                cell_widget = self.results_table.cellWidget(row, ref_peak_col)
                if cell_widget:
                    dropdown = None
                    for child in cell_widget.children():
                        if isinstance(child, TableCellDropdown):
                            dropdown = child
                            break
                    
                    if dropdown:
                        # 更新可用/禁用状态
                        for i in range(dropdown.listWidget.count()):
                            item = dropdown.listWidget.item(i)
                            peak = item.data(Qt.UserRole)
                            if peak in self.selected_reference_peaks and self.selected_reference_peaks[peak] != row:
                                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
                                item.setData(Qt.UserRole + 1, False)
                            else:
                                item.setFlags(item.flags() | Qt.ItemIsEnabled)
                                item.setData(Qt.UserRole + 1, True)
        
        # 更新计数和按钮状态
        self.count_filled_reference_peaks()
        
        selected_count = len(selected_peaks)
        if selected_count > 0:
            # 按碳数排序显示选择的参考峰
            sorted_peaks = sorted(selected_peaks, key=lambda x: self.carbon_numbers.get(x, 0))
            QMessageBox.information(self, "自动选择完成", f"成功自动选择了 {selected_count} 个参考峰。\n\n{', '.join(sorted_peaks)}")
        else:
            QMessageBox.warning(self, "自动选择结果", "未能自动选择任何参考峰，请检查数据是否匹配。")

    def auto_mark_completed_with_loading(self):
        """自动执行标记完成操作，带加载效果"""
        print("🤖 开始自动执行碳数计算...")
        
        # 显示加载覆盖层
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_label.setText("正在自动计算碳数...")
        self.loading_overlay.setVisible(True)
        
        # 启动加载动画
        self.spinner_movie.start()
        
        # 延迟执行实际的计算，让用户看到加载效果
        QTimer.singleShot(1500, self.perform_mark_completed)
    
    def auto_complete_analysis(self):
        """自动完成完整的分析流程"""
        print("\n=== 开始自动完成分析流程 ===")
        
        # 显示加载指示器
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_label.setText("正在自动计算碳数和匹配化合物...")
        self.loading_overlay.setVisible(True)
        self.spinner_movie.start()
        
        # 延迟执行以确保UI更新
        QTimer.singleShot(500, self.perform_auto_complete_analysis)
    
    def perform_auto_complete_analysis(self):
        """执行自动完成分析的具体逻辑"""
        try:
            # 1. 自动标记完成（碳数计算）
            print("步骤1: 执行碳数自动计算...")
            self.perform_mark_completed()
            
            # 2. 延迟执行保留指数计算和化合物匹配
            print("步骤2: 准备执行保留指数计算和化合物匹配...")
            QTimer.singleShot(1000, self.auto_verification_and_matching)
            
        except Exception as e:
            print(f"Error during auto complete analysis: {e}")
            import traceback
            traceback.print_exc()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            QMessageBox.critical(self, "自动分析错误", f"自动分析过程中发生错误：{str(e)}")
    
    def auto_verification_and_matching(self):
        """自动执行核对完成和化合物匹配"""
        try:
            print("步骤3: 执行保留指数计算和化合物匹配...")
            
            # 调用共享计算方法
            library_data, reference_data = self.calculate_retention_indices()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            # 创建最终的按钮组合
            self.setup_final_buttons()
            
            print("✅ PONA分析已完成 - 参考峰自动选择、碳数自动计算、保留指数计算、化合物自动匹配")
            
        except Exception as e:
            print(f"Error during auto verification and matching: {e}")
            import traceback
            traceback.print_exc()
            
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            QMessageBox.critical(self, "自动分析错误", f"保留指数计算和化合物匹配过程中发生错误：{str(e)}")
    
    def setup_final_buttons(self):
        """设置最终的按钮组合"""
        # 清除现有按钮
        if hasattr(self, 'button_layout') and self.button_layout is not None:
            while self.button_layout.count():
                item = self.button_layout.takeAt(0)
                if item.widget():
                    widget = item.widget()
                    widget.setParent(None)
                    widget.deleteLater()
        
        # 重置按钮引用
        self.verify_btn = None
        self.readjust_btn = None
        self.reajust_btn = None
        self.complete_btn = None
        
        # 创建最终的按钮组合
        # 1. "重新调整"按钮
        self.reajust_btn = QPushButton("重新调整")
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

    def restore_dropdowns(self):
        """恢复下拉菜单以进行调整"""
        # 设置loading标记，防止重复操作
        self.is_loading_data = True
        
        # 显示加载覆盖层
        self.loading_overlay.setGeometry(self.rect())
        self.loading_overlay.raise_()
        self.loading_label.setText("正在重置数据...")
        self.loading_overlay.setVisible(True)
        
        # 启动加载动画
        self.spinner_movie.start()
        
        # 清空下拉菜单池
        self.dropdown_pool = []
        
        # 重置已创建标记
        self.cell_widgets_created.clear()
        
        # 重置已选择的参考峰记录
        self.selected_reference_peaks = {}
        
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1      # +1因为序号列
        carbon_col = df_columns_count + 2        # +2因为序号列
        retention_index_col = df_columns_count + 3  # +3因为序号列
        match_result_col = df_columns_count + 4     # +4因为序号列
        match_status_col = df_columns_count + 5     # +5因为序号列
        
        # 收集选中的参考峰
        for row in range(self.results_table.rowCount()):
            if row in self.stored_dropdown_selections:
                selection = self.stored_dropdown_selections[row]
                if selection['data'] is not None:
                    self.selected_reference_peaks[selection['data']] = row
        
        # 使用延时加载处理行，避免UI卡死
        # 将恢复过程分为多个步骤
        self.restore_batch_index = 0
        self.restore_total_rows = self.results_table.rowCount()
        self.restore_batch_size = 20  # 每批处理的行数
        
        # 启动批处理
        QTimer.singleShot(100, self.process_restore_batch)
    
    def process_restore_batch(self):
        """分批处理下拉菜单恢复"""
        if not hasattr(self, 'restore_batch_index') or self.restore_batch_index >= self.restore_total_rows:
            # 所有批次处理完成
            self.complete_restore_process()
            return
        
        df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
        ref_peak_col = df_columns_count + 1      # +1因为序号列
        carbon_col = df_columns_count + 2        # +2因为序号列
        retention_index_col = df_columns_count + 3  # +3因为序号列
        match_result_col = df_columns_count + 4     # +4因为序号列
        match_status_col = df_columns_count + 5     # +5因为序号列
        
        # 计算当前批次的范围
        batch_start = self.restore_batch_index
        batch_end = min(batch_start + self.restore_batch_size, self.restore_total_rows)
        
        # 处理当前批次的行
        for row in range(batch_start, batch_end):
            # 移除现有单元格内容
            self.results_table.takeItem(row, ref_peak_col)
            
            # 创建下拉菜单
            self.create_dropdown_for_cell(row, ref_peak_col)
            
            # 检查是否是参考峰行
            is_reference_peak = row in self.stored_dropdown_selections and self.stored_dropdown_selections[row]['data'] is not None
            
            # 处理碳数列：只有参考峰行保留原始碳数，其他行全部清空
            carbon_item = self.results_table.item(row, carbon_col)
            if carbon_item:
                if not is_reference_peak:
                    carbon_item.setText("")
            
            # 清除保留指数列
            retention_index_item = self.results_table.item(row, retention_index_col)
            if retention_index_item:
                retention_index_item.setText("")
            
            # 清除匹配结果列
            if self.results_table.cellWidget(row, match_result_col):
                self.results_table.removeCellWidget(row, match_result_col)
                
            empty_result = QTableWidgetItem("")
            empty_result.setTextAlignment(Qt.AlignCenter)
            self.results_table.setItem(row, match_result_col, empty_result)
            
            # 清除匹配状态列
            match_status_item = self.results_table.item(row, match_status_col)
            if match_status_item:
                match_status_item.setText("")
                match_status_item.setBackground(QBrush(QColor(0, 0, 0, 0)))  # 透明背景
        
        # 更新进度信息
        progress_percent = int((batch_end / self.restore_total_rows) * 100)
        self.loading_label.setText(f"正在重置数据... {progress_percent}%")
        
        # 更新批次索引
        self.restore_batch_index = batch_end
        
        # 处理下一批
        QTimer.singleShot(10, self.process_restore_batch)
    
    def complete_restore_process(self):
        """完成恢复处理过程"""
        # 清除现有按钮，重新创建完成按钮
        if hasattr(self, 'button_layout') and self.button_layout is not None:
            # 清除现有按钮
            while self.button_layout.count():
                item = self.button_layout.takeAt(0)
                if item.widget():
                    widget = item.widget()
                    widget.setParent(None)
                    widget.deleteLater()
            
            # 重置按钮引用
            self.verify_btn = None
            self.readjust_btn = None
            self.reajust_btn = None
            self.finished_btn = None
            self.view_results_btn = None
            self.generate_report_btn = None
            self.auto_select_btn = None
            self.debug_ref_lib_btn = None
            
            # 创建新的完成按钮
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
            
            # 添加到布局
            self.button_layout.addStretch()
            self.button_layout.addWidget(self.complete_btn)
            self.button_layout.addStretch()
        
        # 更新按钮状态
        self.count_filled_reference_peaks()
        self.update_complete_button_state()
        
        # 停止加载动画
        self.spinner_movie.stop()
        
        # 隐藏加载覆盖层
        self.loading_overlay.setVisible(False)
        
        # 清除 loading 标记
        self.is_loading_data = False
        
        # 清除批处理相关属性
        if hasattr(self, 'restore_batch_index'):
            delattr(self, 'restore_batch_index')
        if hasattr(self, 'restore_total_rows'):
            delattr(self, 'restore_total_rows')
        if hasattr(self, 'restore_batch_size'):
            delattr(self, 'restore_batch_size')

    def start_retention_calculation(self):
        """开始保留指数计算的第一步：加载库数据"""
        try:
            # 获取列索引（考虑序号列的偏移）
            df_columns_count = self.results_table.columnCount() - 6  # -6因为有6个额外列（包括序号列）
            self.ref_peak_col = df_columns_count + 1      # +1因为序号列
            self.carbon_col = df_columns_count + 2        # +2因为序号列
            self.retention_index_col = df_columns_count + 3  # +3因为序号列
            self.match_result_col = df_columns_count + 4     # +4因为序号列
            self.match_status_col = df_columns_count + 5     # +5因为序号列
            
            # 加载库数据
            self.library_data = []
            self.reference_data = []
            
            if hasattr(self, 'parent') and self.parent():
                parent_view = self.parent()
                if hasattr(parent_view, 'library_combo') and parent_view.library_combo.currentData is not None:
                    library_index = parent_view.library_combo.currentData
                    data_manager = DataManager()
                    library = data_manager.get_library(library_index)
                    
                    if library and library.get('file_path') and os.path.exists(library.get('file_path')):
                        self.load_library_data_with_progress(library)
                    else:
                        # 没有库数据时直接进入下一步
                        self.loading_label.setText("正在清除旧数据... 15%")
                        QTimer.singleShot(100, self.start_clearing_old_results)
                else:
                    # 没有库数据时直接进入下一步
                    self.loading_label.setText("正在清除旧数据... 15%")
                    QTimer.singleShot(100, self.start_clearing_old_results)
            else:
                # 没有库数据时直接进入下一步
                self.loading_label.setText("正在清除旧数据... 15%")
                QTimer.singleShot(100, self.start_clearing_old_results)
                
        except Exception as e:
            print(f"Error starting retention calculation: {e}")
            self.finish_retention_calculation_with_error(str(e))
    
    def load_library_data_with_progress(self, library):
        """分步加载库数据"""
        try:
            self.loading_label.setText("正在读取库文件... 10%")
            
            # 加载Excel文件
            library_excel_path = library.get('file_path')
            library_name = library.get('name')
            
            print(f"Loading library from: {library_excel_path}, sheet: {library_name}")
            
            # 读取与库同名的工作表
            import pandas as pd
            try:
                lib_df = pd.read_excel(library_excel_path, sheet_name=library_name)
                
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
                
                # 从当前结果表格中读取正构烷烃的参考数据
                # 遍历结果表格，查找"参考峰(正烷烃）"列中标记为正烷烃的数据
                for row in range(self.results_table.rowCount()):
                    # 获取参考峰列的值
                    ref_peak_cell = self.results_table.item(row, self.ref_peak_col)
                    if ref_peak_cell and ref_peak_cell.text() and ref_peak_cell.text() != "请选择...":
                        ref_peak_name = ref_peak_cell.text().strip()
                        
                        # 检查是否为正构烷烃并获取碳数
                        if ref_peak_name in self.carbon_numbers:
                            carbon_num = self.carbon_numbers[ref_peak_name]
                            
                            # 获取保留时间（使用调整后的保留时间）
                            rt_value = None
                            
                            # 查找并使用调整后的保留时间
                            for i in range(1, self.results_table.columnCount()):
                                header = self.results_table.horizontalHeaderItem(i).text()
                                if "调整保留时间" in header:
                                    rt_cell = self.results_table.item(row, i)
                                    if rt_cell and rt_cell.text():
                                        try:
                                            rt_value = float(rt_cell.text())
                                            break
                                        except (ValueError, TypeError):
                                            continue
                            
                            # 如果成功获取了保留时间，添加到参考数据
                            if rt_value is not None:
                                self.reference_data.append((carbon_num, rt_value))
                
                # 按保留时间排序参考数据
                self.reference_data.sort(key=lambda x: x[1])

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
                                # 尝试转换为浮点数，并检查是否为有效数值
                                kovats_value = float(row[kovats_index_col])
                                # 检查是否为NaN或无穷大
                                if math.isnan(kovats_value) or math.isinf(kovats_value):
                                    item['kovats_index'] = None
                                else:
                                    item['kovats_index'] = kovats_value
                            except (ValueError, TypeError):
                                item['kovats_index'] = None
                        else:
                            item['kovats_index'] = None
                            
                        if linear_index_col and pd.notna(row[linear_index_col]):
                            try:
                                # 尝试转换为浮点数，并检查是否为有效数值
                                linear_value = float(row[linear_index_col])
                                # 检查是否为NaN或无穷大
                                if math.isnan(linear_value) or math.isinf(linear_value):
                                    item['linear_index'] = None
                                else:
                                    item['linear_index'] = linear_value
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
                            self.library_data.append(item)
                            
                    except Exception as e:
                        print(f"Error processing library row: {e}")
                        continue
                
                print(f"Found {len(self.reference_data)} reference n-alkanes from library")
                print(f"Loaded {len(self.library_data)} compounds with retention indices for matching")
                
            except Exception as e:
                print(f"Error reading library sheet: {e}")
                import traceback
                traceback.print_exc()
                
            # 继续下一步
            self.loading_label.setText("正在清除旧数据... 15%")
            QTimer.singleShot(100, self.start_clearing_old_results)
            
        except Exception as e:
            print(f"Error loading library file: {e}")
            self.finish_retention_calculation_with_error(str(e))
    
    def start_clearing_old_results(self):
        """开始清除旧的匹配结果"""
        self.clear_batch_row = 0
        self.clear_batch_size = 25  # 每批清除25行
        
        self.loading_label.setText("正在清除旧数据... 15%")
        QTimer.singleShot(50, self.process_clearing_batch)
    
    def process_clearing_batch(self):
        """分批清除旧的匹配结果"""
        try:
            batch_end = min(self.clear_batch_row + self.clear_batch_size, self.retention_total_rows)
            
            # 更新进度显示
            base_progress = 15
            step_progress = int((self.clear_batch_row / max(self.retention_total_rows, 1)) * 10)  # 清除占10%
            progress_percent = base_progress + step_progress
            self.loading_label.setText(f"正在清除旧数据... {progress_percent}%")
            
            # 处理当前批次
            for row in range(self.clear_batch_row, batch_end):
                # 清除当前匹配结果
                if self.results_table.cellWidget(row, self.match_result_col):
                    self.results_table.removeCellWidget(row, self.match_result_col)
                    
                # 清除当前匹配状态
                match_status_cell = self.results_table.item(row, self.match_status_col)
                if match_status_cell:
                    match_status_cell.setText("")
                    match_status_cell.setBackground(QBrush(QColor(0, 0, 0, 0)))  # 透明背景
            
            self.clear_batch_row = batch_end
            
            # 检查是否完成清除
            if self.clear_batch_row >= self.retention_total_rows:
                # 开始保留指数计算
                self.retention_calculation_row = 0
                self.loading_label.setText("正在计算保留指数... 25%")
                QTimer.singleShot(50, self.process_retention_index_batch)
            else:
                # 继续清除下一批
                QTimer.singleShot(20, self.process_clearing_batch)
                
        except Exception as e:
            print(f"Error clearing old results: {e}")
            self.finish_retention_calculation_with_error(str(e))
    
    def process_retention_index_batch(self):
        """分批处理保留指数计算"""
        try:
            batch_size = 20  # 每批处理20行
            batch_end = min(self.retention_calculation_row + batch_size, self.retention_total_rows)
            
            # 更新进度显示
            base_progress = 25
            step_progress = int((self.retention_calculation_row / max(self.retention_total_rows, 1)) * 35)  # 保留指数计算占35%
            progress_percent = base_progress + step_progress
            self.loading_label.setText(f"正在计算保留指数... {progress_percent}%")
            
            # 处理当前批次
            for row in range(self.retention_calculation_row, batch_end):
                # 获取参考峰信息
                ref_peak_item = self.results_table.item(row, self.ref_peak_col)
                is_reference_peak = ref_peak_item and ref_peak_item.text() and ref_peak_item.text() != "请选择..."
                
                # 重新计算保留指数
                if is_reference_peak:
                    # 对参考峰，保留指数=碳数*100
                    carbon_cell = self.results_table.item(row, self.carbon_col)
                    retention_index_cell = self.results_table.item(row, self.retention_index_col)
                    
                    if carbon_cell and carbon_cell.text() and retention_index_cell:
                        try:
                            carbon_number = int(carbon_cell.text())
                            retention_index = carbon_number * 100
                            retention_index_cell.setText(f"{retention_index:.3f}")
                        except (ValueError, TypeError):
                            retention_index_cell.setText("")
                else:
                    # 对于非参考峰，使用正常的计算方法
                    if self.reference_data and len(self.reference_data) >= 2:
                        self.update_retention_index_with_library(row, self.carbon_col, self.retention_index_col, self.reference_data)
                    else:
                        self.update_retention_index(row, self.carbon_col, self.retention_index_col)
            
            self.retention_calculation_row = batch_end
            
            # 检查是否完成保留指数计算
            if self.retention_calculation_row >= self.retention_total_rows:
                # 开始化合物匹配
                self.compound_matching_row = 0
                self.loading_label.setText("正在匹配化合物... 60%")
                QTimer.singleShot(50, self.process_compound_matching_batch)
            else:
                # 继续处理下一批
                QTimer.singleShot(30, self.process_retention_index_batch)
                
        except Exception as e:
            print(f"Error calculating retention indices: {e}")
            self.finish_retention_calculation_with_error(str(e))
    
    def process_compound_matching_batch(self):
        """分批处理化合物匹配"""
        try:
            batch_size = 15  # 每批处理15行（匹配计算较复杂）
            batch_end = min(self.compound_matching_row + batch_size, self.retention_total_rows)
            
            # 更新进度显示
            base_progress = 60
            step_progress = int((self.compound_matching_row / max(self.retention_total_rows, 1)) * 30)  # 化合物匹配占30%
            progress_percent = base_progress + step_progress
            self.loading_label.setText(f"正在匹配化合物... {progress_percent}%")
            
            # 处理当前批次
            for row in range(self.compound_matching_row, batch_end):
                # 获取参考峰信息
                ref_peak_item = self.results_table.item(row, self.ref_peak_col)
                is_reference_peak = ref_peak_item and ref_peak_item.text() and ref_peak_item.text() != "请选择..."
                
                # 对参考峰和非参考峰区别处理
                if is_reference_peak:
                    # 对于参考峰, 设置匹配状态为"参考峰"
                    match_status_cell = self.results_table.item(row, self.match_status_col)
                    if not match_status_cell:
                        match_status_cell = QTableWidgetItem("参考峰")
                        match_status_cell.setTextAlignment(Qt.AlignCenter)
                        self.results_table.setItem(row, self.match_status_col, match_status_cell)
                    else:
                        match_status_cell.setText("参考峰")
                    match_status_cell.setBackground(QBrush(QColor("#a7e9af")))  # 浅绿色背景

                    # 设置匹配结果为参考峰的值，且不可修改
                    text_item = QTableWidgetItem(ref_peak_item.text())
                    text_item.setTextAlignment(Qt.AlignCenter)
                    text_item.setFlags(text_item.flags() & ~Qt.ItemIsEditable)  # 不可编辑
                    self.results_table.setItem(row, self.match_result_col, text_item)
                else:
                    # 对于非参考峰，查找匹配项
                    if self.library_data:
                        self.find_matches(row, self.retention_index_col, self.match_result_col, self.match_status_col, self.library_data)
            
            self.compound_matching_row = batch_end
            
            # 检查是否完成化合物匹配
            if self.compound_matching_row >= self.retention_total_rows:
                # 完成所有计算
                self.loading_label.setText("正在完成... 95%")
                QTimer.singleShot(200, self.finish_retention_calculation)
            else:
                # 继续处理下一批
                QTimer.singleShot(40, self.process_compound_matching_batch)
                
        except Exception as e:
            print(f"Error matching compounds: {e}")
            self.finish_retention_calculation_with_error(str(e))
    
    def finish_retention_calculation(self):
        """完成保留指数计算和化合物匹配"""
        try:
            # 隐藏加载指示器
            self.spinner_movie.stop()
            self.loading_overlay.setVisible(False)
            
            # 根据操作类型显示相应的消息和设置按钮
            if hasattr(self, 'is_rematch_operation') and self.is_rematch_operation:
                # 重新匹配完成
                print("✅ 化合物重新匹配已完成")
                QMessageBox.information(self, "匹配完成", "化合物重新匹配完成！")
                # 重新匹配后不需要重新设置按钮，保持现有的按钮组合
            else:
                # 初次计算完成
                print("✅ PONA分析已完成 - 参考峰自动选择、碳数自动计算、保留指数计算、化合物自动匹配")
                QMessageBox.information(self, "计算完成", "保留指数计算和化合物匹配已完成！")
                # 创建最终的操作按钮组合
                self.setup_final_action_buttons()
            
            # 重置标志
            self.is_rematch_operation = False
            
        except Exception as e:
            print(f"Error finishing retention calculation: {e}")
            self.finish_retention_calculation_with_error(str(e))
    
    def finish_retention_calculation_with_error(self, error_message):
        """出错时的清理工作"""
        print(f"保留指数计算出错: {error_message}")
        
        # 隐藏加载指示器
        self.spinner_movie.stop()
        self.loading_overlay.setVisible(False)
        
        # 显示错误消息
        QMessageBox.critical(self, "计算错误", f"保留指数计算过程中发生错误：{error_message}")

