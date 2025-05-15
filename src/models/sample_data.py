import os
import shutil

import pandas as pd
from PyQt5.QtCore import QObject, QDateTime

from src.utils.constants import USER_DATA_DIR
from src.utils.file_utils import ensure_dir, read_json_file, write_json_file
from src.utils.logger import get_logger

logger = get_logger(__name__)

class SampleData(QObject):
    """Manager for sample data operations."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        # 设置文件路径
        self.data_dir = os.path.join(USER_DATA_DIR, "sample_files")
        self.data_file = os.path.join(USER_DATA_DIR, "sample_data.json")
        self.samples = []
        self.next_id = 1  # 用于生成唯一ID的计数器
        
        # 确保目录存在
        ensure_dir(self.data_dir)
            
        # 加载数据
        self.load_data()
        
    def extract_sample_name(self, file_path):
        """从文件中提取样品名称（支持Excel和CSV格式）"""
        try:
            if file_path.lower().endswith(('.xlsx', '.xls')):
                # 读取第一个sheet
                df = pd.read_excel(file_path, sheet_name=0)
            elif file_path.lower().endswith('.csv'):
                # 尝试多种编码格式读取CSV文件
                encodings = ['utf-8', 'gbk', 'gb2312', 'latin1']
                for encoding in encodings:
                    try:
                        df = pd.read_csv(file_path, encoding=encoding)
                        break
                    except UnicodeDecodeError:
                        if encoding == encodings[-1]:  # 如果是最后一种编码方式也失败了
                            raise
                        continue
            else:
                logger.error(f"不支持的文件格式: {file_path}")
                return "NULL"
            
            # 查找"字段名称"列（B列）和"值"列（C列）
            for i in range(len(df)):
                field_name = str(df.iloc[i, 1]).strip()  # B列
                if field_name == "样品名称:":
                    sample_name = df.iloc[i, 2]  # C列
                    # 处理各种空值情况
                    if pd.isna(sample_name) or str(sample_name).strip() == "" or str(sample_name).lower() == "nan":
                        return "NULL"
                    return str(sample_name).strip()
            
            logger.warning(f"无法从文件中提取样品名称: {file_path}")
            return "NULL"
        except Exception as e:
            logger.error(f"读取文件时出错: {e}")
            return "NULL"
        
    def load_data(self):
        """从JSON文件加载样品数据"""
        try:
            if os.path.exists(self.data_file):
                loaded_samples = read_json_file(self.data_file, default=[])
                if loaded_samples is None:
                    loaded_samples = []
                    
                # 验证文件是否存在，并确保每个样品都有唯一ID
                max_id = 0
                for sample in loaded_samples:
                    if 'file_path' in sample and sample['file_path']:
                        if not os.path.exists(sample['file_path']):
                            logger.warning(f"文件 '{sample['file_path']}' 不存在")
                            sample['file_path'] = ''
                    
                    # 确保每个样品都有一个唯一ID
                    if 'unique_id' not in sample:
                        sample['unique_id'] = self.next_id
                        self.next_id += 1
                    else:
                        max_id = max(max_id, sample['unique_id'])
                
                # 更新下一个可用ID
                if max_id > 0:
                    self.next_id = max_id + 1
                
                self.samples = loaded_samples
                logger.info(f"已加载 {len(self.samples)} 个样品数据")
                return True
        except Exception as e:
            logger.error(f"加载数据时出错: {e}")
            self.samples = []
            return False
            
    def save_data(self):
        """保存样品数据到JSON文件"""
        try:
            return write_json_file(self.data_file, self.samples, indent=4)
        except Exception as e:
            logger.error(f"保存数据时出错: {e}")
            return False

    def validate_excel_file(self, file_path):
        """验证Excel文件是否符合要求
        
        Returns:
            tuple: (是否通过验证, 错误信息)
        """
        try:
            # 1. 检查文件大小
            file_size = os.path.getsize(file_path)
            max_size = 10 * 1024 * 1024  # 10MB in bytes
            if file_size > max_size:
                return False, f"文件大小超过10MB限制 (当前大小: {file_size / (1024 * 1024):.2f}MB)"

            # 2&3. 检查sheet数量和每个sheet的行数
            xl = pd.ExcelFile(file_path)
            sheet_names = xl.sheet_names
            
            if len(sheet_names) != 2:
                return False, f"Excel文件必须包含2个sheet (当前数量: {len(sheet_names)})"
            
            # 检查必需的sheet是否存在
            if "输入信息" not in sheet_names or "积分结果" not in sheet_names:
                return False, "Excel文件必须包含'输入信息'和'积分结果'两个sheet"
            
            # 检查每个sheet的行数
            for sheet in sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet)
                if len(df) > 5000:
                    return False, f"Sheet '{sheet}' 行数超过5000行限制 (当前行数: {len(df)})"

            # 4. 检查"积分结果"sheet的列数和峰序号
            result_df = pd.read_excel(file_path, sheet_name="积分结果")
            if len(result_df.columns) != 3:
                return False, f"'积分结果' sheet必须是3列 (当前列数: {len(result_df.columns)})"

            # 检查峰序号列是否存在
            peak_number_col = None
            for col in result_df.columns:
                if '峰序号' in str(col):
                    peak_number_col = col
                    break
            
            if peak_number_col is None:
                return False, "'积分结果' sheet中未找到'峰序号'列"

            # 检查峰序号的连续性
            peak_numbers = result_df[peak_number_col].dropna()  # 去除空值
            if len(peak_numbers) == 0:
                return False, "'峰序号'列不能为空"

            # 转换为整数并检查连续性
            try:
                peak_numbers = peak_numbers.astype(int)
                expected_numbers = list(range(1, len(peak_numbers) + 1))
                actual_numbers = list(peak_numbers)

                if actual_numbers != expected_numbers:
                    # 找出第一个不匹配的位置
                    for i, (expected, actual) in enumerate(zip(expected_numbers, actual_numbers), 1):
                        if expected != actual:
                            return False, f"峰序号在第 {i} 行不连续 (期望值: {expected}, 实际值: {actual})"
                    # 如果长度不同，说明在末尾有问题
                    if len(actual_numbers) != len(expected_numbers):
                        return False, f"峰序号不完整，应该有 {len(expected_numbers)} 个峰，实际有 {len(actual_numbers)} 个峰"
            except ValueError as e:
                # 如果转换失败，说明有非数字值
                invalid_rows = result_df[~result_df[peak_number_col].astype(str).str.match(r'^\d+$')].index + 1
                if len(invalid_rows) > 0:
                    return False, f"峰序号在第 {list(invalid_rows)} 行包含非数字值"

            # 5. 检查"甲烷出峰时间"是否为空
            input_df = pd.read_excel(file_path, sheet_name="输入信息")
            methane_time = None
            for i in range(len(input_df)):
                field_name = str(input_df.iloc[i, 1]).strip()  # B列
                if field_name == "甲烷出峰时间:":
                    methane_time = input_df.iloc[i, 2]  # C列
                    break
            
            if methane_time is None or pd.isna(methane_time) or str(methane_time).strip() == "":
                return False, "请输入本次实验的甲烷出峰时间，用于计算调整保留时间。"

            return True, ""

        except Exception as e:
            logger.error(f"验证Excel文件时出错: {e}")
            return False, f"文件验证过程出错: {str(e)}"

    def validate_csv_file(self, file_path):
        """验证CSV文件是否符合要求
        
        Returns:
            tuple: (是否通过验证, 错误信息)
        """
        try:
            # 1. 检查文件大小
            file_size = os.path.getsize(file_path)
            max_size = 10 * 1024 * 1024  # 10MB in bytes
            if file_size > max_size:
                return False, f"文件大小超过10MB限制 (当前大小: {file_size / (1024 * 1024):.2f}MB)"

            # 2. 尝试多种编码格式读取CSV文件
            df = None
            encodings = ['utf-8', 'gbk', 'gb2312', 'latin1']
            last_error = None
            
            for encoding in encodings:
                try:
                    df = pd.read_csv(file_path, encoding=encoding)
                    break
                except UnicodeDecodeError as e:
                    last_error = e
                    continue
            
            if df is None:
                return False, f"无法读取CSV文件，请检查文件编码格式: {str(last_error)}"
            
            # 检查行数
            if len(df) > 5000:
                return False, f"CSV文件行数超过5000行限制 (当前行数: {len(df)})"

            # 3. 只检查是否至少有两列
            if len(df.columns) < 2:
                return False, f"CSV文件至少需要2列 (当前列数: {len(df.columns)})"

            return True, ""
                
        except Exception as e:
            logger.error(f"验证CSV文件时出错: {e}")
            return False, f"文件验证过程出错: {str(e)}"

    def add_sample(self, source_file_path, sample_info=None):
        """添加新样品，允许重复的样品名称，支持Excel和CSV文件
        
        Args:
            source_file_path: 源文件路径
            sample_info: 样品信息字典，包含用户填写的表单数据
        """
        # 首先验证文件格式
        file_ext = os.path.splitext(source_file_path)[1].lower()
        
        # 根据文件扩展名选择验证方法
        if file_ext in ['.xlsx', '.xls']:
            # 验证Excel文件
            is_valid, error_message = self.validate_excel_file(source_file_path)
        elif file_ext == '.csv':
            # 验证CSV文件
            is_valid, error_message = self.validate_csv_file(source_file_path)
        else:
            is_valid = False
            error_message = f"不支持的文件格式: {file_ext}"
            
        if not is_valid:
            logger.error(f"文件验证失败: {error_message}")
            return None, error_message

        # 获取当前时间戳
        current_datetime = QDateTime.currentDateTime()
        
        # 使用用户提供的样品名称或从文件中提取
        sample_name = None
        if sample_info and sample_info.get('sample_name'):
            sample_name = sample_info['sample_name']
        
        if not sample_name:
            sample_name = self.extract_sample_name(source_file_path)
        
        # 复制文件到应用目录
        file_name = os.path.basename(source_file_path)
        # 添加时间戳避免文件名冲突
        timestamp = current_datetime.toString("yyyyMMdd_hhmmss")
        saved_file_name = f"{timestamp}_{file_name}"
        saved_file_path = os.path.join(self.data_dir, saved_file_name)
        
        try:
            # 复制原始文件到应用目录
            shutil.copy2(source_file_path, saved_file_path)
            logger.info(f"已复制 {source_file_path} 到 {saved_file_path}")
        except Exception as e:
            error_msg = f"保存文件时出错: {str(e)}"
            logger.error(error_msg)
            return None, error_msg

        # 创建新样品记录，添加唯一ID
        sample = {
            "unique_id": self.next_id,  # 分配一个唯一标识符
            "name": sample_name,
            "import_date": current_datetime.toString("yyyy/MM/dd hh:mm:ss"),
            "file_path": saved_file_path,
            "original_file_path": source_file_path
        }
        
        # 添加用户提供的额外信息
        if sample_info:
            sample.update({
                "instrument": sample_info.get("instrument", ""),
                "sample_type": sample_info.get("sample_type", ""),
                "test_method": sample_info.get("test_method", ""),
                "submitting_unit": sample_info.get("submitting_unit", ""),
                "injection_volume": sample_info.get("injection_volume", ""),
                "submitter": sample_info.get("submitter", ""),
                "column": sample_info.get("column", ""),
                "detector": sample_info.get("detector", ""),
                "carrier_gas": sample_info.get("carrier_gas", ""),
                "methane_time": sample_info.get("methane_time", ""),
                "chroma_software": sample_info.get("chroma_software", "")
            })
        
        # 递增ID计数器
        self.next_id += 1

        # 直接添加新样品到列表末尾，按导入顺序排序
        self.samples.append(sample)
        logger.info(f"添加新样品: {sample_name}, ID: {sample['unique_id']}")

        self.save_data()
        return sample, None

    def get_samples(self, reload=False):
        """获取所有样品数据，返回带显示序号的列表
        
        Args:
            reload (bool): 是否强制重新加载数据
        """
        # 如果要求重新加载，则从文件系统重新读取数据
        if reload:
            self.load_data()
        
        # 将样品按导入时间倒序排序
        samples_copy = sorted(self.samples.copy(), key=lambda x: x['import_date'], reverse=True)
            
        # 为样品分配显示ID
        numbered_samples = []
        for i, sample in enumerate(samples_copy, 1):
            sample_with_display_id = sample.copy()
            sample_with_display_id['id'] = i  # 显示序号（用于UI显示）
            numbered_samples.append(sample_with_display_id)
            
        return numbered_samples

    def delete_sample(self, display_id):
        """根据显示序号删除样品
        
        注意：显示序号是根据导入时间倒序排列后的序号，而不是原始样品列表的索引
        """
        # 获取按导入时间倒序排序后的样品列表
        sorted_samples = sorted(self.samples, key=lambda x: x['import_date'], reverse=True)
        
        if 1 <= display_id <= len(sorted_samples):
            # 获取要删除的样品
            sample_to_delete = sorted_samples[display_id - 1]
            
            # 记录被删除样品的信息
            unique_id = sample_to_delete.get("unique_id", "未知")
            sample_name = sample_to_delete.get("name", "未知")
            
            # 在原始样品列表中查找这个样品的索引
            for i, sample in enumerate(self.samples):
                if sample.get("unique_id") == unique_id:
                    # 找到了对应的样品，执行删除操作
                    try:
                        if os.path.exists(sample["file_path"]):
                            os.remove(sample["file_path"])
                            logger.info(f"已删除文件: {sample['file_path']}")
                    except Exception as e:
                        logger.error(f"删除文件时出错: {e}")
                    
                    # 从原始列表中删除样品
                    self.samples.pop(i)
                    self.save_data()
                    logger.info(f"已删除样品: {sample_name}, 唯一ID: {unique_id}")
                    return True
            
            # 如果走到这里，说明没有找到对应的样品
            logger.error(f"未能找到要删除的样品: 显示ID {display_id}, 唯一ID {unique_id}")
            return False
        
        # 显示ID超出范围
        logger.error(f"显示ID超出范围: {display_id}, 样品总数: {len(sorted_samples)}")
        return False

    def get_sample_file_path(self, display_id):
        """根据显示序号获取样品文件路径
        
        注意：显示序号是根据导入时间倒序排列后的序号
        """
        # 获取按导入时间倒序排序后的样品列表
        sorted_samples = sorted(self.samples, key=lambda x: x['import_date'], reverse=True)
        
        if 1 <= display_id <= len(sorted_samples):
            sample = sorted_samples[display_id - 1]
            logger.info(f"获取样品文件路径: 显示ID {display_id}, 唯一ID {sample.get('unique_id', '未知')}, 名称 {sample.get('name', '未知')}")
            return sample["file_path"]
        return None
        
    def get_sample(self, display_id):
        """根据显示序号获取样品数据
        
        注意：显示序号是根据导入时间倒序排列后的序号
        """
        # 获取按导入时间倒序排序后的样品列表
        sorted_samples = sorted(self.samples, key=lambda x: x['import_date'], reverse=True)
        
        if 1 <= display_id <= len(sorted_samples):
            sample = sorted_samples[display_id - 1].copy()
            sample['id'] = display_id  # 添加显示序号
            return sample
        return None 