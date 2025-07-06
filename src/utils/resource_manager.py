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
from pathlib import Path
from .logger import get_logger

logger = get_logger(__name__)


def get_resource_path(relative_path):
    """
    获取资源文件的绝对路径
    
    Args:
        relative_path (str): 相对于resources目录的路径
        
    Returns:
        str: 资源文件的绝对路径
    """
    try:
        # PyInstaller创建临时文件夹，并将路径存储在_MEIPASS中
        base_path = sys._MEIPASS
        logger.debug(f"使用PyInstaller临时路径: {base_path}")
    except AttributeError:
        # 开发环境中，从项目根目录获取资源
        base_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        logger.debug(f"使用开发环境路径: {base_path}")
    
    # 构建完整的资源路径
    resource_path = os.path.join(base_path, 'resources', relative_path)
    logger.debug(f"构建的资源路径: {resource_path}")
    
    # 确保路径存在
    if not os.path.exists(resource_path):
        logger.warning(f"资源路径不存在: {resource_path}")
        # 如果资源不存在，尝试其他可能的路径
        alternative_paths = [
            os.path.join(os.path.dirname(sys.executable), 'resources', relative_path),
            os.path.join(os.getcwd(), 'resources', relative_path),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'resources', relative_path)
        ]
        
        for alt_path in alternative_paths:
            logger.debug(f"尝试备用路径: {alt_path}")
            if os.path.exists(alt_path):
                resource_path = alt_path
                logger.info(f"找到有效的备用路径: {resource_path}")
                break
        else:
            logger.error(f"所有路径都不存在，最终使用: {resource_path}")
    else:
        logger.debug(f"资源路径存在: {resource_path}")
    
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
    获取图标文件的路径
    
    Args:
        icon_name (str): 图标文件名（包含扩展名）
        
    Returns:
        str: 图标文件的绝对路径
    """
    return get_resource_path(f'icons/{icon_name}')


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


def resource_exists(relative_path):
    """
    检查资源文件是否存在
    
    Args:
        relative_path (str): 相对于resources目录的路径
        
    Returns:
        bool: 资源文件是否存在
    """
    return os.path.exists(get_resource_path(relative_path))


def list_available_icons():
    """
    列出所有可用的图标文件
    
    Returns:
        list: 可用图标文件名列表
    """
    icons_dir = get_resource_path('icons')
    if os.path.exists(icons_dir):
        return [f for f in os.listdir(icons_dir) if f.endswith(('.svg', '.png', '.ico', '.icns'))]
    return []


# 预定义的图标映射
MENU_ICONS = {
    '用户管理': '1 用户管理.png',
    '导入标准库': '2 标准库导入.png',
    '导入参考峰校正库': '3 校正参考峰.png',
    '导入样品数据': '4 样本导入.png',
    '开始PONA分析': '5 PONA 分析.png',
    '报告管理': '6 报告管理.png'
}


def get_menu_icon_path(menu_name):
    """
    根据菜单名称获取对应的图标路径
    
    Args:
        menu_name (str): 菜单名称
        
    Returns:
        str: 图标文件的绝对路径，如果不存在则返回None
    """
    if menu_name in MENU_ICONS:
        icon_path = get_icon_path(MENU_ICONS[menu_name])
        if os.path.exists(icon_path):
            return icon_path
    return None 