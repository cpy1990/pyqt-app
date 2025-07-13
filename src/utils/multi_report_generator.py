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
        """
        获取报告生成状态摘要
        
        Returns:
            dict: 包含各种报告状态信息的字典
        """
        summary = {
            'total_attempts': 4,  # 总共尝试生成的报告数量
            'successful': 0,
            'failed': 0,
            'report_details': []
        }
        
        # 这里可以根据实际需要扩展状态检查逻辑
        
        return summary

    def generate_selected_reports(self, results_table, library_file_path, selected_report_types, selected_formats, base_output_path=None):
        """
        生成用户选择的特定类型报告
        
        Args:
            results_table: QTableWidget对象，包含分析结果
            library_file_path (str): 标准库文件路径
            selected_report_types (list): 用户选择的报告类型列表 ['single', 'composition', 'ratio', 'heteroatom_composition']
            selected_formats (list): 用户选择的格式列表 ['docx', 'pdf']
            base_output_path (str, optional): 基础输出路径，如果为None则使用默认的用户数据路径
            
        Returns:
            list: 生成的报告文件路径列表，失败时返回None
        """
        try:
            if not selected_report_types:
                self.error_occurred.emit("未选择任何报告类型")
                return None
                
            logger.debug(f"📤 发射进度信号: 0% - 报告生成中...")  # 调试信息
            self.progress_updated.emit(0, "报告生成中...")

            # 如果没有指定基础输出路径，使用默认的用户数据路径的reports文件夹
            if base_output_path is None:
                # 确保reports目录存在
                reports_dir = os.path.join(USER_DATA_DIR, "reports")
                ensure_dir(reports_dir)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                base_output_path = os.path.join(reports_dir, f"PONA分析报告_{timestamp}")
            
            logger.info(f"选定的报告类型: {selected_report_types}")
            logger.info(f"报告将保存到: {base_output_path}")

            # 优先使用新的协调器架构
            try:
                logger.info("🚀 使用新的协调器架构生成选定的报告")
                
                # 连接协调器的进度信号
                def forward_progress(percentage, message):
                    logger.debug(f"📤 协调器发射进度信号: {percentage}% - 报告生成中...")  # 调试信息
                    self.progress_updated.emit(percentage, "报告生成中...")
                
                self.coordinator.progress_updated.connect(forward_progress)
                
                # 第一步：处理数据
                # 数据处理阶段细化进度
                for process_step in [("加载数据", 5), ("处理标准库", 10), ("匹配化合物", 15), ("计算属性", 20)]:
                    step_name, step_progress = process_step
                    logger.debug(f"📤 发射进度信号: {step_progress}% - 报告生成中... (新架构-{step_name})")  # 调试信息
                    self.progress_updated.emit(step_progress, "报告生成中...")
                    from PyQt5.QtWidgets import QApplication
                    QApplication.processEvents()
                
                if not self.coordinator.process_data(results_table, library_file_path):
                    raise ValueError("数据处理失败")
                
                # 第二步：生成选定的报告
                generated_reports = self._generate_selected_reports_with_coordinator(selected_report_types, selected_formats, base_output_path)
                
                if generated_reports:
                    self.progress_updated.emit(100, "报告生成中...")
                    logger.info(f"成功生成选定的 {len(generated_reports)} 份报告")
                    self.report_completed.emit(generated_reports)
                    return generated_reports
                else:
                    raise ValueError("协调器报告生成失败")
                    
            except Exception as coordinator_error:
                logger.warning(f"新架构生成失败，回退到旧架构: {coordinator_error}")
                
                # 回退到旧的架构
                logger.info("📦 回退到旧的报告生成架构")
                
                # 第一步：处理数据（使用单体分析报告生成器的数据处理逻辑）
                
                # 数据处理阶段细化进度
                data_steps = [
                    ("准备处理", 5),
                    ("加载标准库", 10), 
                    ("提取分析结果", 15),
                    ("匹配化合物信息", 20)
                ]
                
                for step_idx, (step_name, step_progress) in enumerate(data_steps):
                    logger.debug(f"📤 发射进度信号: {step_progress}% - 报告生成中... (旧架构-{step_name})")  # 调试信息
                    self.progress_updated.emit(step_progress, "报告生成中...")
                    from PyQt5.QtWidgets import QApplication
                    QApplication.processEvents()
                    
                    # 执行对应的处理步骤
                    if step_idx == 1:  # 加载标准库
                        if not self.single_report_generator.load_standard_library(library_file_path):
                            raise ValueError("加载标准库失败")
                    elif step_idx == 2:  # 提取分析结果
                        if not self.single_report_generator.extract_analysis_results(results_table):
                            raise ValueError("提取分析结果失败")
                    elif step_idx == 3:  # 匹配化合物信息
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

                # 第二步：根据选择生成对应的报告
                generated_reports = self._generate_selected_reports_legacy(selected_report_types, selected_formats, base_output_path)
                
                # 完成
                self.progress_updated.emit(100, "报告生成中...")
                
                # 清理临时PNG文件
                self._cleanup_temporary_png_files()
                
                if generated_reports:
                    logger.info(f"成功生成选定的 {len(generated_reports)} 份报告")
                    self.report_completed.emit(generated_reports)
                    return generated_reports
                else:
                    raise ValueError("选定的报告生成都失败了")

        except Exception as e:
            error_msg = f"生成选定报告过程中发生错误: {str(e)}"
            logger.error(error_msg)
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            self.error_occurred.emit(error_msg)
            return None

    def _generate_selected_reports_with_coordinator(self, selected_report_types, selected_formats, base_output_path):
        """使用协调器生成选定的报告"""
        generated_reports = []
        
        # 报告类型映射
        report_methods = {
            'single': lambda path: self.coordinator.generate_pona_word_report(path),
            'composition': lambda path: self.coordinator.generate_oil_composition_report(path), 
            'ratio': lambda path: self.coordinator.generate_compound_ratio_report(path),
            'heteroatom_composition': lambda path: self.coordinator.generate_heteroatom_composition_report(path)
        }
        
        report_names = {
            'single': '单体分析报告',
            'composition': '油品族组成和碳数分析报告',
            'ratio': '族类内各类化合物占比分析报告', 
            'heteroatom_composition': '油品族组成和碳数分析报告（含杂原子族类）'
        }
        
        # 计算进度步长
        step_size = 80 / len(selected_report_types)  # 80%用于生成报告，20%用于数据处理
        current_progress = 20  # 从20%开始
        
        for i, report_type in enumerate(selected_report_types):
            if report_type in report_methods:
                try:
                    # 报告开始进度
                    start_progress = int(current_progress + i * step_size)
                    end_progress = int(current_progress + (i + 1) * step_size)
                    
                    # 细化进度更新：每个报告生成分为4个阶段
                    stages = ["开始处理", "生成内容", "处理图表", "完成保存"]
                    stage_step = (end_progress - start_progress) / len(stages)
                    
                    for stage_idx, stage in enumerate(stages):
                        stage_progress = int(start_progress + stage_idx * stage_step)
                        logger.debug(f"📤 发射进度信号: {stage_progress}% - 报告生成中... (新架构-{stage})")  # 调试信息
                        self.progress_updated.emit(stage_progress, "报告生成中...")
                        
                        # 添加小延迟模拟处理过程
                        from PyQt5.QtCore import QTimer
                        from PyQt5.QtWidgets import QApplication
                        QApplication.processEvents()
                        
                        # 在开始阶段后生成报告
                        if stage_idx == 1:  # 在"生成内容"阶段执行实际生成
                            # 生成输出路径
                            docx_path = f"{base_output_path}_{report_names[report_type]}.docx"
                            
                            # 调用对应的生成方法
                            success = report_methods[report_type](docx_path)
                            
                            if success and os.path.exists(docx_path):
                                # 根据用户选择的格式处理文件
                                final_reports = self._process_report_formats(docx_path, selected_formats)
                                generated_reports.extend(final_reports)
                                logger.info(f"{report_names[report_type]}生成成功: {final_reports}")
                            else:
                                logger.error(f"{report_names[report_type]}生成失败")
                                break
                    
                    # 最终完成进度
                    logger.debug(f"📤 发射进度信号: {end_progress}% - 报告生成中... (新架构-完成)")  # 调试信息
                    self.progress_updated.emit(end_progress, "报告生成中...")
                    
                except Exception as e:
                    logger.error(f"生成{report_names[report_type]}失败: {str(e)}")
        
        return generated_reports

    def _process_report_formats(self, docx_path, selected_formats):
        """
        根据用户选择的格式处理报告文件
        
        Args:
            docx_path (str): 生成的 docx 文件路径
            selected_formats (list): 用户选择的格式列表 ['docx', 'pdf']
            
        Returns:
            list: 最终保留的报告文件路径列表
        """
        final_reports = []
        
        # 如果用户选择了 DOCX 格式
        if 'docx' in selected_formats:
            final_reports.append(docx_path)
        
        # 如果用户选择了 PDF 格式
        if 'pdf' in selected_formats:
            try:
                from utils.pdf_converter import convert_docx_to_pdf, check_conversion_capabilities
                
                # 检查转换能力
                capabilities = check_conversion_capabilities()
                available_methods = [method for method, available in capabilities.items() if available]
                
                if not available_methods:
                    error_msg = ("没有可用的PDF转换工具。\n\n"
                                "请安装以下工具之一：\n"
                                "1. LibreOffice（推荐）: https://www.libreoffice.org/download/\n"
                                "2. LaTeX引擎（如MiKTeX、TeX Live）用于pypandoc\n\n"
                                "详细安装指南请参考 README.md 文件中的 PDF Conversion Requirements 部分。")
                    logger.error(error_msg)
                    if 'docx' not in selected_formats:
                        self.error_occurred.emit(error_msg)
                        return []
                    else:
                        # 如果用户同时选择了DOCX，则只保留DOCX文件
                        logger.warning("PDF转换失败，但保留DOCX文件")
                        return final_reports
                
                logger.info(f"可用的转换方法: {', '.join(available_methods)}")
                
                # 转换为 PDF
                pdf_path = convert_docx_to_pdf(docx_path)
                
                if pdf_path and os.path.exists(pdf_path):
                    final_reports.append(pdf_path)
                    logger.info(f"成功转换为 PDF: {pdf_path}")
                else:
                    error_msg = (f"PDF转换失败: {docx_path}\n\n"
                                "可能的原因：\n"
                                "1. 缺少LaTeX引擎（pdflatex、xelatex或lualatex）\n"
                                "2. LibreOffice未正确安装或配置\n"
                                "3. 文档格式不支持\n\n"
                                "建议解决方案：\n"
                                "- 安装LibreOffice: https://www.libreoffice.org/download/\n"
                                "- 或安装LaTeX引擎（如MiKTeX、TeX Live）\n"
                                "- 详细说明请参考 README.md 文件中的 PDF Conversion Requirements 部分")
                    logger.error(error_msg)
                    # 如果转换失败，但用户只选择了 PDF，显示错误信息
                    if 'docx' not in selected_formats:
                        self.error_occurred.emit(error_msg)
                        return []
                    else:
                        # 如果用户同时选择了DOCX，则只保留DOCX文件
                        logger.warning("PDF转换失败，但保留DOCX文件")
                        
            except Exception as e:
                error_msg = (f"PDF转换过程中发生错误: {str(e)}\n\n"
                            "这通常是由于缺少必要的转换工具导致的。\n\n"
                            "请确保已安装以下工具之一：\n"
                            "1. LibreOffice（推荐）\n"
                            "2. LaTeX引擎（pdflatex、xelatex或lualatex）\n\n"
                            "详细安装指南请参考 README.md 文件中的 PDF Conversion Requirements 部分。")
                logger.error(error_msg)
                # 如果转换失败，但用户只选择了 PDF，显示错误信息
                if 'docx' not in selected_formats:
                    self.error_occurred.emit(error_msg)
                    return []
                else:
                    # 如果用户同时选择了DOCX，则只保留DOCX文件
                    logger.warning("PDF转换失败，但保留DOCX文件")
        
        # 如果用户只选择了 PDF 格式，并且转换成功，删除 DOCX 文件
        if 'pdf' in selected_formats and 'docx' not in selected_formats:
            # 只有在PDF转换成功的情况下才删除DOCX文件
            pdf_generated = any(path.endswith('.pdf') for path in final_reports)
            if pdf_generated:
                try:
                    if os.path.exists(docx_path):
                        os.remove(docx_path)
                        logger.info(f"已删除临时 DOCX 文件: {docx_path}")
                except Exception as e:
                    logger.warning(f"删除临时 DOCX 文件失败: {str(e)}")
        
        return final_reports

    def _generate_selected_reports_legacy(self, selected_report_types, selected_formats, base_output_path):
        """使用旧架构生成选定的报告"""
        generated_reports = []
        
        # 报告生成器和路径映射
        report_generators = {
            'single': (self.single_report_generator, '单体分析报告'),
            'composition': (self.composition_report_generator, '油品族组成和碳数分析报告'),
            'ratio': (self.ratio_report_generator, '族类内各类化合物占比分析报告'),
            'heteroatom_composition': (self.heteroatom_composition_generator, '油品族组成和碳数分析报告（含杂原子族类）')
        }
        
        # 计算进度步长
        step_size = 80 / len(selected_report_types)  # 80%用于生成报告，20%用于数据处理
        current_progress = 20  # 从20%开始
        
        for i, report_type in enumerate(selected_report_types):
            if report_type in report_generators:
                try:
                    generator, report_name = report_generators[report_type]
                    
                    # 报告开始进度
                    start_progress = int(current_progress + i * step_size)
                    end_progress = int(current_progress + (i + 1) * step_size)
                    
                    # 细化进度更新：每个报告生成分为6个阶段
                    stages = ["准备数据", "生成表格", "计算统计", "创建图表", "格式化文档", "完成保存"]
                    stage_step = (end_progress - start_progress) / len(stages)
                    
                    # 连接报告生成器的进度信号（如果支持）
                    def on_generator_progress(percentage, message):
                        # 将生成器内部进度映射到当前报告的进度范围
                        mapped_progress = int(start_progress + (percentage / 100) * (end_progress - start_progress))
                        logger.debug(f"📤 发射进度信号: {mapped_progress}% - 报告生成中... (旧架构-内部{percentage}%)")  # 调试信息
                        self.progress_updated.emit(mapped_progress, "报告生成中...")
                    
                    # 连接生成器的进度信号
                    if hasattr(generator, 'progress_updated'):
                        generator.progress_updated.connect(on_generator_progress)
                    
                    # 模拟细化进度
                    for stage_idx, stage in enumerate(stages):
                        stage_progress = int(start_progress + stage_idx * stage_step)
                        logger.debug(f"📤 发射进度信号: {stage_progress}% - 报告生成中... (旧架构-{stage})")  # 调试信息
                        self.progress_updated.emit(stage_progress, "报告生成中...")
                        
                        # 添加小延迟模拟处理过程
                        from PyQt5.QtCore import QTimer
                        from PyQt5.QtWidgets import QApplication
                        QApplication.processEvents()
                        
                        # 在第2阶段执行实际生成
                        if stage_idx == 1:  # 在"生成表格"阶段执行实际生成
                            # 生成输出路径
                            docx_path = f"{base_output_path}_{report_name}.docx"
                            
                            # 生成报告
                            if report_type == 'single':
                                # 单体分析报告特殊处理
                                result_path = generator.generate_word_report(docx_path, emit_signal=False)
                            else:
                                # 其他报告
                                result_path = generator.generate_word_report(docx_path)
                            
                            if result_path and os.path.exists(result_path):
                                # 根据用户选择的格式处理文件
                                final_reports = self._process_report_formats(result_path, selected_formats)
                                generated_reports.extend(final_reports)
                                logger.info(f"{report_name}生成成功: {final_reports}")
                            else:
                                logger.error(f"{report_name}生成失败")
                                break
                    
                    # 断开进度信号连接
                    if hasattr(generator, 'progress_updated'):
                        try:
                            generator.progress_updated.disconnect(on_generator_progress)
                        except:
                            pass
                    
                    # 最终完成进度
                    print(f"📤 发射进度信号: {end_progress}% - 报告生成中... (旧架构-完成)")  # 调试信息
                    self.progress_updated.emit(end_progress, "报告生成中...")
                    
                except Exception as e:
                    logger.error(f"生成{report_name}失败: {str(e)}")
        
        return generated_reports
    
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