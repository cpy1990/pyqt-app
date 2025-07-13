"""
PONA分析报告生成器 - 油品族组成和碳数分析报告（含杂原子族类）

该模块负责生成含杂原子族类的油品族组成和碳数分析报告，包括：
1. 样品基本信息填充
2. 色谱峰柱状图生成和插入
3. 定性分析结果表格
4. 物性计算结果表格
5. 杂原子族类相关的特殊图表和表格
6. 报告签发信息

基于BaseReportGenerator基类扩展，与OilCompositionReportGenerator保持相同的核心处理逻辑
"""

import os
import sys
import pandas as pd
from datetime import datetime
from .logger import get_logger
from .base_report_generator import BaseReportGenerator
import docx
import shutil
from docx.shared import Inches, Pt

# 使用统一的资源管理器
from .resource_manager import get_resource_path, get_report_template_path

logger = get_logger(__name__)


class HeteroatomCompositionReportGenerator(BaseReportGenerator):
    """含杂原子族类的油品族组成和碳数分析报告生成器"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data_processor = None

    def set_data_processor(self, data_processor):
        """设置数据处理器（新架构支持）"""
        self.data_processor = data_processor
        logger.info("数据处理器已设置")
        
        if data_processor is not None:
            # 获取处理后的数据
            self.analysis_results = data_processor.get_processed_results()
            self.standard_library_data = data_processor.get_standard_library_data()
            logger.info(f"从数据处理器获取数据：分析结果={len(self.analysis_results) if self.analysis_results is not None else 0}行，"
                       f"标准库={len(self.standard_library_data) if self.standard_library_data is not None else 0}行")

    def generate_word_report(self, output_path=None):
        """
        生成含杂原子族类的油品族组成和碳数分析Word报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            str: 生成的报告文件路径，失败时返回None
        """
        try:
            self.progress_updated.emit(85, "正在生成含杂原子族类的油品族组成和碳数分析报告...")

            if self.analysis_results is None:
                raise ValueError("没有可生成报告的数据")

            # 模板文件路径
            template_path = get_report_template_path("PONA分析报告–油品族组成和碳数分析报告（含杂原子族类）.docx")

            logger.info(f"使用模板文件: {template_path}")

            # 如果没有指定输出路径，自动生成文件名
            if output_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output_path = f"PONA油品族组成和碳数分析报告（含杂原子族类）_{timestamp}.docx"
                logger.info(f"自动生成输出路径: {output_path}")

            logger.info(f"将保存报告到: {output_path}")

            # 复制模板文件到输出路径
            shutil.copy(template_path, output_path)
            logger.info("模板文件复制成功")

            # 打开复制后的文档
            doc = docx.Document(output_path)
            logger.info("成功打开Word文档")

            # 获取样品信息（使用基类方法）
            sample_info = self._get_sample_info()
            logger.info(f"获取样品信息: {sample_info}")

            # 处理文档中的表格
            self._process_document_tables(doc, sample_info)
            
            # 替换实验结论中的占位符
            self._replace_conclusion_placeholders(doc)

            # 生成并插入图表
            logger.info("开始生成和插入图表")
            chart_output_dir = os.path.dirname(output_path) or "resources"
            
            # 1. 生成并插入PONA分类图表（色谱峰状图）
            logger.info("生成PONA分类图表（色谱峰状图）")
            
            # 检查是否有共享图表可用
            if hasattr(self, '_shared_chart_path') and self._shared_chart_path and os.path.exists(self._shared_chart_path):
                logger.info(f"🔗 使用共享色谱峰状图: {self._shared_chart_path}")
                chromatogram_chart_path = self._shared_chart_path
            else:
                chromatogram_chart_path = self._generate_pona_chart(chart_output_dir)

            if chromatogram_chart_path and os.path.exists(chromatogram_chart_path):
                self._insert_chart_into_document(doc, chromatogram_chart_path)
                logger.info("PONA分类图表插入成功")
            else:
                logger.warning("色谱峰状图生成失败，跳过插入")

            # 2. 生成并插入族组成条形分布图
            logger.info("生成含杂原子族类的族组成条形分布图")
            composition_chart_path = self._generate_composition_distribution_chart(chart_output_dir)
            
            if composition_chart_path and os.path.exists(composition_chart_path):
                # 插入族组成条形分布图，替换占位符
                self._insert_composition_chart_into_document(doc, composition_chart_path)
                logger.info("族组成条形分布图插入成功")
            else:
                logger.warning("族组成条形分布图生成失败，跳过插入")

            # 保存文档
            doc.save(output_path)
            logger.info("文档保存成功")

            logger.info(f"含杂原子族类的油品族组成和碳数分析报告生成成功: {output_path}")
            self.progress_updated.emit(100, "含杂原子族类的油品族组成和碳数分析报告生成完成")
            self.report_completed.emit(output_path)

            return output_path

        except Exception as e:
            error_msg = f"生成含杂原子族类的油品族组成和碳数分析报告失败: {str(e)}"
            logger.error(error_msg)
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            self.error_occurred.emit(error_msg)
            return None

    def _process_document_tables(self, doc, sample_info):
        """处理文档中的表格"""
        try:
            logger.info("开始处理文档表格")
            
            for i, table in enumerate(doc.tables):
                # 获取表格第一个单元格的文本以判断表格类型
                first_cell_text = ""
                if len(table.rows) > 0 and len(table.rows[0].cells) > 0:
                    first_cell_text = table.rows[0].cells[0].text.strip()

                logger.info(f"处理表格 {i + 1}，第一个单元格内容: '{first_cell_text}'")

                # 首先检查是否是定性分析结果表格（优先级最高）
                is_qualitative_table = False
                is_physical_properties_table = False
                table_text = ""
                for row in table.rows:
                    for cell in row.cells:
                        cell_text = cell.text.strip()
                        table_text += cell_text + " "
                        if any(keyword in cell_text for keyword in [
                            "样品最小碳数", "样品最大碳数", "参考峰数量", "定性峰数量", 
                            "未识别峰", "峰面积占比", "定性分析结果"
                        ]):
                            is_qualitative_table = True
                            break
                        if any(keyword in cell_text for keyword in [
                            "研究法辛烷值", "马达法辛烷值", "密度", "芳潜含量", 
                            "碳元素含量", "氢元素含量", "碳氢比", "RON", "MON"
                        ]):
                            is_physical_properties_table = True
                            break
                    if is_qualitative_table or is_physical_properties_table:
                        break

                # 判断表格类型并进行相应处理
                if is_qualitative_table:
                    logger.info(f"表格 {i + 1} 识别为定性分析结果表格")
                    self._populate_qualitative_analysis_table(table)
                elif is_physical_properties_table:
                    logger.info(f"表格 {i + 1} 识别为物性计算结果表格")
                    self._populate_physical_properties_table(table)
                elif "基本信息" in first_cell_text or "样品信息" in first_cell_text:
                    logger.info(f"表格 {i + 1} 识别为基本信息表格")
                    self._populate_sample_info_table(table, sample_info)
                elif "族组成" in first_cell_text or "composition" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为族组成分析表格")
                    self._populate_composition_table(table)
                elif first_cell_text == "碳数" or "carbon" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为碳数分析表格")
                    self._populate_carbon_number_table(table)
                elif "签发" in first_cell_text:
                    logger.info(f"表格 {i + 1} 识别为报告签发信息表格")
                    self._populate_signature_table(table, sample_info)
                else:
                    logger.info(f"表格 {i + 1} 识别为普通表格，替换占位符")
                    self._process_general_table(table)

            logger.info("文档表格处理完成")
        except Exception as e:
            logger.error(f"处理文档表格失败: {str(e)}")
            raise

    def _populate_composition_table(self, table):
        """填充族组成分析表格（与OilCompositionReportGenerator保持一致）"""
        try:
            logger.info("开始填充族组成分析表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过族组成分析表格填充")
                return

            # 计算族组成统计
            composition_stats = self._calculate_composition_statistics()
            
            # 填充表格数据
            for i, row in enumerate(table.rows):
                if i == 0:  # 跳过表头
                    continue
                    
                cells = row.cells
                if len(cells) >= 4:  # 确保有足够的列
                    # 根据行索引确定族类型
                    if i == 1:  # 石蜡烷 (P)
                        category = "石蜡烷"
                    elif i == 2:  # 烯烃 (O)
                        category = "烯烃"
                    elif i == 3:  # 环烷烃 (N)
                        category = "环烷烃"
                    elif i == 4:  # 芳烃 (A)
                        category = "芳烃"
                    else:
                        continue
                    
                    # 获取该族类的统计数据
                    stats = composition_stats.get(category, {})
                    
                    # 填充数据：化合物数量、质量%、体积%
                    if len(cells) > 1:
                        cells[1].text = str(stats.get('count', 0))
                    if len(cells) > 2:
                        cells[2].text = f"{stats.get('mass_percent', 0.0):.2f}"
                    if len(cells) > 3:
                        cells[3].text = f"{stats.get('volume_percent', 0.0):.2f}"

            logger.info("族组成分析表格填充完成")
        except Exception as e:
            logger.error(f"填充族组成分析表格失败: {str(e)}")

    def _calculate_composition_statistics(self):
        """计算族组成统计（与OilCompositionReportGenerator保持一致）"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找物质类别列
            category_column = None
            for col_name in ['物质类别（一级分类）', '物质类别_一级', '物质类别']:
                if col_name in self.analysis_results.columns:
                    category_column = col_name
                    break

            if category_column is None:
                logger.warning("未找到物质类别列")
                return {}

            stats = {}
            categories = self.analysis_results[category_column].unique()
            
            for category in categories:
                if pd.isna(category) or str(category).strip() == '':
                    continue
                    
                category_data = self.analysis_results[self.analysis_results[category_column] == category]
                
                # 计算统计数据
                count = len(category_data)
                mass_percent = 0.0
                volume_percent = 0.0
                
                if '质量百分比(m%)' in category_data.columns:
                    mass_percent = pd.to_numeric(category_data['质量百分比(m%)'], errors='coerce').sum()
                
                if '体积百分比(v%)' in category_data.columns:
                    volume_percent = pd.to_numeric(category_data['体积百分比(v%)'], errors='coerce').sum()
                
                stats[category] = {
                    'count': count,
                    'mass_percent': mass_percent,
                    'volume_percent': volume_percent
                }

            return stats
        except Exception as e:
            logger.error(f"计算族组成统计失败: {str(e)}")
            return {}

    def _populate_carbon_number_table(self, table):
        """填充碳数分析表格（与OilCompositionReportGenerator保持一致）"""
        try:
            logger.info("开始填充碳数分析表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过碳数分析表格填充")
                return

            # 打印表格结构用于调试
            # logger.info(f"碳数表格行数: {len(table.rows)}, 列数: {len(table.columns) if table.rows else 0}")
            # for i, row in enumerate(table.rows):
            #     row_text = [cell.text.strip() for cell in row.cells]
            #     logger.info(f"第{i+1}行: {row_text}")

            # 计算基于物质类别（二级分类）的碳数分布统计
            carbon_distribution_stats = self._calculate_carbon_distribution_by_secondary_category()
            total_stats = self._calculate_total_distribution_by_secondary_category()
            logger.info(f"计算得到的碳数分布统计: {carbon_distribution_stats}")
            
            # 检查表格是否需要动态添加行
            if len(table.rows) < 5:  # 表头+C3-C15+#Int+总计至少需要17行，但模板只有2行
                logger.info("⚠️ 检测到表格行数不足，需要动态添加碳数行")
                self._add_carbon_rows_to_table(table, carbon_distribution_stats, total_stats)
            else:
                # 原有逻辑：遍历现有行并填充
                logger.info("📝 使用现有行填充数据")
                self._fill_existing_carbon_rows(table, carbon_distribution_stats, total_stats)

            logger.info(f"碳数分析表格填充完成")
        except Exception as e:
            logger.error(f"填充碳数分析表格失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _add_carbon_rows_to_table(self, table, carbon_distribution_stats, total_stats):
        """动态添加碳数行到表格（与OilCompositionReportGenerator保持一致）"""
        try:
            logger.info("🔨 开始动态添加碳数行")
            
            # 获取表格的列数
            num_cols = len(table.columns)
            logger.info(f"表格列数: {num_cols}")
            
            # 移除空行（如果存在）
            if len(table.rows) > 1 and all(cell.text.strip() == '' for cell in table.rows[1].cells):
                logger.info("🗑️ 移除空行")
                # 删除第二行（空行）
                table._element.remove(table.rows[1]._element)
            
            # 确定需要添加的碳数范围（移除尾部全零行）
            max_carbon_with_data = self._find_max_carbon_with_data(carbon_distribution_stats)
            logger.info(f"🔍 最大有数据的碳数: C{max_carbon_with_data}")
            
            # 添加C3到最大有数据碳数的行
            for carbon_num in range(3, max_carbon_with_data + 1):
                # 添加新行
                new_row = table.add_row()
                
                # 设置碳数列，使用10号字体
                for paragraph in new_row.cells[0].paragraphs:
                    paragraph.clear()
                run = new_row.cells[0].paragraphs[0].add_run(str(carbon_num))
                run.font.size = Pt(10)
                
                # 获取该碳数的统计数据
                stats = carbon_distribution_stats.get(carbon_num, {
                    'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 
                    '含氧化合物': 0.0, '含硫化合物': 0.0, '含氮化合物': 0.0, '其他': 0.0
                })
                
                # 填充数据列（保留两位小数），使用10号字体 - 对应含杂原子族类表格的列结构
                if num_cols > 1:
                    for paragraph in new_row.cells[1].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[1].paragraphs[0].add_run(f"{stats.get('nP', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 2:
                    for paragraph in new_row.cells[2].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[2].paragraphs[0].add_run(f"{stats.get('iP', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 3:
                    for paragraph in new_row.cells[3].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[3].paragraphs[0].add_run(f"{stats.get('O', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 4:
                    for paragraph in new_row.cells[4].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[4].paragraphs[0].add_run(f"{stats.get('N', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 5:
                    for paragraph in new_row.cells[5].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[5].paragraphs[0].add_run(f"{stats.get('A', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 6:
                    for paragraph in new_row.cells[6].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[6].paragraphs[0].add_run(f"{stats.get('含氧化合物', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 7:
                    for paragraph in new_row.cells[7].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[7].paragraphs[0].add_run(f"{stats.get('含硫化合物', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 8:
                    for paragraph in new_row.cells[8].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[8].paragraphs[0].add_run(f"{stats.get('含氮化合物', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 9:
                    for paragraph in new_row.cells[9].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[9].paragraphs[0].add_run(f"{stats.get('其他', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 10:
                    total_percent = sum(stats.values())
                    for paragraph in new_row.cells[10].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[10].paragraphs[0].add_run(f"{total_percent:.2f}")
                    run.font.size = Pt(10)
                
                logger.info(f"✅ 添加C{carbon_num}行: {[cell.text for cell in new_row.cells]}")
            
            # 添加总计行（不添加#Int行），使用10号字体
            total_row = table.add_row()
            for paragraph in total_row.cells[0].paragraphs:
                paragraph.clear()
            run = total_row.cells[0].paragraphs[0].add_run("总计")
            run.font.size = Pt(10)
            run.font.bold = True
            
            if num_cols > 1:
                for paragraph in total_row.cells[1].paragraphs:
                    paragraph.clear()
                run = total_row.cells[1].paragraphs[0].add_run(f"{total_stats.get('nP', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 2:
                for paragraph in total_row.cells[2].paragraphs:
                    paragraph.clear()
                run = total_row.cells[2].paragraphs[0].add_run(f"{total_stats.get('iP', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 3:
                for paragraph in total_row.cells[3].paragraphs:
                    paragraph.clear()
                run = total_row.cells[3].paragraphs[0].add_run(f"{total_stats.get('O', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 4:
                for paragraph in total_row.cells[4].paragraphs:
                    paragraph.clear()
                run = total_row.cells[4].paragraphs[0].add_run(f"{total_stats.get('N', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 5:
                for paragraph in total_row.cells[5].paragraphs:
                    paragraph.clear()
                run = total_row.cells[5].paragraphs[0].add_run(f"{total_stats.get('A', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 6:
                for paragraph in total_row.cells[6].paragraphs:
                    paragraph.clear()
                run = total_row.cells[6].paragraphs[0].add_run(f"{total_stats.get('含氧化合物', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 7:
                for paragraph in total_row.cells[7].paragraphs:
                    paragraph.clear()
                run = total_row.cells[7].paragraphs[0].add_run(f"{total_stats.get('含硫化合物', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 8:
                for paragraph in total_row.cells[8].paragraphs:
                    paragraph.clear()
                run = total_row.cells[8].paragraphs[0].add_run(f"{total_stats.get('含氮化合物', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 9:
                for paragraph in total_row.cells[9].paragraphs:
                    paragraph.clear()
                run = total_row.cells[9].paragraphs[0].add_run(f"{total_stats.get('其他', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 10:
                total_sum = sum(total_stats.values())
                for paragraph in total_row.cells[10].paragraphs:
                    paragraph.clear()
                run = total_row.cells[10].paragraphs[0].add_run(f"{total_sum:.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            
            logger.info(f"✅ 添加总计行: {[cell.text for cell in total_row.cells]}")
            logger.info(f"🎉 动态添加完成，表格现在有 {len(table.rows)} 行")
            
        except Exception as e:
            logger.error(f"动态添加碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _find_max_carbon_with_data(self, carbon_distribution_stats):
        """找到最大有数据的碳数，用于确定表格行数（与OilCompositionReportGenerator保持一致）"""
        try:
            # 从C15向C3检查，找到最后一个有数据的碳数
            for carbon_num in range(15, 2, -1):
                if carbon_num in carbon_distribution_stats:
                    # 检查该碳数是否有非零数据
                    stats = carbon_distribution_stats[carbon_num]
                    total_value = sum(stats.values())
                    if total_value > 0:
                        logger.info(f"🔍 C{carbon_num}有数据，总值: {total_value:.4f}")
                        return carbon_num
                    else:
                        logger.info(f"🔍 C{carbon_num}数据全为零，跳过")
                else:
                    logger.info(f"🔍 C{carbon_num}无数据，跳过")
            
            # 如果都没有数据，至少返回C3（保证至少有一行数据）
            logger.info("🔍 未找到有数据的碳数，返回默认最小值C3")
            return 3
            
        except Exception as e:
            logger.error(f"查找最大有数据碳数失败: {str(e)}")
            # 出错时返回C15（保险起见）
            return 15

    def _fill_existing_carbon_rows(self, table, carbon_distribution_stats, total_stats):
        """填充现有的碳数行（与OilCompositionReportGenerator保持一致）"""
        try:
            logger.info("📝 填充现有碳数行")
            filled_rows = 0
            
            for i, row in enumerate(table.rows):
                cells = row.cells
                if len(cells) == 0:
                    continue
                    
                first_cell = cells[0].text.strip()
                logger.info(f"处理第{i+1}行，第一列内容: '{first_cell}'")
                
                # 检查是否是碳数行（数字或#Int）
                if first_cell.isdigit():
                    try:
                        carbon_num = int(first_cell)
                        logger.info(f"识别到碳数: {carbon_num}")
                        
                        # 设置碳数列（第一列）的字体为10号
                        for paragraph in cells[0].paragraphs:
                            paragraph.clear()
                        run = cells[0].paragraphs[0].add_run(str(carbon_num))
                        run.font.size = Pt(10)
                        
                        # 从统计数据中获取对应的数据，如果没有则使用默认值0.0
                        stats = carbon_distribution_stats.get(carbon_num, {
                            'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 
                            '含氧化合物': 0.0, '含硫化合物': 0.0, '含氮化合物': 0.0, '其他': 0.0
                        })
                        
                        # 填充各列数据（所有值都填充，包括0值，保留两位小数），使用10号字体 - 对应含杂原子族类表格
                        if len(cells) > 1:
                            for paragraph in cells[1].paragraphs:
                                paragraph.clear()
                            run = cells[1].paragraphs[0].add_run(f"{stats.get('nP', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 2:
                            for paragraph in cells[2].paragraphs:
                                paragraph.clear()
                            run = cells[2].paragraphs[0].add_run(f"{stats.get('iP', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 3:
                            for paragraph in cells[3].paragraphs:
                                paragraph.clear()
                            run = cells[3].paragraphs[0].add_run(f"{stats.get('O', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 4:
                            for paragraph in cells[4].paragraphs:
                                paragraph.clear()
                            run = cells[4].paragraphs[0].add_run(f"{stats.get('N', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 5:
                            for paragraph in cells[5].paragraphs:
                                paragraph.clear()
                            run = cells[5].paragraphs[0].add_run(f"{stats.get('A', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 6:
                            for paragraph in cells[6].paragraphs:
                                paragraph.clear()
                            run = cells[6].paragraphs[0].add_run(f"{stats.get('含氧化合物', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 7:
                            for paragraph in cells[7].paragraphs:
                                paragraph.clear()
                            run = cells[7].paragraphs[0].add_run(f"{stats.get('含硫化合物', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 8:
                            for paragraph in cells[8].paragraphs:
                                paragraph.clear()
                            run = cells[8].paragraphs[0].add_run(f"{stats.get('含氮化合物', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 9:
                            for paragraph in cells[9].paragraphs:
                                paragraph.clear()
                            run = cells[9].paragraphs[0].add_run(f"{stats.get('其他', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 10:
                            total_percent = sum(stats.values())
                            for paragraph in cells[10].paragraphs:
                                paragraph.clear()
                            run = cells[10].paragraphs[0].add_run(f"{total_percent:.2f}")
                            run.font.size = Pt(10)
                        
                        filled_rows += 1
                        logger.info(f"✅ 填充C{carbon_num}行完成")
                    
                    except (ValueError, TypeError) as e:
                        logger.warning(f"解析碳数失败: '{first_cell}', 错误: {e}")
                        continue
                
                elif first_cell == "总计":
                    # 只处理总计行，跳过#Int行
                    logger.info(f"处理{first_cell}行")
                    
                    # 设置总计列（第一列）的字体为10号粗体
                    for paragraph in cells[0].paragraphs:
                        paragraph.clear()
                    run = cells[0].paragraphs[0].add_run("总计")
                    run.font.size = Pt(10)
                    run.font.bold = True
                    
                    # 填充总计行数据（所有值都填充，包括0值，保留两位小数），使用10号字体和粗体 - 对应含杂原子族类表格
                    if len(cells) > 1:
                        for paragraph in cells[1].paragraphs:
                            paragraph.clear()
                        run = cells[1].paragraphs[0].add_run(f"{total_stats.get('nP', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 2:
                        for paragraph in cells[2].paragraphs:
                            paragraph.clear()
                        run = cells[2].paragraphs[0].add_run(f"{total_stats.get('iP', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 3:
                        for paragraph in cells[3].paragraphs:
                            paragraph.clear()
                        run = cells[3].paragraphs[0].add_run(f"{total_stats.get('O', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 4:
                        for paragraph in cells[4].paragraphs:
                            paragraph.clear()
                        run = cells[4].paragraphs[0].add_run(f"{total_stats.get('N', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 5:
                        for paragraph in cells[5].paragraphs:
                            paragraph.clear()
                        run = cells[5].paragraphs[0].add_run(f"{total_stats.get('A', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 6:
                        for paragraph in cells[6].paragraphs:
                            paragraph.clear()
                        run = cells[6].paragraphs[0].add_run(f"{total_stats.get('含氧化合物', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 7:
                        for paragraph in cells[7].paragraphs:
                            paragraph.clear()
                        run = cells[7].paragraphs[0].add_run(f"{total_stats.get('含硫化合物', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 8:
                        for paragraph in cells[8].paragraphs:
                            paragraph.clear()
                        run = cells[8].paragraphs[0].add_run(f"{total_stats.get('含氮化合物', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 9:
                        for paragraph in cells[9].paragraphs:
                            paragraph.clear()
                        run = cells[9].paragraphs[0].add_run(f"{total_stats.get('其他', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 10:
                        total_sum = sum(total_stats.values())
                        for paragraph in cells[10].paragraphs:
                            paragraph.clear()
                        run = cells[10].paragraphs[0].add_run(f"{total_sum:.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    
                    filled_rows += 1
                    logger.info(f"✅ 填充{first_cell}行完成")
                
                elif first_cell == "#Int":
                    # 跳过#Int行，不处理
                    logger.info(f"⏭️  跳过{first_cell}行")

            logger.info(f"现有行填充完成，共填充 {filled_rows} 行")
            
        except Exception as e:
            logger.error(f"填充现有碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _process_general_table(self, table):
        """处理一般表格，替换占位符（与OilCompositionReportGenerator保持一致）"""
        try:
            # 更全面地检查表格内容，识别特殊表格类型
            is_qualitative_table = False
            is_physical_properties_table = False
            table_text = ""
            
            # 检查表格的所有文本内容
            for row in table.rows:
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    table_text += cell_text + " "
                    
                    # 检查定性分析结果表格标识
                    if any(keyword in cell_text for keyword in [
                        "定性分析结果", "定性分析", "样品最小碳数", "样品最大碳数", 
                        "参考峰数量", "定性峰数量", "未识别峰", "峰面积占比"
                    ]):
                        is_qualitative_table = True
                        break
                    
                    # 检查物性计算结果表格标识
                    if any(keyword in cell_text for keyword in [
                        "研究法辛烷值", "马达法辛烷值", "密度", "芳潜含量", 
                        "碳元素含量", "氢元素含量", "碳氢比", "RON", "MON"
                    ]):
                        is_physical_properties_table = True
                        break
                
                if is_qualitative_table or is_physical_properties_table:
                    break
            
            logger.info(f"表格内容预览: {table_text[:100]}...")
            
            if is_qualitative_table:
                logger.info("✅ 识别为定性分析结果表格，开始填充统计数据")
                self._populate_qualitative_analysis_table(table)
            elif is_physical_properties_table:
                logger.info("✅ 识别为物性计算结果表格，开始填充物性数据")
                self._populate_physical_properties_table(table)
            else:
                logger.info("📝 识别为普通表格，处理占位符")
                # 处理其他一般表格的占位符
                for row in table.rows:
                    for cell in row.cells:
                        for paragraph in cell.paragraphs:
                            self._replace_placeholders_in_paragraph(paragraph)
        except Exception as e:
            logger.error(f"处理一般表格失败: {str(e)}")

    def _replace_placeholders_in_paragraph(self, paragraph):
        """替换段落中的占位符（与OilCompositionReportGenerator保持一致）"""
        try:
            text = paragraph.text
            
            if not text:
                return

            # 计算汇总数据
            summary_data = self._generate_summary_statistics()
            
            # 常见占位符
            placeholders = {
                "{报告日期}": datetime.now().strftime("%Y年%m月%d日"),
                "{化合物总数}": str(summary_data.get('化合物总数', '0')),
                "{分析日期}": datetime.now().strftime("%Y年%m月%d日")
            }

            # 检查是否有占位符
            has_placeholders = False
            for placeholder in placeholders:
                if placeholder in text:
                    has_placeholders = True
                    text = text.replace(placeholder, placeholders[placeholder])

            # 如果有占位符，更新段落文本
            if has_placeholders:
                paragraph.text = text

        except Exception as e:
            logger.error(f"替换占位符失败: {str(e)}")

    def _populate_qualitative_analysis_table(self, table):
        """填充定性分析结果表格（与OilCompositionReportGenerator保持一致）"""
        try:
            logger.info("开始填充定性分析结果表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过定性分析结果表格填充")
                return

            # 计算定性分析统计数据
            qualitative_stats = self._calculate_qualitative_analysis_statistics()
            logger.info(f"计算得到的统计数据: {qualitative_stats}")
            
            # 定义表格字段映射（基于模板文件的实际结构）
            field_mapping = {
                "样品最小碳数": str(qualitative_stats.get("min_carbon_number", "")),
                "样品最大碳数": str(qualitative_stats.get("max_carbon_number", "")),
                "样品参考峰数量": str(qualitative_stats.get("reference_peak_count", "")),
                "定性峰数量占比": f"{qualitative_stats.get('identified_peak_ratio', 0.0):.2f}%",
                "未识别峰数量总计": str(qualitative_stats.get("unidentified_peak_count", "")),
                "样品最小峰面积": f"{qualitative_stats.get('min_peak_area', 0.0):.2f}" if qualitative_stats.get('min_peak_area') else "",
                "样品最大峰面积": f"{qualitative_stats.get('max_peak_area', 0.0):.2f}" if qualitative_stats.get('max_peak_area') else "",
                "定性峰数量": str(qualitative_stats.get("identified_peak_count", "")),
                "定性峰面积占比": f"{qualitative_stats.get('identified_area_ratio', 0.0):.2f}%",
                "未识别峰面积占比": f"{qualitative_stats.get('unidentified_area_ratio', 0.0):.2f}%"
            }
            
            logger.info(f"字段映射: {field_mapping}")
            
            # 打印表格结构用于调试
            # logger.info(f"表格行数: {len(table.rows)}")
            # for i, row in enumerate(table.rows):
            #     row_text = [cell.text.strip() for cell in row.cells]
            #     logger.info(f"第{i+1}行: {row_text}")
            
            # 遍历表格，根据内容填充数据
            filled_count = 0
            for i, row in enumerate(table.rows):
                cells = row.cells
                logger.info(f"处理第{i+1}行，共{len(cells)}列")
                
                # 处理左侧两列（第0列和第1列）
                if len(cells) >= 2:
                    field_name = cells[0].text.strip()
                    logger.info(f"检查左侧字段: '{field_name}'")
                    
                    # 查找匹配的字段（精确匹配）
                    if field_name in field_mapping:
                        old_value = cells[1].text.strip()
                        cells[1].text = str(field_mapping[field_name])
                        filled_count += 1
                        logger.info(f"✅ 填充左侧字段 '{field_name}': '{old_value}' -> '{field_mapping[field_name]}'")
                
                # 处理右侧两列（第2列和第3列）
                if len(cells) >= 4:
                    field_name_right = cells[2].text.strip()
                    logger.info(f"检查右侧字段: '{field_name_right}'")
                    
                    # 查找匹配的字段（精确匹配）
                    if field_name_right in field_mapping:
                        old_value = cells[3].text.strip()
                        cells[3].text = str(field_mapping[field_name_right])
                        filled_count += 1
                        logger.info(f"✅ 填充右侧字段 '{field_name_right}': '{old_value}' -> '{field_mapping[field_name_right]}'")

            logger.info(f"定性分析结果表格填充完成，共填充 {filled_count} 个字段")
        except Exception as e:
            logger.error(f"填充定性分析结果表格失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _calculate_qualitative_analysis_statistics(self):
        """计算定性分析统计数据（与OilCompositionReportGenerator保持一致）"""
        try:
            if self.analysis_results is None:
                return {}

            stats = {}
            total_peaks = len(self.analysis_results)
            logger.info(f"开始计算定性分析统计，总峰数: {total_peaks}")
            
            # 查找相关列
            carbon_column = self._find_column(['碳数', 'Carbon Number', 'C数'])
            area_column = self._find_column(['峰面积', 'Peak Area', '面积'])
            match_status_column = self._find_column(['匹配状态', 'Match Status', '状态'])
            compound_name_column = self._find_column(['化合物名称', 'Compound Name', '名称', '中文名称'])
            
            logger.info(f"检测到的列: 碳数={carbon_column}, 面积={area_column}, 状态={match_status_column}, 化合物={compound_name_column}")
            
            # 1. 计算碳数范围
            if carbon_column:
                carbon_values = pd.to_numeric(self.analysis_results[carbon_column], errors='coerce')
                carbon_values = carbon_values.dropna()
                if len(carbon_values) > 0:
                    min_carbon = int(carbon_values.min())
                    max_carbon = int(carbon_values.max())
                    stats["min_carbon_number"] = min_carbon
                    stats["max_carbon_number"] = max_carbon
                    logger.info(f"碳数范围: {min_carbon} - {max_carbon}")
                else:
                    stats["min_carbon_number"] = ""
                    stats["max_carbon_number"] = ""
                    logger.warning("未找到有效的碳数数据")
            else:
                stats["min_carbon_number"] = ""
                stats["max_carbon_number"] = ""
                logger.warning("未找到碳数列")
            
            # 2. 计算峰面积范围
            if area_column:
                area_values = pd.to_numeric(self.analysis_results[area_column], errors='coerce')
                area_values = area_values.dropna()
                if len(area_values) > 0:
                    min_area = area_values.min()
                    max_area = area_values.max()
                    stats["min_peak_area"] = min_area  # 保存数值，不在这里格式化
                    stats["max_peak_area"] = max_area  # 保存数值，不在这里格式化
                    logger.info(f"峰面积范围: {min_area:.2f} - {max_area:.2f}")
                else:
                    stats["min_peak_area"] = 0.0
                    stats["max_peak_area"] = 0.0
                    logger.warning("未找到有效的峰面积数据")
            else:
                stats["min_peak_area"] = 0.0
                stats["max_peak_area"] = 0.0
                logger.warning("未找到峰面积列")
            
            # 3. 计算参考峰数量
            reference_peak_count = 0
            if match_status_column:
                reference_peaks_mask = self.analysis_results[match_status_column] == "参考峰"
                reference_peak_count = reference_peaks_mask.sum()
                logger.info(f"参考峰数量: {reference_peak_count}")
            else:
                logger.warning("未找到匹配状态列，无法统计参考峰数量")
            stats["reference_peak_count"] = reference_peak_count
            
            # 4. 计算定性峰数量（有化合物名称或匹配成功的峰）
            identified_peak_count = 0
            identified_peaks_mask = pd.Series([False] * len(self.analysis_results), index=self.analysis_results.index)
            
            if compound_name_column:
                # 方法1: 基于化合物名称判断
                compound_mask = (
                    self.analysis_results[compound_name_column].notna() & 
                    (self.analysis_results[compound_name_column] != "") &
                    (self.analysis_results[compound_name_column] != "请选择...") &
                    (self.analysis_results[compound_name_column] != "未匹配")
                )
                identified_peaks_mask = identified_peaks_mask | compound_mask
                logger.info(f"基于化合物名称识别的峰数量: {compound_mask.sum()}")
            
            if match_status_column:
                # 方法2: 基于匹配状态判断
                status_mask = self.analysis_results[match_status_column].isin([
                    "匹配成功", "匹配完成", "参考峰", "校正匹配成功"
                ])
                identified_peaks_mask = identified_peaks_mask | status_mask
                logger.info(f"基于匹配状态识别的峰数量: {status_mask.sum()}")
            
            identified_peak_count = identified_peaks_mask.sum()
            stats["identified_peak_count"] = identified_peak_count
            logger.info(f"总定性峰数量: {identified_peak_count}")
            
            # 5. 计算未识别峰数量
            unidentified_peak_count = total_peaks - identified_peak_count
            stats["unidentified_peak_count"] = unidentified_peak_count
            logger.info(f"未识别峰数量: {unidentified_peak_count}")
            
            # 6. 计算定性峰数量占比
            if total_peaks > 0:
                identified_peak_ratio = (identified_peak_count / total_peaks) * 100
                stats["identified_peak_ratio"] = identified_peak_ratio
                logger.info(f"定性峰数量占比: {identified_peak_ratio:.2f}%")
            else:
                stats["identified_peak_ratio"] = 0.0
            
            # 7. 计算峰面积占比
            if area_column and identified_peak_count > 0:
                total_area = pd.to_numeric(self.analysis_results[area_column], errors='coerce').sum()
                
                if total_area > 0:
                    # 计算已识别峰的面积总和
                    identified_area = pd.to_numeric(
                        self.analysis_results.loc[identified_peaks_mask, area_column], 
                        errors='coerce'
                    ).sum()
                    
                    identified_area_ratio = (identified_area / total_area) * 100
                    unidentified_area_ratio = 100 - identified_area_ratio
                    
                    stats["identified_area_ratio"] = identified_area_ratio
                    stats["unidentified_area_ratio"] = unidentified_area_ratio
                    logger.info(f"定性峰面积占比: {identified_area_ratio:.2f}%")
                    logger.info(f"未识别峰面积占比: {unidentified_area_ratio:.2f}%")
                else:
                    stats["identified_area_ratio"] = 0.0
                    stats["unidentified_area_ratio"] = 0.0
                    logger.warning("总峰面积为0，无法计算面积占比")
            else:
                stats["identified_area_ratio"] = 0.0
                stats["unidentified_area_ratio"] = 0.0
                logger.warning("无法计算峰面积占比")

            logger.info(f"定性分析统计数据计算完成: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"计算定性分析统计失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _calculate_carbon_distribution_by_secondary_category(self):
        """根据物质类别（二级分类）计算各碳数下各分类的质量占比（含杂原子族类特定映射）"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找相关列
            carbon_column = self._find_column(['碳数', 'Carbon Number', 'C数'])
            area_column = self._find_column(['峰面积', 'Peak Area', '面积'])
            correction_factor_column = self._find_column(['质量校正因子', 'Mass Correction Factor', '校正因子'])
            secondary_category_column = self._find_column(['物质类别（二级分类）', '物质类别_二级', '二级分类'])
            
            logger.info(f"找到的列: 碳数={carbon_column}, 面积={area_column}, 校正因子={correction_factor_column}, 二级分类={secondary_category_column}")

            if not all([carbon_column, area_column, secondary_category_column]):
                logger.warning("缺少必需的列，无法计算碳数分布")
                return {}

            # 定义二级分类到含杂原子族类表格分类的精确映射
            category_mapping = {
                # nP: 正构烷烃
                '正构烷烃': 'nP',
                
                # iP: 异构烷烃
                '异构烷烃': 'iP',
                
                # O: 烯烃（链烯烃 + 环烯烃）
                '链烯烃': 'O',
                '环烯烃': 'O',
                
                # N: 环烷烃（一环烷烃 + 二环烷烃）
                '一环烷烃': 'N',
                '二环烷烃': 'N',
                '环烷烃': 'N',  # 通用环烷烃分类
                
                # A: 芳烃（烷基苯 + 一环芳烃 + 多环芳烃）
                '烷基苯': 'A',
                '一环芳烃': 'A',
                '多环芳烃': 'A',
                
                # 含氧化合物(O, m%)
                '醇类': '含氧化合物',
                '酮类': '含氧化合物',
                '酚类': '含氧化合物',
                '醛类': '含氧化合物',
                '酯类': '含氧化合物',
                '酸类': '含氧化合物',
                
                # 含硫化合物(S, m%)
                '硫醇类': '含硫化合物',
                
                # 含氮化合物(N, m%)
                '腈类': '含氮化合物',
                '吡咯类': '含氮化合物',
                '苯胺类': '含氮化合物',
                '吡啶类': '含氮化合物',
                
                # 其他(m%)
                '炔类': '其他',
                '其他化合物': '其他'
            }

            # 计算各化合物的质量
            masses = []
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                
                if pd.isna(area) or pd.isna(correction_factor):
                    masses.append(0.0)
                else:
                    masses.append(area * correction_factor)
            
            self.analysis_results['计算质量'] = masses
            total_mass = sum(masses) if masses else 1.0  # 避免除零错误
            
            logger.info(f"总质量: {total_mass}")

            # 按碳数和分类统计
            carbon_stats = {}
            
            for _, row in self.analysis_results.iterrows():
                carbon_num = row.get(carbon_column)
                secondary_category = row.get(secondary_category_column)
                mass = row.get('计算质量', 0.0)
                
                if pd.isna(carbon_num) or pd.isna(secondary_category) or mass <= 0:
                    continue
                    
                try:
                    carbon_num = int(float(carbon_num))
                except (ValueError, TypeError):
                    continue
                
                # 映射二级分类到含杂原子族类表格分类
                table_category = category_mapping.get(str(secondary_category).strip(), '其他')
                
                if carbon_num not in carbon_stats:
                    carbon_stats[carbon_num] = {
                        'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 
                        '含氧化合物': 0.0, '含硫化合物': 0.0, '含氮化合物': 0.0, '其他': 0.0
                    }
                
                # 计算质量百分比
                mass_percent = (mass / total_mass) * 100
                carbon_stats[carbon_num][table_category] += mass_percent
                
                logger.debug(f"C{carbon_num} {secondary_category} -> {table_category}: +{mass_percent:.4f}%")

            logger.info(f"计算完成，共有 {len(carbon_stats)} 个碳数的分布数据")
            # for carbon_num, data in carbon_stats.items():
            #     total_for_carbon = sum(data.values())
            #     logger.info(f"  C{carbon_num}: 总计 {total_for_carbon:.2f}%")
            #     for category, value in data.items():
            #         if value > 0:
            #             logger.info(f"    {category}: {value:.2f}%")

            return carbon_stats
        except Exception as e:
            logger.error(f"计算碳数分布失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _calculate_total_distribution_by_secondary_category(self):
        """计算总的含杂原子族类分布"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找相关列
            area_column = self._find_column(['峰面积', 'Peak Area', '面积'])
            correction_factor_column = self._find_column(['质量校正因子', 'Mass Correction Factor', '校正因子'])
            secondary_category_column = self._find_column(['物质类别（二级分类）', '物质类别_二级', '二级分类'])
            
            if not all([area_column, secondary_category_column]):
                logger.warning("缺少必需的列，无法计算总分布")
                return {}

            # 定义二级分类到含杂原子族类表格分类的精确映射
            category_mapping = {
                # nP: 正构烷烃
                '正构烷烃': 'nP',
                
                # iP: 异构烷烃
                '异构烷烃': 'iP',
                
                # O: 烯烃（链烯烃 + 环烯烃）
                '链烯烃': 'O',
                '环烯烃': 'O',
                
                # N: 环烷烃（一环烷烃 + 二环烷烃）
                '一环烷烃': 'N',
                '二环烷烃': 'N',
                '环烷烃': 'N',  # 通用环烷烃分类
                
                # A: 芳烃（烷基苯 + 一环芳烃 + 多环芳烃）
                '烷基苯': 'A',
                '一环芳烃': 'A',
                '多环芳烃': 'A',
                
                # 含氧化合物(O, m%)
                '醇类': '含氧化合物',
                '酮类': '含氧化合物',
                '酚类': '含氧化合物',
                '醛类': '含氧化合物',
                '酯类': '含氧化合物',
                '酸类': '含氧化合物',
                
                # 含硫化合物(S, m%)
                '硫醇类': '含硫化合物',
                
                # 含氮化合物(N, m%)
                '腈类': '含氮化合物',
                '吡咯类': '含氮化合物',
                '苯胺类': '含氮化合物',
                '吡啶类': '含氮化合物',
                
                # 其他(m%)
                '炔类': '其他',
                '其他化合物': '其他'
            }

            # 计算各化合物的质量
            total_mass_by_category = {
                'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 
                '含氧化合物': 0.0, '含硫化合物': 0.0, '含氮化合物': 0.0, '其他': 0.0
            }
            
            total_mass = 0.0
            
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                secondary_category = row.get(secondary_category_column)
                
                if pd.isna(area) or pd.isna(correction_factor) or pd.isna(secondary_category):
                    continue
                
                mass = area * correction_factor
                total_mass += mass
                
                # 映射二级分类到含杂原子族类表格分类
                table_category = category_mapping.get(str(secondary_category).strip(), '其他')
                total_mass_by_category[table_category] += mass

            # 计算百分比
            if total_mass > 0:
                for category in total_mass_by_category:
                    total_mass_by_category[category] = (total_mass_by_category[category] / total_mass) * 100

            logger.info(f"总分布计算完成: {total_mass_by_category}")
            return total_mass_by_category
        except Exception as e:
            logger.error(f"计算总分布失败: {str(e)}")
            return {}

    def _generate_composition_distribution_chart(self, output_dir=None):
        """生成含杂原子族类的族组成条形分布图（重写基类方法）"""
        try:
            logger.info("开始生成含杂原子族类的族组成条形分布图")

            if self.analysis_results is None or len(self.analysis_results) == 0:
                logger.warning("没有分析结果数据，无法生成族组成条形分布图")
                return None

            # 计算碳数分布数据（基于二级分类）
            carbon_distribution_stats = self._calculate_carbon_distribution_by_secondary_category()
            
            if not carbon_distribution_stats:
                logger.warning("没有碳数分布数据，无法生成族组成条形分布图")
                return None

            # 设置中文字体
            import matplotlib.pyplot as plt
            import matplotlib.font_manager as fm
            import platform
            
            system = platform.system()
            if system == "Darwin":  # macOS
                chinese_fonts = ['PingFang SC', 'Hiragino Sans GB', 'STHeiti', 'Arial Unicode MS']
            elif system == "Windows":
                chinese_fonts = ['SimHei', 'Microsoft YaHei', 'SimSun']
            else:  # Linux
                chinese_fonts = ['WenQuanYi Micro Hei', 'DejaVu Sans']
            
            # 查找可用字体
            available_font = None
            for font_name in chinese_fonts:
                try:
                    font_files = fm.findSystemFonts()
                    for font_file in font_files:
                        try:
                            font_prop = fm.FontProperties(fname=font_file)
                            if font_name.lower() in font_prop.get_name().lower():
                                available_font = font_name
                                break
                        except:
                            continue
                    if available_font:
                        break
                except:
                    continue
            
            if not available_font:
                available_font = 'Arial Unicode MS' if system == "Darwin" else 'DejaVu Sans'
            
            plt.rcParams['font.sans-serif'] = [available_font, 'Arial', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            plt.rcParams['font.size'] = 10

            # 确定碳数范围（基于实际数据）
            carbon_numbers = sorted(carbon_distribution_stats.keys())
            if not carbon_numbers:
                logger.warning("没有有效的碳数数据")
                return None
            
            # 扩展碳数范围，确保包括C3-C15的完整范围
            min_carbon = min(min(carbon_numbers), 3)
            max_carbon = max(max(carbon_numbers), 10)
            carbon_range = list(range(min_carbon, max_carbon + 1))
            
            # 定义含杂原子族类的分类和颜色
            categories = ['nP', 'iP', 'O', 'N', 'A', '含氧化合物', '含硫化合物', '含氮化合物', '其他']
            colors = {
                'nP': '#2E8B57',         # 深绿色 (正构烷烃)
                'iP': '#90EE90',         # 浅绿色 (异构烷烃)
                'O': '#FFD700',          # 金黄色 (烯烃)
                'N': '#4169E1',          # 皇家蓝 (环烷烃)
                'A': '#DC143C',          # 深红色 (芳烃)
                '含氧化合物': '#FF6347',   # 番茄红 (含氧化合物)
                '含硫化合物': '#FFB6C1',   # 浅粉色 (含硫化合物)
                '含氮化合物': '#9370DB',   # 中紫色 (含氮化合物)
                '其他': '#708090'         # 石板灰 (其他)
            }
            
            # 组织数据
            data = {category: [] for category in categories}
            for carbon_num in carbon_range:
                stats = carbon_distribution_stats.get(carbon_num, {})
                for category in categories:
                    data[category].append(stats.get(category, 0.0))
            
            # 创建图表
            fig, ax = plt.subplots(figsize=(16, 10))
            
            # 设置柱子宽度和位置
            bar_width = 0.08  # 更窄的柱子以容纳更多分类
            x_positions = range(len(carbon_range))
            
            # 绘制每个类别的柱子
            for i, category in enumerate(categories):
                x_offset = [x + (i - 4) * bar_width for x in x_positions]  # 居中排列
                bars = ax.bar(x_offset, data[category], bar_width, 
                             color=colors[category], label=category, alpha=0.8)
                
                # 在柱子上方添加数值标签（只显示大于0.3的值，避免图表过于拥挤）
                for j, (x, value) in enumerate(zip(x_offset, data[category])):
                    if value > 0.3:  # 只标注大于0.3%的值
                        ax.text(x, value + max(max(data[cat]) for cat in categories) * 0.01, f'{value:.1f}', 
                               ha='center', va='bottom', fontsize=7, rotation=0)

            # 设置标题和标签
            ax.set_title('PONA族类碳数分布图（含杂原子族类）', fontsize=18, fontweight='bold', pad=25)
            ax.set_xlabel('碳数', fontsize=14, fontweight='bold')
            ax.set_ylabel('质量百分比 (m%)', fontsize=14, fontweight='bold')
            
            # 设置x轴标签
            ax.set_xticks(x_positions)
            ax.set_xticklabels([f'C{i}' for i in carbon_range])
            
            # 设置y轴范围，确保显示所有数据
            max_value = max(max(data[cat]) for cat in categories) if any(data[cat] for cat in categories) else 1
            if max_value > 0:
                ax.set_ylim(0, max_value * 1.15)
            
            # 添加网格
            ax.grid(True, alpha=0.3, linestyle='--', axis='y')
            ax.set_axisbelow(True)
            
            # 添加图例（分两列显示）
            legend_labels = {
                'nP': '正构烷烃',
                'iP': '异构烷烃', 
                'O': '烯烃',
                'N': '环烷烃',
                'A': '芳烃',
                '含氧化合物': '含氧化合物',
                '含硫化合物': '含硫化合物',
                '含氮化合物': '含氮化合物',
                '其他': '其他'
            }
            handles = [plt.Rectangle((0,0),1,1, facecolor=colors[cat], alpha=0.8) for cat in categories]
            labels = [legend_labels[cat] for cat in categories]
            ax.legend(handles, labels, loc='upper right', fontsize=9, ncol=2)
            
            # 调整布局
            plt.tight_layout()

            # 生成输出文件名
            if output_dir is None:
                output_dir = "resources"
            
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            chart_filename = f"heteroatom_composition_distribution_{timestamp}.png"
            chart_path = os.path.join(output_dir, chart_filename)
            
            # 保存图表
            plt.savefig(chart_path, dpi=300, bbox_inches='tight', 
                       facecolor='white', edgecolor='none')
            plt.close()
            
            logger.info(f"含杂原子族类的族组成条形分布图已保存到: {chart_path}")
            logger.info(f"含杂原子族类的族组成条形分布图生成成功: {chart_path}")
            
            return chart_path

        except Exception as e:
            logger.error(f"生成含杂原子族类的族组成条形分布图失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return None

    def _insert_composition_chart_into_document(self, doc, chart_path):
        """将族组成条形分布图插入到Word文档中，专门处理#族组成条形分布图#占位符"""
        try:
            logger.info(f"正在将族组成条形分布图插入文档: {chart_path}")

            if not os.path.exists(chart_path):
                logger.error(f"族组成条形分布图文件不存在: {chart_path}")
                return

            chart_inserted = False

            # 方法1: 专门查找#族组成条形分布图#占位符
            for paragraph in doc.paragraphs:
                if "#族组成条形分布图#" in paragraph.text:
                    logger.info(f"找到族组成条形分布图占位符: {paragraph.text}")
                    # 清除占位符内容
                    paragraph.clear()
                    # 插入图表
                    run = paragraph.add_run()
                    run.add_picture(chart_path, width=Inches(6.5))
                    paragraph.alignment = 1  # 居中对齐
                    logger.info("族组成条形分布图已成功替换占位符")
                    chart_inserted = True
                    break

            # 方法2: 查找表格中的占位符
            if not chart_inserted:
                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            for paragraph in cell.paragraphs:
                                if "#族组成条形分布图#" in paragraph.text:
                                    logger.info(f"在表格中找到族组成条形分布图占位符: {paragraph.text}")
                                    # 清除占位符内容
                                    paragraph.clear()
                                    # 插入图表
                                    run = paragraph.add_run()
                                    run.add_picture(chart_path, width=Inches(5.5))  # 表格中稍小一些
                                    paragraph.alignment = 1  # 居中对齐
                                    logger.info("族组成条形分布图已成功替换表格中的占位符")
                                    chart_inserted = True
                                    break
                            if chart_inserted:
                                break
                        if chart_inserted:
                            break
                    if chart_inserted:
                        break

            # 方法3: 查找包含"族组成"或"分布图"关键词的段落
            if not chart_inserted:
                for paragraph in doc.paragraphs:
                    paragraph_text = paragraph.text.strip().lower()
                    if any(keyword in paragraph_text for keyword in
                           ['族组成', '分布图', '条形分布', '族类分布', 'composition', 'distribution']):
                        logger.info(f"在包含关键词的段落中插入族组成条形分布图: '{paragraph_text}'")
                        paragraph.clear()
                        run = paragraph.add_run()
                        run.add_picture(chart_path, width=Inches(6.5))
                        paragraph.alignment = 1
                        logger.info("族组成条形分布图已插入到包含关键词的段落中")
                        chart_inserted = True
                        break

            # 方法4: 如果仍未插入，在文档末尾添加
            if not chart_inserted:
                # 添加标题
                chart_title_paragraph = doc.add_paragraph()
                chart_title_run = chart_title_paragraph.add_run("图2 PONA族类碳数分布图（含杂原子族类）")
                chart_title_run.font.size = Pt(14)
                chart_title_run.font.bold = True
                chart_title_paragraph.alignment = 1

                # 添加图表
                chart_paragraph = doc.add_paragraph()
                chart_run = chart_paragraph.add_run()
                chart_run.add_picture(chart_path, width=Inches(6.5))
                chart_paragraph.alignment = 1

                logger.info("族组成条形分布图已添加到文档末尾")
                chart_inserted = True

            if chart_inserted:
                logger.info("族组成条形分布图插入成功")
            else:
                logger.warning("族组成条形分布图插入失败")

        except Exception as e:
            logger.error(f"插入族组成条形分布图到文档时发生错误: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _calculate_conclusion_statistics(self):
        """计算实验结论所需的统计数据（重写基类方法，支持含杂原子族类）"""
        try:
            if self.analysis_results is None:
                return {}
            
            # 基础统计
            total_peaks = len(self.analysis_results)
            
            # 计算定性峰数量和面积占比
            qualitative_stats = self._calculate_qualitative_analysis_statistics()
            identified_peak_count = qualitative_stats.get('identified_peak_count', 0)
            identified_area_ratio = qualitative_stats.get('identified_area_ratio', 0.0)
            
            # 计算含杂原子族类的质量占比（基于表3数据）
            heteroatom_distribution = self._calculate_total_distribution_by_secondary_category()
            
            stats = {
                'total_peaks': total_peaks,
                'identified_peaks': identified_peak_count, 
                'identified_area_ratio': identified_area_ratio,
                'sum_nP': heteroatom_distribution.get('nP', 0.0),
                'sum_iP': heteroatom_distribution.get('iP', 0.0),
                'sum_O': heteroatom_distribution.get('O', 0.0),
                'sum_N': heteroatom_distribution.get('N', 0.0),
                'sum_A': heteroatom_distribution.get('A', 0.0),
                'sum_oxygen_compounds': heteroatom_distribution.get('含氧化合物', 0.0),   # 含氧化合物
                'sum_sulfur_compounds': heteroatom_distribution.get('含硫化合物', 0.0),   # 含硫化合物
                'sum_nitrogen_compounds': heteroatom_distribution.get('含氮化合物', 0.0), # 含氮化合物
                'sum_others': heteroatom_distribution.get('其他', 0.0)                  # 其他化合物
            }
            
            logger.info(f"计算完成的含杂原子族类结论统计数据: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"计算含杂原子族类结论统计数据失败: {str(e)}")
            return {}

    def _replace_text_placeholders(self, text, stats):
        """替换文本中的占位符（重写基类方法，支持含杂原子族类）"""
        try:
            # 定义含杂原子族类的占位符映射
            placeholder_mapping = {
                '#Sum(nP)#': f"{stats.get('sum_nP', 0.0):.2f}",
                '#Sum(iP)#': f"{stats.get('sum_iP', 0.0):.2f}",
                '#Sum(O)#': f"{stats.get('sum_O', 0.0):.2f}",
                '#Sum(N)#': f"{stats.get('sum_N', 0.0):.2f}",
                '#Sum(A)#': f"{stats.get('sum_A', 0.0):.2f}",
                '#Sum(O)#': f"{stats.get('sum_oxygen_compounds', 0.0):.2f}",   # 含氧化合物（注意：占位符可能重复）
                '#Sum(N)#': f"{stats.get('sum_nitrogen_compounds', 0.0):.2f}", # 含氮化合物（注意：占位符可能重复）
                '#Sum(S)#': f"{stats.get('sum_sulfur_compounds', 0.0):.2f}",   # 含硫化合物
                '#Sum(others)#': f"{stats.get('sum_others', 0.0):.2f}"
            }
            
            new_text = text
            
            # 首先处理特殊的面积占比占位符（"占峰面积#峰号#%"）
            import re
            area_ratio_pattern = r'占峰面积#峰号#%'
            if re.search(area_ratio_pattern, new_text):
                area_ratio_value = f"{stats.get('identified_area_ratio', 0.0):.2f}"
                new_text = re.sub(area_ratio_pattern, f'占峰面积{area_ratio_value}%', new_text)
                logger.info(f"替换面积占比占位符为: 占峰面积{area_ratio_value}%")
            
            # 处理剩余的#峰号#占位符 - 需要根据上下文判断
            peak_placeholders = []
            peak_matches = list(re.finditer(r'#峰号#', new_text))
            
            for i, match in enumerate(peak_matches):
                start = max(0, match.start() - 50)
                end = min(len(new_text), match.end() + 50)
                context = new_text[start:end]
                
                if i == 0:  # 第一个#峰号# - 总峰数
                    value = str(stats.get('total_peaks', 0))
                elif i == 1:  # 第二个#峰号# - 定性峰数
                    value = str(stats.get('identified_peaks', 0))
                else:  # 其他情况，根据上下文判断
                    if any(keyword in context for keyword in ['定性', 'identified', '成功']):
                        value = str(stats.get('identified_peaks', 0))
                    else:
                        value = str(stats.get('total_peaks', 0))
                
                peak_placeholders.append(value)
                logger.info(f"#峰号#{i+1} 上下文: {context}, 替换为: {value}")
            
            # 替换#峰号#占位符
            for i, value in enumerate(peak_placeholders):
                new_text = new_text.replace('#峰号#', value, 1)
            
            # 特殊处理：由于实验结论中的占位符格式，需要按照实际文本内容进行精确替换
            # 从用户提供的图片可以看到，实际的占位符格式可能是这样的：
            # "#Sum(nP)#%, #Sum(iP)#%, #Sum(O)#%, #Sum(N)#%, #Sum(A)#%, #Sum(O)#%, #Sum(N)#%, #Sum(S)#%和#Sum(others)#%"
            
            # 先替换传统PONA分类
            new_text = new_text.replace('#Sum(nP)#', f"{stats.get('sum_nP', 0.0):.2f}")
            new_text = new_text.replace('#Sum(iP)#', f"{stats.get('sum_iP', 0.0):.2f}")
            
            # 对于重复的占位符，需要根据上下文进行区分
            # 第一个#Sum(O)#是烯烃，第二个#Sum(O)#是含氧化合物
            o_count = 0
            while '#Sum(O)#' in new_text:
                if o_count == 0:
                    # 第一个是烯烃
                    new_text = new_text.replace('#Sum(O)#', f"{stats.get('sum_O', 0.0):.2f}", 1)
                else:
                    # 第二个是含氧化合物
                    new_text = new_text.replace('#Sum(O)#', f"{stats.get('sum_oxygen_compounds', 0.0):.2f}", 1)
                o_count += 1
            
            # 对于重复的占位符#Sum(N)#，需要根据上下文进行区分
            # 第一个#Sum(N)#是环烷烃，第二个#Sum(N)#是含氮化合物
            n_count = 0
            while '#Sum(N)#' in new_text:
                if n_count == 0:
                    # 第一个是环烷烃
                    new_text = new_text.replace('#Sum(N)#', f"{stats.get('sum_N', 0.0):.2f}", 1)
                else:
                    # 第二个是含氮化合物
                    new_text = new_text.replace('#Sum(N)#', f"{stats.get('sum_nitrogen_compounds', 0.0):.2f}", 1)
                n_count += 1
            
            # 替换其他占位符
            new_text = new_text.replace('#Sum(A)#', f"{stats.get('sum_A', 0.0):.2f}")
            new_text = new_text.replace('#Sum(S)#', f"{stats.get('sum_sulfur_compounds', 0.0):.2f}")
            new_text = new_text.replace('#Sum(others)#', f"{stats.get('sum_others', 0.0):.2f}")
            
            logger.info(f"含杂原子族类占位符替换完成")
            return new_text
            
        except Exception as e:
            logger.error(f"替换含杂原子族类文本占位符失败: {str(e)}")
            return text

    # 以下方法直接继承自BaseReportGenerator基类，无需重复实现：
    # - _populate_physical_properties_table()
    # - _calculate_physical_properties()
    # - _find_column()
    # - _populate_sample_info_table()
    # - _populate_signature_table()
    # - _generate_summary_statistics()
    # - _generate_pona_chart()
    # - _insert_chart_into_document() 