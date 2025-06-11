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
import pandas as pd
from datetime import datetime
from .logger import get_logger
from .base_report_generator import BaseReportGenerator
import docx
import shutil
from docx.shared import Inches, Pt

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
            template_path = os.path.join("resources", "report_template", "PONA分析报告–族类内各类化合物占比分析.docx")

            logger.info(f"使用模板文件: {template_path}")
            if not os.path.exists(template_path):
                raise FileNotFoundError(f"报告模板文件不存在: {template_path}")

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
            # 更全面地检查表格内容，识别定性分析结果表格
            is_qualitative_table = False
            table_text = ""
            
            # 检查表格的所有文本内容
            for row in table.rows:
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    table_text += cell_text + " "
                    
                    # 检查多种可能的表格标识
                    if any(keyword in cell_text for keyword in [
                        "定性分析结果", "定性分析", "样品最小碳数", "样品最大碳数", 
                        "参考峰数量", "定性峰数量", "未识别峰", "峰面积占比"
                    ]):
                        is_qualitative_table = True
                        break
                if is_qualitative_table:
                    break
            
            logger.info(f"表格内容预览: {table_text[:100]}...")
            
            if is_qualitative_table:
                logger.info("✅ 识别为定性分析结果表格，开始填充统计数据")
                self._populate_qualitative_analysis_table(table)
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

 