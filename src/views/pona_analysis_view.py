from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                           QComboBox, QLabel, QFrame, QLineEdit, QListWidget, QListWidgetItem, QApplication,
                           QDesktopWidget)
from PyQt5.QtCore import Qt, QPoint, pyqtSignal, QTimer, QRect
from src.models.sample_data import SampleData
from src.utils.data_manager import DataManager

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

class PONAAnalysisView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.sample_data = SampleData()
        self.data_manager = DataManager()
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

        main_layout.addLayout(dropdowns_layout)
        
        # Add analyze button right after the dropdowns with minimal spacing
        main_layout.addSpacing(30)  # Add a small fixed space instead of a stretch

        # Add analyze button
        self.analyze_btn = QPushButton("开始PONA分析")  # Changed to instance variable so we can access it
        self.analyze_btn.setFixedSize(200, 40)
        self.analyze_btn.setEnabled(False)  # Initially disabled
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

        # Create button container for center alignment
        btn_container = QWidget()
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.addStretch()
        btn_layout.addWidget(self.analyze_btn)
        btn_layout.addStretch()
        btn_container.setLayout(btn_layout)

        main_layout.addWidget(btn_container)
        
        # Add a stretch after the button to push everything up
        main_layout.addStretch(10)
        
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