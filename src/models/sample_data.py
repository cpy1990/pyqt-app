"""
Sample data model for managing sample information and data.
"""
import os
import shutil

import pandas as pd
from PyQt5.QtCore import QObject, QDateTime

from utils.constants import USER_DATA_DIR
from utils.file_utils import ensure_dir, read_json_file, write_json_file
from utils.logger import get_logger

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

            # 2. 检查sheet数量和每个sheet的行数
            xl = pd.ExcelFile(file_path)
            sheet_names = xl.sheet_names
            
            if len(sheet_names) < 1:
                return False, "Excel文件必须至少包含一个sheet"
            
            # 检查每个sheet的行数
            for sheet in sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet)
                if len(df) > 5000:
                    return False, f"Sheet '{sheet}' 行数超过5000行限制 (当前行数: {len(df)})"

            # 3. 检查文件结构 - 读取第一个sheet
            df = pd.read_excel(file_path, sheet_name=0)
            
            # 检查是否包含必要的列
            required_columns = ['保留时间 (min)', '峰面积 (signal*min)']
            found_columns = []
            
            for col in df.columns:
                col_str = str(col)
                if '保留时间' in col_str and '分钟' in col_str:
                    found_columns.append('保留时间 (min)')
                elif '峰面积' in col_str:
                    found_columns.append('峰面积 (signal*min)')
            
            missing_columns = [col for col in required_columns if col not in found_columns]
            if missing_columns:
                return False, f"文件缺少必要的列: {', '.join(missing_columns)}"
            
            # 检查保留时间列的数据类型
            retention_time_col = None
            for col in df.columns:
                if '保留时间' in str(col) and '分钟' in str(col):
                    retention_time_col = col
                    break
            
            if retention_time_col is not None:
                # 检查保留时间列的值是否为数值
                try:
                    # 尝试将保留时间列转换为浮点数
                    retention_times = pd.to_numeric(df[retention_time_col], errors='coerce')
                    if retention_times.isna().any():
                        non_numeric_rows = df[retention_times.isna()].index + 1
                        return False, f"保留时间列在第 {list(non_numeric_rows)} 行包含非数值"
                except Exception as e:
                    return False, f"验证保留时间列时出错: {str(e)}"
            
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
                "sample_type": sample_info.get("sample_type", ""),
                "receive_date": sample_info.get("receive_date", ""),
                "submitter": sample_info.get("submitter", ""),
                "submitting_unit": sample_info.get("submitting_unit", ""),
                "injection_date": sample_info.get("injection_date", ""),
                "injection_time": sample_info.get("injection_time", ""),
                "data_file": sample_info.get("data_file", ""),
                "instrument": sample_info.get("instrument", ""),
                "test_method": sample_info.get("test_method", ""),
                "injection_volume": sample_info.get("injection_volume", ""),
                "column": sample_info.get("column", ""),
                "detector": sample_info.get("detector", ""),
                "carrier_gas": sample_info.get("carrier_gas", ""),
                "methane_time": sample_info.get("methane_time", ""),
                "chroma_software": sample_info.get("chroma_software", ""),
                "analyst": sample_info.get("analyst", ""),
                "reviewer": sample_info.get("reviewer", ""),
                "approver": sample_info.get("approver", ""),
                "analysis_date": sample_info.get("analysis_date", "")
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
        
    def get_sample(self, sample_id):
        """根据样品ID获取样品数据
        
        Args:
            sample_id: 可以是显示序号(display_id)或唯一ID(unique_id)
        
        Returns:
            dict: 样品数据，如果未找到则返回None
        """
        logger.info(f"查找样品，样品ID: {sample_id} (类型: {type(sample_id)})")
        
        # 首先尝试按unique_id查找（直接搜索原始列表）
        for sample in self.samples:
            if sample.get('unique_id') == sample_id:
                result_sample = sample.copy()
                # 为了兼容性，计算并添加显示序号
                sorted_samples = sorted(self.samples, key=lambda x: x['import_date'], reverse=True)
                for i, sorted_sample in enumerate(sorted_samples, 1):
                    if sorted_sample.get('unique_id') == sample_id:
                        result_sample['id'] = i
                        break
                logger.info(f"通过unique_id找到样品: {result_sample.get('name', '未知')}, unique_id: {sample_id}, display_id: {result_sample.get('id', '未知')}")
                return result_sample
        
        # 如果按unique_id没找到，再尝试按display_id查找
        try:
            display_id = int(sample_id)
            # 获取按导入时间倒序排序后的样品列表
            sorted_samples = sorted(self.samples, key=lambda x: x['import_date'], reverse=True)
            
            if 1 <= display_id <= len(sorted_samples):
                sample = sorted_samples[display_id - 1].copy()
                sample['id'] = display_id  # 添加显示序号
                logger.info(f"通过display_id找到样品: {sample.get('name', '未知')}, unique_id: {sample.get('unique_id', '未知')}, display_id: {display_id}")
                return sample
        except (ValueError, TypeError):
            pass
        
        logger.warning(f"未找到样品ID {sample_id} 对应的样品")
        return None 