"""
PONA分析报告生成器 - 族类内各类化合物占比分析报告

该模块负责生成族类内各类化合物占比分析报告，包括：
1. 样品基本信息填充
2. 色谱峰柱状图生成和插入
3. 族类内化合物占比分析表格
4. 详细的化合物分布统计
5. 其他专用统计信息

基于BaseReportGenerator基类扩展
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


class CompoundRatioReportGenerator(BaseReportGenerator):
    """族类内各类化合物占比分析报告生成器"""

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
        生成族类内各类化合物占比分析Word报告
        
        Args:
            output_path (str, optional): 输出文件路径
            
        Returns:
            str: 生成的报告文件路径，失败时返回None
        """
        try:
            self.progress_updated.emit(85, "正在生成族类内各类化合物占比分析报告...")

            if self.analysis_results is None:
                raise ValueError("没有可生成报告的数据")

            # 模板文件路径
            template_path = get_report_template_path("PONA分析报告–族类内各类化合物占比分析.docx")

            logger.info(f"使用模板文件: {template_path}")

            # 如果没有指定输出路径，自动生成文件名
            if output_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output_path = f"PONA族类内各类化合物占比分析报告_{timestamp}.docx"
                logger.info(f"自动生成输出路径: {output_path}")

            logger.info(f"将保存报告到: {output_path}")

            # 复制模板文件到输出路径
            shutil.copy(template_path, output_path)
            logger.info("模板文件复制成功")

            # 打开复制后的文档
            doc = docx.Document(output_path)
            logger.info("成功打开Word文档")

            # 获取样品信息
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
            logger.info("生成族组成条形分布图")
            composition_chart_path = self._generate_composition_distribution_chart(chart_output_dir)
            
            if composition_chart_path and os.path.exists(composition_chart_path):
                self._insert_composition_chart_into_document(doc, composition_chart_path)
                logger.info("族组成条形分布图插入成功")
            else:
                logger.warning("族组成条形分布图生成失败，跳过插入")

            # 3. 生成并插入杂原子族组成碳数分布图
            logger.info("生成杂原子族组成碳数分布图")
            heteroatom_chart_path = self._generate_heteroatom_distribution_chart(chart_output_dir)
            
            if heteroatom_chart_path and os.path.exists(heteroatom_chart_path):
                self._insert_heteroatom_chart_into_document(doc, heteroatom_chart_path)
                logger.info("杂原子族组成碳数分布图插入成功")
            else:
                logger.warning("杂原子族组成碳数分布图生成失败，跳过插入")

            # 保存文档
            doc.save(output_path)
            logger.info("文档保存成功")

            logger.info(f"族类内各类化合物占比分析报告生成成功: {output_path}")
            self.progress_updated.emit(100, "族类内各类化合物占比分析报告生成完成")
            self.report_completed.emit(output_path)

            return output_path

        except Exception as e:
            error_msg = f"生成族类内各类化合物占比分析报告失败: {str(e)}"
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

                # 判断表格类型并进行相应处理
                if "基本信息" in first_cell_text or "样品信息" in first_cell_text:
                    logger.info(f"表格 {i + 1} 识别为基本信息表格")
                    self._populate_sample_info_table(table, sample_info)
                elif first_cell_text == "分类" or "PONA族类碳数分布" in first_cell_text or (first_cell_text in ["分类", "Carbon Number", "碳数"] and self._is_pona_carbon_distribution_table(table)):
                    logger.info(f"表格 {i + 1} 识别为PONA族类碳数分布表格")
                    self._populate_pona_carbon_distribution_table(table)
                elif "石蜡烷" in first_cell_text or "paraffin" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为石蜡烷占比表格")
                    self._populate_paraffin_ratio_table(table)
                elif "烯烃" in first_cell_text or "olefin" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为烯烃占比表格")
                    self._populate_olefin_ratio_table(table)
                elif "环烷烃" in first_cell_text or "naphthene" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为环烷烃占比表格")
                    self._populate_naphthene_ratio_table(table)
                elif "芳烃" in first_cell_text or "aromatic" in first_cell_text.lower():
                    logger.info(f"表格 {i + 1} 识别为芳烃占比表格")
                    self._populate_aromatic_ratio_table(table)
                elif "杂原子族类碳数分布" in first_cell_text or (first_cell_text == "族" and self._is_heteroatom_carbon_distribution_table(table)):
                    logger.info(f"表格 {i + 1} 识别为杂原子族类碳数分布表格")
                    self._populate_heteroatom_carbon_distribution_table(table)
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



    def _populate_paraffin_ratio_table(self, table):
        """填充石蜡烷占比表格"""
        try:
            logger.info("开始填充石蜡烷占比表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过石蜡烷占比表格填充")
                return

            # 计算石蜡烷类内部占比
            paraffin_stats = self._calculate_category_internal_ratio("石蜡烷")
            
            # 填充表格数据
            self._fill_ratio_table(table, paraffin_stats)

            logger.info("石蜡烷占比表格填充完成")
        except Exception as e:
            logger.error(f"填充石蜡烷占比表格失败: {str(e)}")

    def _populate_olefin_ratio_table(self, table):
        """填充烯烃占比表格"""
        try:
            logger.info("开始填充烯烃占比表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过烯烃占比表格填充")
                return

            # 计算烯烃类内部占比
            olefin_stats = self._calculate_category_internal_ratio("烯烃")
            
            # 填充表格数据
            self._fill_ratio_table(table, olefin_stats)

            logger.info("烯烃占比表格填充完成")
        except Exception as e:
            logger.error(f"填充烯烃占比表格失败: {str(e)}")

    def _populate_naphthene_ratio_table(self, table):
        """填充环烷烃占比表格"""
        try:
            logger.info("开始填充环烷烃占比表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过环烷烃占比表格填充")
                return

            # 计算环烷烃类内部占比
            naphthene_stats = self._calculate_category_internal_ratio("环烷烃")
            
            # 填充表格数据
            self._fill_ratio_table(table, naphthene_stats)

            logger.info("环烷烃占比表格填充完成")
        except Exception as e:
            logger.error(f"填充环烷烃占比表格失败: {str(e)}")

    def _populate_aromatic_ratio_table(self, table):
        """填充芳烃占比表格"""
        try:
            logger.info("开始填充芳烃占比表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过芳烃占比表格填充")
                return

            # 计算芳烃类内部占比
            aromatic_stats = self._calculate_category_internal_ratio("芳烃")
            
            # 填充表格数据
            self._fill_ratio_table(table, aromatic_stats)

            logger.info("芳烃占比表格填充完成")
        except Exception as e:
            logger.error(f"填充芳烃占比表格失败: {str(e)}")

    def _fill_ratio_table(self, table, ratio_stats):
        """填充占比表格的通用方法"""
        try:
            row_index = 1  # 从第二行开始（跳过表头）
            
            for compound_type in sorted(ratio_stats.keys()):
                if row_index >= len(table.rows):
                    # 如果表格行数不够，添加新行
                    new_row = table.add_row()
                    cells = new_row.cells
                else:
                    cells = table.rows[row_index].cells
                
                stats = ratio_stats[compound_type]
                
                # 填充数据：化合物类型、数量、质量占比%、体积占比%
                if len(cells) > 0:
                    cells[0].text = compound_type
                if len(cells) > 1:
                    cells[1].text = str(stats.get('count', 0))
                if len(cells) > 2:
                    cells[2].text = f"{stats.get('mass_ratio', 0.0):.2f}"
                if len(cells) > 3:
                    cells[3].text = f"{stats.get('volume_ratio', 0.0):.2f}"
                
                row_index += 1

        except Exception as e:
            logger.error(f"填充占比表格失败: {str(e)}")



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

    def _calculate_category_internal_ratio(self, target_category):
        """计算族类内部各类化合物的占比"""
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

            # 过滤出目标族类的数据
            category_data = self.analysis_results[self.analysis_results[category_column] == target_category]
            
            if len(category_data) == 0:
                logger.warning(f"未找到{target_category}类的数据")
                return {}

            # 查找二级分类列或具体化合物名称列
            subtype_column = None
            for col_name in ['物质类别（二级分类）', '物质类别_二级', '化合物名称', '单体名称']:
                if col_name in category_data.columns:
                    subtype_column = col_name
                    break

            if subtype_column is None:
                logger.warning(f"未找到{target_category}的二级分类列")
                return {}

            # 计算该族类的总质量和体积百分比
            total_mass = 0.0
            total_volume = 0.0
            
            if '质量百分比(m%)' in category_data.columns:
                total_mass = pd.to_numeric(category_data['质量百分比(m%)'], errors='coerce').sum()
            
            if '体积百分比(v%)' in category_data.columns:
                total_volume = pd.to_numeric(category_data['体积百分比(v%)'], errors='coerce').sum()

            # 按二级分类或化合物名称统计
            stats = {}
            subtypes = category_data[subtype_column].unique()
            
            for subtype in subtypes:
                if pd.isna(subtype) or str(subtype).strip() == '':
                    continue
                    
                subtype_data = category_data[category_data[subtype_column] == subtype]
                
                # 计算统计数据
                count = len(subtype_data)
                mass_percent = 0.0
                volume_percent = 0.0
                
                if '质量百分比(m%)' in subtype_data.columns:
                    mass_percent = pd.to_numeric(subtype_data['质量百分比(m%)'], errors='coerce').sum()
                
                if '体积百分比(v%)' in subtype_data.columns:
                    volume_percent = pd.to_numeric(subtype_data['体积百分比(v%)'], errors='coerce').sum()
                
                # 计算在该族类内的占比
                mass_ratio = (mass_percent / total_mass * 100) if total_mass > 0 else 0.0
                volume_ratio = (volume_percent / total_volume * 100) if total_volume > 0 else 0.0
                
                stats[str(subtype)] = {
                    'count': count,
                    'mass_ratio': mass_ratio,
                    'volume_ratio': volume_ratio,
                    'mass_percent': mass_percent,
                    'volume_percent': volume_percent
                }

            return stats
        except Exception as e:
            logger.error(f"计算{target_category}内部占比失败: {str(e)}")
            return {}

    def _generate_summary_statistics(self):
        """生成汇总统计信息"""
        if self.analysis_results is None:
            return {}

        total_compounds = len(self.analysis_results)
        
        return {
            '化合物总数': total_compounds
        }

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
            
            # 定义表格字段映射（基于截图中的表格结构）
            field_mapping = {
                "样品最小碳数": str(qualitative_stats.get("min_carbon_number", "")),
                "样品最大碳数": str(qualitative_stats.get("max_carbon_number", "")),
                "样品参考峰数量": str(qualitative_stats.get("reference_peak_count", "")),
                "定性峰数量占比": f"{qualitative_stats.get('identified_peak_ratio', 0.0):.2f}%",
                "未识别峰数量总计": str(qualitative_stats.get("unidentified_peak_count", "")),
                "样品最小峰面积": str(qualitative_stats.get("min_peak_area", "")),
                "样品最大峰面积": str(qualitative_stats.get("max_peak_area", "")),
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
                
                # 处理左侧两列
                if len(cells) >= 2:
                    field_name = cells[0].text.strip()
                    logger.info(f"检查左侧字段: '{field_name}'")
                    
                    # 查找匹配的字段（优先精确匹配）
                    matched = False
                    # 首先尝试精确匹配
                    for key, value in field_mapping.items():
                        if key == field_name:
                            old_value = cells[1].text.strip()
                            cells[1].text = str(value)
                            filled_count += 1
                            logger.info(f"✅ 填充左侧字段 '{field_name}': '{old_value}' -> '{value}' (精确匹配)")
                            matched = True
                            break
                    # 如果没有精确匹配，再尝试包含匹配
                    if not matched:
                        for key, value in field_mapping.items():
                            if key in field_name or field_name in key:
                                old_value = cells[1].text.strip()
                                cells[1].text = str(value)
                                filled_count += 1
                                logger.info(f"✅ 填充左侧字段 '{field_name}': '{old_value}' -> '{value}' (包含匹配)")
                                break
                
                # 处理右侧两列（如果存在）
                if len(cells) >= 4:
                    field_name_right = cells[2].text.strip()
                    logger.info(f"检查右侧字段: '{field_name_right}'")
                    
                    # 查找匹配的字段（优先精确匹配）
                    matched = False
                    # 首先尝试精确匹配
                    for key, value in field_mapping.items():
                        if key == field_name_right:
                            old_value = cells[3].text.strip()
                            cells[3].text = str(value)
                            filled_count += 1
                            logger.info(f"✅ 填充右侧字段 '{field_name_right}': '{old_value}' -> '{value}' (精确匹配)")
                            matched = True
                            break
                    # 如果没有精确匹配，再尝试包含匹配
                    if not matched:
                        for key, value in field_mapping.items():
                            if key in field_name_right or field_name_right in key:
                                old_value = cells[3].text.strip()
                                cells[3].text = str(value)
                                filled_count += 1
                                logger.info(f"✅ 填充右侧字段 '{field_name_right}': '{old_value}' -> '{value}' (包含匹配)")
                                break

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
                    stats["min_peak_area"] = f"{min_area:.2f}"
                    stats["max_peak_area"] = f"{max_area:.2f}"
                    logger.info(f"峰面积范围: {min_area:.2f} - {max_area:.2f}")
                else:
                    stats["min_peak_area"] = ""
                    stats["max_peak_area"] = ""
                    logger.warning("未找到有效的峰面积数据")
            else:
                stats["min_peak_area"] = ""
                stats["max_peak_area"] = ""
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

    # _find_column() 方法已移动到基类 BaseReportGenerator 中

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

    def _insert_heteroatom_chart_into_document(self, doc, chart_path):
        """将杂原子族组成碳数分布图插入到Word文档中"""
        try:
            logger.info(f"正在将杂原子族组成碳数分布图插入文档: {chart_path}")
            
            if not os.path.exists(chart_path):
                logger.error(f"杂原子族组成碳数分布图文件不存在: {chart_path}")
                return

            chart_inserted = False

            # 查找杂原子族组成碳数分布图的专用占位符
            heteroatom_placeholder_patterns = [
                "#杂原子族组成碳数分布图#",
                "#杂原子分布图#",
                "#杂原子碳数分布图#",
                "#杂原子族分布图#"
            ]
            
            for paragraph in doc.paragraphs:
                for pattern in heteroatom_placeholder_patterns:
                    if pattern in paragraph.text:
                        logger.info(f"找到杂原子族组成碳数分布图占位符: {pattern}")
                        paragraph.clear()
                        run = paragraph.add_run()
                        run.add_picture(chart_path, width=Inches(7))
                        paragraph.alignment = 1  # 居中对齐
                        logger.info("杂原子族组成碳数分布图已成功替换占位符")
                        chart_inserted = True
                        break
                if chart_inserted:
                    break

            # 如果没有找到专用占位符，在文档末尾添加
            if not chart_inserted:
                # 添加图表标题
                chart_title_paragraph = doc.add_paragraph()
                chart_title_run = chart_title_paragraph.add_run("图3 杂原子族组成碳数分布图")
                chart_title_run.font.size = Pt(14)
                chart_title_run.font.bold = True
                chart_title_paragraph.alignment = 1

                # 添加图表
                chart_paragraph = doc.add_paragraph()
                chart_run = chart_paragraph.add_run()
                chart_run.add_picture(chart_path, width=Inches(7))
                chart_paragraph.alignment = 1

                logger.info("杂原子族组成碳数分布图已添加到文档末尾")
                chart_inserted = True

            if chart_inserted:
                logger.info("杂原子族组成碳数分布图插入成功")
            else:
                logger.warning("杂原子族组成碳数分布图插入失败")

        except Exception as e:
            logger.error(f"插入杂原子族组成碳数分布图到文档时发生错误: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    # 物性表格填充和计算方法已移动到基类 BaseReportGenerator 中，避免代码重复
    # _populate_physical_properties_table() 和 _calculate_physical_properties() 
    # 现在继承自基类，无需在子类中重复实现

    def _generate_composition_distribution_chart(self, output_dir=None):
        """生成族组成条形分布图（基于表3 PONA族类碳数分布）"""
        try:
            logger.info("开始生成族组成条形分布图（基于表3数据）")

            if self.analysis_results is None or len(self.analysis_results) == 0:
                logger.warning("没有分析结果数据，无法生成族组成条形分布图")
                return None

            # 计算表3的详细碳数分布数据
            carbon_distribution_stats = self._calculate_detailed_carbon_distribution()
            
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

            # 准备数据 - 基于表3的细分类别
            carbon_numbers = list(range(3, 13))  # C3-C12（根据实际数据范围调整）
            categories = ['nP', 'iP', 'chain_olefin', 'cyclic_olefin', 'monocyclic_alkane', 
                         'bicyclic_alkane', 'alkylbenzene', 'monoaromatic', 'polyaromatic', 'heteroatom']
            
            # 定义颜色 - 根据用户指定的颜色映射
            colors = {
                'nP': '#006400',                # 正构烷烃
                'iP': '#66CDAA',                # 异构烷烃
                'chain_olefin': '#FFD700',      # 链烯烃
                'cyclic_olefin': '#8B4513',     # 环烯烃
                'monocyclic_alkane': '#1E90FF', # 一环烷烃
                'bicyclic_alkane': '#20B2AA',   # 二环烷烃
                'alkylbenzene': '#FF4500',      # 烷基苯
                'monoaromatic': '#8B0000',      # 一环芳烃
                'polyaromatic': '#C71585',      # 多环芳烃
                'heteroatom': '#800080'         # 杂原子类
            }
            
            # 组织数据
            data = {category: [] for category in categories}
            for carbon_num in carbon_numbers:
                stats = carbon_distribution_stats.get(carbon_num, {})
                for category in categories:
                    data[category].append(stats.get(category, 0.0))
            
            # 创建图表
            fig, ax = plt.subplots(figsize=(16, 8))
            
            # 设置柱子宽度和位置
            bar_width = 0.08  # 调整宽度适应更多类别
            x_positions = range(len(carbon_numbers))
            
            # 绘制每个类别的柱子
            for i, category in enumerate(categories):
                x_offset = [x + (i - 4.5) * bar_width for x in x_positions]  # 调整偏移量
                bars = ax.bar(x_offset, data[category], bar_width, 
                             color=colors[category], label=category, alpha=0.8)
                
                # 在柱子上方添加数值标签（只显示大于0.3的值）
                for j, (x, value) in enumerate(zip(x_offset, data[category])):
                    if value > 0.3:  # 只标注大于0.3%的值
                        ax.text(x, value + max(max(data[cat]) for cat in categories if data[cat]) * 0.01, f'{value:.1f}', 
                               ha='center', va='bottom', fontsize=7)

            # 设置标题和标签
            ax.set_title('族组成条形分布图', fontsize=16, fontweight='bold', pad=20)
            ax.set_xlabel('碳数', fontsize=14, fontweight='bold')
            ax.set_ylabel('含量(m%)', fontsize=14, fontweight='bold')
            
            # 设置x轴标签
            ax.set_xticks(x_positions)
            ax.set_xticklabels([str(i) for i in carbon_numbers])
            
            # 设置y轴范围，确保显示所有数据
            max_value = max(max(data[cat]) for cat in categories if data[cat]) if any(data[cat] for cat in categories) else 1
            if max_value > 0:
                ax.set_ylim(0, max_value * 1.15)
            
            # 添加网格
            ax.grid(True, alpha=0.3, linestyle='--')
            ax.set_axisbelow(True)
            
            # 添加图例 - 使用中文标签
            legend_labels = {
                'nP': '正构烷烃',
                'iP': '异构烷烃',
                'chain_olefin': '链烯烃',
                'cyclic_olefin': '环烯烃',
                'monocyclic_alkane': '一环烷烃',
                'bicyclic_alkane': '二环烷烃',
                'alkylbenzene': '烷基苯',
                'monoaromatic': '一环芳烃',
                'polyaromatic': '多环芳烃',
                'heteroatom': '杂原子类'
            }
            handles = [plt.Rectangle((0,0),1,1, facecolor=colors[cat], alpha=0.8) for cat in categories]
            labels = [legend_labels[cat] for cat in categories]
            ax.legend(handles, labels, loc='upper right', fontsize=10, ncol=2)
            
            # 调整布局
            plt.tight_layout()

            # 生成输出文件名
            if output_dir is None:
                output_dir = "resources"
            
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            chart_filename = f"composition_distribution_{timestamp}.png"
            chart_path = os.path.join(output_dir, chart_filename)
            
            # 保存图表
            plt.savefig(chart_path, dpi=300, bbox_inches='tight', 
                       facecolor='white', edgecolor='none')
            plt.close()
            
            logger.info(f"族组成条形分布图已保存到: {chart_path}")
            logger.info(f"族组成条形分布图生成成功: {chart_path}")
            
            return chart_path

        except Exception as e:
            logger.error(f"生成族组成条形分布图失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return None

    def _generate_heteroatom_distribution_chart(self, output_dir=None):
        """生成杂原子族组成碳数分布图（基于表4 杂原子族类碳数分布）"""
        try:
            logger.info("开始生成杂原子族组成碳数分布图（基于表4数据）")

            if self.analysis_results is None or len(self.analysis_results) == 0:
                logger.warning("没有分析结果数据，无法生成杂原子族组成碳数分布图")
                return None

            # 计算表4的杂原子族类碳数分布数据
            carbon_distribution_stats = self._calculate_heteroatom_carbon_distribution()
            
            if not carbon_distribution_stats:
                logger.warning("没有杂原子碳数分布数据，无法生成杂原子族组成碳数分布图")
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

            # 准备数据 - 基于表4的杂原子细分类别
            carbon_numbers = list(range(3, 13))  # C3-C12（根据实际数据范围调整）
            categories = ['醇类', '酮类', '酚类', '醛类', '酯类', '酸类', '腈类', 
                         '吡咯类', '苯胺类', '吡啶类', '硫醇类', '炔类', '其他']
            
            # 定义颜色 - 根据用户指定的颜色映射
            colors = {
                '醇类': '#1E90FF',
                '酮类': '#87CEFA',
                '酚类': '#4B0082',
                '醛类': '#00BFFF',
                '酯类': '#48D1CC',
                '酸类': '#003366',
                '腈类': '#8B4513',
                '吡咯类': '#FFFACD',
                '苯胺类': '#FF6347',
                '吡啶类': '#FFD700',
                '硫醇类': '#228B22',
                '炔类': '#DC143C',
                '其他': '#2F2F2F'
            }
            
            # 组织数据
            data = {category: [] for category in categories}
            for carbon_num in carbon_numbers:
                stats = carbon_distribution_stats.get(carbon_num, {})
                for category in categories:
                    data[category].append(stats.get(category, 0.0))
            
            # 检查是否有数据
            has_data = any(sum(data[cat]) > 0 for cat in categories)
            if not has_data:
                logger.warning("没有杂原子数据，跳过图表生成")
                return None
            
            # 创建图表
            fig, ax = plt.subplots(figsize=(16, 8))
            
            # 设置柱子宽度和位置
            bar_width = 0.06  # 调整宽度适应13个类别
            x_positions = range(len(carbon_numbers))
            
            # 绘制每个类别的柱子
            for i, category in enumerate(categories):
                x_offset = [x + (i - 6) * bar_width for x in x_positions]  # 调整偏移量居中
                bars = ax.bar(x_offset, data[category], bar_width, 
                             color=colors[category], label=category, alpha=0.8)
                
                # 在柱子上方添加数值标签（只显示大于0.1的值）
                for j, (x, value) in enumerate(zip(x_offset, data[category])):
                    if value > 0.1:  # 只标注大于0.1%的值
                        ax.text(x, value + max(max(data[cat]) for cat in categories if data[cat]) * 0.01, f'{value:.1f}', 
                               ha='center', va='bottom', fontsize=6)

            # 设置标题和标签
            ax.set_title('杂原子族组成碳数分布图', fontsize=16, fontweight='bold', pad=20)
            ax.set_xlabel('碳数', fontsize=14, fontweight='bold')
            ax.set_ylabel('含量(m%)', fontsize=14, fontweight='bold')
            
            # 设置x轴标签
            ax.set_xticks(x_positions)
            ax.set_xticklabels([str(i) for i in carbon_numbers])
            
            # 设置y轴范围，确保显示所有数据
            max_value = max(max(data[cat]) for cat in categories if data[cat]) if any(data[cat] for cat in categories) else 1
            if max_value > 0:
                ax.set_ylim(0, max_value * 1.15)
            
            # 添加网格
            ax.grid(True, alpha=0.3, linestyle='--')
            ax.set_axisbelow(True)
            
            # 添加图例 - 使用中文标签
            handles = [plt.Rectangle((0,0),1,1, facecolor=colors[cat], alpha=0.8) for cat in categories]
            ax.legend(handles, categories, loc='upper right', fontsize=9, ncol=3)
            
            # 调整布局
            plt.tight_layout()

            # 生成输出文件名
            if output_dir is None:
                output_dir = "resources"
            
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            chart_filename = f"heteroatom_distribution_{timestamp}.png"
            chart_path = os.path.join(output_dir, chart_filename)
            
            # 保存图表
            plt.savefig(chart_path, dpi=300, bbox_inches='tight', 
                       facecolor='white', edgecolor='none')
            plt.close()
            
            logger.info(f"杂原子族组成碳数分布图已保存到: {chart_path}")
            logger.info(f"杂原子族组成碳数分布图生成成功: {chart_path}")
            
            return chart_path

        except Exception as e:
            logger.error(f"生成杂原子族组成碳数分布图失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return None

    def _is_pona_carbon_distribution_table(self, table):
        """判断是否为PONA族类碳数分布表格"""
        try:
            # 检查表格结构是否符合PONA碳数分布表格的特征
            if len(table.rows) < 2:
                return False
            
            # 检查表头是否包含PONA相关的列
            header_text = ""
            if len(table.rows) > 0:
                for cell in table.rows[0].cells:
                    header_text += cell.text.strip() + " "
            
            # 检查是否包含PONA分类相关的关键词
            pona_keywords = ["正构烷烃", "异构烷烃", "链烯烃", "环烯烃", "环烷烃", "烷基苯", "一环芳烃", "多环芳烃", "杂原子类", "总计"]
            
            found_keywords = sum(1 for keyword in pona_keywords if keyword in header_text)
            
            # 如果找到3个或以上的PONA关键词，认为是PONA碳数分布表格
            is_pona_table = found_keywords >= 3
            
            logger.info(f"PONA表格判断: 表头='{header_text[:100]}...', 找到关键词数={found_keywords}, 判断结果={is_pona_table}")
            return is_pona_table
            
        except Exception as e:
            logger.error(f"判断PONA碳数分布表格失败: {str(e)}")
            return False

    def _populate_pona_carbon_distribution_table(self, table):
        """填充PONA族类碳数分布表格"""
        try:
            logger.info("开始填充PONA族类碳数分布表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过PONA族类碳数分布表格填充")
                return

            # 计算基于物质类别（二级分类）的详细碳数分布统计
            carbon_distribution_stats = self._calculate_detailed_carbon_distribution()
            total_stats = self._calculate_detailed_total_distribution()
            
            logger.info(f"计算得到的详细碳数分布统计: {carbon_distribution_stats}")
            logger.info(f"计算得到的详细总计统计: {total_stats}")
            
            # 打印表格结构用于调试
            logger.info(f"PONA碳数分布表格行数: {len(table.rows)}, 列数: {len(table.columns) if table.rows else 0}")
            for i, row in enumerate(table.rows):
                row_text = [cell.text.strip() for cell in row.cells]
                logger.info(f"第{i+1}行: {row_text}")

            # 检查表格是否需要动态添加行
            if len(table.rows) < 5:  # 表头+数据行+总计至少需要几行
                logger.info("⚠️ 检测到表格行数不足，需要动态添加碳数行")
                self._add_detailed_pona_carbon_rows_to_table(table, carbon_distribution_stats, total_stats)
            else:
                # 原有逻辑：遍历现有行并填充
                logger.info("📝 使用现有行填充PONA碳数分布数据")
                self._fill_existing_detailed_pona_carbon_rows(table, carbon_distribution_stats, total_stats)

            logger.info(f"PONA族类碳数分布表格填充完成")
        except Exception as e:
            logger.error(f"填充PONA族类碳数分布表格失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _add_pona_carbon_rows_to_table(self, table, carbon_distribution_stats, total_stats):
        """动态添加PONA碳数行到表格"""
        try:
            logger.info("🔨 开始动态添加PONA碳数行")
            
            # 获取表格的列数
            num_cols = len(table.columns)
            logger.info(f"表格列数: {num_cols}")
            
            # 移除空行（如果存在）
            if len(table.rows) > 1 and all(cell.text.strip() == '' for cell in table.rows[1].cells):
                logger.info("🗑️ 移除空行")
                # 删除第二行（空行）
                table._element.remove(table.rows[1]._element)
            
            # 确定需要添加的碳数范围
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
            
            # 添加总计行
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
            logger.error(f"动态添加PONA碳数行失败: {str(e)}")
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

    def _fill_existing_pona_carbon_rows(self, table, carbon_distribution_stats, total_stats):
        """填充现有的PONA碳数行"""
        try:
            logger.info("📝 填充现有PONA碳数行")
            filled_rows = 0
            
            for i, row in enumerate(table.rows):
                cells = row.cells
                if len(cells) == 0:
                    continue
                    
                first_cell = cells[0].text.strip()
                logger.info(f"处理第{i+1}行，第一列内容: '{first_cell}'")
                
                # 检查是否是碳数行（数字）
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

            logger.info(f"现有PONA碳数行填充完成，共填充 {filled_rows} 行")
            
        except Exception as e:
            logger.error(f"填充现有PONA碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _calculate_detailed_carbon_distribution(self):
        """计算详细的PONA族类碳数分布（支持表3的细分类别）"""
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

            # 定义二级分类到表3细分类别的映射（对应新的表3结构）
            detailed_category_mapping = {
                '正构烷烃': 'nP',           # 正构烷烃
                '异构烷烃': 'iP',           # 异构烷烃
                '链烯烃': 'chain_olefin',   # 链烯烃
                '环烯烃': 'cyclic_olefin',  # 环烯烃
                '一环烷烃': 'monocyclic_alkane',   # 一环烷烃
                '二环烷烃': 'bicyclic_alkane',     # 二环烷烃
                '环烷烃': 'monocyclic_alkane',     # 环烷烃 -> 一环烷烃
                '烷基苯': 'alkylbenzene',   # 烷基苯
                '一环芳烃': 'monoaromatic', # 一环芳烃
                '多环芳烃': 'polyaromatic', # 多环芳烃
                # 杂原子类（不包括"其他化合物"）
                '醇类': 'heteroatom',
                '酮类': 'heteroatom',
                '酚类': 'heteroatom',
                '醛类': 'heteroatom',
                '酯类': 'heteroatom',
                '酸类': 'heteroatom',
                '腈类': 'heteroatom',
                '吡咯类': 'heteroatom',
                '苯胺类': 'heteroatom',
                '吡啶类': 'heteroatom',
                '硫醇类': 'heteroatom',
                '炔类': 'heteroatom'
                # 注意：'其他化合物' 不包含在映射中，不纳入统计范围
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
            total_mass = sum(masses) if masses else 1.0  # 总质量包括所有化合物（含排除的）
            
            logger.info(f"总质量（包括所有化合物）: {total_mass}")

            # 按碳数和详细分类统计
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
                
                # 映射二级分类到详细分类
                secondary_cat_str = str(secondary_category).strip()
                detailed_category = detailed_category_mapping.get(secondary_cat_str)
                
                # 如果没有映射关系（如"其他化合物"），跳过不统计
                if detailed_category is None:
                    logger.info(f"跳过未映射的分类: '{secondary_cat_str}'，不纳入统计范围")
                    continue
                
                if carbon_num not in carbon_stats:
                    carbon_stats[carbon_num] = {
                        'nP': 0.0,                    # 正构烷烃
                        'iP': 0.0,                    # 异构烷烃
                        'chain_olefin': 0.0,          # 链烯烃
                        'cyclic_olefin': 0.0,         # 环烯烃
                        'monocyclic_alkane': 0.0,     # 一环烷烃
                        'bicyclic_alkane': 0.0,       # 二环烷烃
                        'alkylbenzene': 0.0,          # 烷基苯
                        'monoaromatic': 0.0,          # 一环芳烃
                        'polyaromatic': 0.0,          # 多环芳烃
                        'heteroatom': 0.0             # 杂原子类
                    }
                
                # 计算质量百分比
                mass_percent = (mass / total_mass) * 100
                carbon_stats[carbon_num][detailed_category] += mass_percent

            logger.info(f"详细分类计算完成，共有 {len(carbon_stats)} 个碳数的分布数据")
            for carbon_num, data in carbon_stats.items():
                logger.info(f"  C{carbon_num}: {data}")

            return carbon_stats
        except Exception as e:
            logger.error(f"计算详细碳数分布失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _calculate_detailed_total_distribution(self):
        """计算详细分类的总分布"""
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

            # 定义二级分类到表3细分类别的映射
            detailed_category_mapping = {
                '正构烷烃': 'nP',
                '异构烷烃': 'iP',
                '链烯烃': 'chain_olefin',
                '环烯烃': 'cyclic_olefin',
                '一环烷烃': 'monocyclic_alkane',
                '二环烷烃': 'bicyclic_alkane',
                '环烷烃': 'monocyclic_alkane',     # 环烷烃 -> 一环烷烃
                '烷基苯': 'alkylbenzene',
                '一环芳烃': 'monoaromatic',
                '多环芳烃': 'polyaromatic',
                '醇类': 'heteroatom',
                '酮类': 'heteroatom',
                '酚类': 'heteroatom',
                '醛类': 'heteroatom',
                '酯类': 'heteroatom',
                '酸类': 'heteroatom',
                '腈类': 'heteroatom',
                '吡咯类': 'heteroatom',
                '苯胺类': 'heteroatom',
                '吡啶类': 'heteroatom',
                '硫醇类': 'heteroatom',
                '炔类': 'heteroatom'
                # 注意：'其他化合物' 不包含在映射中，不纳入统计范围
            }

            # 计算各化合物的质量
            total_mass_by_category = {
                'nP': 0.0,
                'iP': 0.0,
                'chain_olefin': 0.0,
                'cyclic_olefin': 0.0,
                'monocyclic_alkane': 0.0,
                'bicyclic_alkane': 0.0,
                'alkylbenzene': 0.0,
                'monoaromatic': 0.0,
                'polyaromatic': 0.0,
                'heteroatom': 0.0
            }
            
            # 先计算总质量（包括所有化合物）
            total_mass_all = 0.0
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                
                if pd.isna(area) or pd.isna(correction_factor):
                    continue
                    
                total_mass_all += area * correction_factor
            
            logger.info(f"样品总质量（包括所有化合物）: {total_mass_all}")
            
            # 再计算各分类的质量
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                secondary_category = row.get(secondary_category_column)
                
                if pd.isna(area) or pd.isna(correction_factor) or pd.isna(secondary_category):
                    continue
                
                mass = area * correction_factor
                
                # 映射二级分类到详细分类
                secondary_cat_str = str(secondary_category).strip()
                detailed_category = detailed_category_mapping.get(secondary_cat_str)
                
                # 如果没有映射关系（如"其他化合物"），跳过不统计
                if detailed_category is None:
                    logger.info(f"跳过未映射的分类: '{secondary_cat_str}'，质量={mass}，不纳入统计范围")
                    continue
                
                total_mass_by_category[detailed_category] += mass

            # 计算基于总质量的百分比（包括被排除的化合物）
            if total_mass_all > 0:
                for category in total_mass_by_category:
                    total_mass_by_category[category] = (total_mass_by_category[category] / total_mass_all) * 100

            logger.info(f"详细总分布计算完成: {total_mass_by_category}")
            return total_mass_by_category
        except Exception as e:
            logger.error(f"计算详细总分布失败: {str(e)}")
            return {}

    def _add_detailed_pona_carbon_rows_to_table(self, table, carbon_distribution_stats, total_stats):
        """动态添加详细PONA碳数行到表格"""
        try:
            logger.info("🔨 开始动态添加详细PONA碳数行")
            
            # 获取表格的列数
            num_cols = len(table.columns)
            logger.info(f"表格列数: {num_cols}")
            
            # 移除空行（如果存在）
            if len(table.rows) > 1 and all(cell.text.strip() == '' for cell in table.rows[1].cells):
                logger.info("🗑️ 移除空行")
                # 删除第二行（空行）
                table._element.remove(table.rows[1]._element)
            
            # 确定需要添加的碳数范围
            max_carbon_with_data = self._find_max_carbon_with_detailed_data(carbon_distribution_stats)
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
                    'nP': 0.0, 'iP': 0.0, 'chain_olefin': 0.0, 'cyclic_olefin': 0.0,
                    'monocyclic_alkane': 0.0, 'bicyclic_alkane': 0.0, 'alkylbenzene': 0.0, 
                    'monoaromatic': 0.0, 'polyaromatic': 0.0, 'heteroatom': 0.0
                })
                
                # 根据表格列数填充数据（保留两位小数），使用10号字体
                if num_cols > 1:   # 正构烷烃
                    for paragraph in new_row.cells[1].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[1].paragraphs[0].add_run(f"{stats.get('nP', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 2:   # 异构烷烃
                    for paragraph in new_row.cells[2].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[2].paragraphs[0].add_run(f"{stats.get('iP', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 3:   # 链烯烃
                    for paragraph in new_row.cells[3].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[3].paragraphs[0].add_run(f"{stats.get('chain_olefin', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 4:   # 环烯烃
                    for paragraph in new_row.cells[4].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[4].paragraphs[0].add_run(f"{stats.get('cyclic_olefin', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 5:   # 一环烷烃
                    for paragraph in new_row.cells[5].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[5].paragraphs[0].add_run(f"{stats.get('monocyclic_alkane', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 6:   # 二环烷烃
                    for paragraph in new_row.cells[6].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[6].paragraphs[0].add_run(f"{stats.get('bicyclic_alkane', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 7:   # 烷基苯
                    for paragraph in new_row.cells[7].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[7].paragraphs[0].add_run(f"{stats.get('alkylbenzene', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 8:   # 一环芳烃
                    for paragraph in new_row.cells[8].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[8].paragraphs[0].add_run(f"{stats.get('monoaromatic', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 9:   # 多环芳烃
                    for paragraph in new_row.cells[9].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[9].paragraphs[0].add_run(f"{stats.get('polyaromatic', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 10:  # 杂原子类
                    for paragraph in new_row.cells[10].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[10].paragraphs[0].add_run(f"{stats.get('heteroatom', 0.0):.2f}")
                    run.font.size = Pt(10)
                if num_cols > 11:  # 总计
                    total_percent = sum(stats.values())
                    for paragraph in new_row.cells[11].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[11].paragraphs[0].add_run(f"{total_percent:.2f}")
                    run.font.size = Pt(10)
                
                logger.info(f"✅ 添加C{carbon_num}行: {[cell.text for cell in new_row.cells]}")
            
            # 添加总计行，使用10号字体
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
                run = total_row.cells[3].paragraphs[0].add_run(f"{total_stats.get('chain_olefin', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 4:
                for paragraph in total_row.cells[4].paragraphs:
                    paragraph.clear()
                run = total_row.cells[4].paragraphs[0].add_run(f"{total_stats.get('cyclic_olefin', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 5:
                for paragraph in total_row.cells[5].paragraphs:
                    paragraph.clear()
                run = total_row.cells[5].paragraphs[0].add_run(f"{total_stats.get('monocyclic_alkane', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 6:
                for paragraph in total_row.cells[6].paragraphs:
                    paragraph.clear()
                run = total_row.cells[6].paragraphs[0].add_run(f"{total_stats.get('bicyclic_alkane', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 7:
                for paragraph in total_row.cells[7].paragraphs:
                    paragraph.clear()
                run = total_row.cells[7].paragraphs[0].add_run(f"{total_stats.get('alkylbenzene', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 8:
                for paragraph in total_row.cells[8].paragraphs:
                    paragraph.clear()
                run = total_row.cells[8].paragraphs[0].add_run(f"{total_stats.get('monoaromatic', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 9:
                for paragraph in total_row.cells[9].paragraphs:
                    paragraph.clear()
                run = total_row.cells[9].paragraphs[0].add_run(f"{total_stats.get('polyaromatic', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 10:
                for paragraph in total_row.cells[10].paragraphs:
                    paragraph.clear()
                run = total_row.cells[10].paragraphs[0].add_run(f"{total_stats.get('heteroatom', 0.0):.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            if num_cols > 11:
                total_sum = sum(total_stats.values())
                for paragraph in total_row.cells[11].paragraphs:
                    paragraph.clear()
                run = total_row.cells[11].paragraphs[0].add_run(f"{total_sum:.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            
            logger.info(f"✅ 添加总计行: {[cell.text for cell in total_row.cells]}")
            logger.info(f"🎉 动态添加完成，表格现在有 {len(table.rows)} 行")
            
        except Exception as e:
            logger.error(f"动态添加详细PONA碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _find_max_carbon_with_detailed_data(self, carbon_distribution_stats):
        """找到最大有数据的碳数（用于详细分类）"""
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

    def _fill_existing_detailed_pona_carbon_rows(self, table, carbon_distribution_stats, total_stats):
        """填充现有的详细PONA碳数行"""
        try:
            logger.info("📝 填充现有详细PONA碳数行")
            filled_rows = 0
            
            for i, row in enumerate(table.rows):
                cells = row.cells
                if len(cells) == 0:
                    continue
                    
                first_cell = cells[0].text.strip()
                logger.info(f"处理第{i+1}行，第一列内容: '{first_cell}'")
                
                # 检查是否是碳数行（数字）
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
                            'nP': 0.0, 'iP': 0.0, 'chain_olefin': 0.0, 'cyclic_olefin': 0.0,
                            'monocyclic_alkane': 0.0, 'bicyclic_alkane': 0.0, 'alkylbenzene': 0.0, 
                            'monoaromatic': 0.0, 'polyaromatic': 0.0, 'heteroatom': 0.0
                        })
                        
                        # 填充各列数据（所有值都填充，包括0值，保留两位小数），使用10号字体
                        if len(cells) > 1:   # 正构烷烃
                            for paragraph in cells[1].paragraphs:
                                paragraph.clear()
                            run = cells[1].paragraphs[0].add_run(f"{stats.get('nP', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 2:   # 异构烷烃
                            for paragraph in cells[2].paragraphs:
                                paragraph.clear()
                            run = cells[2].paragraphs[0].add_run(f"{stats.get('iP', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 3:   # 链烯烃
                            for paragraph in cells[3].paragraphs:
                                paragraph.clear()
                            run = cells[3].paragraphs[0].add_run(f"{stats.get('chain_olefin', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 4:   # 环烯烃
                            for paragraph in cells[4].paragraphs:
                                paragraph.clear()
                            run = cells[4].paragraphs[0].add_run(f"{stats.get('cyclic_olefin', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 5:   # 一环烷烃
                            for paragraph in cells[5].paragraphs:
                                paragraph.clear()
                            run = cells[5].paragraphs[0].add_run(f"{stats.get('monocyclic_alkane', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 6:   # 二环烷烃
                            for paragraph in cells[6].paragraphs:
                                paragraph.clear()
                            run = cells[6].paragraphs[0].add_run(f"{stats.get('bicyclic_alkane', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 7:   # 烷基苯
                            for paragraph in cells[7].paragraphs:
                                paragraph.clear()
                            run = cells[7].paragraphs[0].add_run(f"{stats.get('alkylbenzene', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 8:   # 一环芳烃
                            for paragraph in cells[8].paragraphs:
                                paragraph.clear()
                            run = cells[8].paragraphs[0].add_run(f"{stats.get('monoaromatic', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 9:   # 多环芳烃
                            for paragraph in cells[9].paragraphs:
                                paragraph.clear()
                            run = cells[9].paragraphs[0].add_run(f"{stats.get('polyaromatic', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 10:  # 杂原子类
                            for paragraph in cells[10].paragraphs:
                                paragraph.clear()
                            run = cells[10].paragraphs[0].add_run(f"{stats.get('heteroatom', 0.0):.2f}")
                            run.font.size = Pt(10)
                        if len(cells) > 11:  # 总计
                            total_percent = sum(stats.values())
                            for paragraph in cells[11].paragraphs:
                                paragraph.clear()
                            run = cells[11].paragraphs[0].add_run(f"{total_percent:.2f}")
                            run.font.size = Pt(10)
                        
                        filled_rows += 1
                        logger.info(f"✅ 填充C{carbon_num}行完成")
                    
                    except (ValueError, TypeError) as e:
                        logger.warning(f"解析碳数失败: '{first_cell}', 错误: {e}")
                        continue
                
                elif first_cell == "总计":
                    logger.info(f"处理{first_cell}行")
                    
                    # 设置总计列（第一列）的字体为10号粗体
                    for paragraph in cells[0].paragraphs:
                        paragraph.clear()
                    run = cells[0].paragraphs[0].add_run("总计")
                    run.font.size = Pt(10)
                    run.font.bold = True
                    
                    # 填充总计行数据（所有值都填充，包括0值，保留两位小数），使用10号字体和粗体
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
                        run = cells[3].paragraphs[0].add_run(f"{total_stats.get('chain_olefin', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 4:
                        for paragraph in cells[4].paragraphs:
                            paragraph.clear()
                        run = cells[4].paragraphs[0].add_run(f"{total_stats.get('cyclic_olefin', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 5:
                        for paragraph in cells[5].paragraphs:
                            paragraph.clear()
                        run = cells[5].paragraphs[0].add_run(f"{total_stats.get('monocyclic_alkane', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 6:
                        for paragraph in cells[6].paragraphs:
                            paragraph.clear()
                        run = cells[6].paragraphs[0].add_run(f"{total_stats.get('bicyclic_alkane', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 7:
                        for paragraph in cells[7].paragraphs:
                            paragraph.clear()
                        run = cells[7].paragraphs[0].add_run(f"{total_stats.get('alkylbenzene', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 8:
                        for paragraph in cells[8].paragraphs:
                            paragraph.clear()
                        run = cells[8].paragraphs[0].add_run(f"{total_stats.get('monoaromatic', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 9:
                        for paragraph in cells[9].paragraphs:
                            paragraph.clear()
                        run = cells[9].paragraphs[0].add_run(f"{total_stats.get('polyaromatic', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 10:
                        for paragraph in cells[10].paragraphs:
                            paragraph.clear()
                        run = cells[10].paragraphs[0].add_run(f"{total_stats.get('heteroatom', 0.0):.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    if len(cells) > 11:
                        total_sum = sum(total_stats.values())
                        for paragraph in cells[11].paragraphs:
                            paragraph.clear()
                        run = cells[11].paragraphs[0].add_run(f"{total_sum:.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    
                    filled_rows += 1
                    logger.info(f"✅ 填充{first_cell}行完成")

            logger.info(f"现有详细PONA碳数行填充完成，共填充 {filled_rows} 行")
            
        except Exception as e:
            logger.error(f"填充现有详细PONA碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _is_heteroatom_carbon_distribution_table(self, table):
        """判断是否为杂原子族类碳数分布表格"""
        try:
            # 检查表格结构是否符合杂原子族类碳数分布表格的特征
            if len(table.rows) < 2:
                return False
            
            # 检查表头是否包含杂原子类相关的列
            header_text = ""
            if len(table.rows) > 0:
                for cell in table.rows[0].cells:
                    header_text += cell.text.strip() + " "
            
            # 检查是否包含杂原子分类相关的关键词
            heteroatom_keywords = ["醇类", "酮类", "酚类", "醛类", "酯类", "酸类", "腈类", "吡咯类", "苯胺类", "吡啶类", "硫醇类", "炔类", "含氧", "含氮", "含硫"]
            
            found_keywords = sum(1 for keyword in heteroatom_keywords if keyword in header_text)
            
            # 如果找到3个或以上的杂原子关键词，认为是杂原子族类碳数分布表格
            is_heteroatom_table = found_keywords >= 3
            
            logger.info(f"杂原子表格判断: 表头='{header_text[:100]}...', 找到关键词数={found_keywords}, 判断结果={is_heteroatom_table}")
            return is_heteroatom_table
            
        except Exception as e:
            logger.error(f"判断杂原子族类碳数分布表格失败: {str(e)}")
            return False

    def _populate_heteroatom_carbon_distribution_table(self, table):
        """填充杂原子族类碳数分布表格"""
        try:
            logger.info("开始填充杂原子族类碳数分布表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过杂原子族类碳数分布表格填充")
                return

            # 计算杂原子族类的详细碳数分布统计
            carbon_distribution_stats = self._calculate_heteroatom_carbon_distribution()
            total_stats = self._calculate_heteroatom_total_distribution()
            
            logger.info(f"计算得到的杂原子族类碳数分布统计: {carbon_distribution_stats}")
            logger.info(f"计算得到的杂原子族类总计统计: {total_stats}")
            
            # 打印表格结构用于调试
            logger.info(f"杂原子族类碳数分布表格行数: {len(table.rows)}, 列数: {len(table.columns) if table.rows else 0}")
            for i, row in enumerate(table.rows):
                row_text = [cell.text.strip() for cell in row.cells]
                logger.info(f"第{i+1}行: {row_text}")

            # 检查表格是否需要动态添加行
            if len(table.rows) < 5:  # 表头+数据行+总计至少需要几行
                logger.info("⚠️ 检测到表格行数不足，需要动态添加碳数行")
                self._add_heteroatom_carbon_rows_to_table(table, carbon_distribution_stats, total_stats)
            else:
                # 原有逻辑：遍历现有行并填充
                logger.info("📝 使用现有行填充杂原子族类碳数分布数据")
                self._fill_existing_heteroatom_carbon_rows(table, carbon_distribution_stats, total_stats)

            logger.info(f"杂原子族类碳数分布表格填充完成")
        except Exception as e:
            logger.error(f"填充杂原子族类碳数分布表格失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _calculate_heteroatom_carbon_distribution(self):
        """计算杂原子族类的碳数分布（基于13个细分类别）"""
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
                logger.warning("缺少必需的列，无法计算杂原子族类碳数分布")
                return {}

            # 定义杂原子类的13个细分类别（对应表4的列结构）
            heteroatom_categories = [
                '醇类', '酮类', '酚类', '醛类', '酯类', '酸类', '腈类', 
                '吡咯类', '苯胺类', '吡啶类', '硫醇类', '炔类', '其他'
            ]
            
            # 映射"其他化合物"到"其他"分类
            category_mapping = {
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
            total_mass = sum(masses) if masses else 1.0  # 总质量包括所有化合物
            
            logger.info(f"总质量（包括所有化合物）: {total_mass}")

            # 按碳数和杂原子细分类别统计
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
                
                # 处理杂原子类和"其他化合物"
                secondary_cat_str = str(secondary_category).strip()
                
                # 映射"其他化合物"到"其他"
                if secondary_cat_str in category_mapping:
                    target_category = category_mapping[secondary_cat_str]
                elif secondary_cat_str in heteroatom_categories:
                    target_category = secondary_cat_str
                else:
                    continue  # 跳过非杂原子类和非其他化合物
                
                if carbon_num not in carbon_stats:
                    carbon_stats[carbon_num] = {
                        '醇类': 0.0, '酮类': 0.0, '酚类': 0.0, '醛类': 0.0, '酯类': 0.0, '酸类': 0.0,
                        '腈类': 0.0, '吡咯类': 0.0, '苯胺类': 0.0, '吡啶类': 0.0, '硫醇类': 0.0, '炔类': 0.0, '其他': 0.0
                    }
                
                # 计算质量百分比
                mass_percent = (mass / total_mass) * 100
                carbon_stats[carbon_num][target_category] += mass_percent

            logger.info(f"杂原子族类碳数分布计算完成，共有 {len(carbon_stats)} 个碳数的分布数据")
            for carbon_num, data in carbon_stats.items():
                logger.info(f"  C{carbon_num}: {data}")

            return carbon_stats
        except Exception as e:
            logger.error(f"计算杂原子族类碳数分布失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _calculate_heteroatom_total_distribution(self):
        """计算杂原子族类的总分布"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找相关列
            area_column = self._find_column(['峰面积', 'Peak Area', '面积'])
            correction_factor_column = self._find_column(['质量校正因子', 'Mass Correction Factor', '校正因子'])
            secondary_category_column = self._find_column(['物质类别（二级分类）', '物质类别_二级', '二级分类'])
            
            if not all([area_column, secondary_category_column]):
                logger.warning("缺少必需的列，无法计算杂原子族类总分布")
                return {}

            # 定义杂原子类的13个细分类别
            heteroatom_categories = [
                '醇类', '酮类', '酚类', '醛类', '酯类', '酸类', '腈类', 
                '吡咯类', '苯胺类', '吡啶类', '硫醇类', '炔类', '其他'
            ]
            
            # 映射"其他化合物"到"其他"分类
            category_mapping = {
                '其他化合物': '其他'
            }

            # 计算各杂原子细分类别的质量
            total_mass_by_category = {category: 0.0 for category in heteroatom_categories}
            
            # 先计算总质量（包括所有化合物）
            total_mass_all = 0.0
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                
                if pd.isna(area) or pd.isna(correction_factor):
                    continue
                    
                total_mass_all += area * correction_factor
            
            logger.info(f"样品总质量（包括所有化合物）: {total_mass_all}")
            
            # 再计算各杂原子细分类别的质量
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                secondary_category = row.get(secondary_category_column)
                
                if pd.isna(area) or pd.isna(correction_factor) or pd.isna(secondary_category):
                    continue
                
                mass = area * correction_factor
                secondary_cat_str = str(secondary_category).strip()
                
                # 处理杂原子类和"其他化合物"
                if secondary_cat_str in category_mapping:
                    target_category = category_mapping[secondary_cat_str]
                    total_mass_by_category[target_category] += mass
                elif secondary_cat_str in heteroatom_categories:
                    total_mass_by_category[secondary_cat_str] += mass

            # 计算基于总质量的百分比
            if total_mass_all > 0:
                for category in total_mass_by_category:
                    total_mass_by_category[category] = (total_mass_by_category[category] / total_mass_all) * 100

            logger.info(f"杂原子族类总分布计算完成: {total_mass_by_category}")
            return total_mass_by_category
        except Exception as e:
            logger.error(f"计算杂原子族类总分布失败: {str(e)}")
            return {}

    def _add_heteroatom_carbon_rows_to_table(self, table, carbon_distribution_stats, total_stats):
        """动态添加杂原子族类碳数行到表格"""
        try:
            logger.info("🔨 开始动态添加杂原子族类碳数行")
            
            # 获取表格的列数
            num_cols = len(table.columns)
            logger.info(f"表格列数: {num_cols}")
            
            # 移除空行（如果存在）
            if len(table.rows) > 1 and all(cell.text.strip() == '' for cell in table.rows[1].cells):
                logger.info("🗑️ 移除空行")
                # 删除第二行（空行）
                table._element.remove(table.rows[1]._element)
            
            # 确定需要添加的碳数范围
            max_carbon_with_data = self._find_max_carbon_with_heteroatom_data(carbon_distribution_stats)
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
                    '醇类': 0.0, '酮类': 0.0, '酚类': 0.0, '醛类': 0.0, '酯类': 0.0, '酸类': 0.0,
                    '腈类': 0.0, '吡咯类': 0.0, '苯胺类': 0.0, '吡啶类': 0.0, '硫醇类': 0.0, '炔类': 0.0, '其他': 0.0
                })
                
                # 根据表格列数填充数据（保留两位小数），使用10号字体
                heteroatom_categories = ['醇类', '酮类', '酚类', '醛类', '酯类', '酸类', '腈类', '吡咯类', '苯胺类', '吡啶类', '硫醇类', '炔类', '其他']
                
                for i, category in enumerate(heteroatom_categories):
                    if num_cols > i + 1:  # +1 因为第一列是碳数
                        for paragraph in new_row.cells[i + 1].paragraphs:
                            paragraph.clear()
                        run = new_row.cells[i + 1].paragraphs[0].add_run(f"{stats.get(category, 0.0):.2f}")
                        run.font.size = Pt(10)
                
                # 总计列（如果存在）
                if num_cols > len(heteroatom_categories) + 1:
                    total_percent = sum(stats.values())
                    for paragraph in new_row.cells[len(heteroatom_categories) + 1].paragraphs:
                        paragraph.clear()
                    run = new_row.cells[len(heteroatom_categories) + 1].paragraphs[0].add_run(f"{total_percent:.2f}")
                    run.font.size = Pt(10)
                
                logger.info(f"✅ 添加C{carbon_num}行: {[cell.text for cell in new_row.cells]}")
            
            # 添加总计行，使用10号字体
            total_row = table.add_row()
            for paragraph in total_row.cells[0].paragraphs:
                paragraph.clear()
            run = total_row.cells[0].paragraphs[0].add_run("总计")
            run.font.size = Pt(10)
            run.font.bold = True
            
            heteroatom_categories = ['醇类', '酮类', '酚类', '醛类', '酯类', '酸类', '腈类', '吡咯类', '苯胺类', '吡啶类', '硫醇类', '炔类', '其他']
            
            for i, category in enumerate(heteroatom_categories):
                if num_cols > i + 1:
                    for paragraph in total_row.cells[i + 1].paragraphs:
                        paragraph.clear()
                    run = total_row.cells[i + 1].paragraphs[0].add_run(f"{total_stats.get(category, 0.0):.2f}")
                    run.font.size = Pt(10)
                    run.font.bold = True
            
            # 总计列（如果存在）
            if num_cols > len(heteroatom_categories) + 1:
                total_sum = sum(total_stats.values())
                for paragraph in total_row.cells[len(heteroatom_categories) + 1].paragraphs:
                    paragraph.clear()
                run = total_row.cells[len(heteroatom_categories) + 1].paragraphs[0].add_run(f"{total_sum:.2f}")
                run.font.size = Pt(10)
                run.font.bold = True
            
            logger.info(f"✅ 添加总计行: {[cell.text for cell in total_row.cells]}")
            logger.info(f"🎉 动态添加完成，表格现在有 {len(table.rows)} 行")
            
        except Exception as e:
            logger.error(f"动态添加杂原子族类碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _find_max_carbon_with_heteroatom_data(self, carbon_distribution_stats):
        """找到最大有杂原子数据的碳数"""
        try:
            # 从C15向C3检查，找到最后一个有数据的碳数
            for carbon_num in range(15, 2, -1):
                if carbon_num in carbon_distribution_stats:
                    # 检查该碳数是否有非零数据
                    stats = carbon_distribution_stats[carbon_num]
                    total_value = sum(stats.values())
                    if total_value > 0:
                        logger.info(f"🔍 C{carbon_num}有杂原子数据，总值: {total_value:.4f}")
                        return carbon_num
                    else:
                        logger.info(f"🔍 C{carbon_num}杂原子数据全为零，跳过")
                else:
                    logger.info(f"🔍 C{carbon_num}无杂原子数据，跳过")
            
            # 如果都没有数据，至少返回C3（保证至少有一行数据）
            logger.info("🔍 未找到有杂原子数据的碳数，返回默认最小值C3")
            return 3
            
        except Exception as e:
            logger.error(f"查找最大有杂原子数据碳数失败: {str(e)}")
            # 出错时返回C15（保险起见）
            return 15

    def _fill_existing_heteroatom_carbon_rows(self, table, carbon_distribution_stats, total_stats):
        """填充现有的杂原子族类碳数行"""
        try:
            logger.info("📝 填充现有杂原子族类碳数行")
            filled_rows = 0
            
            heteroatom_categories = ['醇类', '酮类', '酚类', '醛类', '酯类', '酸类', '腈类', '吡咯类', '苯胺类', '吡啶类', '硫醇类', '炔类', '其他']
            
            for i, row in enumerate(table.rows):
                cells = row.cells
                if len(cells) == 0:
                    continue
                    
                first_cell = cells[0].text.strip()
                logger.info(f"处理第{i+1}行，第一列内容: '{first_cell}'")
                
                # 检查是否是碳数行（数字）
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
                            '醇类': 0.0, '酮类': 0.0, '酚类': 0.0, '醛类': 0.0, '酯类': 0.0, '酸类': 0.0,
                            '腈类': 0.0, '吡咯类': 0.0, '苯胺类': 0.0, '吡啶类': 0.0, '硫醇类': 0.0, '炔类': 0.0, '其他': 0.0
                        })
                        
                        # 填充各列数据（所有值都填充，包括0值，保留两位小数），使用10号字体
                        for j, category in enumerate(heteroatom_categories):
                            if len(cells) > j + 1:  # +1 因为第一列是碳数
                                for paragraph in cells[j + 1].paragraphs:
                                    paragraph.clear()
                                run = cells[j + 1].paragraphs[0].add_run(f"{stats.get(category, 0.0):.2f}")
                                run.font.size = Pt(10)
                        
                        # 总计列（如果存在）
                        if len(cells) > len(heteroatom_categories) + 1:
                            total_percent = sum(stats.values())
                            for paragraph in cells[len(heteroatom_categories) + 1].paragraphs:
                                paragraph.clear()
                            run = cells[len(heteroatom_categories) + 1].paragraphs[0].add_run(f"{total_percent:.2f}")
                            run.font.size = Pt(10)
                        
                        filled_rows += 1
                        logger.info(f"✅ 填充C{carbon_num}行完成")
                    
                    except (ValueError, TypeError) as e:
                        logger.warning(f"解析碳数失败: '{first_cell}', 错误: {e}")
                        continue
                
                elif first_cell == "总计":
                    logger.info(f"处理{first_cell}行")
                    
                    # 设置总计列（第一列）的字体为10号粗体
                    for paragraph in cells[0].paragraphs:
                        paragraph.clear()
                    run = cells[0].paragraphs[0].add_run("总计")
                    run.font.size = Pt(10)
                    run.font.bold = True
                    
                    # 填充总计行数据（所有值都填充，包括0值，保留两位小数），使用10号字体和粗体
                    for j, category in enumerate(heteroatom_categories):
                        if len(cells) > j + 1:
                            for paragraph in cells[j + 1].paragraphs:
                                paragraph.clear()
                            run = cells[j + 1].paragraphs[0].add_run(f"{total_stats.get(category, 0.0):.2f}")
                            run.font.size = Pt(10)
                            run.font.bold = True
                    
                    # 总计列（如果存在）
                    if len(cells) > len(heteroatom_categories) + 1:
                        total_sum = sum(total_stats.values())
                        for paragraph in cells[len(heteroatom_categories) + 1].paragraphs:
                            paragraph.clear()
                        run = cells[len(heteroatom_categories) + 1].paragraphs[0].add_run(f"{total_sum:.2f}")
                        run.font.size = Pt(10)
                        run.font.bold = True
                    
                    filled_rows += 1
                    logger.info(f"✅ 填充{first_cell}行完成")

            logger.info(f"现有杂原子族类碳数行填充完成，共填充 {filled_rows} 行")
            
        except Exception as e:
            logger.error(f"填充现有杂原子族类碳数行失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

 