"""
多报告生成管理器

该模块负责管理和协调三种PONA分析报告的生成：
1. PONA分析报告–单体分析报告
2. PONA分析报告–油品族组成和碳数分析报告
3. PONA分析报告–族类内各类化合物占比分析报告

统一管理报告生成流程，确保数据一致性和用户体验

@deprecated: 推荐使用 ReportGenerationCoordinator 替代
"""

import os
import pandas as pd
from datetime import datetime
from PyQt5.QtWidgets import QMessageBox, QProgressDialog, QFileDialog
from PyQt5.QtCore import QObject, pyqtSignal, QThread, QTimer
from .logger import get_logger
from .pona_report_generator import PONAReportGenerator
from .oil_composition_report_generator import OilCompositionReportGenerator
from .compound_ratio_report_generator import CompoundRatioReportGenerator
from .heteroatom_composition_report_generator import HeteroatomCompositionReportGenerator
from .report_generation_coordinator import ReportGenerationCoordinator
from .constants import USER_DATA_DIR
from .file_utils import ensure_dir

logger = get_logger(__name__)


class MultiReportGenerator(QObject):
    """多报告生成管理器"""

    # 信号定义
    progress_updated = pyqtSignal(int, str)  # 进度更新信号 (百分比, 状态信息)
    report_completed = pyqtSignal(object)  # 报告完成信号 (报告路径列表)
    error_occurred = pyqtSignal(str)  # 错误信号 (错误信息)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_sample_id = None
        self.analysis_results = None
        self.standard_library_data = None
        
        # 优先使用新的协调器架构
        self.coordinator = ReportGenerationCoordinator(self)
        
        # 保持向后兼容性 - 旧的报告生成器
        self.single_report_generator = PONAReportGenerator(self)
        self.composition_report_generator = OilCompositionReportGenerator(self)
        self.ratio_report_generator = CompoundRatioReportGenerator(self)
        self.heteroatom_composition_generator = HeteroatomCompositionReportGenerator(self)

    def set_current_sample_id(self, sample_id):
        """设置当前样品ID"""
        self.current_sample_id = sample_id
        logger.info(f"设置当前样品ID: {sample_id}")
        
        # 为协调器和旧报告生成器设置样品ID
        self.coordinator.set_current_sample_id(sample_id)
        self.single_report_generator.set_current_sample_id(sample_id)
        self.composition_report_generator.set_current_sample_id(sample_id)
        self.ratio_report_generator.set_current_sample_id(sample_id)
        self.heteroatom_composition_generator.set_current_sample_id(sample_id)

    def generate_all_reports(self, results_table, library_file_path, base_output_path=None):
        """
        生成所有三种报告
        
        Args:
            results_table: QTableWidget对象，包含分析结果
            library_file_path (str): 标准库文件路径
            base_output_path (str, optional): 基础输出路径，如果为None则使用默认的用户数据路径
            
        Returns:
            list: 生成的报告文件路径列表，失败时返回None
        """
        try:
            self.progress_updated.emit(0, "开始生成三份PONA分析报告...")

            # 如果没有指定基础输出路径，使用默认的用户数据路径的reports文件夹
            if base_output_path is None:
                # 确保reports目录存在
                reports_dir = os.path.join(USER_DATA_DIR, "reports")
                ensure_dir(reports_dir)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                base_output_path = os.path.join(reports_dir, f"PONA分析报告_{timestamp}")
            
            logger.info(f"报告将保存到: {base_output_path}")

            # 优先使用新的协调器架构
            try:
                logger.info("🚀 使用新的协调器架构生成报告")
                
                # 连接协调器的进度信号
                def forward_progress(percentage, message):
                    self.progress_updated.emit(percentage, message)
                
                self.coordinator.progress_updated.connect(forward_progress)
                
                # 第一步：处理数据
                self.progress_updated.emit(10, "正在处理分析数据...")
                if not self.coordinator.process_data(results_table, library_file_path):
                    raise ValueError("数据处理失败")
                
                # 第二步：生成所有报告
                generated_reports = self.coordinator.generate_all_reports(base_output_path)
                
                if generated_reports:
                    self.progress_updated.emit(100, "所有报告生成完成")
                    logger.info(f"成功生成 {len(generated_reports)} 份报告")
                    self.report_completed.emit(generated_reports)
                    return generated_reports
                else:
                    raise ValueError("协调器报告生成失败")
                    
            except Exception as coordinator_error:
                logger.warning(f"新架构生成失败，回退到旧架构: {coordinator_error}")
                
                # 回退到旧的架构
                logger.info("📦 回退到旧的报告生成架构")
                
                # 准备输出路径
                report_paths = {
                    'single': f"{base_output_path}_单体分析报告.docx",
                    'composition': f"{base_output_path}_油品族组成和碳数分析报告.docx", 
                    'ratio': f"{base_output_path}_族类内各类化合物占比分析报告.docx",
                    'heteroatom_composition': f"{base_output_path}_油品族组成和碳数分析报告（含杂原子族类）.docx"
                }

                # 第一步：处理数据（使用单体分析报告生成器的数据处理逻辑）
                self.progress_updated.emit(10, "正在处理分析数据...")
                
                # 加载标准库
                if not self.single_report_generator.load_standard_library(library_file_path):
                    raise ValueError("加载标准库失败")

                # 提取分析结果
                if not self.single_report_generator.extract_analysis_results(results_table):
                    raise ValueError("提取分析结果失败")

                # 从标准库匹配化合物信息
                if not self.single_report_generator.enrich_with_standard_library():
                    raise ValueError("标准库匹配失败")

                # 获取处理后的数据
                self.analysis_results = self.single_report_generator.analysis_results
                self.standard_library_data = self.single_report_generator.standard_library_data

                # 为其他报告生成器设置数据
                self.composition_report_generator.set_analysis_data(
                    self.analysis_results, self.standard_library_data
                )
                self.ratio_report_generator.set_analysis_data(
                    self.analysis_results, self.standard_library_data
                )
                self.heteroatom_composition_generator.set_analysis_data(
                    self.analysis_results, self.standard_library_data
                )

                generated_reports = []

                # 第二步：生成单体分析报告
                self.progress_updated.emit(30, "正在生成单体分析报告...")
                single_report_path = self.single_report_generator.generate_word_report(
                    report_paths['single'], emit_signal=False
                )
                if single_report_path:
                    generated_reports.append(single_report_path)
                    logger.info(f"单体分析报告生成成功: {single_report_path}")
                else:
                    logger.error("单体分析报告生成失败")

                # 第三步：生成油品族组成和碳数分析报告
                self.progress_updated.emit(60, "正在生成油品族组成和碳数分析报告...")
                composition_report_path = self.composition_report_generator.generate_word_report(
                    report_paths['composition']
                )
                if composition_report_path:
                    generated_reports.append(composition_report_path)
                    logger.info(f"油品族组成和碳数分析报告生成成功: {composition_report_path}")
                else:
                    logger.error("油品族组成和碳数分析报告生成失败")

                # 第四步：生成族类内各类化合物占比分析报告
                self.progress_updated.emit(75, "正在生成族类内各类化合物占比分析报告...")
                ratio_report_path = self.ratio_report_generator.generate_word_report(
                    report_paths['ratio']
                )
                if ratio_report_path:
                    generated_reports.append(ratio_report_path)
                    logger.info(f"族类内各类化合物占比分析报告生成成功: {ratio_report_path}")
                else:
                    logger.error("族类内各类化合物占比分析报告生成失败")

                # 第五步：生成含杂原子族类的油品族组成和碳数分析报告
                self.progress_updated.emit(90, "正在生成含杂原子族类的油品族组成和碳数分析报告...")
                heteroatom_composition_path = self.heteroatom_composition_generator.generate_word_report(
                    report_paths['heteroatom_composition']
                )
                if heteroatom_composition_path:
                    generated_reports.append(heteroatom_composition_path)
                    logger.info(f"含杂原子族类的油品族组成和碳数分析报告生成成功: {heteroatom_composition_path}")
                else:
                    logger.error("含杂原子族类的油品族组成和碳数分析报告生成失败")

                # 完成
                self.progress_updated.emit(100, "所有报告生成完成")
                
                # 清理临时PNG文件
                self._cleanup_temporary_png_files()
                
                if generated_reports:
                    logger.info(f"成功生成 {len(generated_reports)} 份报告")
                    self.report_completed.emit(generated_reports)
                    return generated_reports
                else:
                    raise ValueError("所有报告生成都失败了")

        except Exception as e:
            error_msg = f"生成报告过程中发生错误: {str(e)}"
            logger.error(error_msg)
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            self.error_occurred.emit(error_msg)
            return None

    def generate_single_report_with_debug(self, results_table, library_file_path, output_path=None):
        """
        生成单体分析报告（包含Word报告和Excel调试文件）
        
        Args:
            results_table: QTableWidget对象，包含分析结果
            library_file_path (str): 标准库文件路径
            output_path (str, optional): Word报告输出路径
            
        Returns:
            tuple: (Word报告路径, Excel调试文件路径)，失败时返回(None, None)
        """
        try:
            self.progress_updated.emit(0, "开始生成单体分析报告（包含调试文件）...")
            
            # 设置样品ID
            if self.current_sample_id is not None:
                self.single_report_generator.set_current_sample_id(self.current_sample_id)
            
            # 连接进度信号
            def update_progress(percentage, message):
                self.progress_updated.emit(percentage, message)
            
            self.single_report_generator.progress_updated.connect(update_progress)
            
            # 生成报告
            result = self.single_report_generator.generate_report_from_table_with_debug(
                results_table, library_file_path, output_path
            )
            
            if result and isinstance(result, tuple) and len(result) == 2:
                word_path, excel_path = result
                logger.info(f"单体分析报告生成成功: Word={word_path}, Excel={excel_path}")
                self.report_completed.emit(result)
                return result
            else:
                raise ValueError("单体分析报告生成失败")

        except Exception as e:
            error_msg = f"生成单体分析报告失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return None, None

    def get_report_status_summary(self):
        """获取报告生成状态摘要"""
        if self.analysis_results is None:
            return "未加载数据"
        
        total_compounds = len(self.analysis_results)
        
        # 统计匹配状态
        status_summary = f"已加载 {total_compounds} 个化合物"
        
        if '匹配状态' in self.analysis_results.columns:
            status_counts = self.analysis_results['匹配状态'].value_counts()
            successful_matches = status_counts.get('匹配成功', 0) + status_counts.get('匹配完成', 0)
            match_rate = (successful_matches / total_compounds * 100) if total_compounds > 0 else 0
            status_summary += f"，成功匹配 {successful_matches} 个（{match_rate:.1f}%）"
        
        return status_summary 
    
    def _cleanup_temporary_png_files(self):
        """清理临时PNG文件"""
        try:
            png_files_deleted = []
            
            # 清理各个报告生成器可能生成的PNG文件
            generators = [
                self.single_report_generator,
                self.composition_report_generator,
                self.ratio_report_generator,
                self.heteroatom_composition_generator
            ]
            
            for generator in generators:
                # 检查是否有_shared_chart_path属性
                if hasattr(generator, '_shared_chart_path') and generator._shared_chart_path:
                    chart_path = generator._shared_chart_path
                    if os.path.exists(chart_path):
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
            
            if png_files_deleted:
                logger.info(f"PNG文件清理完成，共删除 {len(png_files_deleted)} 个文件: {', '.join(png_files_deleted)}")
            else:
                logger.info("没有找到需要清理的PNG文件")
                
        except Exception as e:
            logger.error(f"清理PNG文件时发生错误: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}") 