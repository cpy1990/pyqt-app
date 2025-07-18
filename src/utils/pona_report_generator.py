"""
PONA分析报告生成器

该模块负责处理PONA分析结果的报告生成，包括：
1. 从分析结果表格中提取数据
2. 从标准库中匹配化合物的详细信息（支持智能中文名称提取）
3. 计算各种百分比和元素含量：
   - 峰面积百分比
   - 质量百分比(m%)
   - 体积百分比(v%)
   - 样品元素含量(C%, H%, O%, S%, N%)
4. 生成包含完整化合物属性和统计信息的Excel报告
5. 生成包含图表的Word报告

新增功能特性：
- 智能中文名称提取：支持从复杂格式的"匹配结果"中提取中文名称
- 多层次匹配策略：精确匹配、部分匹配、中文字符匹配
- 智能行过滤：只对有标准库数据的行进行百分比计算
- 空值处理：标准库数据为空的行在新增列中显示为空白（而不是0）
- 自动计算百分比：基于峰面积、分子量、密度等参数
- 元素含量分析：基于分子式自动计算样品的元素组成
- 分类统计增强：包含质量和体积百分比统计
- 图表生成和插入：自动生成PONA分类柱状图并插入Word报告

数据处理规则：
- 有效行判定：至少具有分子量、碳数或氢数中的一个有效值（>0）
- 百分比计算：只基于有效行计算，确保总和为100%
- 无效行显示：标准库数据为空的行在新增列中显示为空白
- 统计报告：分别统计全部行和有效行的数据
"""

import os
import re
import pandas as pd
from datetime import datetime
from PyQt5.QtWidgets import QMessageBox, QFileDialog
from PyQt5.QtCore import QObject, pyqtSignal
from .logger import get_logger
import docx  # 导入python-docx
from docx.shared import Pt, Cm, Inches  # 导入文档样式单位
import shutil  # 用于文件复制
import tempfile  # 用于临时文件处理
import sys
import logging
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches

# 使用统一的资源管理器
from .resource_manager import get_resource_path, get_report_template_path

logger = get_logger(__name__)


class PONAReportGenerator(QObject):
    """PONA分析报告生成器"""

    # 信号定义
    progress_updated = pyqtSignal(int, str)  # 进度更新信号 (百分比, 状态信息)
    report_completed = pyqtSignal(object)  # 报告完成信号 (文件路径或元组)
    error_occurred = pyqtSignal(str)  # 错误信号 (错误信息)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.standard_library_data = None
        self.analysis_results = None
        self.current_sample_id = None  # 添加当前样品ID属性
        self.data_processor = None  # 数据处理器实例
        self.original_results_data = None  # 原始数据副本

    def set_current_sample_id(self, sample_id):
        """
        设置当前样品ID，用于报告生成时获取样品基本信息
        
        Args:
            sample_id (int): 样品的显示序号ID
        """
        self.current_sample_id = sample_id
        logger.info(f"设置当前样品ID: {sample_id}")

    def set_data_processor(self, data_processor):
        """
        设置数据处理器（新架构兼容方法）
        
        Args:
            data_processor (PONADataProcessor): 数据处理器实例
        """
        self.data_processor = data_processor
        
        # 从数据处理器获取数据
        if data_processor:
            self.original_results_data = data_processor.get_original_results()
            self.analysis_results = data_processor.get_processed_results()
            self.standard_library_data = data_processor.get_standard_library_data()
            logger.info(f"PONA报告生成器从数据处理器设置分析数据，原始数据 {len(self.original_results_data) if self.original_results_data is not None else 0} 行，"
                       f"处理后数据 {len(self.analysis_results) if self.analysis_results is not None else 0} 行")

    def load_standard_library(self, library_file_path):
        """
        加载化合物标准库
        
        Args:
            library_file_path (str): 标准库文件路径
            
        Returns:
            bool: 是否成功加载
        """
        try:
            self.progress_updated.emit(10, "正在加载化合物标准库...")

            if not os.path.exists(library_file_path):
                raise FileNotFoundError(f"标准库文件不存在: {library_file_path}")

            # 读取Excel文件
            df = pd.read_excel(library_file_path, sheet_name=0)

            # 验证必要的列是否存在
            required_columns = ['英文名称', '中文名称', '分子式', '碳数', '氢数', '氧数', '硫数', '氮数',
                                '分子量  （四位小数）', '密度（g/cm3）', '物质类别（一级分类）', '物质类别（二级分类）',
                                '芳潜转化系数', '质量校正因子', 'RON', 'MON']

            missing_columns = []
            for col in required_columns:
                if col not in df.columns:
                    missing_columns.append(col)

            if missing_columns:
                raise ValueError(f"标准库缺少必要的列: {', '.join(missing_columns)}")

            self.standard_library_data = df
            logger.info(f"成功加载标准库，包含 {len(df)} 条化合物记录")
            self.progress_updated.emit(20, f"标准库加载完成，共 {len(df)} 条记录")

            return True

        except Exception as e:
            error_msg = f"加载标准库失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def extract_analysis_results(self, results_table):
        """
        从PONA分析结果表格中提取数据
        
        Args:
            results_table: QTableWidget对象，包含分析结果
            
        Returns:
            bool: 是否成功提取数据
            
        @deprecated: 推荐使用 ReportGenerationCoordinator.process_data() 替代
        """
        try:
            self.progress_updated.emit(30, "正在提取分析结果数据...")

            # 获取表格基本信息
            row_count = results_table.rowCount()
            col_count = results_table.columnCount()

            if row_count == 0:
                raise ValueError("分析结果表格为空")

            # 提取表头
            headers = []
            for col in range(col_count):
                header_item = results_table.horizontalHeaderItem(col)
                if header_item:
                    headers.append(header_item.text())
                else:
                    headers.append(f"Column_{col}")

            # 提取表格数据
            data = []
            for row in range(row_count):
                row_data = {}
                for col in range(col_count):
                    item = results_table.item(row, col)
                    if item:
                        # 处理下拉选择框的情况
                        cell_widget = results_table.cellWidget(row, col)
                        if cell_widget and hasattr(cell_widget, 'children'):
                            # 查找下拉组件
                            for child in cell_widget.children():
                                if hasattr(child, 'currentText') and hasattr(child, 'currentData'):
                                    if child.currentData is not None:
                                        row_data[headers[col]] = child.currentText
                                    else:
                                        row_data[headers[col]] = ""
                                    break
                            else:
                                row_data[headers[col]] = item.text()
                        else:
                            row_data[headers[col]] = item.text()
                    else:
                        row_data[headers[col]] = ""

                data.append(row_data)

            # 转换为DataFrame
            self.analysis_results = pd.DataFrame(data)
            logger.info(f"成功提取 {len(data)} 行分析结果")
            self.progress_updated.emit(50, f"分析结果提取完成，共 {len(data)} 条记录")

            return True

        except Exception as e:
            error_msg = f"提取分析结果失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def _extract_chinese_name_from_match_result(self, match_result):
        """
        从匹配结果中提取中文名称
        
        Args:
            match_result (str): 匹配结果字符串，可能包含中英文混合内容
            
        Returns:
            str: 提取的中文名称，如果没有找到则返回原字符串
        """
        if not match_result or match_result.strip() == '':
            return ""

        match_result = match_result.strip()

        # 策略1: 如果包含中文字符，尝试提取中文部分
        chinese_pattern = re.compile(r'[\u4e00-\u9fff]+')
        chinese_matches = chinese_pattern.findall(match_result)

        if chinese_matches:
            # 连接所有中文字符
            chinese_name = ''.join(chinese_matches)
            if chinese_name:
                return chinese_name

        # 策略2: 尝试按常见分隔符分割，寻找中文部分
        separators = ['/', '\\', '-', '_', '|', ';', ':', ' ', '\t']
        for sep in separators:
            if sep in match_result:
                parts = match_result.split(sep)
                for part in parts:
                    part = part.strip()
                    if part and re.search(r'[\u4e00-\u9fff]', part):
                        # 提取这个部分的中文字符
                        chinese_in_part = ''.join(re.findall(r'[\u4e00-\u9fff]+', part))
                        if chinese_in_part:
                            return chinese_in_part

        # 策略3: 尝试括号内容提取
        bracket_patterns = [
            r'\(([^)]*[\u4e00-\u9fff][^)]*)\)',  # 圆括号内的中文
            r'\[([^\]]*[\u4e00-\u9fff][^\]]*)\]',  # 方括号内的中文
            r'\{([^}]*[\u4e00-\u9fff][^}]*)\}',  # 花括号内的中文
        ]

        for pattern in bracket_patterns:
            matches = re.findall(pattern, match_result)
            for match in matches:
                chinese_in_match = ''.join(re.findall(r'[\u4e00-\u9fff]+', match))
                if chinese_in_match:
                    return chinese_in_match

        # 如果没有中文字符，返回原字符串
        return match_result

    def _find_best_library_match(self, name_to_match, library_index):
        """
        在标准库中查找最佳匹配
        
        Args:
            name_to_match (str): 要匹配的名称
            library_index (dict): 标准库索引
            
        Returns:
            tuple: (是否找到匹配, 匹配的库行数据, 匹配的键)
        """
        if not name_to_match:
            return False, None, None

        # 1. 精确匹配
        if name_to_match in library_index:
            return True, library_index[name_to_match], name_to_match

        # 2. 提取中文名称后匹配
        chinese_name = self._extract_chinese_name_from_match_result(name_to_match)
        if chinese_name and chinese_name != name_to_match and chinese_name in library_index:
            return True, library_index[chinese_name], chinese_name

        # 3. 部分匹配 - 检查库中是否有包含待匹配名称的条目
        for lib_key in library_index.keys():
            if name_to_match in lib_key or lib_key in name_to_match:
                return True, library_index[lib_key], lib_key

        # 4. 中文字符匹配 - 如果待匹配名称包含中文，检查库中的中文名称
        if chinese_name:
            for lib_key in library_index.keys():
                # 检查库中的键是否包含相同的中文字符
                lib_chinese = ''.join(re.findall(r'[\u4e00-\u9fff]+', lib_key))
                if lib_chinese and (chinese_name in lib_chinese or lib_chinese in chinese_name):
                    return True, library_index[lib_key], lib_key

        return False, None, None

    def enrich_with_standard_library(self):
        """
        从标准库中匹配并补充化合物的详细信息
        
        Returns:
            bool: 是否成功补充信息
            
        @deprecated: 推荐使用 PONADataProcessor.process_data() 替代
        """
        try:
            self.progress_updated.emit(60, "正在从标准库匹配化合物信息...")

            if self.analysis_results is None:
                raise ValueError("分析结果数据为空")

            if self.standard_library_data is None:
                raise ValueError("标准库数据为空")

            # 创建标准库索引，以化合物名称为键
            library_index = {}
            for _, row in self.standard_library_data.iterrows():
                # 使用中文名称和英文名称作为索引
                chinese_name = str(row.get('中文名称', '')).strip()
                english_name = str(row.get('英文名称', '')).strip()

                if chinese_name and chinese_name != 'nan':
                    library_index[chinese_name] = row
                if english_name and english_name != 'nan':
                    library_index[english_name] = row

            # 为分析结果添加标准库字段
            enriched_data = self.analysis_results.copy()
            
            # 移除可能冲突的列，避免与标准库字段冲突
            conflicting_columns = ['碳数（RI）', '碳数(RI)', '碳数 (RI)', '碳数 (RI)', '碳数RI']
            for col in conflicting_columns:
                if col in enriched_data.columns:
                    enriched_data = enriched_data.drop(col, axis=1)
                    logger.info(f"移除冲突列: {col}")

            # 需要从标准库添加的字段
            library_fields = {
                '英文名称': '英文名称',
                '中文名称': '中文名称',
                '分子式': '分子式',
                '碳数': '碳数',
                '氢数': '氢数',
                '氧数': '氧数',
                '硫数': '硫数',
                '氮数': '氮数',
                '分子量  （四位小数）': '分子量  （四位小数）',
                '密度（g/cm3）': '密度（g/cm3）',
                '物质类别（一级分类）': '物质类别（一级分类）',
                '物质类别（二级分类）': '物质类别（二级分类）',
                '芳潜转化系数': '芳潜转化系数',
                '质量校正因子': '质量校正因子',
                'RON': 'RON',
                'MON': 'MON'
            }

            # 初始化新字段
            for new_field in library_fields.keys():
                enriched_data[new_field] = ""

            matched_count = 0

            # 遍历每一行分析结果，尝试匹配标准库
            for idx, row in enriched_data.iterrows():
                matched = False
                match_info = ""

                # 尝试从"匹配结果"列获取化合物名称
                match_result = str(row.get('匹配结果', '')).strip()
                if match_result and match_result != 'nan' and match_result != '请选择...':
                    found, lib_row, matched_key = self._find_best_library_match(match_result, library_index)
                    if found:
                        matched = True
                        matched_count += 1
                        match_info = f"匹配结果: {match_result} -> {matched_key}"

                        # 填充标准库信息
                        for new_field, lib_field in library_fields.items():
                            value = lib_row.get(lib_field, '')
                            enriched_data.at[idx, new_field] = str(value) if pd.notna(value) else ""

                # 如果没有匹配结果，尝试从"参考峰"列匹配
                if not matched:
                    ref_peak = str(row.get('参考峰 (正烷烃)', '')).strip()
                    if ref_peak and ref_peak != 'nan' and ref_peak != '请选择...':
                        found, lib_row, matched_key = self._find_best_library_match(ref_peak, library_index)
                        if found:
                            matched = True
                            matched_count += 1
                            match_info = f"参考峰: {ref_peak} -> {matched_key}"

                            # 填充标准库信息
                            for new_field, lib_field in library_fields.items():
                                value = lib_row.get(lib_field, '')
                                enriched_data.at[idx, new_field] = str(value) if pd.notna(value) else ""

                # 记录匹配信息
                if matched:
                    logger.info(f"行{idx + 1}匹配成功: {match_info}")
                else:
                    logger.debug(
                        f"行{idx + 1}未找到匹配: 匹配结果='{match_result}', 参考峰='{row.get('参考峰 (正烷烃)', '')}'")

            self.analysis_results = enriched_data

            # 计算新增的百分比和元素含量列
            self._calculate_additional_columns(enriched_data)

            logger.info(f"成功匹配 {matched_count} 条化合物的标准库信息")
            self.progress_updated.emit(80, f"标准库匹配完成，成功匹配 {matched_count} 条记录")

            return True

        except Exception as e:
            error_msg = f"标准库信息匹配失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def _calculate_additional_columns(self, enriched_data):
        """
        计算额外的列：百分比和元素含量
        
        Args:
            enriched_data: 已经匹配标准库信息的数据
            
        @deprecated: 推荐使用 PONADataProcessor._calculate_additional_columns() 替代
        """
        try:
            logger.info("开始计算百分比和元素含量列")

            # 初始化新列
            new_columns = [
                '峰面积百分比',
                '质量百分比(m%)',
                '体积百分比(v%)',
                '样品碳含量(C%)',
                '样品氢含量(H%)',
                '样品氧含量(O%)',
                '样品硫含量(S%)',
                '样品氮含量(N%)'
            ]

            # 将新列初始化为空值（空字符串），而不是0
            for col in new_columns:
                enriched_data[col] = ""

            # 获取峰面积列
            area_column = '峰面积 (signal*min)'
            if area_column not in enriched_data.columns:
                logger.warning(f"未找到峰面积列: {area_column}")
                return

            # 转换峰面积为数值，处理无效值
            enriched_data[area_column] = pd.to_numeric(enriched_data[area_column], errors='coerce').fillna(0)

            # 筛选出有标准库数据的行进行计算
            valid_rows = self._get_valid_rows_with_library_data(enriched_data)

            if len(valid_rows) == 0:
                logger.warning("没有找到有效的标准库数据行，跳过百分比计算")
                return

            logger.info(f"找到 {len(valid_rows)} 行有效的标准库数据，共 {len(enriched_data)} 行总数据")

            # 计算有效行的总峰面积
            total_area = enriched_data.loc[valid_rows, area_column].sum()

            if total_area <= 0:
                logger.warning("有效行的总峰面积为0或负数，无法计算百分比")
                return

            # 1. 计算峰面积百分比（只对有效行计算）
            enriched_data.loc[valid_rows, '峰面积百分比'] = (
                    enriched_data.loc[valid_rows, area_column] / total_area * 100
            ).round(4)

            # 2. 计算质量百分比和体积百分比
            total_mass = 0
            total_volume = 0

            # 先计算每行的质量和体积（只计算有效行）
            for idx in valid_rows:
                row = enriched_data.loc[idx]
                area = float(row.get(area_column, 0))
                molecular_weight = self._safe_float(row.get('分子量  （四位小数）', 0))
                density = self._safe_float(row.get('密度（g/cm3）', 0))
                correction_factor = self._safe_float(row.get('质量校正因子', 1))

                # 计算质量 = 峰面积 * 分子量 * 校正因子
                mass = area * molecular_weight * correction_factor if molecular_weight > 0 and correction_factor > 0 else 0

                # 计算体积 = 质量 / 密度
                volume = mass / density if density > 0 and mass > 0 else 0

                enriched_data.at[idx, 'mass_temp'] = mass
                enriched_data.at[idx, 'volume_temp'] = volume

                total_mass += mass
                total_volume += volume

            # 计算质量百分比和体积百分比（只对有效行）
            if total_mass > 0:
                for idx in valid_rows:
                    mass = enriched_data.at[idx, 'mass_temp']
                    enriched_data.at[idx, '质量百分比(m%)'] = round(mass / total_mass * 100, 4)
            else:
                logger.warning("总质量为0，质量百分比将为0")

            if total_volume > 0:
                for idx in valid_rows:
                    volume = enriched_data.at[idx, 'volume_temp']
                    enriched_data.at[idx, '体积百分比(v%)'] = round(volume / total_volume * 100, 4)
            else:
                logger.warning("总体积为0，体积百分比将为0")

            # 3. 计算元素含量百分比（只基于有效行）
            self._calculate_element_content(enriched_data, valid_rows)

            # 清理临时列
            enriched_data.drop(['mass_temp', 'volume_temp'], axis=1, inplace=True, errors='ignore')

            self.analysis_results = enriched_data
            logger.info(f"百分比和元素含量列计算完成，基于 {len(valid_rows)} 行有效数据")

        except Exception as e:
            logger.error(f"计算附加列时发生错误: {str(e)}")

    def _get_valid_rows_with_library_data(self, enriched_data):
        """
        获取有标准库数据的有效行索引
        
        Args:
            enriched_data: 数据框
            
        Returns:
            list: 有效行的索引列表
        """
        valid_rows = []

        # 检查关键的标准库字段是否有数据
        key_library_fields = ['分子量  （四位小数）', '碳数', '氢数']

        for idx, row in enriched_data.iterrows():
            has_valid_data = False

            # 检查是否至少有一个关键字段有有效数据
            for field in key_library_fields:
                if field in enriched_data.columns:
                    value = row.get(field, '')
                    if value and str(value).strip() != '' and str(value) != 'nan' and pd.notna(value):
                        try:
                            float_value = float(value)
                            if float_value > 0:  # 分子量、碳数、氢数应该大于0
                                has_valid_data = True
                                break
                        except (ValueError, TypeError):
                            continue

            if has_valid_data:
                valid_rows.append(idx)
            else:
                logger.debug(f"行{idx + 1}没有有效的标准库数据，跳过计算")

        return valid_rows

    def _safe_float(self, value, default=0.0):
        """
        安全转换为浮点数
        
        Args:
            value: 要转换的值
            default: 默认值
            
        Returns:
            float: 转换后的浮点数
        """
        try:
            if pd.isna(value) or value == '' or value == 'nan':
                return default
            return float(value)
        except (ValueError, TypeError):
            return default

    def _calculate_element_content(self, enriched_data, valid_rows):
        """
        计算样品中各元素的含量百分比
        
        Args:
            enriched_data: 数据框
            valid_rows: 有效行的索引列表
        """
        try:
            # 元素原子量
            atomic_weights = {
                'C': 12.01,  # 碳
                'H': 1.008,  # 氢（更精确的原子量）
                'O': 15.999,  # 氧（更精确的原子量）
                'S': 32.065,  # 硫（更精确的原子量）
                'N': 14.007  # 氮（更精确的原子量）
            }

            # 初始化总元素质量
            total_element_masses = {element: 0.0 for element in atomic_weights.keys()}
            total_sample_mass = 0.0

            # 添加调试日志
            # logger.info(f"开始计算元素含量，有效行数: {len(valid_rows)}")
            # logger.info(f"有效行索引: {valid_rows}")

            # 计算每个化合物对总元素质量的贡献
            for idx in valid_rows:
                row = enriched_data.loc[idx]
                # 获取化合物信息
                mass_percent = self._safe_float(row.get('质量百分比(m%)', 0)) / 100
                carbon_count = self._safe_float(row.get('碳数', 0))
                hydrogen_count = self._safe_float(row.get('氢数', 0))
                oxygen_count = self._safe_float(row.get('氧数', 0))
                sulfur_count = self._safe_float(row.get('硫数', 0))
                nitrogen_count = self._safe_float(row.get('氮数', 0))
                molecular_weight = self._safe_float(row.get('分子量  （四位小数）', 0))

                # 详细调试日志：记录每一行的原始数据
                # logger.info(f"行{idx}数据检查:")
                # logger.info(f"  匹配结果: {row.get('匹配结果', 'N/A')}")
                # logger.info(f"  原始氧数: {repr(row.get('氧数', 'N/A'))} -> 转换后: {oxygen_count}")
                # logger.info(f"  原始氮数: {repr(row.get('氮数', 'N/A'))} -> 转换后: {nitrogen_count}")
                # logger.info(f"  原始硫数: {repr(row.get('硫数', 'N/A'))} -> 转换后: {sulfur_count}")
                # logger.info(f"  质量百分比: {mass_percent:.6f}")
                # logger.info(f"  分子量: {molecular_weight}")

                if molecular_weight <= 0 or mass_percent <= 0:
                    logger.info(f"  跳过行{idx}: 分子量或质量百分比无效")
                    continue

                # 计算该化合物在样品中的质量贡献
                compound_mass_contribution = mass_percent

                # 计算各元素在该化合物中的质量
                element_masses_in_compound = {
                    'C': carbon_count * atomic_weights['C'],
                    'H': hydrogen_count * atomic_weights['H'],
                    'O': oxygen_count * atomic_weights['O'],
                    'S': sulfur_count * atomic_weights['S'],
                    'N': nitrogen_count * atomic_weights['N']
                }

                # 详细记录元素质量计算
                logger.info(f"  元素质量计算:")
                for element, mass in element_masses_in_compound.items():
                    count = \
                    {'C': carbon_count, 'H': hydrogen_count, 'O': oxygen_count, 'S': sulfur_count, 'N': nitrogen_count}[
                        element]
                    logger.info(f"    {element}: {count} × {atomic_weights[element]} = {mass:.8f}")

                # 计算各元素对总样品的质量贡献
                logger.info(f"  元素贡献计算:")
                for element, element_mass_in_compound in element_masses_in_compound.items():
                    if molecular_weight > 0:
                        element_mass_fraction = element_mass_in_compound / molecular_weight
                        element_contribution = compound_mass_contribution * element_mass_fraction
                        total_element_masses[element] += element_contribution

                        # 特别关注氧、硫、氮的贡献
                        if element in ['O', 'S', 'N'] and element_contribution > 0:
                            logger.warning(f"    ⚠️  行{idx}对{element}有非零贡献: {element_contribution:.8f}")

                        logger.info(
                            f"    {element}: ({element_mass_in_compound:.8f} / {molecular_weight}) × {compound_mass_contribution:.6f} = {element_contribution:.8f}")
                        logger.info(f"    累计{element}: {total_element_masses[element]:.8f}")

                total_sample_mass += compound_mass_contribution
                logger.info(f"  累计样品质量: {total_sample_mass:.6f}")

            # 记录最终的元素质量总和
            logger.info(f"最终元素质量总和:")
            for element, total_mass in total_element_masses.items():
                logger.info(f"  {element}: {total_mass:.8f}")
            logger.info(f"总样品质量: {total_sample_mass:.6f}")

            # 计算各元素在样品中的质量百分比
            if total_sample_mass > 0:
                # 元素名称映射（中文全称）
                element_name_mapping = {
                    'C': '碳',
                    'H': '氢',
                    'O': '氧',
                    'S': '硫',
                    'N': '氮'
                }

                # 详细记录元素百分比计算
                logger.info(f"元素含量百分比计算:")

                # 对所有有效行应用相同的元素含量值（因为这是整个样品的元素含量）
                for element in ['C', 'H', 'O', 'S', 'N']:
                    col_name = f'样品{element_name_mapping[element]}含量({element}%)'
                    if col_name in enriched_data.columns:
                        # 只对有效行设置元素含量值
                        element_content = (total_element_masses[element] / total_sample_mass * 100)
                        enriched_data.loc[valid_rows, col_name] = round(element_content, 4)

                        logger.info(
                            f"  {col_name}: ({total_element_masses[element]:.8f} / {total_sample_mass:.6f}) × 100 = {element_content:.8f}%")

                        # 特别警告非零的氧、硫、氮含量
                        if element in ['O', 'S', 'N'] and element_content > 0:
                            logger.warning(f"⚠️  {col_name} 计算出非零值: {element_content:.8f}%")

                logger.info(
                    f"样品元素含量计算完成（基于{len(valid_rows)}行有效数据）: C={total_element_masses['C'] / total_sample_mass * 100:.2f}%, "
                    f"H={total_element_masses['H'] / total_sample_mass * 100:.2f}%, "
                    f"O={total_element_masses['O'] / total_sample_mass * 100:.2f}%, "
                    f"S={total_element_masses['S'] / total_sample_mass * 100:.2f}%, "
                    f"N={total_element_masses['N'] / total_sample_mass * 100:.2f}%")
            else:
                logger.warning("总样品质量为0，无法计算元素含量")

        except Exception as e:
            logger.error(f"计算元素含量时发生错误: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def generate_excel_report(self, output_path=None):
        """
        生成Excel格式的PONA分析报告
        
        Args:
            output_path (str, optional): 输出文件路径，如果为None则弹出保存对话框
            
        Returns:
            str: 生成的报告文件路径，失败时返回None
        """
        try:
            self.progress_updated.emit(85, "正在生成Excel报告...")

            if self.analysis_results is None:
                raise ValueError("没有可生成报告的数据")

            # 如果没有指定输出路径，自动生成文件名
            if output_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output_path = f"PONA分析报告_{timestamp}.xlsx"
                logger.info(f"自动生成Excel输出路径: {output_path}")

            # 创建Excel写入器
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                # 写入主要分析结果
                self.analysis_results.to_excel(writer, sheet_name='PONA分析结果', index=False)

                # 生成汇总统计
                summary_data = self._generate_summary_statistics()
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='汇总统计', index=False)

                # 生成分类统计
                category_stats = self._generate_category_statistics()
                if not category_stats.empty:
                    category_stats.to_excel(writer, sheet_name='分类统计', index=False)

                # 添加报告信息页
                report_info = self._generate_report_info()
                report_info_df = pd.DataFrame(report_info)
                report_info_df.to_excel(writer, sheet_name='报告信息', index=False)

            logger.info(f"PONA分析报告生成成功: {output_path}")
            self.progress_updated.emit(100, "报告生成完成")
            self.report_completed.emit(output_path)

            return output_path

        except Exception as e:
            error_msg = f"生成Excel报告失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return None

    def _generate_summary_statistics(self):
        """生成汇总统计信息"""
        if self.analysis_results is None:
            return []

        total_compounds = len(self.analysis_results)

        # 获取有效行（有标准库数据的行）
        valid_rows = self._get_valid_rows_with_library_data(self.analysis_results)
        valid_compounds = len(valid_rows)

        # 统计匹配状态
        status_counts = {}
        if '匹配状态' in self.analysis_results.columns:
            status_counts = self.analysis_results['匹配状态'].value_counts().to_dict()

        # 计算匹配率
        successful_matches = status_counts.get('匹配成功', 0) + status_counts.get('匹配完成', 0) + status_counts.get(
            '校正匹配成功', 0)
        match_rate = (successful_matches / total_compounds * 100) if total_compounds > 0 else 0

        # 统计峰面积（全部行和有效行）
        total_area_all = 0
        total_area_valid = 0
        if '峰面积 (signal*min)' in self.analysis_results.columns:
            area_col = self.analysis_results['峰面积 (signal*min)']
            total_area_all = pd.to_numeric(area_col, errors='coerce').sum()
            if len(valid_rows) > 0:
                total_area_valid = pd.to_numeric(self.analysis_results.loc[valid_rows, '峰面积 (signal*min)'],
                                                 errors='coerce').sum()

        # 统计质量和体积百分比验证（只统计有效行）
        mass_percentage_sum = 0
        volume_percentage_sum = 0
        if len(valid_rows) > 0:
            if '质量百分比(m%)' in self.analysis_results.columns:
                mass_percentage_sum = pd.to_numeric(self.analysis_results.loc[valid_rows, '质量百分比(m%)'],
                                                    errors='coerce').sum()
            if '体积百分比(v%)' in self.analysis_results.columns:
                volume_percentage_sum = pd.to_numeric(self.analysis_results.loc[valid_rows, '体积百分比(v%)'],
                                                      errors='coerce').sum()

        summary = [
            ['项目', '数值', '单位'],
            ['化合物总数', total_compounds, '个'],
            ['有效化合物数（有标准库数据）', valid_compounds, '个'],
            ['成功匹配数', successful_matches, '个'],
            ['匹配率', f"{match_rate:.2f}", '%'],
            ['总峰面积（全部）', f"{total_area_all:.4f}", 'signal*min'],
            ['总峰面积（有效）', f"{total_area_valid:.4f}", 'signal*min'],
            ['质量百分比总和（有效行）', f"{mass_percentage_sum:.2f}", '%'],
            ['体积百分比总和（有效行）', f"{volume_percentage_sum:.2f}", '%'],
        ]

        # 添加各状态的统计
        for status, count in status_counts.items():
            summary.append([f'{status}数量', count, '个'])

        # 添加元素含量统计（基于有效行）
        if len(valid_rows) > 0:
            element_columns = ['样品碳含量(C%)', '样品氢含量(H%)', '样品氧含量(O%)', '样品硫含量(S%)', '样品氮含量(N%)']
            for col in element_columns:
                if col in self.analysis_results.columns:
                    element_content = pd.to_numeric(self.analysis_results.loc[valid_rows[0], col],
                                                    errors='coerce') if len(valid_rows) > 0 else 0
                    element_name = col.replace('样品', '').replace('含量', '')
                    summary.append([f'{element_name}（有效行）', f"{element_content:.4f}", '%'])

        return summary

    def _generate_category_statistics(self):
        """生成物质分类统计"""
        # 尝试多个可能的列名
        category_column_candidates = ['物质类别（一级分类）', '物质类别_一级', '物质类别']
        category_column = None

        if self.analysis_results is None:
            return pd.DataFrame()

        # 查找存在的物质类别列
        for col_name in category_column_candidates:
            if col_name in self.analysis_results.columns:
                category_column = col_name
                break

        if category_column is None:
            logger.warning(f"未找到物质类别列，检查列名: {list(self.analysis_results.columns)}")
            return pd.DataFrame()

        # 按一级分类统计
        category_stats = []

        primary_categories = self.analysis_results[category_column].value_counts()
        for category, count in primary_categories.items():
            if category and str(category) != 'nan' and str(category).strip() != '':
                # 计算该分类的峰面积占比和质量占比
                category_data = self.analysis_results[self.analysis_results[category_column] == category]

                # 峰面积统计
                if '峰面积 (signal*min)' in category_data.columns:
                    category_area = pd.to_numeric(category_data['峰面积 (signal*min)'], errors='coerce').sum()
                    total_area = pd.to_numeric(self.analysis_results['峰面积 (signal*min)'], errors='coerce').sum()
                    area_percentage = (category_area / total_area * 100) if total_area > 0 else 0
                else:
                    category_area = 0
                    area_percentage = 0

                # 质量百分比统计
                mass_percentage = 0
                if '质量百分比(m%)' in category_data.columns:
                    mass_percentage = pd.to_numeric(category_data['质量百分比(m%)'], errors='coerce').sum()

                # 体积百分比统计
                volume_percentage = 0
                if '体积百分比(v%)' in category_data.columns:
                    volume_percentage = pd.to_numeric(category_data['体积百分比(v%)'], errors='coerce').sum()

                category_stats.append({
                    '物质类别': category,
                    '化合物数量': count,
                    '峰面积': f"{category_area:.4f}",
                    '峰面积占比(%)': f"{area_percentage:.2f}",
                    '质量百分比(%)': f"{mass_percentage:.2f}",
                    '体积百分比(%)': f"{volume_percentage:.2f}"
                })

        return pd.DataFrame(category_stats)

    def _generate_report_info(self):
        """生成报告信息"""
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        report_info = [
            ['项目', '信息'],
            ['报告生成时间', current_time],
            ['报告类型', 'PONA分析结果报告'],
            ['数据来源', '气相色谱-质谱分析'],
            ['分析方法', 'PONA (石蜡烷、烯烃、环烷烃、芳烃) 分析'],
            ['报告版本', 'V1.0'],
            ['生成工具', 'PyQt PONA分析系统']
        ]

        return report_info

    def generate_word_report(self, output_path=None, emit_signal=True):
        """
        基于Word模板生成PONA分析报告文档
        
        Args:
            output_path (str, optional): 输出文件路径，如果为None则弹出保存对话框
            emit_signal (bool): 是否发送完成信号，默认为True
            
        Returns:
            str: 生成的报告文件路径，失败时返回None
        """
        try:
            self.progress_updated.emit(85, "正在生成Word报告...")

            if self.analysis_results is None:
                raise ValueError("没有可生成报告的数据")

            # 模板文件路径
            template_path = get_report_template_path("PONA分析报告–单体分析报告.docx")

            logger.info(f"使用模板文件: {template_path}")

            # 如果没有指定输出路径，自动生成文件名
            if output_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                output_path = f"PONA分析报告_{timestamp}.docx"
                logger.info(f"自动生成输出路径: {output_path}")

            logger.info(f"将保存报告到: {output_path}")

            # 复制模板文件到输出路径
            try:
                shutil.copy(template_path, output_path)
                logger.info("模板文件复制成功")
            except Exception as e:
                logger.error(f"复制模板文件失败: {str(e)}")
                raise

            # 打开复制后的文档
            try:
                doc = docx.Document(output_path)
                logger.info("成功打开Word文档")
            except Exception as e:
                logger.error(f"打开Word文档失败: {str(e)}")
                raise

            # 获取样品信息
            sample_info = self._get_sample_info()
            logger.info(f"获取样品信息: {sample_info}")

            # 获取有效行（有标准库数据的行）
            valid_rows = self._get_valid_rows_with_library_data(self.analysis_results)
            logger.info(f"找到 {len(valid_rows)} 行有效数据")

            # 替换文档中的占位符
            try:
                logger.info("开始替换文档占位符")
                paragraph_count = len(doc.paragraphs)
                logger.info(f"文档中共有 {paragraph_count} 个段落")

                for i, paragraph in enumerate(doc.paragraphs):
                    if i < 10:  # 仅记录前10个段落，避免日志过大
                        logger.debug(f"段落 {i + 1}: {paragraph.text[:50]}...")
                    self._replace_placeholders_in_paragraph(paragraph)

                logger.info("文档占位符替换完成")
            except Exception as e:
                logger.error(f"替换文档占位符失败: {str(e)}")
                raise

            # 替换表格中的占位符
            try:
                logger.info("开始处理表格")
                table_count = len(doc.tables)
                logger.info(f"文档中共有 {table_count} 个表格")

                for i, table in enumerate(doc.tables):
                    logger.info(f"表格 {i + 1}: {len(table.rows)} 行, {len(table.columns)} 列")

                    # 检查表格第一行第一列的文本，通常包含表格标题或表格类型
                    first_cell_text = ""
                    if len(table.rows) > 0 and len(table.rows[0].cells) > 0:
                        first_cell_text = table.rows[0].cells[0].text.strip()
                        logger.info(f"表格 {i + 1} 首单元格文本: {first_cell_text}")

                    # 更详细地检查表格内容，查找关键词来确定表格类型
                    is_sample_info_table = False
                    is_data_table = False
                    is_signature_table = False

                    # 查找表格中的关键词来确定表格类型
                    for row in table.rows:
                        for cell in row.cells:
                            cell_text = cell.text.strip()
                            if "基本信息" in cell_text or "样品信息" in cell_text:
                                is_sample_info_table = True
                                break
                            if "峰号" in cell_text or "保留时间" in cell_text or "面积百分比" in cell_text:
                                is_data_table = True
                                break
                            if "签发" in cell_text or "Signatures" in cell_text or ("分析员" in cell_text and "批准人" in cell_text):
                                is_signature_table = True
                                break

                    # 处理基本信息表格
                    if is_sample_info_table or "基本信息" in first_cell_text or "样品信息" in first_cell_text:
                        logger.info(f"表格 {i + 1} 识别为基本信息表格，填充样品信息")
                        self._populate_sample_info_table(table, sample_info)
                    # 处理报告签发信息表格
                    elif is_signature_table or "签发" in first_cell_text or "Signatures" in first_cell_text:
                        logger.info(f"表格 {i + 1} 识别为报告签发信息表格，填充分析日期")
                        self._populate_signature_table(table, sample_info)
                    # 处理数据表格
                    elif is_data_table or len(table.rows) > 1 and len(table.columns) > 3:
                        logger.info(f"表格 {i + 1} 识别为数据表格，开始填充数据")
                        self._populate_data_table(table)
                    else:
                        logger.info(f"表格 {i + 1} 识别为普通表格，替换占位符")
                        # 处理包含占位符的普通表格
                        for row in table.rows:
                            for cell in row.cells:
                                for paragraph in cell.paragraphs:
                                    self._replace_placeholders_in_paragraph(paragraph)

                logger.info("表格处理完成")
            except Exception as e:
                logger.error(f"处理表格失败: {str(e)}")
                raise

            # 生成并插入PONA分类图表
            try:
                logger.info("开始生成和插入PONA分类图表")
                self.progress_updated.emit(90, "正在生成PONA分类图表...")

                # 检查是否有共享图表可用
                if hasattr(self, '_shared_chart_path') and self._shared_chart_path and os.path.exists(self._shared_chart_path):
                    logger.info(f"🔗 使用共享图表: {self._shared_chart_path}")
                    chart_path = self._shared_chart_path
                else:
                    # 确定图表输出目录（使用与Word文档相同的目录）
                    chart_output_dir = os.path.dirname(output_path) or "."
                    chart_path = self._generate_pona_chart(chart_output_dir)

                if chart_path and os.path.exists(chart_path):
                    # 将图表插入到Word文档中
                    self._insert_chart_into_document(doc, chart_path)
                    logger.info("PONA分类图表插入成功")

                    # 清理临时图表文件（如果需要的话）
                    # 注意：这里暂时保留图表文件，以便用户查看
                    # 如果需要清理，可以在保存文档后删除
                else:
                    logger.warning("图表生成失败，跳过图表插入")

            except Exception as e:
                logger.error(f"生成或插入图表失败: {str(e)}")
                # 图表插入失败不应该影响整个报告生成过程，所以继续执行

            # 保存文档
            try:
                logger.info(f"正在保存文档到: {output_path}")
                doc.save(output_path)
                logger.info("文档保存成功")
            except Exception as e:
                logger.error(f"保存文档失败: {str(e)}")
                raise

            logger.info(f"PONA Word分析报告生成成功: {output_path}")
            if emit_signal:
                self.progress_updated.emit(100, "Word报告生成完成")
                self.report_completed.emit(output_path)

            return output_path

        except Exception as e:
            error_msg = f"生成Word报告失败: {str(e)}"
            logger.error(error_msg)
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            self.error_occurred.emit(error_msg)
            return None

    def _get_sample_info(self):
        """
        从当前分析环境中获取样品信息
        
        Returns:
            dict: 样品相关信息
        """
        sample_info = {
            "样品名称": "",
            "样品类型": "",
            "送样单位": "",
            "送样人": "",
            "接收日期": "",
            "进样时间": "",
            "进样日期": "",
            "数据文件": "",
            "分析仪器": "",
            "检测器": "",
            "测试方法": "",
            "载气": "",
            "进样量": "",
            "甲烷出峰时间": "",
            "色谱柱": "",
            "色谱处理软件": "",
            "分析员": "",
            "审核人": "",
            "批准人": "",
            "分析日期": ""
        }

        # 使用当前样品ID直接获取样品信息
        try:
            if self.current_sample_id is not None:
                from models.sample_data import SampleData
                sample_data_mgr = SampleData()
                sample = sample_data_mgr.get_sample(self.current_sample_id)

                if sample:
                    logger.info(f"使用样品ID {self.current_sample_id} 获取样品数据: {sample}")
                    
                    # 处理导入日期字段 - 兼容旧版本数据
                    import_date = str(sample.get("import_date", "")).strip()
                    receive_date = str(sample.get("receive_date", "")).strip()
                    injection_date = str(sample.get("injection_date", "")).strip()
                    injection_time = str(sample.get("injection_time", "")).strip()
                    analysis_date = str(sample.get("analysis_date", "")).strip()
                    
                    # 如果新字段为空，尝试从导入日期中提取
                    if not receive_date and import_date:
                        receive_date = import_date.split(" ")[0] if " " in import_date else import_date
                    
                    if not injection_date and import_date:
                        injection_date = import_date.split(" ")[0] if " " in import_date else import_date
                        
                    if not injection_time and import_date:
                        injection_time = import_date.split(" ")[1] if " " in import_date else ""
                    
                    # 如果分析日期为空，使用当前日期
                    if not analysis_date:
                        from datetime import datetime
                        analysis_date = datetime.now().strftime("%Y/%m/%d")

                    # 处理数据文件名称
                    data_file = str(sample.get("data_file", "")).strip()
                    if not data_file:
                        # 如果data_file字段为空，从file_path中提取文件名
                        file_path = str(sample.get("file_path", "")).strip()
                        if file_path:
                            data_file = os.path.basename(file_path)

                    # 更新样品信息字典，确保所有字段都有值
                    sample_info.update({
                        "样品名称": str(sample.get("name", "")).strip(),
                        "样品类型": str(sample.get("sample_type", "")).strip(),
                        "送样单位": str(sample.get("submitting_unit", "")).strip(),
                        "送样人": str(sample.get("submitter", "")).strip(),
                        "接收日期": receive_date,
                        "进样日期": injection_date,
                        "进样时间": injection_time,
                        "数据文件": data_file,
                        "分析仪器": str(sample.get("instrument", "")).strip(),
                        "检测器": str(sample.get("detector", "")).strip(),
                        "测试方法": str(sample.get("test_method", "")).strip(),
                        "载气": str(sample.get("carrier_gas", "")).strip(),
                        "进样量": str(sample.get("injection_volume", "")).strip(),
                        "甲烷出峰时间": str(sample.get("methane_time", "")).strip(),
                        "色谱柱": str(sample.get("column", "")).strip(),
                        "色谱处理软件": str(sample.get("chroma_software", "")).strip(),
                        "分析员": str(sample.get("analyst", "")).strip(),
                        "审核人": str(sample.get("reviewer", "")).strip(),
                        "批准人": str(sample.get("approver", "")).strip(),
                        "分析日期": analysis_date
                    })
                    
                    # 记录获取到的样品信息
                    logger.info(f"成功获取样品基本信息:")
                    for key, value in sample_info.items():
                        if value:  # 只记录非空字段
                            logger.info(f"  {key}: {value}")
                    
                    return sample_info
                else:
                    logger.warning(f"未找到样品ID {self.current_sample_id} 对应的样品数据")
        except Exception as e:
            logger.error(f"直接获取样品信息失败: {str(e)}")

        # 尝试从父窗口获取样品信息（备用方案）
        try:
            parent = self.parent()
            if parent and hasattr(parent, 'parent') and parent.parent():
                # 获取主窗口对象
                main_window = parent.parent()

                # 尝试获取当前样品ID
                current_sample_id = None
                if hasattr(main_window, 'current_sample_id'):
                    current_sample_id = main_window.current_sample_id

                # 如果有样品ID，尝试获取样品数据
                if current_sample_id:
                    from models.sample_data import SampleData
                    sample_data_mgr = SampleData()
                    sample = sample_data_mgr.get_sample(current_sample_id)

                    if sample:
                        logger.info(f"从主窗口获取样品数据: {sample}")
                        
                        # 处理日期字段
                        import_date = str(sample.get("import_date", "")).strip()
                        receive_date = str(sample.get("receive_date", "")).strip()
                        injection_date = str(sample.get("injection_date", "")).strip()
                        injection_time = str(sample.get("injection_time", "")).strip()
                        analysis_date = str(sample.get("analysis_date", "")).strip()
                        
                        # 向后兼容处理
                        if not receive_date and import_date:
                            receive_date = import_date.split(" ")[0] if " " in import_date else import_date
                        
                        if not injection_date and import_date:
                            injection_date = import_date.split(" ")[0] if " " in import_date else import_date
                            
                        if not injection_time and import_date:
                            injection_time = import_date.split(" ")[1] if " " in import_date else ""
                        
                        if not analysis_date:
                            from datetime import datetime
                            analysis_date = datetime.now().strftime("%Y/%m/%d")

                        # 处理数据文件
                        data_file = str(sample.get("data_file", "")).strip()
                        if not data_file:
                            file_path = str(sample.get("file_path", "")).strip()
                            if file_path:
                                data_file = os.path.basename(file_path)

                        # 使用完整的字段结构
                        sample_info.update({
                            "样品名称": str(sample.get("name", "")).strip(),
                            "样品类型": str(sample.get("sample_type", "")).strip(),
                            "接收日期": receive_date,
                            "送样人": str(sample.get("submitter", "")).strip(),
                            "送样单位": str(sample.get("submitting_unit", "")).strip(),
                            "进样日期": injection_date,
                            "进样时间": injection_time,
                            "数据文件": data_file,
                            "分析仪器": str(sample.get("instrument", "")).strip(),
                            "测试方法": str(sample.get("test_method", "")).strip(),
                            "进样量": str(sample.get("injection_volume", "")).strip(),
                            "色谱柱": str(sample.get("column", "")).strip(),
                            "检测器": str(sample.get("detector", "")).strip(),
                            "载气": str(sample.get("carrier_gas", "")).strip(),
                            "甲烷出峰时间": str(sample.get("methane_time", "")).strip(),
                            "色谱处理软件": str(sample.get("chroma_software", "")).strip(),
                            "分析员": str(sample.get("analyst", "")).strip(),
                            "审核人": str(sample.get("reviewer", "")).strip(),
                            "批准人": str(sample.get("approver", "")).strip(),
                            "分析日期": analysis_date
                        })
                        
                        # 记录获取到的样品信息
                        logger.info(f"从主窗口成功获取样品基本信息:")
                        for key, value in sample_info.items():
                            if value:  # 只记录非空字段
                                logger.info(f"  {key}: {value}")
        except Exception as e:
            logger.error(f"从主窗口获取样品信息失败: {str(e)}")

        # 如果仍然没有获取到有效信息，记录警告
        non_empty_fields = [k for k, v in sample_info.items() if v.strip()]
        if len(non_empty_fields) == 0:
            logger.warning("未能获取到任何样品基本信息，报告中的样品信息将为空")
        else:
            logger.info(f"最终获取到 {len(non_empty_fields)} 个非空样品信息字段")

        return sample_info

    def _populate_signature_table(self, table, sample_info=None):
        """
        填充报告签发信息表格
        
        Args:
            table: Word文档中的表格对象
            sample_info: 样品信息字典，如果为None则重新获取
        """
        try:
            logger.info("开始填充报告签发信息表格")
            
            # 获取样品信息
            if sample_info is None:
                sample_info = self._get_sample_info()
            
            # 获取当前日期作为默认分析日期
            current_date = datetime.now().strftime("%Y/%m/%d")
            
            # 准备签发信息字段映射
            signature_fields = {
                "分析员": sample_info.get("分析员", ""),
                "审核人": sample_info.get("审核人", ""), 
                "批准人": sample_info.get("批准人", ""),
                "分析日期": sample_info.get("分析日期", current_date)
            }
            
            # 打印表格结构，帮助调试
            # logger.info("报告签发信息表格结构分析:")
            # for i, row in enumerate(table.rows):
            #     row_cells = []
            #     for j, cell in enumerate(row.cells):
            #         row_cells.append(f"[{j}]{cell.text}")
            #     logger.info(f"行 {i}: {' | '.join(row_cells)}")

            # 记录要填充的签发信息
            logger.info("准备填充的签发信息:")
            for field_name, field_value in signature_fields.items():
                logger.debug(f"  {field_name}: '{field_value}'")

            # 遍历表格，查找并填充各个签发信息字段
            for i, row in enumerate(table.rows):
                for j, cell in enumerate(row.cells):
                    cell_text = cell.text.strip()
                    
                    # 检查每个签发信息字段
                    for field_name, field_value in signature_fields.items():
                        if field_name in cell_text:
                            logger.debug(f"找到{field_name}单元格: 行{i}, 列{j}, 内容: '{cell_text}'")
                            
                            # 尝试在右侧单元格填充数据
                            if j + 1 < len(row.cells):
                                target_cell = row.cells[j + 1]
                                # 清空单元格内容
                                for paragraph in target_cell.paragraphs:
                                    paragraph.clear()
                                # 添加字段值
                                if field_value:  # 只有当字段值不为空时才填充
                                    target_cell.paragraphs[0].add_run(field_value)
                                    logger.debug(f"已在右侧单元格填充{field_name}: '{field_value}'")
                                else:
                                    logger.debug(f"{field_name}字段为空，跳过填充")
                            else:
                                # 如果右侧没有单元格，尝试在同一单元格中替换或添加
                                if field_value:
                                    # 清空单元格内容
                                    for paragraph in cell.paragraphs:
                                        paragraph.clear()
                                    # 重新添加标签和值
                                    cell.paragraphs[0].add_run(f"{field_name}: {field_value}")
                                    logger.debug(f"已在同一单元格填充{field_name}: '{field_value}'")
                            
                            break  # 找到匹配的字段后跳出内层循环
            
            logger.info("报告签发信息表格填充完成")
            
        except Exception as e:
            logger.error(f"填充报告签发信息表格失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            # 继续处理，不中断报告生成过程

    def _populate_sample_info_table(self, table, sample_info):
        """
        填充样品基本信息表格
        
        Args:
            table: Word文档中的表格对象
            sample_info: 样品信息字典
        """
        try:
            # 打印表格结构，帮助调试
            # logger.info("基本信息表格结构分析:")
            # for i, row in enumerate(table.rows):
            #     row_cells = []
            #     for j, cell in enumerate(row.cells):
            #         row_cells.append(f"[{j}]{cell.text}")
            #     logger.info(f"行 {i}: {' | '.join(row_cells)}")

            # 根据表格结构定位单元格位置
            cell_positions = {}
            for i, row in enumerate(table.rows):
                for j, cell in enumerate(row.cells):
                    cell_text = cell.text.strip()
                    # 记录找到的单元格位置
                    if cell_text in ["样品信息", "样品名称", "样品类型", "接收日期", "送样人", "送样单位",
                                     "进样日期", "进样时间", "数据信息", "数据文件",
                                     "实验方法", "分析仪器", "测试方法", "进样量", "色谱柱",
                                     "检测器", "载气", "甲烷出峰时间", "色谱处理软件",
                                     "分析员", "审核人", "批准人", "分析日期"]:
                        cell_positions[cell_text] = (i, j)

            logger.info(f"找到以下单元格位置: {cell_positions}")

            # 映射样品信息字段名称到表格单元格文本
            field_mapping = {
                "样品名称": "样品名称",
                "样品类型": "样品类型",
                "接收日期": "接收日期",
                "送样人": "送样人",
                "送样单位": "送样单位",
                "进样日期": "进样日期",
                "进样时间": "进样时间",
                "数据文件": "数据文件",
                "分析仪器": "分析仪器",
                "测试方法": "测试方法",
                "进样量": "进样量",
                "色谱柱": "色谱柱",
                "检测器": "检测器",
                "载气": "载气",
                "甲烷出峰时间": "甲烷出峰时间",
                "色谱处理软件": "色谱处理软件",
                "分析员": "分析员",
                "审核人": "审核人",
                "批准人": "批准人",
                "分析日期": "分析日期"
            }

            # 根据表格结构填充样品信息
            for field_name, table_field in field_mapping.items():
                if field_name in sample_info and sample_info[field_name]:
                    info_value = str(sample_info[field_name]).strip()  # 去除前后空格

                    # 在表格中查找对应的单元格位置
                    if table_field in cell_positions:
                        row_idx, col_idx = cell_positions[table_field]

                        # 如果这是一个标题单元格，尝试在右侧单元格填充数据
                        if col_idx + 1 < len(table.rows[row_idx].cells):
                            cell = table.rows[row_idx].cells[col_idx + 1]

                            # 清空单元格内容
                            for paragraph in cell.paragraphs:
                                paragraph.clear()

                            # 添加新内容（已去除空格）
                            cell.paragraphs[0].add_run(info_value)
                            logger.debug(f"填充样品信息: {table_field} -> '{info_value}'")

            # 如果上面的方法没有找到匹配的单元格，使用通用方法尝试匹配
            if len(cell_positions) == 0:
                logger.info("未找到精确匹配的单元格，使用通用方法")

                # 遍历表格的每个单元格
                for row in table.rows:
                    for i, cell in enumerate(row.cells):
                        cell_text = cell.text.strip()

                        # 查找与样品信息字段匹配的单元格
                        for field_name, table_field in field_mapping.items():
                            if table_field in cell_text:
                                # 获取样品信息值并去除前后空格
                                info_value = str(sample_info.get(field_name, "")).strip()

                                # 如果有对应的样品信息，填充到下一个单元格中
                                if info_value and i + 1 < len(row.cells):
                                    # 清空单元格内容
                                    target_cell = row.cells[i + 1]
                                    for paragraph in target_cell.paragraphs:
                                        paragraph.clear()

                                    # 添加新内容（已去除空格）
                                    target_cell.paragraphs[0].add_run(info_value)
                                    logger.debug(f"通用方法填充: {table_field} -> '{info_value}'")

            logger.info("样品基本信息表格填充完成")
        except Exception as e:
            logger.error(f"填充样品信息表格失败: {str(e)}")
            # 继续处理，不中断报告生成过程

    def _replace_placeholders_in_paragraph(self, paragraph):
        """
        替换段落中的占位符
        
        Args:
            paragraph: 文档段落对象
        """
        text = paragraph.text

        # 获取汇总统计数据并转换为适当的字典格式
        summary_list = self._generate_summary_statistics()
        summary_data = {}

        # 跳过表头行
        if len(summary_list) > 1:
            for row in summary_list[1:]:  # 跳过第一行（表头）
                if len(row) >= 2:  # 确保至少有两个元素（项目名和数值）
                    summary_data[row[0]] = row[1]  # 使用项目名作为键，数值作为值

        # 计算新的统计数据
        compound_count = self._calculate_compound_count()
        successful_identification_count = self._calculate_successful_identification_count()
        peak_area_percentage = self._calculate_peak_area_percentage()

        # 常见占位符
        placeholders = {
            "{报告日期}": datetime.now().strftime("%Y年%m月%d日"),
            "{化合物总数}": str(summary_data.get('化合物总数', '0')),
            "{有效化合物数}": str(summary_data.get('有效化合物数（有标准库数据）', '0')),
            "{成功匹配数}": str(summary_data.get('成功匹配数', '0')),
            "{匹配率}": str(summary_data.get('匹配率', '0')),
            "{碳含量}": str(summary_data.get('碳（有效行）', '0')),
            "{氢含量}": str(summary_data.get('氢（有效行）', '0')),
            "{氧含量}": str(summary_data.get('氧（有效行）', '0')),
            "{硫含量}": str(summary_data.get('硫（有效行）', '0')),
            "{氮含量}": str(summary_data.get('氮（有效行）', '0')),
            # 新增的占位符
            "#单体化合物个数#": str(compound_count),
            "#成功定性个数#": str(successful_identification_count),
            "#峰面积百分比#": f"{peak_area_percentage:.2f}",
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

    def _calculate_compound_count(self):
        """
        计算单体化合物个数：保留时间 (min) 不为空的总行数
        
        Returns:
            int: 单体化合物个数
        """
        try:
            if self.analysis_results is None:
                return 0
            
            retention_time_col = '保留时间 (min)'
            if retention_time_col not in self.analysis_results.columns:
                logger.warning(f"未找到列: {retention_time_col}")
                return 0
            
            # 计算保留时间不为空的行数
            count = 0
            for _, row in self.analysis_results.iterrows():
                retention_time = str(row.get(retention_time_col, '')).strip()
                if retention_time and retention_time != 'nan' and retention_time != '':
                    try:
                        # 尝试转换为数字，确保是有效的保留时间
                        float(retention_time)
                        count += 1
                    except (ValueError, TypeError):
                        continue
            
            logger.debug(f"计算单体化合物个数: {count}")
            return count
            
        except Exception as e:
            logger.error(f"计算单体化合物个数时发生错误: {str(e)}")
            return 0

    def _calculate_successful_identification_count(self):
        """
        计算成功定性个数：匹配状态是"参考峰"或者"匹配成功"的总行数
        
        Returns:
            int: 成功定性个数
        """
        try:
            if self.analysis_results is None:
                return 0
            
            match_status_col = '匹配状态'
            if match_status_col not in self.analysis_results.columns:
                logger.warning(f"未找到列: {match_status_col}")
                return 0
            
            # 计算匹配状态为"参考峰"或"匹配成功"的行数
            count = 0
            successful_statuses = ['匹配成功', '匹配完成', '参考峰', '校正匹配成功']
            
            for _, row in self.analysis_results.iterrows():
                match_status = str(row.get(match_status_col, '')).strip()
                if match_status in successful_statuses:
                    count += 1
            
            logger.debug(f"计算成功定性个数: {count}")
            return count
            
        except Exception as e:
            logger.error(f"计算成功定性个数时发生错误: {str(e)}")
            return 0

    def _calculate_peak_area_percentage(self):
        """
        计算峰面积百分比：匹配状态是"参考峰"或者"匹配成功"的峰面积总和除以所有峰面积总和
        
        Returns:
            float: 峰面积百分比
        """
        try:
            if self.analysis_results is None:
                return 0.0
            
            match_status_col = '匹配状态'
            peak_area_col = '峰面积 (signal*min)'
            
            if match_status_col not in self.analysis_results.columns:
                logger.warning(f"未找到列: {match_status_col}")
                return 0.0
            
            if peak_area_col not in self.analysis_results.columns:
                logger.warning(f"未找到列: {peak_area_col}")
                return 0.0
            
            # 计算总峰面积和成功匹配的峰面积
            total_peak_area = 0.0
            successful_peak_area = 0.0
            successful_statuses = ['匹配成功', '匹配完成', '参考峰', '校正匹配成功']
            
            for _, row in self.analysis_results.iterrows():
                peak_area = self._safe_float(row.get(peak_area_col, 0))
                total_peak_area += peak_area
                
                match_status = str(row.get(match_status_col, '')).strip()
                if match_status in successful_statuses:
                    successful_peak_area += peak_area
            
            # 计算百分比
            if total_peak_area > 0:
                percentage = (successful_peak_area / total_peak_area) * 100
            else:
                percentage = 0.0
            
            logger.debug(f"计算峰面积百分比: 成功匹配峰面积={successful_peak_area:.4f}, 总峰面积={total_peak_area:.4f}, 百分比={percentage:.2f}%")
            return percentage
            
        except Exception as e:
            logger.error(f"计算峰面积百分比时发生错误: {str(e)}")
            return 0.0

    def _populate_data_table(self, table):
        """
        填充数据表格
        
        Args:
            table: 文档表格对象
        """
        # 获取有效行
        valid_rows = self._get_valid_rows_with_library_data(self.analysis_results)

        # 确保数据行足够
        if len(table.rows) < len(valid_rows) + 1:  # +1 是表头
            # 复制最后一行作为模板
            for _ in range(len(valid_rows) + 1 - len(table.rows)):
                table.add_row()

        # 检查表格类型，确定使用哪种数据映射
        table_type = self._identify_table_type(table)
        logger.info(f"识别的表格类型: {table_type}")

        # 填充表格数据
        row_index = 1  # 从第二行开始填充数据（第一行是表头）

        # 根据表格类型定义要展示的列
        if table_type == "chromatographic_integration":
            # 2.2色谱峰积分结果表格的列定义
            display_columns = [
                ('序号', lambda i, _: str(i + 1)),
                ('保留时间', lambda _, row: str(row.get('保留时间 (min)', '')).strip()),
                ('单体名称', lambda _, row: str(row.get('中文名称', '')).strip()),
                ('峰面积', lambda _, row: self._format_peak_area(row.get('峰面积 (signal*min)', ''))),
                ('面积%', lambda _, row: str(row.get('峰面积百分比', '')).strip()),
                ('保留指数', lambda _, row: self._format_retention_index(row.get('保留指数 (RI)', ''))),
                ('类型', lambda _, row: self._get_pona_type_from_category(str(row.get('物质类别（二级分类）', '')).strip())),
            ]
        else:
            # 默认的详细数据表格列定义
            display_columns = [
                ('序号', lambda i, _: str(i + 1)),
                ('匹配结果', lambda _, row: str(row.get('匹配结果', '')).strip()),
                ('英文名称', lambda _, row: str(row.get('英文名称', '')).strip()),
                ('中文名称', lambda _, row: str(row.get('中文名称', '')).strip()),
                ('分子式', lambda _, row: str(row.get('分子式', '')).strip()),
                ('分子量  （四位小数）', lambda _, row: str(row.get('分子量  （四位小数）', '')).strip()),
                ('密度（g/cm3）', lambda _, row: str(row.get('密度（g/cm3）', '')).strip()),
                ('峰面积 (signal*min)', lambda _, row: str(row.get('峰面积 (signal*min)', '')).strip()),
                ('峰面积百分比', lambda _, row: str(row.get('峰面积百分比', '')).strip()),
                ('质量百分比(m%)', lambda _, row: str(row.get('质量百分比(m%)', '')).strip()),
                ('体积百分比(v%)', lambda _, row: str(row.get('体积百分比(v%)', '')).strip()),
                ('物质类别（一级分类）', lambda _, row: str(row.get('物质类别（一级分类）', '')).strip()),
                ('物质类别（二级分类）', lambda _, row: str(row.get('物质类别（二级分类）', '')).strip()),
            ]

        # 填充数据
        total_peak_area = 0
        total_area_percentage = 0
        
        for i, idx in enumerate(valid_rows):
            row = self.analysis_results.loc[idx]

            # 填充每个单元格
            for col_idx, (col_name, value_func) in enumerate(display_columns):
                if col_idx < len(table.columns):  # 确保列索引有效
                    cell = table.cell(row_index, col_idx)
                    # 清空单元格内容
                    for paragraph in cell.paragraphs:
                        paragraph.clear()
                    # 添加新内容
                    run = cell.paragraphs[0].add_run(value_func(i, row))
                    # 如果是色谱峰积分结果表格，设置字体大小为10号
                    if table_type == "chromatographic_integration":
                        run.font.size = Pt(10)

            # 累计峰面积和面积百分比（仅对色谱峰积分结果表格）
            if table_type == "chromatographic_integration":
                peak_area = self._safe_float(row.get('峰面积 (signal*min)', 0))
                area_percentage = self._safe_float(row.get('峰面积百分比', 0))
                total_peak_area += peak_area
                total_area_percentage += area_percentage

            row_index += 1

            # 如果已填充所有行，结束循环
            if row_index >= len(table.rows):
                break

        # 为色谱峰积分结果表格添加总计行
        if table_type == "chromatographic_integration" and len(valid_rows) > 0:
            self._add_total_row(table, row_index, total_peak_area, total_area_percentage, display_columns)

    def _identify_table_type(self, table):
        """
        识别表格类型
        
        Args:
            table: Word文档表格对象
            
        Returns:
            str: 表格类型标识
        """
        try:
            # 检查表格的表头内容来识别表格类型
            if len(table.rows) > 0:
                header_texts = []
                for cell in table.rows[0].cells:
                    header_texts.append(cell.text.strip().lower())
                
                header_text = ' '.join(header_texts)
                logger.info(f"表格表头内容: {header_text}")
                
                # 检查是否是色谱峰积分结果表格
                chromatographic_keywords = ['保留时间', '单体名称', '峰面积', '面积百分比', '保留指数', '类型']
                if any(keyword in header_text for keyword in chromatographic_keywords):
                    return "chromatographic_integration"
                
                # 检查是否是详细数据表格
                detail_keywords = ['匹配结果', '英文名称', '中文名称', '分子式', '分子量']
                if any(keyword in header_text for keyword in detail_keywords):
                    return "detailed_data"
            
            return "unknown"
            
        except Exception as e:
            logger.error(f"识别表格类型时发生错误: {str(e)}")
            return "unknown"

    def _format_peak_area(self, value):
        """
        格式化峰面积数据，保留2位小数
        
        Args:
            value: 峰面积数值
            
        Returns:
            str: 格式化后的字符串
        """
        try:
            if value is None or str(value).strip() == '' or str(value) == 'nan':
                return ''
            
            float_value = float(value)
            return f"{float_value:.2f}"
        except (ValueError, TypeError):
            return str(value).strip()

    def _format_retention_index(self, value):
        """
        格式化保留指数数据，保留1位小数
        
        Args:
            value: 保留指数数值
            
        Returns:
            str: 格式化后的字符串
        """
        try:
            if value is None or str(value).strip() == '' or str(value) == 'nan':
                return ''
            
            float_value = float(value)
            return f"{float_value:.1f}"
        except (ValueError, TypeError):
            return str(value).strip()

    def _get_pona_type_from_category(self, category):
        """
        根据物质类别（二级分类）获取PONA类型
        
        Args:
            category (str): 物质类别（二级分类）
            
        Returns:
            str: PONA类型 (P, O, N, A, Other)
        """
        if not category or category == 'nan' or category.strip() == '':
            return 'Other'
        
        category = category.strip()
        
        # PONA分类映射规则
        pona_mapping = {
            '正构烷烃': 'P',
            '异构烷烃': 'P',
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
        
        return pona_mapping.get(category, 'Other')

    def _add_total_row(self, table, row_index, total_peak_area, total_area_percentage, display_columns):
        """
        为色谱峰积分结果表格添加总计行
        
        Args:
            table: Word文档表格对象
            row_index: 当前行索引
            total_peak_area: 峰面积总和
            total_area_percentage: 面积百分比总和
            display_columns: 列定义
        """
        try:
            # 确保有足够的行来添加总计行
            if row_index >= len(table.rows):
                table.add_row()
            
            # 填充总计行
            for col_idx, (col_name, _) in enumerate(display_columns):
                if col_idx < len(table.columns):
                    cell = table.cell(row_index, col_idx)
                    
                    # 清空单元格内容
                    for paragraph in cell.paragraphs:
                        paragraph.clear()
                    
                    # 根据列名填充相应内容
                    if col_name == '序号':
                        # 序号列留空或显示"总计"
                        pass
                    elif col_name == '保留时间':
                        # 保留时间列显示"总计"
                        run = cell.paragraphs[0].add_run("总计")
                        run.font.bold = True
                        run.font.size = Pt(10)
                    elif col_name == '单体名称':
                        # 单体名称列留空
                        pass
                    elif col_name == '峰面积':
                        # 显示峰面积总和，保留2位小数
                        run = cell.paragraphs[0].add_run(f"{total_peak_area:.2f}")
                        run.font.bold = True
                        run.font.size = Pt(10)
                    elif col_name == '面积%':
                        # 显示面积百分比总和
                        run = cell.paragraphs[0].add_run(f"{total_area_percentage:.2f}")
                        run.font.bold = True
                        run.font.size = Pt(10)
                    elif col_name == '保留指数':
                        # 保留指数列留空
                        pass
                    elif col_name == '类型':
                        # 类型列留空
                        pass
                    
                    # 设置总计行的样式（可选）
                    if col_name in ['保留时间', '峰面积', '面积%']:
                        # 可以在这里设置单元格背景色或其他样式
                        pass
            
            logger.info(f"已添加总计行: 峰面积总和={total_peak_area:.2f}, 面积百分比总和={total_area_percentage:.2f}")
            
        except Exception as e:
            logger.error(f"添加总计行时发生错误: {str(e)}")

    def generate_report_from_table(self, results_table, library_file_path, output_path=None, report_type="excel"):
        """
        从结果表格生成完整的PONA分析报告
        
        Args:
            results_table: QTableWidget对象，包含分析结果
            library_file_path (str): 标准库文件路径
            output_path (str, optional): 输出文件路径
            report_type (str): 报告类型，"excel"或"word"
            
        Returns:
            str: 生成的报告文件路径，失败时返回None
            
        @deprecated: 推荐使用 ReportGenerationCoordinator 替代
        """
        try:
            # 优先使用数据处理器的数据
            if self.data_processor is not None and self.analysis_results is not None:
                logger.info("使用数据处理器提供的数据生成报告")
            # else:
                # logger.info("使用旧方式处理数据")
                # # 步骤1: 加载标准库
                # if not self.load_standard_library(library_file_path):
                #     return None
                #
                # # 步骤2: 提取分析结果
                # if not self.extract_analysis_results(results_table):
                #     return None
                #
                # # 步骤3: 从标准库匹配化合物信息
                # if not self.enrich_with_standard_library():
                #     return None

            # 步骤4: 根据报告类型生成报告
            if report_type.lower() == "word":
                return self.generate_word_report(output_path)
            else:
                return self.generate_excel_report(output_path)

        except Exception as e:
            error_msg = f"生成报告过程中发生错误: {str(e)}"
            logger.error(error_msg)
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            self.error_occurred.emit(error_msg)
            return None

    def _generate_pona_chart(self, output_dir=None):
        """
        生成PONA分类柱状图
        
        Args:
            output_dir (str): 输出目录，如果为None则使用临时目录
            
        Returns:
            str: 生成的图表文件路径，失败时返回None
        """
        try:
            logger.info("开始生成PONA分类柱状图")

            if self.analysis_results is None or len(self.analysis_results) == 0:
                logger.warning("没有分析结果数据，无法生成图表")
                return None

            # 打印可用的列名以便调试
            # logger.info(f"可用的列名: {list(self.analysis_results.columns)}")

            # 智能检测列名
            retention_time_col = None
            peak_area_col = None
            category_col = None

            # 查找保留时间列
            for col in self.analysis_results.columns:
                col_lower = str(col).lower()
                if any(keyword in col_lower for keyword in ['保留时间', 'retention', 'time', 'rt']):
                    retention_time_col = col
                    break

            # 查找峰面积列
            for col in self.analysis_results.columns:
                col_lower = str(col).lower()
                if any(keyword in col_lower for keyword in ['峰面积', 'peak', 'area', 'signal']):
                    peak_area_col = col
                    break

            # 查找物质类别列
            for col in self.analysis_results.columns:
                if '物质类别（一级分类）' in str(col) or '物质类别' in str(col):
                    category_col = col
                    break

            logger.info(
                f"检测到的列名: 保留时间='{retention_time_col}', 峰面积='{peak_area_col}', 物质类别='{category_col}'")

            if not retention_time_col or not peak_area_col:
                logger.error("未找到必需的保留时间或峰面积列")
                return None

            # 准备图表数据
            chart_data = []
            valid_rows = self._get_valid_rows_with_library_data(self.analysis_results)

            if len(valid_rows) == 0:
                logger.warning("没有有效的标准库数据，无法生成图表")
                return None

            # 从分析结果中提取数据
            for idx in valid_rows:
                row = self.analysis_results.loc[idx]

                # 提取保留时间和峰面积
                retention_time = self._safe_float(row.get(retention_time_col, 0))
                peak_area = self._safe_float(row.get(peak_area_col, 0))
                category = str(row.get(category_col, '')).strip() if category_col else '未知'

                if retention_time > 0 and peak_area > 0:
                    chart_data.append({
                        'retention_time': retention_time,
                        'peak_area': peak_area,
                        'category': category if category and category != 'nan' else '未知'
                    })

            if len(chart_data) == 0:
                logger.warning("没有有效的图表数据点")
                return None

            logger.info(f"准备了 {len(chart_data)} 个数据点用于图表生成")

            # 确定输出路径
            if output_dir is None:
                output_dir = tempfile.gettempdir()

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            chart_filename = f"pona_chart_{timestamp}.png"
            chart_path = os.path.join(output_dir, chart_filename)

            # 生成图表
            success = self._create_pona_chart(chart_data, chart_path, retention_time_col, peak_area_col)

            if success and os.path.exists(chart_path):
                logger.info(f"PONA图表生成成功: {chart_path}")
                return chart_path
            else:
                logger.error("图表生成失败")
                return None

        except Exception as e:
            logger.error(f"生成PONA图表时发生错误: {str(e)}")
            return None

    def _create_pona_chart(self, chart_data, output_path, retention_time_col, peak_area_col):
        """
        创建PONA分类柱状图
        
        Args:
            chart_data (list): 图表数据列表
            output_path (str): 输出文件路径
            retention_time_col (str): 保留时间列名
            peak_area_col (str): 峰面积列名
            
        Returns:
            bool: 是否成功生成图表
        """
        try:
            import matplotlib
            matplotlib.use('Agg')  # 使用非交互式后端
            import matplotlib.pyplot as plt
            import matplotlib.font_manager as fm
            import seaborn as sns
            import platform
            import numpy as np

            # 设置中文字体
            def setup_chinese_font():
                system = platform.system()
                if system == "Darwin":  # macOS
                    chinese_fonts = ['PingFang SC', 'Hiragino Sans GB', 'STHeiti', 'Arial Unicode MS']
                elif system == "Windows":
                    chinese_fonts = ['SimHei', 'Microsoft YaHei', 'SimSun']
                else:  # Linux
                    chinese_fonts = ['WenQuanYi Micro Hei', 'DejaVu Sans']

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

                plt.rcParams['font.sans-serif'] = [available_font] + ['Arial', 'DejaVu Sans']
                plt.rcParams['axes.unicode_minus'] = False
                plt.rcParams['font.size'] = 12
                return available_font

            # PONA分类映射
            def get_pona_classification(category):
                if not category or category == '未知':
                    return 'Other'
                category_str = str(category).strip()
                if category_str in ['正构烷烃', '异构烷烃', '链烷烃']:
                    return 'P'
                elif category_str in ['链烯烃', '环烯烃', '烯烃']:
                    return 'O'
                elif category_str in ['环烷烃']:
                    return 'N'
                elif category_str in ['烷基苯', '一环芳烃', '多环芳烃', '芳烃']:
                    return 'A'
                else:
                    return 'Other'

            # PONA颜色映射
            def get_pona_color(pona_type):
                color_map = {
                    'P': '#2E8B57',  # 绿色
                    'O': '#FFD700',  # 黄色
                    'N': '#4169E1',  # 蓝色
                    'A': '#DC143C',  # 红色
                    'Other': '#2F2F2F'  # 深灰色
                }
                return color_map.get(pona_type, '#2F2F2F')

            # 设置字体
            font_name = setup_chinese_font()

            # 准备数据
            df = pd.DataFrame(chart_data)
            df['pona_type'] = df['category'].apply(get_pona_classification)
            df['color'] = df['pona_type'].apply(get_pona_color)

            # 设置图表样式
            sns.set_style("whitegrid")

            # 创建图表
            plt.figure(figsize=(16, 8))
            ax = plt.subplot(111)

            # 绘制柱状图
            bars = ax.bar(df['retention_time'], df['peak_area'],
                          color=df['color'], width=0.2, alpha=0.8)

            # 设置坐标轴
            min_time = df['retention_time'].min()
            max_time = df['retention_time'].max()

            # 设置时间刻度（每5分钟一个刻度）
            time_interval = 5
            start_time = int(min_time // time_interval) * time_interval
            if start_time >= min_time:
                start_time -= time_interval
            end_time = int(max_time // time_interval) * time_interval
            if end_time <= max_time:
                end_time += time_interval

            time_ticks = []
            current_time = start_time
            while current_time <= end_time:
                time_ticks.append(current_time)
                current_time += time_interval

            ax.set_xticks(time_ticks)
            ax.set_xticklabels([f'{t:.0f}' for t in time_ticks], rotation=0, ha='center', fontsize=10)

            # 设置标签和标题
            ax.set_xlabel(f'{retention_time_col}', fontsize=14, fontweight='bold', fontfamily=font_name)
            ax.set_ylabel(f'{peak_area_col}', fontsize=14, fontweight='bold', fontfamily=font_name)
            ax.set_title('色谱峰状图 - PONA分析结果',
                         fontsize=16, fontweight='bold', pad=20, fontfamily=font_name)

            # 设置网格
            ax.grid(True, alpha=0.3, linestyle='--')
            ax.set_axisbelow(True)

            # 调整布局
            plt.tight_layout()

            # 保存图片
            plt.savefig(output_path, dpi=300, bbox_inches='tight',
                        facecolor='white', edgecolor='none')

            plt.close()  # 关闭图形以释放内存

            logger.info(f"图表已保存到: {output_path}")
            return True

        except Exception as e:
            logger.error(f"创建图表时发生错误: {str(e)}")
            return False

    def _insert_chart_into_document(self, doc, chart_path):
        """
        将图表插入到Word文档中
        
        Args:
            doc: Word文档对象
            chart_path (str): 图表文件路径
        """
        try:
            logger.info(f"正在将图表插入文档: {chart_path}")

            if not os.path.exists(chart_path):
                logger.error(f"图表文件不存在: {chart_path}")
                return

            chart_inserted = False

            # 方法1: 优先查找特定的占位符 "#色谱柱图片占位符#"
            for paragraph in doc.paragraphs:
                if "#色谱柱图片占位符#" in paragraph.text:
                    logger.info(f"找到图片占位符: {paragraph.text}")
                    # 清空段落内容
                    paragraph.clear()
                    # 插入图片
                    run = paragraph.add_run()
                    run.add_picture(chart_path, width=Inches(6.5))
                    paragraph.alignment = 1  # 居中对齐
                    logger.info("图表已成功替换占位符")
                    chart_inserted = True
                    break

            # 方法2: 如果没有找到特定占位符，查找包含图片关键词的段落
            if not chart_inserted:
                for paragraph in doc.paragraphs:
                    paragraph_text = paragraph.text.strip().lower()
                    if any(keyword in paragraph_text for keyword in
                           ['图', '图表', '图片', 'chart', 'figure', '分布图', '柱状图', '峰状图']):
                        # 清空段落内容
                        paragraph.clear()
                        # 插入图片
                        run = paragraph.add_run()
                        run.add_picture(chart_path, width=Inches(6.5))
                        paragraph.alignment = 1  # 居中对齐
                        logger.info(f"图表已插入到包含关键词的段落中: '{paragraph_text}'")
                        chart_inserted = True
                        break

            # 方法3: 如果没有找到关键词段落，查找现有的图片并替换
            if not chart_inserted:
                from docx.oxml.ns import qn
                from docx.oxml import parse_xml

                for paragraph in doc.paragraphs:
                    for run in paragraph.runs:
                        # 检查run中是否包含图片
                        if run._element.xpath('.//a:blip', namespaces={
                            'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}):
                            # 清空包含图片的run
                            run.clear()
                            # 插入新图片
                            run.add_picture(chart_path, width=Inches(6.5))
                            paragraph.alignment = 1  # 居中对齐
                            logger.info("图表已替换文档中的现有图片")
                            chart_inserted = True
                            break
                    if chart_inserted:
                        break

            # 方法4: 查找空段落或者只有空白字符的段落
            if not chart_inserted:
                for i, paragraph in enumerate(doc.paragraphs):
                    if not paragraph.text.strip():  # 空段落
                        run = paragraph.add_run()
                        run.add_picture(chart_path, width=Inches(6.5))
                        paragraph.alignment = 1  # 居中对齐
                        logger.info(f"图表已插入到第{i + 1}个空段落中")
                        chart_inserted = True
                        break

            # 方法5: 如果以上方法都没有成功，在文档指定位置插入图表
            if not chart_inserted:
                # 尝试在文档的1/3位置插入图表（通常是在样品信息表格之后）
                insert_position = len(doc.paragraphs) // 3
                if insert_position < len(doc.paragraphs):
                    # 在指定位置插入新段落
                    target_paragraph = doc.paragraphs[insert_position]

                    # 添加图表标题段落
                    title_p = target_paragraph.insert_paragraph_before()
                    title_run = title_p.add_run("图1 色谱峰状图")
                    title_run.font.size = Pt(14)
                    title_run.font.bold = True
                    title_p.alignment = 1  # 居中对齐

                    # 添加图表段落
                    chart_p = target_paragraph.insert_paragraph_before()
                    chart_run = chart_p.add_run()
                    chart_run.add_picture(chart_path, width=Inches(6.5))
                    chart_p.alignment = 1  # 居中对齐

                    logger.info(f"图表已插入到文档的第{insert_position}个段落位置")
                    chart_inserted = True

            # 方法6: 最后的备选方案 - 在文档末尾添加图表
            if not chart_inserted:
                # 添加图表标题段落
                chart_title_paragraph = doc.add_paragraph()
                chart_title_run = chart_title_paragraph.add_run("图1 色谱峰状图")
                chart_title_run.font.size = Pt(14)
                chart_title_run.font.bold = True
                chart_title_paragraph.alignment = 1  # 居中对齐

                # 添加图表段落
                chart_paragraph = doc.add_paragraph()
                chart_run = chart_paragraph.add_run()
                chart_run.add_picture(chart_path, width=Inches(6.5))
                chart_paragraph.alignment = 1  # 居中对齐

                logger.info("图表已添加到文档末尾")
                chart_inserted = True

            if chart_inserted:
                logger.info("图表插入成功")
            else:
                logger.warning("图表插入失败")

        except Exception as e:
            logger.error(f"插入图表到文档时发生错误: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def generate_excel_debug_file(self, word_output_path=None):
        """
        生成Excel调试文件，包含所有分析数据和统计信息
        
        Args:
            word_output_path (str, optional): Word报告路径，用于生成对应的Excel文件名
            
        Returns:
            str: 生成的Excel调试文件路径，失败时返回None
        """
        try:
            if self.analysis_results is None:
                raise ValueError("没有可生成调试文件的数据")

            # 确定Excel调试文件路径
            if word_output_path:
                # 基于Word报告路径生成Excel调试文件名
                base_name = os.path.splitext(word_output_path)[0]
                excel_debug_path = f"{base_name}_调试数据.xlsx"
            else:
                # 生成默认的Excel调试文件名
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                excel_debug_path = f"PONA分析调试数据_{timestamp}.xlsx"

            logger.info(f"生成Excel调试文件: {excel_debug_path}")
            self.progress_updated.emit(85, "正在生成Excel调试文件...")

            # 创建Excel写入器
            with pd.ExcelWriter(excel_debug_path, engine='openpyxl') as writer:
                # 写入主要分析结果
                self.analysis_results.to_excel(writer, sheet_name='PONA分析结果', index=False)

                # 生成汇总统计
                summary_data = self._generate_summary_statistics()
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='汇总统计', index=False)

                # 生成分类统计
                category_stats = self._generate_category_statistics()
                if not category_stats.empty:
                    category_stats.to_excel(writer, sheet_name='分类统计', index=False)

                # 添加报告信息页
                report_info = self._generate_report_info()
                report_info_df = pd.DataFrame(report_info)
                report_info_df.to_excel(writer, sheet_name='报告信息', index=False)

            logger.info(f"Excel调试文件生成成功: {excel_debug_path}")
            return excel_debug_path

        except Exception as e:
            error_msg = f"生成Excel调试文件失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return None

    # def generate_word_report_with_excel_debug(self, output_path=None):
    #     """
    #     生成Word报告并同时生成Excel调试文件
    #
    #     Args:
    #         output_path (str, optional): Word报告输出路径
    #
    #     Returns:
    #         tuple: (Word报告路径, Excel调试文件路径)，失败时返回(None, None)
    #     """
    #     try:
    #         # 生成Word报告（不发送信号，避免重复弹框）
    #         word_path = self.generate_word_report(output_path, emit_signal=False)
    #         if not word_path:
    #             return None, None
    #
    #         # 生成Excel调试文件
    #         excel_debug_path = self.generate_excel_debug_file(word_path)
    #
    #         # 更新进度信息，显示两个文件路径
    #         if excel_debug_path:
    #             self.progress_updated.emit(100, f"报告生成完成\nWord报告: {os.path.basename(word_path)}\nExcel调试: {os.path.basename(excel_debug_path)}")
    #             logger.info(f"Word报告和Excel调试文件生成完成: Word={word_path}, Excel={excel_debug_path}")
    #             # 发送完成信号，传递元组
    #             self.report_completed.emit((word_path, excel_debug_path))
    #         else:
    #             self.progress_updated.emit(100, f"Word报告生成完成，Excel调试文件生成失败\nWord报告: {os.path.basename(word_path)}")
    #             logger.warning(f"Word报告生成成功但Excel调试文件生成失败: Word={word_path}")
    #             # 发送完成信号，只有Word路径
    #             self.report_completed.emit((word_path, None))
    #
    #         return word_path, excel_debug_path
    #
    #     except Exception as e:
    #         error_msg = f"生成Word报告和Excel调试文件失败: {str(e)}"
    #         logger.error(error_msg)
    #         self.error_occurred.emit(error_msg)
    #         return None, None

    # def generate_report_from_table_with_debug(self, results_table, library_file_path, output_path=None):
    #     """
    #     从结果表格生成完整的PONA分析报告（包含Word报告和Excel调试文件）
    #
    #     Args:
    #         results_table: QTableWidget对象，包含分析结果
    #         library_file_path (str): 标准库文件路径
    #         output_path (str, optional): Word报告输出路径
    #
    #     Returns:
    #         tuple: (Word报告路径, Excel调试文件路径)，失败时返回(None, None)
    #     """
    #     try:
    #         # 步骤1: 加载标准库
    #         if not self.load_standard_library(library_file_path):
    #             return None, None
    #
    #         # 步骤2: 提取分析结果
    #         if not self.extract_analysis_results(results_table):
    #             return None, None
    #
    #         # 步骤3: 从标准库匹配化合物信息
    #         if not self.enrich_with_standard_library():
    #             return None, None
    #
    #         # 步骤4: 生成Word报告和Excel调试文件
    #         return self.generate_word_report_with_excel_debug(output_path)
    #
    #     except Exception as e:
    #         error_msg = f"生成报告过程中发生错误: {str(e)}"
    #         logger.error(error_msg)
    #         import traceback
    #         logger.error(f"详细错误信息: {traceback.format_exc()}")
    #         self.error_occurred.emit(error_msg)
    #         return None, None
