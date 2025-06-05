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

新增功能特性：
- 智能中文名称提取：支持从复杂格式的"匹配结果"中提取中文名称
- 多层次匹配策略：精确匹配、部分匹配、中文字符匹配
- 智能行过滤：只对有标准库数据的行进行百分比计算
- 空值处理：标准库数据为空的行在新增列中显示为空白（而不是0）
- 自动计算百分比：基于峰面积、分子量、密度等参数
- 元素含量分析：基于分子式自动计算样品的元素组成
- 分类统计增强：包含质量和体积百分比统计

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

logger = get_logger(__name__)

class PONAReportGenerator(QObject):
    """PONA分析报告生成器"""
    
    # 信号定义
    progress_updated = pyqtSignal(int, str)  # 进度更新信号 (百分比, 状态信息)
    report_completed = pyqtSignal(str)  # 报告完成信号 (文件路径)
    error_occurred = pyqtSignal(str)  # 错误信号 (错误信息)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.standard_library_data = None
        self.analysis_results = None
        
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
            r'\{([^}]*[\u4e00-\u9fff][^}]*)\}',   # 花括号内的中文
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
                    logger.info(f"行{idx+1}匹配成功: {match_info}")
                else:
                    logger.debug(f"行{idx+1}未找到匹配: 匹配结果='{match_result}', 参考峰='{row.get('参考峰 (正烷烃)', '')}'")
            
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
                logger.debug(f"行{idx+1}没有有效的标准库数据，跳过计算")
        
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
            logger.info(f"开始计算元素含量，有效行数: {len(valid_rows)}")
            logger.info(f"有效行索引: {valid_rows}")
            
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
                logger.info(f"行{idx}数据检查:")
                logger.info(f"  匹配结果: {row.get('匹配结果', 'N/A')}")
                logger.info(f"  原始氧数: {repr(row.get('氧数', 'N/A'))} -> 转换后: {oxygen_count}")
                logger.info(f"  原始氮数: {repr(row.get('氮数', 'N/A'))} -> 转换后: {nitrogen_count}")
                logger.info(f"  原始硫数: {repr(row.get('硫数', 'N/A'))} -> 转换后: {sulfur_count}")
                logger.info(f"  质量百分比: {mass_percent:.6f}")
                logger.info(f"  分子量: {molecular_weight}")
                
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
                    count = {'C': carbon_count, 'H': hydrogen_count, 'O': oxygen_count, 'S': sulfur_count, 'N': nitrogen_count}[element]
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
                        
                        logger.info(f"    {element}: ({element_mass_in_compound:.8f} / {molecular_weight}) × {compound_mass_contribution:.6f} = {element_contribution:.8f}")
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
                        
                        logger.info(f"  {col_name}: ({total_element_masses[element]:.8f} / {total_sample_mass:.6f}) × 100 = {element_content:.8f}%")
                        
                        # 特别警告非零的氧、硫、氮含量
                        if element in ['O', 'S', 'N'] and element_content > 0:
                            logger.warning(f"⚠️  {col_name} 计算出非零值: {element_content:.8f}%")
                
                logger.info(f"样品元素含量计算完成（基于{len(valid_rows)}行有效数据）: C={total_element_masses['C']/total_sample_mass*100:.2f}%, "
                           f"H={total_element_masses['H']/total_sample_mass*100:.2f}%, "
                           f"O={total_element_masses['O']/total_sample_mass*100:.2f}%, "
                           f"S={total_element_masses['S']/total_sample_mass*100:.2f}%, "
                           f"N={total_element_masses['N']/total_sample_mass*100:.2f}%")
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
            
            # 如果没有指定输出路径，弹出保存对话框
            if output_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                default_filename = f"PONA分析报告_{timestamp}.xlsx"
                
                output_path, _ = QFileDialog.getSaveFileName(
                    None,
                    "保存PONA分析报告",
                    default_filename,
                    "Excel文件 (*.xlsx);;所有文件 (*)"
                )
                
                if not output_path:
                    return None  # 用户取消了保存
            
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
        successful_matches = status_counts.get('匹配成功', 0) + status_counts.get('匹配完成', 0) + status_counts.get('校正匹配成功', 0)
        match_rate = (successful_matches / total_compounds * 100) if total_compounds > 0 else 0
        
        # 统计峰面积（全部行和有效行）
        total_area_all = 0
        total_area_valid = 0
        if '峰面积 (signal*min)' in self.analysis_results.columns:
            area_col = self.analysis_results['峰面积 (signal*min)']
            total_area_all = pd.to_numeric(area_col, errors='coerce').sum()
            if len(valid_rows) > 0:
                total_area_valid = pd.to_numeric(self.analysis_results.loc[valid_rows, '峰面积 (signal*min)'], errors='coerce').sum()
        
        # 统计质量和体积百分比验证（只统计有效行）
        mass_percentage_sum = 0
        volume_percentage_sum = 0
        if len(valid_rows) > 0:
            if '质量百分比(m%)' in self.analysis_results.columns:
                mass_percentage_sum = pd.to_numeric(self.analysis_results.loc[valid_rows, '质量百分比(m%)'], errors='coerce').sum()
            if '体积百分比(v%)' in self.analysis_results.columns:
                volume_percentage_sum = pd.to_numeric(self.analysis_results.loc[valid_rows, '体积百分比(v%)'], errors='coerce').sum()
        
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
                    element_content = pd.to_numeric(self.analysis_results.loc[valid_rows[0], col], errors='coerce') if len(valid_rows) > 0 else 0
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
    
    def generate_report_from_table(self, results_table, library_file_path, output_path=None):
        """
        从结果表格生成完整的PONA分析报告
        
        Args:
            results_table: QTableWidget对象，包含分析结果
            library_file_path (str): 标准库文件路径
            output_path (str, optional): 输出文件路径
            
        Returns:
            str: 生成的报告文件路径，失败时返回None
        """
        try:
            # 步骤1: 加载标准库
            if not self.load_standard_library(library_file_path):
                return None
            
            # 步骤2: 提取分析结果
            if not self.extract_analysis_results(results_table):
                return None
            
            # 步骤3: 从标准库匹配化合物信息
            if not self.enrich_with_standard_library():
                return None
            
            # 步骤4: 生成Excel报告
            return self.generate_excel_report(output_path)
            
        except Exception as e:
            error_msg = f"生成报告过程中发生错误: {str(e)}"
            logger.error(error_msg)
            self.error_occurred.emit(error_msg)
            return None 