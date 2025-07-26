"""
数据处理器 - 负责PONA分析数据的处理和增强

该模块负责处理所有报告生成器共用的数据处理逻辑，包括：
1. 从QTableWidget提取分析结果数据
2. 加载和匹配标准库信息
3. 计算百分比和元素含量
4. 数据验证和清洗
5. 为各种报告生成器提供统一的数据接口

设计原则：
- 单一职责：只负责数据处理，不涉及报告生成
- 数据完整性：保护原始数据不被意外修改
- 高内聚低耦合：提供清晰的接口给报告生成器
- 可扩展性：易于添加新的数据处理功能
"""

import os
import re
import pandas as pd
from PyQt5.QtCore import QObject, pyqtSignal
from .logger import get_logger

logger = get_logger(__name__)


class PONADataProcessor(QObject):
    """PONA分析数据处理器"""

    # 信号定义
    progress_updated = pyqtSignal(int, str)  # 进度更新信号 (百分比, 状态信息)
    processing_completed = pyqtSignal()  # 处理完成信号
    error_occurred = pyqtSignal(str)  # 错误信号 (错误信息)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.original_results = None  # 原始分析结果
        self.standard_library_data = None  # 标准库数据
        self.processed_results = None  # 处理后的结果
        self.processing_metadata = {}  # 处理元数据

    def load_standard_library(self, library_file_path, library_name):
        """
        加载标准库文件
        
        Args:
            library_file_path (str): 标准库文件路径
            library_name: sheet名称
            
        Returns:
            bool: 是否成功加载
        """
        try:
            self.progress_updated.emit(10, "正在加载标准库文件...")

            if not os.path.exists(library_file_path):
                raise FileNotFoundError(f"标准库文件不存在: {library_file_path}")

            # 尝试读取Excel文件
            try:
                self.standard_library_data = pd.read_excel(library_file_path, sheet_name=library_name)
            except Exception as e:
                raise ValueError(f"读取标准库文件失败: {str(e)}")

            if self.standard_library_data is None or len(self.standard_library_data) == 0:
                raise ValueError("标准库文件为空或格式不正确")

            logger.info(f"成功加载标准库，路径：{library_file_path}, sheet:{library_name}")
            logger.info(f"一共 {len(self.standard_library_data)} 条记录")
            logger.info(f"标准库列名: {list(self.standard_library_data.columns)}")

            self.progress_updated.emit(20, f"标准库加载完成，共 {len(self.standard_library_data)} 条记录")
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

            # 转换为DataFrame并保存原始数据
            self.original_results = pd.DataFrame(data)
            logger.info(f"成功提取 {len(data)} 行分析结果")
            logger.info(f"原始数据列名: {list(self.original_results.columns)}")

            self.progress_updated.emit(50, f"分析结果提取完成，共 {len(data)} 条记录")
            return True

        except Exception as e:
            error_msg = f"提取分析结果失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def process_data(self):
        """
        处理数据：标准库匹配 + 计算增强列
        
        Returns:
            bool: 是否成功处理
        """
        try:
            if self.original_results is None:
                raise ValueError("原始分析结果数据为空")

            if self.standard_library_data is None:
                raise ValueError("标准库数据为空")

            self.progress_updated.emit(60, "正在匹配标准库信息...")

            # 步骤1: 匹配标准库信息
            enriched_data = self._enrich_with_standard_library()

            self.progress_updated.emit(80, "正在计算增强列...")

            # 步骤2: 计算增强列（百分比、元素含量等）
            self.processed_results = self._calculate_additional_columns(enriched_data)

            # self.export_processed_results_to_excel()

            # 步骤3: 生成处理元数据
            self._generate_processing_metadata()

            logger.info(f"数据处理完成，处理后数据列数: {len(self.processed_results.columns)}")
            self.progress_updated.emit(100, "数据处理完成")
            self.processing_completed.emit()

            return True

        except Exception as e:
            error_msg = f"数据处理失败: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return False

    def get_original_results(self):
        """获取原始分析结果数据"""
        return self.original_results.copy() if self.original_results is not None else None

    def get_processed_results(self):
        """获取处理后的结果数据"""
        return self.processed_results.copy() if self.processed_results is not None else None

    def get_standard_library_data(self):
        """获取标准库数据"""
        return self.standard_library_data.copy() if self.standard_library_data is not None else None

    def get_processing_metadata(self):
        """获取处理元数据"""
        return self.processing_metadata.copy()

    # def export_processed_results_to_excel(self, output_dir="resources"):  # 新增方法
    #     """
    #     将处理后的结果导出为Excel文件，保存在指定目录（默认resources）
    #     返回导出文件的完整路径，失败返回None
    #     """
    #     import pandas as pd
    #     from datetime import datetime
    #     import os
    #     try:
    #         if self.processed_results is None:
    #             logger.error("没有可导出的处理结果数据")
    #             return None
    #         # 确保输出目录存在
    #         if not os.path.exists(output_dir):
    #             os.makedirs(output_dir)
    #         # 生成文件名
    #         timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    #         file_name = f"PONA处理结果_{timestamp}.xlsx"
    #         output_path = os.path.join(output_dir, file_name)
    #         # 导出为Excel
    #         self.processed_results.to_excel(output_path, index=False)
    #         logger.info(f"处理结果已导出到: {output_path}")
    #         return output_path
    #     except Exception as e:
    #         logger.error(f"导出处理结果到Excel失败: {str(e)}")
    #         return None

    def _enrich_with_standard_library(self):
        """
        从标准库中匹配并补充化合物的详细信息
        
        Returns:
            DataFrame: 增强后的数据
        """
        # 创建标准库索引，以化合物名称为键
        library_index = {}
        for _, row in self.standard_library_data.iterrows():
            # 使用中文名称作为索引
            chinese_name = str(row.get('中文名称', '')).strip()

            if chinese_name and chinese_name != 'nan':
                library_index[chinese_name] = row

        # 为分析结果添加标准库字段
        enriched_data = self.original_results.copy()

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
                # 只取“/”前面的物质名称
                compound_name = match_result.split('/')[0].strip()
                found, lib_row, matched_key = self._find_best_library_match(compound_name, library_index)
                if found:
                    matched = True
                    matched_count += 1
                    match_info = f"匹配结果: {compound_name} -> {matched_key}"

                    # 填充标准库信息
                    for new_field, lib_field in library_fields.items():
                        value = lib_row.get(lib_field, '')
                        enriched_data.at[idx, new_field] = str(value) if pd.notna(value) else ""

            # 如果没有匹配结果，尝试从"参考峰"列匹配
            if not matched:
                ref_peak = str(row.get('参考峰 (正烷烃)', '')).strip()
                if ref_peak and ref_peak != 'nan' and ref_peak != '请选择...':
                    found, lib_row, matched_key = self._find_best_library_match(ref_peak, library_index, True)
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
                logger.debug(f"行{idx + 1}匹配成功: {match_info}")
            else:
                logger.debug(f"行{idx + 1}未找到匹配: 匹配结果='{match_result}', 参考峰='{row.get('参考峰 (正烷烃)', '')}'")

        logger.info(f"成功匹配 {matched_count} 条化合物的标准库信息")
        return enriched_data

    def _find_best_library_match(self, name_to_match, library_index, partial_match=False):
        """
        在标准库中查找最佳匹配
        """
        # 精确匹配
        if name_to_match in library_index:
            return True, library_index[name_to_match], name_to_match
        # # 尝试提取中文名称
        # chinese_name = self._extract_chinese_name_from_match_result(name_to_match)
        # if chinese_name and chinese_name in library_index:
        #     return True, library_index[chinese_name], chinese_name
        #
        # 部分匹配
        if partial_match:
            for key in library_index.keys():
                if name_to_match.lower() in key.lower() or key.lower() in name_to_match.lower():
                    return True, library_index[key], key

        return False, None, None

    def _extract_chinese_name_from_match_result(self, match_result):
        """
        从匹配结果中提取中文名称
        
        Args:
            match_result (str): 匹配结果字符串
            
        Returns:
            str: 提取的中文名称，没有找到则返回None
        """
        if not match_result:
            return None

        # 正则表达式匹配中文字符
        chinese_pattern = r'[\u4e00-\u9fff]+'
        chinese_matches = re.findall(chinese_pattern, match_result)

        if chinese_matches:
            # 返回最长的中文匹配
            return max(chinese_matches, key=len)

        return None

    def _calculate_additional_columns(self, enriched_data):
        """
        计算额外的列：百分比和元素含量（保护原始数据）
        
        Args:
            enriched_data (DataFrame): 已经匹配标准库信息的数据
            
        Returns:
            DataFrame: 计算完成的数据
        """
        try:
            logger.info("开始计算百分比和元素含量列")

            # 重要：创建副本，保护原始数据
            result_data = enriched_data.copy()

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

            # 检查是否已经存在原始的碳氢含量数据
            original_carbon_col = None
            original_hydrogen_col = None

            for col in enriched_data.columns:
                if '碳' in str(col) and ('含量' in str(col) or '%' in str(col)):
                    original_carbon_col = col
                if '氢' in str(col) and ('含量' in str(col) or '%' in str(col)):
                    original_hydrogen_col = col

            # 将新列初始化为空值（空字符串），而不是0
            for col in new_columns:
                if col not in result_data.columns:
                    result_data[col] = ""

            # 获取峰面积列
            area_column = self._find_column(['峰面积', 'Peak Area', '面积'], result_data)
            if not area_column:
                logger.warning("未找到峰面积列，跳过百分比计算")
                return result_data

            # 转换峰面积为数值，处理无效值
            result_data[area_column] = pd.to_numeric(result_data[area_column], errors='coerce').fillna(0)

            # 筛选出有标准库数据的行进行计算
            valid_rows = self._get_valid_rows_with_library_data(result_data)

            if len(valid_rows) == 0:
                logger.warning("没有找到有效的标准库数据行，跳过百分比计算")
                return result_data

            logger.info(f"找到 {len(valid_rows)} 行有效的标准库数据，共 {len(result_data)} 行总数据")

            # 计算百分比
            self._calculate_percentages(result_data, valid_rows, area_column)

            # 计算元素含量（保护原始碳氢含量数据）
            self._calculate_element_content_protected(result_data, valid_rows, original_carbon_col,
                                                      original_hydrogen_col)

            logger.info(f"百分比和元素含量列计算完成，基于 {len(valid_rows)} 行有效数据")
            return result_data

        except Exception as e:
            logger.error(f"计算附加列时发生错误: {str(e)}")
            return enriched_data  # 返回原始数据，不影响后续处理

    def _calculate_percentages(self, result_data, valid_rows, area_column):
        """计算各种百分比"""
        # 计算有效行的总峰面积
        total_area = result_data.loc[valid_rows, area_column].sum()

        if total_area <= 0:
            logger.warning("有效行的总峰面积为0或负数，无法计算百分比")
            return

        # 1. 计算峰面积百分比（只对有效行计算）
        result_data.loc[valid_rows, '峰面积百分比'] = (
                result_data.loc[valid_rows, area_column] / total_area * 100
        ).round(4)

        # 2. 计算质量百分比和体积百分比
        total_mass = 0
        total_volume = 0

        # 先计算每行的质量和体积（只计算有效行）
        for idx in valid_rows:
            row = result_data.loc[idx]
            area = float(row.get(area_column, 0))
            area_percent_value = self._safe_float(row.get("峰面积百分比", 0)) / 100
            molecular_weight = self._safe_float(row.get('分子量  （四位小数）', 0))
            density = self._safe_float(row.get('密度（g/cm3）', 0))
            correction_factor = self._safe_float(row.get('质量校正因子', 1))

            # 计算质量Mi = 峰面积百分比 * 校正因子
            # mass = area * molecular_weight * correction_factor if molecular_weight > 0 and correction_factor > 0 else 0
            mass = area_percent_value * correction_factor

            # 计算体积Vi = 质量 / 密度
            volume = mass / density if density > 0 and mass > 0 else 0

            result_data.at[idx, 'mass_temp'] = mass
            result_data.at[idx, 'volume_temp'] = volume

            total_mass += mass
            total_volume += volume

        # 计算质量百分比和体积百分比（只对有效行）
        if total_mass > 0:
            for idx in valid_rows:
                mass = result_data.at[idx, 'mass_temp']
                result_data.at[idx, '质量百分比(m%)'] = round(mass / total_mass * 100, 4)

        if total_volume > 0:
            for idx in valid_rows:
                volume = result_data.at[idx, 'volume_temp']
                result_data.at[idx, '体积百分比(v%)'] = round(volume / total_volume * 100, 4)

        # 清理临时列
        result_data.drop(['mass_temp', 'volume_temp'], axis=1, inplace=True, errors='ignore')

    def _calculate_element_content_protected(self, result_data, valid_rows, original_carbon_col, original_hydrogen_col):
        """
        计算元素含量（保护原始碳氢含量数据）
        
        Args:
            result_data: 结果数据
            valid_rows: 有效行
            original_carbon_col: 原始碳含量列名
            original_hydrogen_col: 原始氢含量列名
        """
        try:
            # 如果存在原始的碳氢含量数据，优先保护它们
            if original_carbon_col and original_hydrogen_col:
                logger.info(f"检测到原始碳氢含量数据列: {original_carbon_col}, {original_hydrogen_col}")

                # 查找第一个有效的碳氢含量值
                carbon_content = None
                hydrogen_content = None

                # 遍历所有行查找有效的碳氢含量
                for i in range(len(result_data)):
                    if carbon_content is None:
                        carbon_val = self._safe_float(result_data.iloc[i][original_carbon_col])
                        if carbon_val > 0:
                            carbon_content = carbon_val
                            logger.info(f"从第{i + 1}行获取碳含量: {carbon_content}")

                    if hydrogen_content is None:
                        hydrogen_val = self._safe_float(result_data.iloc[i][original_hydrogen_col])
                        if hydrogen_val > 0:
                            hydrogen_content = hydrogen_val
                            logger.info(f"从第{i + 1}行获取氢含量: {hydrogen_content}")

                    # 如果都找到了就停止
                    if carbon_content is not None and hydrogen_content is not None:
                        break

                # 如果找到了有效的碳氢含量，应用到所有有效行
                if carbon_content is not None and carbon_content > 0:
                    for idx in valid_rows:
                        result_data.at[idx, '样品碳含量(C%)'] = round(carbon_content, 4)
                    logger.info(f"应用碳含量 {carbon_content:.4f}% 到 {len(valid_rows)} 行")

                if hydrogen_content is not None and hydrogen_content > 0:
                    for idx in valid_rows:
                        result_data.at[idx, '样品氢含量(H%)'] = round(hydrogen_content, 4)
                    logger.info(f"应用氢含量 {hydrogen_content:.4f}% 到 {len(valid_rows)} 行")

                # 如果成功获取了碳氢含量，直接返回，不需要重新计算
                if carbon_content is not None and hydrogen_content is not None:
                    logger.info("使用原始碳氢含量数据，跳过重新计算")
                    return

            # 如果没有原始数据或原始数据无效，则进行传统计算
            logger.info("未找到有效的原始碳氢含量数据，进行基于分子式的计算")
            self._calculate_element_content_from_formula(result_data, valid_rows)

        except Exception as e:
            logger.error(f"计算元素含量时发生错误: {str(e)}")
            # 如果出错，尝试基于分子式计算
            try:
                logger.info("尝试基于分子式计算元素含量")
                self._calculate_element_content_from_formula(result_data, valid_rows)
            except Exception as e2:
                logger.error(f"基于分子式计算元素含量也失败: {str(e2)}")

    def _calculate_element_content_from_formula(self, result_data, valid_rows):
        """基于分子式计算元素含量"""
        # 元素原子量
        atomic_weights = {
            'C': 12.01,  # 碳
            'H': 1.008,  # 氢
            'O': 15.999,  # 氧
            'S': 32.065,  # 硫
            'N': 14.007  # 氮
        }

        # 初始化总元素质量
        total_element_masses = {element: 0.0 for element in atomic_weights.keys()}
        total_sample_mass = 0.0

        # 计算每个化合物对总元素质量的贡献
        for idx in valid_rows:
            row = result_data.loc[idx]
            # 获取化合物信息
            mass_percent = self._safe_float(row.get('质量百分比(m%)', 0)) / 100
            carbon_count = self._safe_float(row.get('碳数', 0))
            hydrogen_count = self._safe_float(row.get('氢数', 0))
            oxygen_count = self._safe_float(row.get('氧数', 0))
            sulfur_count = self._safe_float(row.get('硫数', 0))
            nitrogen_count = self._safe_float(row.get('氮数', 0))
            molecular_weight = self._safe_float(row.get('分子量  （四位小数）', 0))

            if molecular_weight <= 0 or mass_percent <= 0:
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

            # 计算各元素对总样品的质量贡献
            for element, element_mass_in_compound in element_masses_in_compound.items():
                if molecular_weight > 0:
                    element_mass_fraction = element_mass_in_compound / molecular_weight
                    element_contribution = compound_mass_contribution * element_mass_fraction
                    total_element_masses[element] += element_contribution

            total_sample_mass += compound_mass_contribution

        # 计算各元素在样品中的质量百分比
        if total_sample_mass > 0:
            element_name_mapping = {
                'C': '碳',
                'H': '氢',
                'O': '氧',
                'S': '硫',
                'N': '氮'
            }

            # 对所有有效行应用相同的元素含量值（整体样品的元素含量）
            for element in ['C', 'H', 'O', 'S', 'N']:
                col_name = f'样品{element_name_mapping[element]}含量({element}%)'
                if col_name in result_data.columns:
                    element_content = (total_element_masses[element] / total_sample_mass * 100)
                    # 将计算得到的元素含量设置到所有有效行
                    for idx in valid_rows:
                        result_data.at[idx, col_name] = round(element_content, 4)

                    logger.info(
                        f"计算{element_name_mapping[element]}元素含量: {element_content:.4f}% (应用到{len(valid_rows)}行)")
        else:
            logger.warning("总样品质量为0，无法计算元素含量")

    def _get_valid_rows_with_library_data(self, enriched_data):
        """获取有标准库数据的有效行索引"""
        valid_rows = []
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

        return valid_rows

    def _find_column(self, possible_names, data):
        """查找匹配的列名"""
        for col_name in data.columns:
            for possible_name in possible_names:
                if possible_name in col_name:
                    return col_name
        return None

    def _safe_float(self, value, default=0.0):
        """安全转换为浮点数"""
        try:
            if pd.isna(value) or value == '' or value == 'nan':
                return default
            return float(value)
        except (ValueError, TypeError):
            return default

    def _generate_processing_metadata(self):
        """生成处理元数据"""
        if self.processed_results is None:
            return

        self.processing_metadata = {
            'original_row_count': len(self.original_results) if self.original_results is not None else 0,
            'processed_row_count': len(self.processed_results),
            'original_column_count': len(self.original_results.columns) if self.original_results is not None else 0,
            'processed_column_count': len(self.processed_results.columns),
            'standard_library_count': len(self.standard_library_data) if self.standard_library_data is not None else 0,
            'valid_rows_count': len(self._get_valid_rows_with_library_data(self.processed_results)),
            'processing_complete': True
        }

        logger.info(f"处理元数据: {self.processing_metadata}")
