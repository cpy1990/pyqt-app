"""
报告生成协调器 - 统一管理数据处理和报告生成流程

该模块负责协调数据处理器和各种报告生成器，提供统一的报告生成接口：
1. 统一的数据处理流程
2. 多种报告生成器的协调
3. 错误处理和进度管理
4. 缓存和性能优化（图表共享、数据共享）

设计原则：
- 单一入口：提供统一的报告生成接口
- 数据一致性：确保所有报告生成器使用相同的处理后数据
- 性能优化：缓存数据处理结果和图表，避免重复计算
- 错误隔离：各个报告生成器的错误不互相影响
"""

import os
from datetime import datetime
from PyQt5.QtCore import QObject, pyqtSignal
from .logger import get_logger
from .data_processor import PONADataProcessor
from .oil_composition_report_generator import OilCompositionReportGenerator
from .pona_report_generator import PONAReportGenerator
from .compound_ratio_report_generator import CompoundRatioReportGenerator
from .heteroatom_composition_report_generator import HeteroatomCompositionReportGenerator
from .constants import USER_DATA_DIR

logger = get_logger(__name__)


class ReportGenerationCoordinator(QObject):
    """报告生成协调器"""

    # 信号定义
    progress_updated = pyqtSignal(int, str)  # 进度更新信号 (百分比, 状态信息)
    data_processing_completed = pyqtSignal()  # 数据处理完成信号
    report_completed = pyqtSignal(str, str)  # 报告完成信号 (报告类型, 文件路径)
    error_occurred = pyqtSignal(str)  # 错误信号 (错误信息)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data_processor = PONADataProcessor(self)
        self.oil_composition_generator = OilCompositionReportGenerator(self)
        self.pona_generator = PONAReportGenerator(self)
        self.compound_ratio_generator = CompoundRatioReportGenerator(self)
        self.heteroatom_composition_generator = HeteroatomCompositionReportGenerator(self)
        
        # 数据状态
        self.is_data_processed = False
        self.current_sample_id = None
        
        # 缓存机制
        self.shared_chart_path = None  # 共享的图表文件路径
        self.chart_generated = False   # 图表是否已生成
        
        # 连接信号
        self._connect_signals()

    def _connect_signals(self):
        """连接内部信号"""
        # 数据处理器信号
        self.data_processor.progress_updated.connect(self.progress_updated)
        self.data_processor.processing_completed.connect(self._on_data_processing_completed)
        self.data_processor.error_occurred.connect(self.error_occurred)
        
        # 报告生成器信号
        self.oil_composition_generator.progress_updated.connect(self.progress_updated)
        self.oil_composition_generator.report_completed.connect(
            lambda path: self.report_completed.emit("oil_composition", path)
        )
        self.oil_composition_generator.error_occurred.connect(self.error_occurred)
        
        self.pona_generator.progress_updated.connect(self.progress_updated)
        self.pona_generator.report_completed.connect(
            lambda result: self.report_completed.emit("pona", result if isinstance(result, str) else result[0])
        )
        self.pona_generator.error_occurred.connect(self.error_occurred)
        
        self.compound_ratio_generator.progress_updated.connect(self.progress_updated)
        self.compound_ratio_generator.report_completed.connect(
            lambda path: self.report_completed.emit("compound_ratio", path)
        )
        self.compound_ratio_generator.error_occurred.connect(self.error_occurred)
        
        self.heteroatom_composition_generator.progress_updated.connect(self.progress_updated)
        self.heteroatom_composition_generator.report_completed.connect(
            lambda path: self.report_completed.emit("heteroatom_composition", path)
        )
        self.heteroatom_composition_generator.error_occurred.connect(self.error_occurred)

    def set_current_sample_id(self, sample_id):
        """设置当前样品ID"""
        self.current_sample_id = sample_id
        # 将样品ID传递给所有报告生成器
        self.oil_composition_generator.set_current_sample_id(sample_id)
        self.pona_generator.set_current_sample_id(sample_id)
        self.compound_ratio_generator.set_current_sample_id(sample_id)
        self.heteroatom_composition_generator.set_current_sample_id(sample_id)
        logger.info(f"协调器设置当前样品ID: {sample_id}")

    def process_data(self, results_table, library_file_path):
        """
        处理数据：从表格提取数据并进行标准库匹配和计算
        
        Args:
            results_table: QTableWidget对象，包含分析结果
            library_file_path (str): 标准库文件路径
            
        Returns:
            bool: 是否成功处理
        """
        try:
            self.progress_updated.emit(0, "开始数据处理流程...")
            
            # 标记数据未处理状态和清理图表缓存
            self.is_data_processed = False
            self.chart_generated = False
            self.shared_chart_path = None
            
            # 步骤1: 加载标准库
            logger.info("步骤1: 加载标准库")
            if not self.data_processor.load_standard_library(library_file_path):
                return False
            
            # 步骤2: 提取分析结果
            logger.info("步骤2: 提取分析结果")
            if not self.data_processor.extract_analysis_results(results_table):
                return False
            
            # 步骤3: 处理数据（匹配标准库+计算增强列）
            logger.info("步骤3: 处理数据")
            if not self.data_processor.process_data():
                return False
            
            return True
            
        except Exception as e:
            error_msg = f"数据处理流程失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def _on_data_processing_completed(self):
        """数据处理完成回调"""
        try:
            # 标记数据已处理
            self.is_data_processed = True
            
            # 将处理后的数据设置到所有报告生成器
            self.oil_composition_generator.set_data_processor(self.data_processor)
            self.pona_generator.set_data_processor(self.data_processor)
            self.compound_ratio_generator.set_data_processor(self.data_processor)
            self.heteroatom_composition_generator.set_data_processor(self.data_processor)
            
            logger.info("数据处理完成，已设置到所有报告生成器")
            self.data_processing_completed.emit()
            
        except Exception as e:
            error_msg = f"数据处理完成后设置失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)

    def _ensure_chart_generated(self, output_dir=None):
        """
        确保图表已生成（只生成一次）
        
        Args:
            output_dir (str, optional): 图表输出目录
            
        Returns:
            str: 图表文件路径，失败时返回None
        """
        try:
            if self.chart_generated and self.shared_chart_path and os.path.exists(self.shared_chart_path):
                logger.info(f"使用缓存的图表: {self.shared_chart_path}")
                return self.shared_chart_path
            
            logger.info("🎨 开始生成共享PONA图表...")
            
            # 使用第一个报告生成器生成图表
            if not self.is_data_processed:
                logger.warning("数据尚未处理，无法生成图表")
                return None
            
            # 确定输出目录
            if output_dir is None:
                output_dir = "resources"  # 默认输出到resources目录
            
            # 生成图表
            chart_path = self.pona_generator._generate_pona_chart(output_dir)
            
            if chart_path and os.path.exists(chart_path):
                self.shared_chart_path = chart_path
                self.chart_generated = True
                logger.info(f"✅ 共享图表生成成功: {chart_path}")
                return chart_path
            else:
                logger.error("❌ 图表生成失败")
                return None
                
        except Exception as e:
            logger.error(f"生成共享图表失败: {str(e)}")
            return None

    def generate_oil_composition_report(self, output_path=None):
        """
        生成油品族组成和碳数分析报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            bool: 是否成功开始生成
        """
        try:
            if not self.is_data_processed:
                self.error_occurred.emit("数据尚未处理，请先完成数据处理")
                return False
            
            logger.info("开始生成油品族组成和碳数分析报告")
            
            # 确保图表已生成
            chart_output_dir = os.path.dirname(output_path) if output_path else None
            chart_path = self._ensure_chart_generated(chart_output_dir)
            
            # 生成报告，并传递共享图表路径
            self.oil_composition_generator._shared_chart_path = chart_path
            self.oil_composition_generator.generate_word_report(output_path)
            return True
            
        except Exception as e:
            error_msg = f"启动油品族组成报告生成失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def generate_pona_excel_report(self, output_path=None):
        """
        生成PONA Excel报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            bool: 是否成功开始生成
        """
        try:
            if not self.is_data_processed:
                self.error_occurred.emit("数据尚未处理，请先完成数据处理")
                return False
            
            logger.info("开始生成PONA Excel报告")
            self.pona_generator.generate_excel_report(output_path)
            return True
            
        except Exception as e:
            error_msg = f"启动PONA Excel报告生成失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def generate_pona_word_report(self, output_path=None):
        """
        生成PONA Word报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            bool: 是否成功开始生成
        """
        try:
            if not self.is_data_processed:
                self.error_occurred.emit("数据尚未处理，请先完成数据处理")
                return False
            
            logger.info("开始生成PONA Word报告")
            
            # 确保图表已生成
            chart_output_dir = os.path.dirname(output_path) if output_path else None
            chart_path = self._ensure_chart_generated(chart_output_dir)
            
            # 生成报告，并传递共享图表路径
            self.pona_generator._shared_chart_path = chart_path
            self.pona_generator.generate_word_report(output_path)
            return True
            
        except Exception as e:
            error_msg = f"启动PONA Word报告生成失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def generate_compound_ratio_report(self, output_path=None):
        """
        生成族类内各类化合物占比分析报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            bool: 是否成功开始生成
        """
        try:
            if not self.is_data_processed:
                self.error_occurred.emit("数据尚未处理，请先完成数据处理")
                return False
            
            logger.info("开始生成族类内各类化合物占比分析报告")
            
            # 确保图表已生成
            chart_output_dir = os.path.dirname(output_path) if output_path else None
            chart_path = self._ensure_chart_generated(chart_output_dir)
            
            # 生成报告，并传递共享图表路径
            self.compound_ratio_generator._shared_chart_path = chart_path
            self.compound_ratio_generator.generate_word_report(output_path)
            return True
            
        except Exception as e:
            error_msg = f"启动族类内各类化合物占比报告生成失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def generate_heteroatom_composition_report(self, output_path=None):
        """
        生成含杂原子族类的油品族组成和碳数分析报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            bool: 是否成功开始生成
        """
        try:
            if not self.is_data_processed:
                self.error_occurred.emit("数据尚未处理，请先完成数据处理")
                return False
            
            logger.info("开始生成含杂原子族类的油品族组成和碳数分析报告")
            
            # 确保图表已生成
            chart_output_dir = os.path.dirname(output_path) if output_path else None
            chart_path = self._ensure_chart_generated(chart_output_dir)
            
            # 生成报告，并传递共享图表路径
            self.heteroatom_composition_generator._shared_chart_path = chart_path
            self.heteroatom_composition_generator.generate_word_report(output_path)
            return True
            
        except Exception as e:
            error_msg = f"启动含杂原子族类报告生成失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def generate_all_reports(self, base_output_path=None):
        """
        生成所有类型的报告（优化版：共享图表和数据）
        
        Args:
            base_output_path (str, optional): 基础输出路径前缀
            
        Returns:
            list: 成功生成的报告文件路径列表，失败时返回None
        """
        try:
            if not self.is_data_processed:
                self.error_occurred.emit("数据尚未处理，请先完成数据处理")
                return None
            
            # 如果没有提供基础路径，使用默认路径
            if base_output_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                base_output_path = f"PONA分析报告_{timestamp}"
            
            # 生成各种报告
            logger.info("开始生成所有报告")
            generated_reports = []
            
            # 预先生成共享图表（只生成一次）
            chart_output_dir = os.path.dirname(base_output_path) or "."
            shared_chart_path = self._ensure_chart_generated(chart_output_dir)
            
            # 为所有报告生成器设置共享图表路径
            if shared_chart_path:
                self.pona_generator._shared_chart_path = shared_chart_path
                self.oil_composition_generator._shared_chart_path = shared_chart_path
                self.compound_ratio_generator._shared_chart_path = shared_chart_path
                self.heteroatom_composition_generator._shared_chart_path = shared_chart_path
                logger.info(f"🔗 已为所有报告生成器设置共享图表: {shared_chart_path}")
            
            # 1. 单体分析报告（Word报告）
            try:
                self.progress_updated.emit(30, "正在生成PONA单体分析报告...")
                pona_word_path = f"{base_output_path}_单体分析报告.docx"
                result = self.pona_generator.generate_word_report(pona_word_path, emit_signal=False)
                if result:
                    generated_reports.append(result)
                    logger.info(f"PONA单体分析报告生成成功: {result}")
                else:
                    logger.error("PONA单体分析报告生成失败")
            except Exception as e:
                logger.error(f"生成PONA单体分析报告失败: {str(e)}")
            
            # 2. 油品族组成和碳数分析报告
            try:
                self.progress_updated.emit(60, "正在生成油品族组成和碳数分析报告...")
                oil_composition_path = f"{base_output_path}_油品族组成和碳数分析报告.docx"
                result = self.oil_composition_generator.generate_word_report(oil_composition_path)
                if result:
                    generated_reports.append(result)
                    logger.info(f"油品族组成和碳数分析报告生成成功: {result}")
                else:
                    logger.error("油品族组成和碳数分析报告生成失败")
            except Exception as e:
                logger.error(f"生成油品族组成和碳数分析报告失败: {str(e)}")
            
            # 3. 族类内各类化合物占比分析报告
            try:
                self.progress_updated.emit(75, "正在生成族类内各类化合物占比分析报告...")
                compound_ratio_path = f"{base_output_path}_族类内各类化合物占比分析报告.docx"
                result = self.compound_ratio_generator.generate_word_report(compound_ratio_path)
                if result:
                    generated_reports.append(result)
                    logger.info(f"族类内各类化合物占比分析报告生成成功: {result}")
                else:
                    logger.error("族类内各类化合物占比分析报告生成失败")
            except Exception as e:
                logger.error(f"生成族类内各类化合物占比分析报告失败: {str(e)}")
            
            # 4. 含杂原子族类的油品族组成和碳数分析报告
            try:
                self.progress_updated.emit(90, "正在生成含杂原子族类的油品族组成和碳数分析报告...")
                heteroatom_composition_path = f"{base_output_path}_油品族组成和碳数分析报告（含杂原子族类）.docx"
                result = self.heteroatom_composition_generator.generate_word_report(heteroatom_composition_path)
                if result:
                    generated_reports.append(result)
                    logger.info(f"含杂原子族类的油品族组成和碳数分析报告生成成功: {result}")
                else:
                    logger.error("含杂原子族类的油品族组成和碳数分析报告生成失败")
            except Exception as e:
                logger.error(f"生成含杂原子族类的油品族组成和碳数分析报告失败: {str(e)}")
            
            self.progress_updated.emit(100, "所有报告生成完成")
            
            # 清理临时PNG文件
            self._cleanup_temporary_png_files()
            
            if generated_reports:
                logger.info(f"成功生成 {len(generated_reports)} 份报告（使用共享图表和数据）")
                return generated_reports
            else:
                logger.error("所有报告生成都失败了")
                return None
            
        except Exception as e:
            error_msg = f"批量生成报告失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def get_processing_metadata(self):
        """获取数据处理元数据"""
        if self.is_data_processed:
            return self.data_processor.get_processing_metadata()
        return {}

    def get_processed_data(self):
        """获取处理后的数据（用于调试）"""
        if self.is_data_processed:
            return self.data_processor.get_processed_results()
        return None

    def get_original_data(self):
        """获取原始数据（用于调试）"""
        if self.is_data_processed:
            return self.data_processor.get_original_results()
        return None

    def clear_data(self):
        """清理数据和状态"""
        self.is_data_processed = False
        self.chart_generated = False
        self.shared_chart_path = None
        self.data_processor = PONADataProcessor(self)
        # 重新连接信号
        self._connect_signals()
        logger.info("数据和状态已清理")

    def _cleanup_temporary_png_files(self):
        """清理临时PNG文件"""
        try:
            png_files_deleted = []
            
            # 清理共享图表文件
            if self.shared_chart_path and os.path.exists(self.shared_chart_path):
                try:
                    os.remove(self.shared_chart_path)
                    png_files_deleted.append(os.path.basename(self.shared_chart_path))
                    logger.info(f"已删除共享图表文件: {self.shared_chart_path}")
                except Exception as e:
                    logger.warning(f"删除共享图表文件失败 {self.shared_chart_path}: {e}")
            
            # 清理各个报告生成器可能生成的PNG文件
            generators = [
                self.pona_generator,
                self.oil_composition_generator, 
                self.compound_ratio_generator,
                self.heteroatom_composition_generator
            ]
            
            for generator in generators:
                # 检查是否有_shared_chart_path属性
                if hasattr(generator, '_shared_chart_path') and generator._shared_chart_path:
                    chart_path = generator._shared_chart_path
                    if os.path.exists(chart_path) and chart_path != self.shared_chart_path:
                        try:
                            os.remove(chart_path)
                            png_files_deleted.append(os.path.basename(chart_path))
                            logger.info(f"已删除报告生成器图表文件: {chart_path}")
                        except Exception as e:
                            logger.warning(f"删除报告生成器图表文件失败 {chart_path}: {e}")
            
            # 清理多个目录下的临时PNG文件
            search_dirs = [
                "resources",  # 项目resources目录
                os.path.join(USER_DATA_DIR, "reports"),  # 用户数据reports目录
                USER_DATA_DIR  # 用户数据根目录
            ]
            
            import glob
            # 匹配时间戳格式的PNG文件
            png_patterns = [
                "pona_chart_*.png",
                "composition_distribution_*.png", 
                "heteroatom_distribution_*.png",
                "heteroatom_composition_distribution_*.png"
            ]
            
            for search_dir in search_dirs:
                if os.path.exists(search_dir):
                    logger.info(f"正在清理目录: {search_dir}")
                    
                    for pattern in png_patterns:
                        pattern_path = os.path.join(search_dir, pattern)
                        matching_files = glob.glob(pattern_path)
                        
                        for file_path in matching_files:
                            try:
                                # 检查文件是否是最近生成的（1小时内）
                                file_mtime = os.path.getmtime(file_path)
                                current_time = datetime.now().timestamp()
                                if current_time - file_mtime <= 3600:  # 1小时内的文件
                                    os.remove(file_path)
                                    png_files_deleted.append(os.path.basename(file_path))
                                    logger.info(f"已删除临时PNG文件: {file_path}")
                                else:
                                    logger.info(f"跳过旧文件（超过1小时）: {file_path}")
                            except Exception as e:
                                logger.warning(f"删除临时PNG文件失败 {file_path}: {e}")
            
            # 重置图表状态
            self.chart_generated = False
            self.shared_chart_path = None
            
            if png_files_deleted:
                logger.info(f"PNG文件清理完成，共删除 {len(png_files_deleted)} 个文件: {', '.join(png_files_deleted)}")
            else:
                logger.info("没有找到需要清理的PNG文件")
                
        except Exception as e:
            logger.error(f"清理PNG文件时发生错误: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}") 