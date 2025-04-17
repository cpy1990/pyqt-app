from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                           QTableWidget, QTableWidgetItem, QHeaderView, QLabel)
from PyQt5.QtCore import Qt

class PONAAnalysisView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        # Create main layout
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(20)

        # Create two table sections
        left_section = self.create_table_section("选择样品", "下拉列表，展示样品名+导入时间")
        right_section = self.create_table_section("选择标准库", "下拉列表，展示所有标准库名")

        # Create horizontal layout for tables
        tables_layout = QHBoxLayout()
        tables_layout.setSpacing(20)
        tables_layout.addWidget(left_section)
        tables_layout.addWidget(right_section)

        main_layout.addLayout(tables_layout)

        # Add analyze button
        analyze_btn = QPushButton("开始PONA分析")
        analyze_btn.setFixedSize(200, 40)
        analyze_btn.setStyleSheet("""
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

        # Create button container for center alignment
        btn_container = QWidget()
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(analyze_btn)
        btn_layout.addStretch()
        btn_container.setLayout(btn_layout)

        main_layout.addWidget(btn_container)
        
        # Set widget background color
        self.setStyleSheet("""
            QWidget {
                background-color: #f5f7fa;
            }
        """)
        
        self.setLayout(main_layout)

    def create_table_section(self, title, description):
        section = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Add title
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            QLabel {
                color: #333333;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        layout.addWidget(title_label)

        # Add description
        desc_label = QLabel(description)
        desc_label.setStyleSheet("""
            QLabel {
                color: #666666;
                font-size: 13px;
            }
        """)
        layout.addWidget(desc_label)

        # Add table
        table = QTableWidget()
        table.setStyleSheet("""
            QTableWidget {
                border: none;
                background-color: white;
                gridline-color: transparent;
            }
            QTableWidget::item {
                padding: 12px;
                border-bottom: 1px solid #eeeeee;
            }
        """)

        # Configure table
        table.horizontalHeader().setVisible(False)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setColumnCount(1)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)

        layout.addWidget(table)
        section.setLayout(layout)
        return section 