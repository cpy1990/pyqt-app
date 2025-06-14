import os
import shutil
import pandas as pd
from PyQt5.QtCore import QObject, QDateTime

from ..utils.constants import USER_DATA_DIR
from ..utils.file_utils import ensure_dir, read_json_file, write_json_file
from ..utils.logger import get_logger

logger = get_logger(__name__)

class ReferenceLibrary(QObject):
    """Manager for reference peak calibration library operations."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        # 设置文件路径
        self.data_dir = os.path.join(USER_DATA_DIR, "reference_libraries")
        self.data_file = os.path.join(USER_DATA_DIR, "reference_library_data.json")
        self.libraries = []
        self.next_id = 1  # 用于生成唯一ID的计数器
        
        # 确保目录存在
        ensure_dir(self.data_dir)
            
        # 加载数据
        self.load_data()
        
    def extract_library_name(self, file_path):
        """从文件中提取参考峰校正库名称（支持Excel和CSV格式）"""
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
            
            # 查找"标准库名称"或类似的字段
            for i in range(min(10, len(df))):  # 只检查前10行
                for j in range(min(5, len(df.columns))):  # 只检查前5列
                    cell_value = str(df.iloc[i, j]).strip()
                    if "标准库" in cell_value or "校正库" in cell_value or "参考库" in cell_value:
                        # 尝试获取下一列或下一行的值作为名称
                        if j + 1 < len(df.columns):
                            name = str(df.iloc[i, j + 1]).strip()
                            if name and name != "nan" and name != "NULL":
                                return name
                        if i + 1 < len(df):
                            name = str(df.iloc[i + 1, j]).strip()
                            if name and name != "nan" and name != "NULL":
                                return name
            
            # 如果找不到特定名称，使用文件名（不含扩展名）
            file_name = os.path.basename(file_path)
            name_without_ext = os.path.splitext(file_name)[0]
            logger.info(f"使用文件名作为参考峰校正库名称: {name_without_ext}")
            return name_without_ext
            
        except Exception as e:
            logger.error(f"读取文件时出错: {e}")
            # 使用文件名作为备选
            file_name = os.path.basename(file_path)
            return os.path.splitext(file_name)[0]
        
    def load_data(self):
        """从JSON文件加载参考峰校正库数据"""
        try:
            if os.path.exists(self.data_file):
                loaded_libraries = read_json_file(self.data_file, default=[])
                if loaded_libraries is None:
                    loaded_libraries = []
                    
                # 验证文件是否存在，并确保每个库都有唯一ID
                max_id = 0
                for library in loaded_libraries:
                    if 'file_path' in library and library['file_path']:
                        if not os.path.exists(library['file_path']):
                            logger.warning(f"文件 '{library['file_path']}' 不存在")
                            library['file_path'] = ''
                    
                    # 确保每个库都有一个唯一ID
                    if 'unique_id' not in library:
                        library['unique_id'] = self.next_id
                        self.next_id += 1
                    else:
                        max_id = max(max_id, library['unique_id'])
                
                # 更新下一个可用ID
                if max_id > 0:
                    self.next_id = max_id + 1
                
                self.libraries = loaded_libraries
                logger.info(f"已加载 {len(self.libraries)} 个参考峰校正库数据")
                return True
        except Exception as e:
            logger.error(f"加载数据时出错: {e}")
            self.libraries = []
            return False
            
    def save_data(self):
        """保存参考峰校正库数据到JSON文件"""
        try:
            return write_json_file(self.data_file, self.libraries, indent=4)
        except Exception as e:
            logger.error(f"保存数据时出错: {e}")
            return False

    def validate_reference_file(self, file_path):
        """验证参考峰校正库文件是否符合要求
        
        Returns:
            tuple: (是否通过验证, 错误信息)
        """
        try:
            # 1. 检查文件大小
            file_size = os.path.getsize(file_path)
            max_size = 10 * 1024 * 1024  # 10MB in bytes
            if file_size > max_size:
                return False, f"文件大小超过10MB限制 (当前大小: {file_size / (1024 * 1024):.2f}MB)"

            # 2. 根据文件类型读取数据
            file_ext = os.path.splitext(file_path)[1].lower()
            
            if file_ext in ['.xlsx', '.xls']:
                # 验证Excel文件
                xl = pd.ExcelFile(file_path)
                sheet_names = xl.sheet_names
                
                if len(sheet_names) < 1:
                    return False, "Excel文件必须至少包含一个sheet"
                
                # 检查每个sheet的行数
                for sheet in sheet_names:
                    df = pd.read_excel(file_path, sheet_name=sheet)
                    if len(df) > 5000:
                        return False, f"Sheet '{sheet}' 行数超过5000行限制 (当前行数: {len(df)})"
                
                # 读取第一个sheet进行结构验证
                df = pd.read_excel(file_path, sheet_name=0)
                
            elif file_ext == '.csv':
                # 验证CSV文件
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
            else:
                return False, f"不支持的文件格式: {file_ext}"

            # 3. 检查文件结构 - 查找必要的列
            # 检查是否包含保留时间相关的列
            has_retention_time = False
            has_compound_name = False
            
            for col in df.columns:
                col_str = str(col).lower()
                print("---------------")
                print(col_str)
                if '保留时间' in col_str or 'retention' in col_str or '时间' in col_str:
                    has_retention_time = True
                if '烷烃' in col_str or '化合物' in col_str or '名称' in col_str or 'compound' in col_str or 'name' in col_str:
                    has_compound_name = True
            
            if not has_retention_time:
                return False, "文件缺少保留时间列（应包含'保留时间'或'时间'字段）"
            
            # 检查数据行数
            if len(df) < 3:
                return False, f"参考峰校正库数据太少，至少需要3行数据 (当前: {len(df)}行)"
            
            return True, ""

        except Exception as e:
            logger.error(f"验证参考峰校正库文件时出错: {e}")
            return False, f"文件验证过程出错: {str(e)}"

    def add_library(self, source_file_path, library_info=None):
        """添加新的参考峰校正库
        
        Args:
            source_file_path: 源文件路径
            library_info: 库信息字典，包含用户填写的表单数据（可选）
        """
        # 首先验证文件格式
        is_valid, error_message = self.validate_reference_file(source_file_path)
            
        if not is_valid:
            logger.error(f"文件验证失败: {error_message}")
            return None, error_message

        # 获取当前时间戳
        current_datetime = QDateTime.currentDateTime()
        
        # 使用用户提供的库名称或从文件中提取
        library_name = None
        if library_info and library_info.get('library_name'):
            library_name = library_info['library_name']
        
        if not library_name:
            library_name = self.extract_library_name(source_file_path)
        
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

        # 创建新库记录，添加唯一ID
        library = {
            "unique_id": self.next_id,  # 分配一个唯一标识符
            "name": library_name,
            "import_date": current_datetime.toString("yyyy/MM/dd hh:mm:ss"),
            "file_path": saved_file_path,
            "original_file_path": source_file_path
        }
        
        # 添加用户提供的额外信息（如果有的话）
        if library_info:
            library.update({
                "description": library_info.get("description", ""),
                "version": library_info.get("version", ""),
                "creator": library_info.get("creator", ""),
                "applicable_instrument": library_info.get("applicable_instrument", ""),
                "column_type": library_info.get("column_type", ""),
                "temperature_program": library_info.get("temperature_program", ""),
                "carrier_gas": library_info.get("carrier_gas", ""),
                "notes": library_info.get("notes", "")
            })
        else:
            # 使用默认空值
            library.update({
                "description": "",
                "version": "",
                "creator": "",
                "applicable_instrument": "",
                "column_type": "",
                "temperature_program": "",
                "carrier_gas": "",
                "notes": ""
            })
        
        # 递增ID计数器
        self.next_id += 1

        # 直接添加新库到列表末尾，按导入顺序排序
        self.libraries.append(library)
        logger.info(f"添加新参考峰校正库: {library_name}, ID: {library['unique_id']}")

        self.save_data()
        return library, None

    def get_libraries(self, reload=False):
        """获取所有参考峰校正库数据，返回带显示序号的列表
        
        Args:
            reload (bool): 是否强制重新加载数据
        """
        # 如果要求重新加载，则从文件系统重新读取数据
        if reload:
            self.load_data()
        
        # 将库按导入时间倒序排序
        libraries_copy = sorted(self.libraries.copy(), key=lambda x: x['import_date'], reverse=True)
            
        # 为库分配显示ID
        numbered_libraries = []
        for i, library in enumerate(libraries_copy, 1):
            library_with_display_id = library.copy()
            library_with_display_id['id'] = i  # 显示序号（用于UI显示）
            numbered_libraries.append(library_with_display_id)
            
        return numbered_libraries

    def delete_library(self, display_id):
        """根据显示序号删除参考峰校正库
        
        注意：显示序号是根据导入时间倒序排列后的序号，而不是原始库列表的索引
        """
        # 获取按导入时间倒序排序后的库列表
        sorted_libraries = sorted(self.libraries, key=lambda x: x['import_date'], reverse=True)
        
        if 1 <= display_id <= len(sorted_libraries):
            # 获取要删除的库
            library_to_delete = sorted_libraries[display_id - 1]
            
            # 记录被删除库的信息
            unique_id = library_to_delete.get("unique_id", "未知")
            library_name = library_to_delete.get("name", "未知")
            
            # 在原始库列表中查找这个库的索引
            for i, library in enumerate(self.libraries):
                if library.get("unique_id") == unique_id:
                    # 找到了对应的库，执行删除操作
                    try:
                        if os.path.exists(library["file_path"]):
                            os.remove(library["file_path"])
                            logger.info(f"已删除文件: {library['file_path']}")
                    except Exception as e:
                        logger.error(f"删除文件时出错: {e}")
                    
                    # 从原始列表中删除库
                    self.libraries.pop(i)
                    self.save_data()
                    logger.info(f"已删除参考峰校正库: {library_name}, 唯一ID: {unique_id}")
                    return True
            
            # 如果走到这里，说明没有找到对应的库
            logger.error(f"未能找到要删除的参考峰校正库: 显示ID {display_id}, 唯一ID {unique_id}")
            return False
        
        # 显示ID超出范围
        logger.error(f"显示ID超出范围: {display_id}, 库总数: {len(sorted_libraries)}")
        return False

    def get_library_file_path(self, display_id):
        """根据显示序号获取参考峰校正库文件路径
        
        注意：显示序号是根据导入时间倒序排列后的序号
        """
        # 获取按导入时间倒序排序后的库列表
        sorted_libraries = sorted(self.libraries, key=lambda x: x['import_date'], reverse=True)
        
        if 1 <= display_id <= len(sorted_libraries):
            library = sorted_libraries[display_id - 1]
            logger.info(f"获取参考峰校正库文件路径: 显示ID {display_id}, 唯一ID {library.get('unique_id', '未知')}, 名称 {library.get('name', '未知')}")
            return library["file_path"]
        return None
        
    def get_library(self, display_id):
        """根据显示序号获取参考峰校正库数据
        
        注意：显示序号是根据导入时间倒序排列后的序号
        """
        # 获取按导入时间倒序排序后的库列表
        sorted_libraries = sorted(self.libraries, key=lambda x: x['import_date'], reverse=True)
        
        if 1 <= display_id <= len(sorted_libraries):
            library = sorted_libraries[display_id - 1].copy()
            library['id'] = display_id  # 添加显示序号
            return library
        return None 