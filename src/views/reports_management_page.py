import os
import shutil
from datetime import datetime
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, 
                             QTableWidgetItem, QPushButton, QHeaderView, QLabel, 
                             QMessageBox, QFileDialog, QFrame)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont

from ..utils.constants import USER_DATA_DIR
from ..utils.file_utils import ensure_dir, read_json_file, write_json_file
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ReportsManagementPage(QWidget):
    """报告管理页面"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # 设置数据存储路径
        self.data_dir = os.path.join(USER_DATA_DIR, "reports")
        self.data_file = os.path.join(USER_DATA_DIR, "reports_data.json")
        self.reports = []
        
        # 确保目录存在
        ensure_dir(self.data_dir)
        
        # 初始化UI
        self.setup_ui()
        
        # 加载数据
        self.load_data()
        self.update_table()
    
    def setup_ui(self):
        """设置UI界面"""
        # 创建主布局
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)  # 与样品导入页面一致的边距
        layout.setSpacing(20)
        
        # 创建标题区域
        header_layout = QHBoxLayout()
        
        # 添加标题标签
        title_label = QLabel("添加测量报告记录：")
        title_label.setStyleSheet("color: #333333; font-size: 14px;")
        header_layout.addWidget(title_label)
        
        # 添加弹性空间，将按钮推到右边
        header_layout.addStretch()
        
        layout.addLayout(header_layout)
        
        # 创建表格
        self.setup_table()
        layout.addWidget(self.table)
    
    def setup_table(self):
        """设置表格"""
        self.table = QTableWidget()
        self.table.setColumnCount(7)  # 序号、样品、标准库、参考峰标准库、报告文件、生成时间、操作
        
        # 设置表头
        headers = ["序号", "样品", "标准库", "参考峰标准库", "报告", "生成时间", "操作"]
        self.table.setHorizontalHeaderLabels(headers)
        
        # 设置表格属性
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)  # 序号
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)  # 样品
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)  # 标准库
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)  # 参考峰标准库
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)  # 报告（自适应）
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Fixed)  # 生成时间
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.Fixed)  # 操作
        
        # 设置列宽
        self.table.setColumnWidth(0, 60)   # 序号列宽
        self.table.setColumnWidth(1, 120)  # 样品列宽
        self.table.setColumnWidth(2, 120)  # 标准库列宽
        self.table.setColumnWidth(3, 150)  # 参考峰标准库列宽
        self.table.setColumnWidth(5, 140)  # 生成时间列宽
        self.table.setColumnWidth(6, 180)  # 操作列宽
        
        # 移除网格线并设置基础行高
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(80)  # 设置基础行高
        self.table.verticalHeader().setVisible(False)  # 隐藏行号
        
        # 启用自动行高调整
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        
        # 设置选择行为
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        
        # 应用样式
        self.apply_styles()
        self.setup_scrollbars()
    
    def apply_styles(self):
        """应用CSS样式到表格和标题"""
        # 样式化水平标题（与样品导入页面一致）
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
        
        # 样式化表格，支持文本换行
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
                padding: 15px 12px;
                border-bottom: 1px solid #eeeeee;
                vertical-align: top;
                word-wrap: break-word;
                white-space: pre-wrap;
            }
            QTableWidget::item:selected {
                background-color: #f5f7fa;
                color: #333;
            }
        """)
        
        # 设置文本换行模式
        self.table.setWordWrap(True)
        
        # 设置整体背景（与样品导入页面一致）
        self.setStyleSheet("background-color: #f5f7fa;")
    
    def setup_scrollbars(self):
        """配置滚动条的行为和外观（与样品导入页面一致）"""
        # 确保滚动条不延伸到标题
        self.table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)

        # 调整垂直滚动条位置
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

        # 样式化水平滚动条以匹配垂直滚动条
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
    
    def load_data(self):
        """加载报告数据"""
        try:
            if os.path.exists(self.data_file):
                self.reports = read_json_file(self.data_file, default=[])
                if self.reports is None:
                    self.reports = []
                logger.info(f"已加载 {len(self.reports)} 个报告记录")
        except Exception as e:
            logger.error(f"加载报告数据时出错: {e}")
            self.reports = []
    
    def save_data(self):
        """保存报告数据"""
        try:
            return write_json_file(self.data_file, self.reports, indent=4)
        except Exception as e:
            logger.error(f"保存报告数据时出错: {e}")
            return False
    
    def add_report_record(self, sample_name, library_name, reference_library_name, 
                         report_files, timestamp=None):
        """添加报告记录
        
        Args:
            sample_name: 样品名称
            library_name: 标准库名称
            reference_library_name: 参考峰标准库名称
            report_files: 报告文件路径列表
            timestamp: 生成时间戳，如果为None则使用当前时间
        """
        logger.info(f"开始添加报告记录: 样品={sample_name}, 标准库={library_name}, 参考峰库={reference_library_name}, 文件数={len(report_files)}")
        
        if timestamp is None:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 提取报告文件名
        report_names = []
        for file_path in report_files:
            logger.info(f"检查报告文件: {file_path}")
            if os.path.exists(file_path):
                report_names.append(os.path.basename(file_path))
                logger.info(f"文件存在，添加文件名: {os.path.basename(file_path)}")
            else:
                logger.warning(f"报告文件不存在: {file_path}")
        
        # 创建报告记录
        report_record = {
            "sample_name": sample_name,
            "library_name": library_name,
            "reference_library_name": reference_library_name,
            "report_files": report_files,  # 完整路径
            "report_names": report_names,  # 文件名
            "timestamp": timestamp
        }
        
        logger.info(f"创建报告记录: {report_record}")
        
        # 添加到列表开头（最新的在前面）
        self.reports.insert(0, report_record)
        logger.info(f"添加报告记录到列表，当前总数: {len(self.reports)}")
        
        # 保存数据
        save_result = self.save_data()
        logger.info(f"保存数据结果: {save_result}")
        
        # 更新表格
        logger.info("开始更新表格")
        self.update_table()
        logger.info("表格更新完成")
        
        logger.info(f"添加报告记录完成: {sample_name} - {len(report_files)} 个文件")
    
    def update_table(self):
        """更新表格显示"""
        self.table.setRowCount(len(self.reports))
        
        for row, report in enumerate(self.reports):
            # 序号（从1开始）
            id_item = QTableWidgetItem(str(row + 1))
            id_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            id_item.setFlags(id_item.flags() & ~Qt.ItemIsEditable)
            font = id_item.font()
            font.setBold(True)
            id_item.setFont(font)
            self.table.setItem(row, 0, id_item)
            
            # 样品
            sample_name = report.get("sample_name", "未知")
            sample_item = QTableWidgetItem(sample_name)
            sample_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            sample_item.setFlags(sample_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 1, sample_item)
            
            # 标准库
            library_name = report.get("library_name", "未知")
            library_item = QTableWidgetItem(library_name)
            library_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            library_item.setFlags(library_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 2, library_item)
            
            # 参考峰标准库
            ref_library_name = report.get("reference_library_name", "未知")
            ref_library_item = QTableWidgetItem(ref_library_name)
            ref_library_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            ref_library_item.setFlags(ref_library_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 3, ref_library_item)
            
            # 报告文件
            report_names = report.get("report_names", [])
            if report_names:
                # 显示报告文件名列表，使用数字编号，每行一个文件
                report_lines = []
                for i, name in enumerate(report_names, 1):
                    report_lines.append(f"{i}. {name}")
                report_text = "\n".join(report_lines)
            else:
                report_text = "无报告文件"
            report_item = QTableWidgetItem(report_text)
            report_item.setTextAlignment(Qt.AlignLeft | Qt.AlignTop)  # 左对齐，顶部对齐，便于多行显示
            report_item.setFlags(report_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 4, report_item)
            
            # 生成时间
            timestamp = report.get("timestamp", "未知")
            timestamp_item = QTableWidgetItem(timestamp)
            timestamp_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            timestamp_item.setFlags(timestamp_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 5, timestamp_item)
            
            # 操作按钮
            self.setup_action_buttons(row)
    
    def setup_action_buttons(self, row):
        """设置操作按钮（匹配样品导入页面样式）"""
        # 操作按钮
        operation_cell = QWidget()
        operation_cell.setFixedWidth(180)
        # 移除固定高度，让容器自适应行高
        
        # 创建水平布局
        layout = QHBoxLayout(operation_cell)
        layout.setContentsMargins(15, 10, 15, 10)  # 调整上下边距
        layout.setSpacing(15)
        layout.setAlignment(Qt.AlignVCenter)  # 垂直居中
        
        # 创建按钮
        download_btn = QPushButton("下载")
        download_btn.setFixedSize(70, 32)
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
        
        # 添加按钮到布局
        layout.addWidget(download_btn)
        layout.addWidget(delete_btn)
        layout.addStretch()
        
        # 连接按钮信号
        download_btn.clicked.connect(lambda: self.download_reports(row))
        delete_btn.clicked.connect(lambda: self.delete_report(row))
        
        self.table.setCellWidget(row, 6, operation_cell)
    
    def download_reports(self, row):
        """下载报告文件"""
        if row >= len(self.reports):
            QMessageBox.warning(self, "错误", "报告记录不存在")
            return
        
        report = self.reports[row]
        report_files = report.get("report_files", [])
        
        if not report_files:
            QMessageBox.warning(self, "错误", "没有可下载的报告文件")
            return
        
        # 选择下载目录
        download_dir = QFileDialog.getExistingDirectory(
            self, "选择下载目录", 
            os.path.expanduser("~/Downloads")
        )
        
        if not download_dir:
            return
        
        success_count = 0
        error_files = []
        
        # 复制所有报告文件到选择的目录
        for file_path in report_files:
            if os.path.exists(file_path):
                try:
                    file_name = os.path.basename(file_path)
                    dest_path = os.path.join(download_dir, file_name)
                    
                    # 如果文件已存在，添加时间戳避免覆盖
                    if os.path.exists(dest_path):
                        name, ext = os.path.splitext(file_name)
                        timestamp = datetime.now().strftime("%H%M%S")
                        file_name = f"{name}_{timestamp}{ext}"
                        dest_path = os.path.join(download_dir, file_name)
                    
                    shutil.copy2(file_path, dest_path)
                    success_count += 1
                    logger.info(f"已下载: {file_name}")
                    
                except Exception as e:
                    error_files.append(os.path.basename(file_path))
                    logger.error(f"下载文件失败 {file_path}: {e}")
            else:
                error_files.append(os.path.basename(file_path))
                logger.warning(f"文件不存在: {file_path}")
        
        # 显示结果
        if success_count > 0:
            message = f"成功下载 {success_count} 个文件到:\n{download_dir}"
            if error_files:
                message += f"\n\n以下文件下载失败:\n" + "\n".join(error_files)
            QMessageBox.information(self, "下载完成", message)
        else:
            QMessageBox.warning(self, "下载失败", "没有成功下载任何文件")
    
    def delete_report(self, row):
        """删除报告记录和相关文件"""
        if row >= len(self.reports):
            QMessageBox.warning(self, "错误", "报告记录不存在")
            return
        
        report = self.reports[row]
        sample_name = report.get("sample_name", "未知")
        report_files = report.get("report_files", [])
        
        # 统计文件信息
        existing_files = []
        missing_files = []
        for file_path in report_files:
            if os.path.exists(file_path):
                existing_files.append(file_path)
            else:
                missing_files.append(file_path)
        
        # 构建确认删除的消息
        message = f"确定要删除样品 '{sample_name}' 的报告记录和相关文件吗？\n\n"
        
        if existing_files:
            message += f"将删除 {len(existing_files)} 个报告文件：\n"
            for file_path in existing_files[:3]:  # 只显示前3个文件名
                message += f"• {os.path.basename(file_path)}\n"
            if len(existing_files) > 3:
                message += f"• ... 还有 {len(existing_files) - 3} 个文件\n"
        
        if missing_files:
            message += f"\n注意：{len(missing_files)} 个文件已不存在，只会删除记录。"
        
        message += "\n⚠️ 此操作不可撤销！"
        
        # 确认删除
        reply = QMessageBox.question(
            self, "确认删除", 
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # 删除实际文件
            deleted_files = []
            failed_files = []
            
            for file_path in existing_files:
                try:
                    os.remove(file_path)
                    deleted_files.append(os.path.basename(file_path))
                    logger.info(f"已删除文件: {file_path}")
                except Exception as e:
                    failed_files.append(os.path.basename(file_path))
                    logger.error(f"删除文件失败 {file_path}: {e}")
            
            # 删除记录
            del self.reports[row]
            self.save_data()
            self.update_table()
            
            # 显示删除结果
            result_message = f"已删除样品 '{sample_name}' 的报告记录"
            
            if deleted_files:
                result_message += f"\n\n成功删除 {len(deleted_files)} 个文件："
                for file_name in deleted_files[:5]:  # 显示前5个文件名
                    result_message += f"\n• {file_name}"
                if len(deleted_files) > 5:
                    result_message += f"\n• ... 还有 {len(deleted_files) - 5} 个文件"
            
            if failed_files:
                result_message += f"\n\n⚠️ {len(failed_files)} 个文件删除失败："
                for file_name in failed_files:
                    result_message += f"\n• {file_name}"
            
            if missing_files:
                result_message += f"\n\n📝 {len(missing_files)} 个文件已不存在，仅删除了记录"
            
            logger.info(f"已删除报告记录和文件: {sample_name}")
            QMessageBox.information(self, "删除完成", result_message)
    
    def get_report_count(self):
        """获取报告记录数量"""
        return len(self.reports)
    
    def clear_all_reports(self):
        """清空所有报告记录和相关文件（用于测试或重置）"""
        if not self.reports:
            QMessageBox.information(self, "提示", "没有报告记录需要清空")
            return
        
        # 统计所有文件
        all_files = []
        existing_files = []
        missing_files = []
        
        for report in self.reports:
            report_files = report.get("report_files", [])
            all_files.extend(report_files)
            for file_path in report_files:
                if os.path.exists(file_path):
                    existing_files.append(file_path)
                else:
                    missing_files.append(file_path)
        
        # 构建确认消息
        message = f"确定要清空所有 {len(self.reports)} 个报告记录和相关文件吗？\n\n"
        
        if existing_files:
            message += f"将删除 {len(existing_files)} 个报告文件\n"
        
        if missing_files:
            message += f"注意：{len(missing_files)} 个文件已不存在，只会删除记录\n"
        
        message += "\n⚠️ 此操作不可撤销！"
        
        reply = QMessageBox.question(
            self, "确认清空", 
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            # 删除所有实际文件
            deleted_files = []
            failed_files = []
            
            for file_path in existing_files:
                try:
                    os.remove(file_path)
                    deleted_files.append(os.path.basename(file_path))
                    logger.info(f"已删除文件: {file_path}")
                except Exception as e:
                    failed_files.append(os.path.basename(file_path))
                    logger.error(f"删除文件失败 {file_path}: {e}")
            
            # 清空记录
            self.reports = []
            self.save_data()
            self.update_table()
            
            # 显示清空结果
            result_message = "已清空所有报告记录"
            
            if deleted_files:
                result_message += f"\n\n成功删除 {len(deleted_files)} 个文件"
            
            if failed_files:
                result_message += f"\n\n⚠️ {len(failed_files)} 个文件删除失败"
            
            if missing_files:
                result_message += f"\n\n📝 {len(missing_files)} 个文件已不存在，仅删除了记录"
            
            logger.info("已清空所有报告记录和文件")
            QMessageBox.information(self, "清空完成", result_message)
    
    def refresh_data(self):
        """强制刷新数据和界面"""
        logger.info("强制刷新报告管理页面数据")
        
        # 重新加载数据
        self.load_data()
        
        # 更新表格
        self.update_table()
        
        logger.info(f"刷新完成，当前报告数量: {len(self.reports)}") 