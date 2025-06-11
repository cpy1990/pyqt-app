"""
PONA分析报告生成器 - 油品族组成和碳数分析报告

该模块负责生成油品族组成和碳数分析报告，包括：
1. 样品基本信息填充
2. 色谱峰柱状图生成和插入
3. 油品族组成分析表格
4. 碳数分析表格
5. 其他专用统计信息

基于BaseReportGenerator基类扩展
"""

import os
import pandas as pd
from datetime import datetime
from .logger import get_logger
from .base_report_generator import BaseReportGenerator
import docx
import shutil
from docx.shared import Inches, Pt

logger = get_logger(__name__)


class OilCompositionReportGenerator(BaseReportGenerator):
    """油品族组成和碳数分析报告生成器"""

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
        生成油品族组成和碳数分析Word报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            str: 生成的报告文件路径，失败时返回None
        """
        try:
            self.progress_updated.emit(85, "正在生成油品族组成和碳数分析报告...")

            if self.analysis_results is None:
                raise ValueError("没有可生成报告的数据")

            # 模板文件路径
            template_path = os.path.join("resources", "report_template", "PONA分析报告–油品族组成和碳数分析报告.docx")

            logger.info(f"使用模板文件: {template_path}")
            if not os.path.exists(template_path):
                raise FileNotFoundError(f"报告模板文件不存在: {template_path}")

            # 如果没有指定输出路径，自动生成文件名
            if output_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output_path = f"PONA油品族组成和碳数分析报告_{timestamp}.docx"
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
            logger.info("生成族组成条形分布图")
            composition_chart_path = self._generate_composition_distribution_chart(chart_output_dir)
            
            if composition_chart_path and os.path.exists(composition_chart_path):
                self._insert_composition_chart_into_document(doc, composition_chart_path)
                logger.info("族组成条形分布图插入成功")
            else:
                logger.warning("族组成条形分布图生成失败，跳过插入")

            # 保存文档
            doc.save(output_path)
            logger.info("文档保存成功")

            logger.info(f"油品族组成和碳数分析报告生成成功: {output_path}")
            self.progress_updated.emit(100, "油品族组成和碳数分析报告生成完成")
            self.report_completed.emit(output_path)

            return output_path

        except Exception as e:
            error_msg = f"生成油品族组成和碳数分析报告失败: {str(e)}"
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
                    if is_qualitative_table:
                        break

                # 判断表格类型并进行相应处理
                if is_qualitative_table:
                    logger.info(f"表格 {i + 1} 识别为定性分析结果表格")
                    self._populate_qualitative_analysis_table(table)
                elif "基本信息" in first_cell_text or "样品信息" in first_cell_text:
                    logger.info(f"表格 {i + 1} 识别为基本信息表格")
                    self._populate_sample_info_table(table, sample_info)
                elif "族组成" in first_cell_text or "composition" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为族组成分析表格")
                    self._populate_composition_table(table)
                elif first_cell_text == "碳数" or "carbon" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为碳数分析表格")
                    self._populate_carbon_number_table(table)
                elif "物性计算结果" in first_cell_text or any(keyword in first_cell_text for keyword in ["研究法辛烷值", "马达法辛烷值", "密度", "芳潜含量"]):
                    logger.info(f"表格 {i + 1} 识别为物性计算结果表格")
                    self._populate_physical_properties_table(table)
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
        """填充族组成分析表格"""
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

    def _populate_carbon_number_table(self, table):
        """填充碳数分析表格"""
        try:
            logger.info("开始填充碳数分析表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过碳数分析表格填充")
                return

            # 打印表格结构用于调试
            logger.info(f"碳数表格行数: {len(table.rows)}, 列数: {len(table.columns) if table.rows else 0}")
            for i, row in enumerate(table.rows):
                row_text = [cell.text.strip() for cell in row.cells]
                logger.info(f"第{i+1}行: {row_text}")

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
        """动态添加碳数行到表格"""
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
                
                # 设置碳数列
                new_row.cells[0].text = str(carbon_num)
                
                # 获取该碳数的统计数据
                stats = carbon_distribution_stats.get(carbon_num, {
                    'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 'Other': 0.0
                })
                
                # 填充数据列（保留两位小数）
                if num_cols > 1:
                    new_row.cells[1].text = f"{stats.get('nP', 0.0):.2f}"
                if num_cols > 2:
                    new_row.cells[2].text = f"{stats.get('iP', 0.0):.2f}"
                if num_cols > 3:
                    new_row.cells[3].text = f"{stats.get('O', 0.0):.2f}"
                if num_cols > 4:
                    new_row.cells[4].text = f"{stats.get('N', 0.0):.2f}"
                if num_cols > 5:
                    new_row.cells[5].text = f"{stats.get('A', 0.0):.2f}"
                if num_cols > 6:
                    new_row.cells[6].text = f"{stats.get('Other', 0.0):.2f}"
                if num_cols > 7:
                    total_percent = sum(stats.values())
                    new_row.cells[7].text = f"{total_percent:.2f}"
                
                logger.info(f"✅ 添加C{carbon_num}行: {[cell.text for cell in new_row.cells]}")
            
            # 添加总计行（不添加#Int行）
            total_row = table.add_row()
            total_row.cells[0].text = "总计"
            if num_cols > 1:
                total_row.cells[1].text = f"{total_stats.get('nP', 0.0):.2f}"
            if num_cols > 2:
                total_row.cells[2].text = f"{total_stats.get('iP', 0.0):.2f}"
            if num_cols > 3:
                total_row.cells[3].text = f"{total_stats.get('O', 0.0):.2f}"
            if num_cols > 4:
                total_row.cells[4].text = f"{total_stats.get('N', 0.0):.2f}"
            if num_cols > 5:
                total_row.cells[5].text = f"{total_stats.get('A', 0.0):.2f}"
            if num_cols > 6:
                total_row.cells[6].text = f"{total_stats.get('Other', 0.0):.2f}"
            if num_cols > 7:
                total_sum = sum(total_stats.values())
                total_row.cells[7].text = f"{total_sum:.2f}"
            
            logger.info(f"✅ 添加总计行: {[cell.text for cell in total_row.cells]}")
            logger.info(f"🎉 动态添加完成，表格现在有 {len(table.rows)} 行")
            
        except Exception as e:
            logger.error(f"动态添加碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _find_max_carbon_with_data(self, carbon_distribution_stats):
        """找到最大有数据的碳数，用于确定表格行数"""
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
        """填充现有的碳数行"""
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
                        
                        # 从统计数据中获取对应的数据，如果没有则使用默认值0.0
                        stats = carbon_distribution_stats.get(carbon_num, {
                            'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 'Other': 0.0
                        })
                        
                        # 填充各列数据（所有值都填充，包括0值，保留两位小数）
                        if len(cells) > 1:
                            cells[1].text = f"{stats.get('nP', 0.0):.2f}"
                        if len(cells) > 2:
                            cells[2].text = f"{stats.get('iP', 0.0):.2f}"
                        if len(cells) > 3:
                            cells[3].text = f"{stats.get('O', 0.0):.2f}"
                        if len(cells) > 4:
                            cells[4].text = f"{stats.get('N', 0.0):.2f}"
                        if len(cells) > 5:
                            cells[5].text = f"{stats.get('A', 0.0):.2f}"
                        if len(cells) > 6:
                            cells[6].text = f"{stats.get('Other', 0.0):.2f}"
                        if len(cells) > 7:
                            total_percent = sum(stats.values())
                            cells[7].text = f"{total_percent:.2f}"
                        
                        filled_rows += 1
                        logger.info(f"✅ 填充C{carbon_num}行完成")
                    
                    except (ValueError, TypeError) as e:
                        logger.warning(f"解析碳数失败: '{first_cell}', 错误: {e}")
                        continue
                
                elif first_cell == "总计":
                    # 只处理总计行，跳过#Int行
                    logger.info(f"处理{first_cell}行")
                    
                    # 填充总计行数据（所有值都填充，包括0值，保留两位小数）
                    if len(cells) > 1:
                        cells[1].text = f"{total_stats.get('nP', 0.0):.2f}"
                    if len(cells) > 2:
                        cells[2].text = f"{total_stats.get('iP', 0.0):.2f}"
                    if len(cells) > 3:
                        cells[3].text = f"{total_stats.get('O', 0.0):.2f}"
                    if len(cells) > 4:
                        cells[4].text = f"{total_stats.get('N', 0.0):.2f}"
                    if len(cells) > 5:
                        cells[5].text = f"{total_stats.get('A', 0.0):.2f}"
                    if len(cells) > 6:
                        cells[6].text = f"{total_stats.get('Other', 0.0):.2f}"
                    if len(cells) > 7:
                        total_sum = sum(total_stats.values())
                        cells[7].text = f"{total_sum:.2f}"
                    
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
        """处理一般表格，替换占位符"""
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
        """替换段落中的占位符"""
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

    def _calculate_composition_statistics(self):
        """计算族组成统计"""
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

    def _calculate_carbon_distribution_by_secondary_category(self):
        """根据物质类别（二级分类）计算各碳数下各分类的质量占比"""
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

            # 定义二级分类到PONA分类的映射
            category_mapping = {
                '正构烷烃': 'nP',
                '异构烷烃': 'iP',
                '链烯烃': 'O',
                '环烯烃': 'O',
                '环烷烃': 'N',
                '烷基苯': 'A',
                '一环芳烃': 'A',
                '多环芳烃': 'A',
                '醇类': 'Other',
                '酮类': 'Other',
                '酚类': 'Other',
                '醛类': 'Other',
                '酯类': 'Other',
                '酸类': 'Other',
                '腈类': 'Other',
                '吡咯类': 'Other',
                '苯胺类': 'Other',
                '吡啶类': 'Other',
                '硫醇类': 'Other',
                '炔类': 'Other',
                '其他化合物': 'Other'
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
                
                # 映射二级分类到PONA分类
                pona_category = category_mapping.get(str(secondary_category).strip(), 'Other')
                
                if carbon_num not in carbon_stats:
                    carbon_stats[carbon_num] = {
                        'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 'Other': 0.0
                    }
                
                # 计算质量百分比
                mass_percent = (mass / total_mass) * 100
                carbon_stats[carbon_num][pona_category] += mass_percent

            logger.info(f"计算完成，共有 {len(carbon_stats)} 个碳数的分布数据")
            for carbon_num, data in carbon_stats.items():
                logger.info(f"  C{carbon_num}: {data}")

            return carbon_stats
        except Exception as e:
            logger.error(f"计算碳数分布失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _calculate_total_distribution_by_secondary_category(self):
        """计算总的分类分布"""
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

            # 定义二级分类到PONA分类的映射
            category_mapping = {
                '正构烷烃': 'nP',
                '异构烷烃': 'iP',
                '链烯烃': 'O',
                '环烯烃': 'O',
                '环烷烃': 'N',
                '烷基苯': 'A',
                '一环芳烃': 'A',
                '多环芳烃': 'A',
                '醇类': 'Other',
                '酮类': 'Other',
                '酚类': 'Other',
                '醛类': 'Other',
                '酯类': 'Other',
                '酸类': 'Other',
                '腈类': 'Other',
                '吡咯类': 'Other',
                '苯胺类': 'Other',
                '吡啶类': 'Other',
                '硫醇类': 'Other',
                '炔类': 'Other',
                '其他化合物': 'Other'
            }

            # 计算各化合物的质量
            total_mass_by_category = {
                'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 'Other': 0.0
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
                
                # 映射二级分类到PONA分类
                pona_category = category_mapping.get(str(secondary_category).strip(), 'Other')
                total_mass_by_category[pona_category] += mass

            # 计算百分比
            if total_mass > 0:
                for category in total_mass_by_category:
                    total_mass_by_category[category] = (total_mass_by_category[category] / total_mass) * 100

            logger.info(f"总分布计算完成: {total_mass_by_category}")
            return total_mass_by_category
        except Exception as e:
            logger.error(f"计算总分布失败: {str(e)}")
            return {}

    def _populate_qualitative_analysis_table(self, table):
        """填充定性分析结果表格"""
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
            logger.info(f"表格行数: {len(table.rows)}")
            for i, row in enumerate(table.rows):
                row_text = [cell.text.strip() for cell in row.cells]
                logger.info(f"第{i+1}行: {row_text}")
            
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
        """计算定性分析统计数据"""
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

    def _populate_physical_properties_table(self, table):
        """填充物性计算结果表格"""
        try:
            logger.info("开始填充物性计算结果表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过物性计算结果表格填充")
                return

            # 计算物性参数
            physical_properties = self._calculate_physical_properties()
            logger.info(f"计算得到的物性参数: {physical_properties}")
            
            # 定义物性参数映射
            property_mapping = {
                "研究法辛烷值(RON)": physical_properties.get("ron", ""),
                "马达法辛烷值(MON)": physical_properties.get("mon", ""),
                "密度(g/cm³)": physical_properties.get("density", ""),
                "芳潜含量(m%)": physical_properties.get("aromatic_potential", ""),
                "碳元素含量(C, m%)": physical_properties.get("carbon_content", ""),
                "氢元素含量(H, m%)": physical_properties.get("hydrogen_content", ""),
                "碳氢比计算值": physical_properties.get("carbon_hydrogen_ratio", "")
            }
            
            # 打印表格结构用于调试
            logger.info(f"物性表格行数: {len(table.rows)}")
            for i, row in enumerate(table.rows):
                row_text = [cell.text.strip() for cell in row.cells]
                logger.info(f"第{i+1}行: {row_text}")
            
            # 遍历表格，根据内容填充数据
            filled_count = 0
            for i, row in enumerate(table.rows):
                cells = row.cells
                
                # 处理左侧的参数（第0列和第1列）
                if len(cells) >= 2:
                    property_name = cells[0].text.strip()
                    logger.info(f"检查左侧物性参数: '{property_name}'")
                    
                    # 查找匹配的物性参数
                    matched = False
                    for key, value in property_mapping.items():
                        if key in property_name or property_name in key:
                            old_value = cells[1].text.strip()
                            cells[1].text = str(value)
                            filled_count += 1
                            matched = True
                            logger.info(f"✅ 填充左侧物性参数 '{property_name}': '{old_value}' -> '{value}'")
                            break
                    
                    if not matched:
                        # 如果没有直接匹配，尝试关键词匹配
                        if any(keyword in property_name for keyword in ["研究法", "RON"]):
                            cells[1].text = str(physical_properties.get("ron", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充RON: '{cells[1].text}'")
                        elif any(keyword in property_name for keyword in ["马达法", "MON"]):
                            cells[1].text = str(physical_properties.get("mon", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充MON: '{cells[1].text}'")
                        elif "密度" in property_name:
                            cells[1].text = str(physical_properties.get("density", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充密度: '{cells[1].text}'")
                        elif "芳潜" in property_name:
                            cells[1].text = str(physical_properties.get("aromatic_potential", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充芳潜含量: '{cells[1].text}'")
                
                # 处理右侧的参数（第2列和第3列）
                if len(cells) >= 4:
                    property_name_right = cells[2].text.strip()
                    logger.info(f"检查右侧物性参数: '{property_name_right}'")
                    
                    # 只处理非空的参数名称
                    if property_name_right and property_name_right != '':
                        # 查找匹配的物性参数
                        matched_right = False
                        for key, value in property_mapping.items():
                            if key in property_name_right or property_name_right in key:
                                old_value = cells[3].text.strip()
                                if value != "":  # 只填充有值的数据
                                    cells[3].text = str(value)
                                    filled_count += 1
                                    matched_right = True
                                    logger.info(f"✅ 填充右侧物性参数 '{property_name_right}': '{old_value}' -> '{value}'")
                                break
                        
                        if not matched_right:
                            # 如果没有直接匹配，尝试关键词匹配
                            if "碳元素" in property_name_right or "碳含量" in property_name_right:
                                carbon_value = physical_properties.get("carbon_content", "")
                                if carbon_value != "":
                                    cells[3].text = str(carbon_value)
                                    filled_count += 1
                                    logger.info(f"✅ 通过关键词匹配填充碳元素含量: '{carbon_value}'")
                            elif "氢元素" in property_name_right or "氢含量" in property_name_right:
                                hydrogen_value = physical_properties.get("hydrogen_content", "")
                                if hydrogen_value != "":
                                    cells[3].text = str(hydrogen_value)
                                    filled_count += 1
                                    logger.info(f"✅ 通过关键词匹配填充氢元素含量: '{hydrogen_value}'")
                            elif "碳氢比" in property_name_right:
                                ratio_value = physical_properties.get("carbon_hydrogen_ratio", "")
                                if ratio_value != "":
                                    cells[3].text = str(ratio_value)
                                    filled_count += 1
                                    logger.info(f"✅ 通过关键词匹配填充碳氢比: '{ratio_value}'")

            logger.info(f"物性计算结果表格填充完成，共填充 {filled_count} 个参数")
        except Exception as e:
            logger.error(f"填充物性计算结果表格失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _calculate_physical_properties(self):
        """计算物性参数"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找相关列
            mass_percent_column = self._find_column(['质量百分比(m%)', '质量百分比', 'Mass Percent'])
            ron_column = self._find_column(['RON', '研究法辛烷值'])
            mon_column = self._find_column(['MON', '马达法辛烷值'])
            density_column = self._find_column(['密度（g/cm3）', '密度', 'Density'])
            aromatic_potential_column = self._find_column(['芳潜转化系数', '芳潜系数', 'Aromatic Potential'])
            carbon_content_column = self._find_column(['样品碳含量(C%)', '碳含量', 'Carbon Content'])
            hydrogen_content_column = self._find_column(['样品氢含量(H%)', '氢含量', 'Hydrogen Content'])
            
            logger.info(f"找到的列: 质量百分比={mass_percent_column}, RON={ron_column}, MON={mon_column}, "
                       f"密度={density_column}, 芳潜={aromatic_potential_column}, "
                       f"碳含量={carbon_content_column}, 氢含量={hydrogen_content_column}")

            # 筛选有效数据行
            valid_rows = []
            for idx, row in self.analysis_results.iterrows():
                # 检查是否有匹配的化合物
                match_result = str(row.get('匹配结果', '')).strip()
                match_status = str(row.get('匹配状态', '')).strip()
                
                # 有效行条件：有匹配结果且匹配状态为成功
                if (match_result and match_result != '' and match_result != '请选择...' and
                    match_status in ['匹配成功', '匹配完成', '参考峰', '校正匹配成功']):
                    valid_rows.append(idx)
            
            if not valid_rows:
                logger.warning("没有找到有效的匹配数据行")
                return {}
            
            logger.info(f"找到 {len(valid_rows)} 行有效数据")

            # 计算加权平均值
            properties = {}
            
            # 1. 计算研究法辛烷值(RON) - 基于质量百分比的加权平均
            if mass_percent_column and ron_column:
                total_weight = 0.0
                weighted_ron = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    ron_value = pd.to_numeric(self.analysis_results.loc[idx, ron_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(ron_value) and mass_percent > 0:
                        weighted_ron += ron_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['ron'] = f"{(weighted_ron / total_weight):.2f}"
                    logger.info(f"计算RON: {weighted_ron:.4f} / {total_weight:.4f} = {properties['ron']}")
                else:
                    properties['ron'] = ""
                    logger.warning("无法计算RON，总权重为0")
            else:
                properties['ron'] = ""
                logger.warning(f"缺少RON计算所需列: 质量百分比={mass_percent_column}, RON={ron_column}")

            # 2. 计算马达法辛烷值(MON) - 基于质量百分比的加权平均
            if mass_percent_column and mon_column:
                total_weight = 0.0
                weighted_mon = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    mon_value = pd.to_numeric(self.analysis_results.loc[idx, mon_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(mon_value) and mass_percent > 0:
                        weighted_mon += mon_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['mon'] = f"{(weighted_mon / total_weight):.2f}"
                    logger.info(f"计算MON: {weighted_mon:.4f} / {total_weight:.4f} = {properties['mon']}")
                else:
                    properties['mon'] = ""
                    logger.warning("无法计算MON，总权重为0")
            else:
                properties['mon'] = ""
                logger.warning(f"缺少MON计算所需列: 质量百分比={mass_percent_column}, MON={mon_column}")

            # 3. 计算密度 - 基于质量百分比的加权平均
            if mass_percent_column and density_column:
                total_weight = 0.0
                weighted_density = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    density_value = pd.to_numeric(self.analysis_results.loc[idx, density_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(density_value) and mass_percent > 0:
                        weighted_density += density_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['density'] = f"{(weighted_density / total_weight):.4f}"
                    logger.info(f"计算密度: {weighted_density:.6f} / {total_weight:.4f} = {properties['density']}")
                else:
                    properties['density'] = ""
                    logger.warning("无法计算密度，总权重为0")
            else:
                properties['density'] = ""
                logger.warning(f"缺少密度计算所需列: 质量百分比={mass_percent_column}, 密度={density_column}")

            # 4. 计算芳潜含量 - 基于质量百分比的加权平均
            if mass_percent_column and aromatic_potential_column:
                total_weight = 0.0
                weighted_aromatic = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    aromatic_value = pd.to_numeric(self.analysis_results.loc[idx, aromatic_potential_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(aromatic_value) and mass_percent > 0:
                        weighted_aromatic += aromatic_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['aromatic_potential'] = f"{(weighted_aromatic / total_weight):.2f}"
                    logger.info(f"计算芳潜含量: {weighted_aromatic:.4f} / {total_weight:.4f} = {properties['aromatic_potential']}")
                else:
                    properties['aromatic_potential'] = ""
                    logger.warning("无法计算芳潜含量，总权重为0")
            else:
                properties['aromatic_potential'] = ""
                logger.warning(f"缺少芳潜含量计算所需列: 质量百分比={mass_percent_column}, 芳潜={aromatic_potential_column}")

            # 5. 碳元素含量 - 优先使用原始数据，然后使用计算值
            carbon_content_value = None
            
            # 首先尝试从原始的中间表格数据中获取（如果存在的话）
            if hasattr(self, 'original_results_data') and self.original_results_data is not None:
                # 查找原始数据中的碳含量列
                for col in self.original_results_data.columns:
                    if '碳' in str(col) and ('含量' in str(col) or '%' in str(col)):
                        try:
                            carbon_content_value = pd.to_numeric(self.original_results_data[col].iloc[0], errors='coerce')
                            if pd.notna(carbon_content_value) and carbon_content_value > 0:
                                logger.info(f"从原始数据获取碳元素含量: {carbon_content_value}")
                                break
                        except (IndexError, TypeError):
                            continue
            
            # 如果原始数据中没有找到，使用当前数据
            if carbon_content_value is None or pd.isna(carbon_content_value):
                if carbon_content_column and valid_rows:
                    carbon_content_value = pd.to_numeric(self.analysis_results.loc[valid_rows[0], carbon_content_column], errors='coerce')
                    logger.info(f"从处理后数据获取碳元素含量: {carbon_content_value}")
            
            if pd.notna(carbon_content_value) and carbon_content_value > 0:
                properties['carbon_content'] = f"{carbon_content_value:.2f}"
                logger.info(f"最终碳元素含量: {properties['carbon_content']}")
            else:
                properties['carbon_content'] = ""
                logger.warning("碳元素含量数据无效或为零")

            # 6. 氢元素含量 - 优先使用原始数据，然后使用计算值
            hydrogen_content_value = None
            
            # 首先尝试从原始的中间表格数据中获取（如果存在的话）
            if hasattr(self, 'original_results_data') and self.original_results_data is not None:
                # 查找原始数据中的氢含量列
                for col in self.original_results_data.columns:
                    if '氢' in str(col) and ('含量' in str(col) or '%' in str(col)):
                        try:
                            hydrogen_content_value = pd.to_numeric(self.original_results_data[col].iloc[0], errors='coerce')
                            if pd.notna(hydrogen_content_value) and hydrogen_content_value > 0:
                                logger.info(f"从原始数据获取氢元素含量: {hydrogen_content_value}")
                                break
                        except (IndexError, TypeError):
                            continue
            
            # 如果原始数据中没有找到，使用当前数据
            if hydrogen_content_value is None or pd.isna(hydrogen_content_value):
                if hydrogen_content_column and valid_rows:
                    hydrogen_content_value = pd.to_numeric(self.analysis_results.loc[valid_rows[0], hydrogen_content_column], errors='coerce')
                    logger.info(f"从处理后数据获取氢元素含量: {hydrogen_content_value}")
            
            if pd.notna(hydrogen_content_value) and hydrogen_content_value > 0:
                properties['hydrogen_content'] = f"{hydrogen_content_value:.2f}"
                logger.info(f"最终氢元素含量: {properties['hydrogen_content']}")
            else:
                properties['hydrogen_content'] = ""
                logger.warning("氢元素含量数据无效或为零")

            # 7. 碳氢比计算值 - 碳元素含量/氢元素含量
            if properties.get('carbon_content') and properties.get('hydrogen_content'):
                try:
                    carbon_val = float(properties['carbon_content'])
                    hydrogen_val = float(properties['hydrogen_content'])
                    if hydrogen_val > 0:
                        carbon_hydrogen_ratio = carbon_val / hydrogen_val
                        properties['carbon_hydrogen_ratio'] = f"{carbon_hydrogen_ratio:.3f}"
                        logger.info(f"计算碳氢比: {carbon_val} / {hydrogen_val} = {properties['carbon_hydrogen_ratio']}")
                    else:
                        properties['carbon_hydrogen_ratio'] = ""
                        logger.warning("氢元素含量为0，无法计算碳氢比")
                except (ValueError, TypeError):
                    properties['carbon_hydrogen_ratio'] = ""
                    logger.warning("碳氢比计算失败，数据格式错误")
            else:
                properties['carbon_hydrogen_ratio'] = ""
                logger.warning("缺少碳或氢元素含量，无法计算碳氢比")

            logger.info(f"物性参数计算完成: {properties}")
            return properties

        except Exception as e:
            logger.error(f"计算物性参数失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _find_column(self, possible_names):
        """查找匹配的列名"""
        if self.analysis_results is None:
            return None
            
        for col_name in self.analysis_results.columns:
            for possible_name in possible_names:
                if possible_name in col_name:
                    return col_name
        return None 

    def _insert_composition_chart_into_document(self, doc, chart_path):
        """将族组成条形分布图插入到Word文档中"""
        try:
            logger.info(f"正在将族组成条形分布图插入文档: {chart_path}")
            
            if not os.path.exists(chart_path):
                logger.error(f"族组成条形分布图文件不存在: {chart_path}")
                return

            chart_inserted = False

            # 查找族组成条形分布图的专用占位符
            composition_placeholder_patterns = [
                "#族组成条形分布图#",
                "#族组成分布图#",
                "#碳数分布图#",
                "#条形分布图#"
            ]
            
            for paragraph in doc.paragraphs:
                for pattern in composition_placeholder_patterns:
                    if pattern in paragraph.text:
                        logger.info(f"找到族组成条形分布图占位符: {pattern}")
                        paragraph.clear()
                        run = paragraph.add_run()
                        run.add_picture(chart_path, width=Inches(7))
                        paragraph.alignment = 1  # 居中对齐
                        logger.info("族组成条形分布图已成功替换占位符")
                        chart_inserted = True
                        break
                if chart_inserted:
                    break

            # 如果没有找到专用占位符，在文档末尾添加
            if not chart_inserted:
                # 添加图表标题
                chart_title_paragraph = doc.add_paragraph()
                chart_title_run = chart_title_paragraph.add_run("图2 族组成条形分布图")
                chart_title_run.font.size = Pt(14)
                chart_title_run.font.bold = True
                chart_title_paragraph.alignment = 1

                # 添加图表
                chart_paragraph = doc.add_paragraph()
                chart_run = chart_paragraph.add_run()
                chart_run.add_picture(chart_path, width=Inches(7))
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

 