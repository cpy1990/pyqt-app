"""
资源管理器模块

该模块负责统一管理应用程序的资源文件路径，包括：
1. 报告模板文件
2. 图标文件
3. 其他静态资源

支持开发环境和PyInstaller打包环境
"""

import os
import sys
from .logger import get_logger

logger = get_logger(__name__)


def get_resource_path(relative_path):
    """
    获取资源文件的绝对路径，适用于开发环境和打包环境
    
    Args:
        relative_path (str): 相对于resources目录的路径
        
    Returns:
        str: 资源文件的绝对路径
    """
    try:
        # PyInstaller 打包后的临时目录
        base_path = sys._MEIPASS
        resource_path = os.path.join(base_path, 'resources', relative_path)
        logger.debug(f"PyInstaller环境: 资源路径 {relative_path} -> {resource_path}")
        return resource_path
    except AttributeError:
        # 开发环境
        # 获取当前文件的目录，然后向上找到项目根目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(current_dir))
        resource_path = os.path.join(project_root, 'resources', relative_path)
        logger.debug(f"开发环境: 资源路径 {relative_path} -> {resource_path}")
        return resource_path


def verify_resource_exists(relative_path):
    """
    验证资源文件是否存在
    
    Args:
        relative_path (str): 相对于resources目录的路径
        
    Returns:
        tuple: (bool, str) - (是否存在, 绝对路径)
    """
    absolute_path = get_resource_path(relative_path)
    exists = os.path.exists(absolute_path)
    
    if not exists:
        logger.warning(f"资源文件不存在: {absolute_path}")
    else:
        logger.debug(f"资源文件存在: {absolute_path}")
    
    return exists, absolute_path


def get_report_template_path(template_name):
    """
    获取报告模板文件的绝对路径
    
    Args:
        template_name (str): 模板文件名
        
    Returns:
        str: 模板文件的绝对路径
        
    Raises:
        FileNotFoundError: 如果模板文件不存在
    """
    relative_path = os.path.join("report_template", template_name)
    exists, absolute_path = verify_resource_exists(relative_path)
    
    if not exists:
        raise FileNotFoundError(f"报告模板文件不存在: {absolute_path}")
    
    return absolute_path


def get_icon_path(icon_name):
    """
    获取图标文件的绝对路径
    
    Args:
        icon_name (str): 图标文件名
        
    Returns:
        str: 图标文件的绝对路径，如果不存在返回None
    """
    relative_path = os.path.join("icons", icon_name)
    exists, absolute_path = verify_resource_exists(relative_path)
    
    return absolute_path if exists else None


def list_available_templates():
    """
    列出所有可用的报告模板
    
    Returns:
        list: 可用模板文件名列表
    """
    try:
        template_dir = get_resource_path("report_template")
        if os.path.exists(template_dir):
            templates = [f for f in os.listdir(template_dir) if f.endswith('.docx')]
            logger.info(f"找到 {len(templates)} 个报告模板: {templates}")
            return templates
        else:
            logger.warning(f"报告模板目录不存在: {template_dir}")
            return []
    except Exception as e:
        logger.error(f"列出报告模板失败: {str(e)}")
        return []


def get_pyinstaller_base_path():
    """
    获取PyInstaller的基础路径
    
    Returns:
        str: 基础路径，如果不在PyInstaller环境中返回None
    """
    try:
        return sys._MEIPASS
    except AttributeError:
        return None


def is_pyinstaller_environment():
    """
    检查是否在PyInstaller打包环境中运行
    
    Returns:
        bool: 是否在PyInstaller环境中
    """
    return hasattr(sys, '_MEIPASS') 