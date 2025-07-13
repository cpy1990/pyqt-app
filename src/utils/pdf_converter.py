"""
PDF 转换工具
提供 docx 转 pdf 的功能，支持多种转换方法
根据操作系统智能选择最佳转换方法
"""

import os
import logging
import subprocess
import platform
from typing import Optional, List

logger = logging.getLogger(__name__)

def convert_docx_to_pdf(docx_path: str, pdf_path: Optional[str] = None) -> Optional[str]:
    """
    将 docx 文件转换为 pdf 文件
    根据操作系统智能选择转换方法：
    - Windows: 优先使用 Microsoft Office，备用 LibreOffice，最后 pypandoc
    - macOS/Linux: 优先使用 LibreOffice，备用 pypandoc
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str, optional): 输出的 pdf 文件路径，如果不提供则使用相同名称但扩展名为 .pdf
        
    Returns:
        str: 成功生成的 pdf 文件路径，失败返回 None
    """
    try:
        # 检查输入文件是否存在
        if not os.path.exists(docx_path):
            logger.error(f"输入文件不存在: {docx_path}")
            return None
        
        # 如果没有提供输出路径，使用相同名称但扩展名为 .pdf
        if pdf_path is None:
            pdf_path = os.path.splitext(docx_path)[0] + '.pdf'
        
        # 确保输出目录存在
        output_dir = os.path.dirname(pdf_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # 根据操作系统选择转换方法
        system = platform.system()
        
        if system == 'Windows':
            # Windows: 优先使用 Microsoft Office，备用 LibreOffice，最后 pypandoc
            conversion_methods = [
                ("Microsoft Office", _try_microsoft_office_conversion),
                ("LibreOffice", _try_libreoffice_conversion),
                ("pypandoc", _try_pypandoc_conversion)
            ]
        else:
            # macOS/Linux: 优先使用 LibreOffice，备用 pypandoc
            conversion_methods = [
                ("LibreOffice", _try_libreoffice_conversion),
                ("pypandoc", _try_pypandoc_conversion)
            ]
        
        for method_name, method in conversion_methods:
            try:
                logger.info(f"尝试使用 {method_name} 进行转换...")
                if method(docx_path, pdf_path):
                    logger.info(f"成功使用 {method_name} 将 {docx_path} 转换为 {pdf_path}")
                    return pdf_path
                else:
                    logger.warning(f"{method_name} 转换失败，尝试下一种方法...")
            except Exception as e:
                logger.warning(f"{method_name} 转换出错: {str(e)}")
                continue
        
        logger.error(f"所有转换方法都失败了，无法将 {docx_path} 转换为 PDF")
        return None
        
    except Exception as e:
        logger.error(f"转换过程中发生意外错误: {str(e)}")
        return None

def _try_pypandoc_conversion(docx_path: str, pdf_path: str) -> bool:
    """
    使用 pypandoc 库进行转换
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        import pypandoc
        
        # 检查pandoc是否可用
        try:
            pandoc_version = pypandoc.get_pandoc_version()
            logger.info(f"pypandoc: 使用 Pandoc 版本 {pandoc_version}")
        except Exception as e:
            logger.warning(f"pypandoc: 无法获取 Pandoc 版本 - {str(e)}")
            # 尝试自动安装pandoc
            try:
                logger.info("pypandoc: 尝试自动安装 Pandoc...")
                pypandoc.download_pandoc()
                logger.info("pypandoc: Pandoc 安装成功")
            except Exception as install_error:
                logger.warning(f"pypandoc: 无法安装 Pandoc - {str(install_error)}")
                return False
        
        # 删除已存在的输出文件
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        
        # 执行转换
        logger.info(f"pypandoc: 开始转换 {docx_path} -> {pdf_path}")
        
        # 尝试多种转换方式
        conversion_attempts = []
        
        # 如果有LaTeX引擎可用，尝试使用LaTeX转换
        latex_engines = ['xelatex', 'pdflatex', 'lualatex']
        for engine in latex_engines:
            try:
                extra_args = [
                    f'--pdf-engine={engine}',
                    '--variable=geometry:margin=1in',
                    '--variable=fontsize:12pt',
                    '--variable=documentclass:article',
                ]
                
                logger.info(f"pypandoc: 尝试使用 {engine} 引擎转换...")
                pypandoc.convert_file(docx_path, 'pdf', outputfile=pdf_path, extra_args=extra_args)
                
                # 检查是否成功生成
                if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                    logger.info(f"pypandoc: 使用 {engine} 引擎转换成功")
                    return True
                    
            except Exception as e:
                logger.warning(f"pypandoc: {engine} 引擎转换失败: {str(e)}")
                conversion_attempts.append(f"{engine}: {str(e)}")
                continue
        
        # 如果LaTeX引擎都不可用，尝试通过HTML中转
        try:
            logger.info("pypandoc: 尝试通过HTML中转转换...")
            
            # 先转换为HTML
            html_content = pypandoc.convert_file(docx_path, 'html')
            
            # 再从HTML转换为PDF（使用weasyprint如果可用）
            try:
                import weasyprint
                logger.info("pypandoc: 使用weasyprint将HTML转换为PDF...")
                
                # 创建HTML文档
                html_doc = weasyprint.HTML(string=html_content)
                html_doc.write_pdf(pdf_path)
                
                if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                    logger.info("pypandoc: 通过HTML中转转换成功")
                    return True
                    
            except ImportError:
                logger.warning("pypandoc: weasyprint未安装，无法使用HTML中转")
                
        except Exception as e:
            logger.warning(f"pypandoc: HTML中转转换失败: {str(e)}")
            conversion_attempts.append(f"HTML中转: {str(e)}")
        
        # 最后尝试基本转换
        try:
            logger.info("pypandoc: 尝试基本转换...")
            pypandoc.convert_file(docx_path, 'pdf', outputfile=pdf_path)
            
            if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                logger.info("pypandoc: 基本转换成功")
                return True
                
        except Exception as e:
            logger.warning(f"pypandoc: 基本转换失败: {str(e)}")
            conversion_attempts.append(f"基本转换: {str(e)}")
        
        # 如果所有方法都失败，记录详细信息
        logger.warning(f"pypandoc: 所有转换方法都失败:")
        for attempt in conversion_attempts:
            logger.warning(f"  - {attempt}")
        
        return False
            
    except ImportError:
        logger.warning("pypandoc: 库未安装")
        return False
    except Exception as e:
        logger.warning(f"pypandoc: 转换失败 - {str(e)}")
        return False

def _try_libreoffice_conversion(docx_path: str, pdf_path: str) -> bool:
    """
    使用 LibreOffice 命令行进行转换
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        # 检查 LibreOffice 是否可用
        system = platform.system()
        libreoffice_paths = []
        
        if system == 'Darwin':  # macOS
            libreoffice_paths = [
                '/Applications/LibreOffice.app/Contents/MacOS/soffice',
                '/opt/homebrew/bin/soffice',
                '/usr/local/bin/soffice'
            ]
        elif system == 'Windows':  # Windows
            libreoffice_paths = [
                'C:\\Program Files\\LibreOffice\\program\\soffice.exe',
                'C:\\Program Files (x86)\\LibreOffice\\program\\soffice.exe',
                'soffice.exe',
                'soffice'
            ]
        else:  # Linux
            libreoffice_paths = [
                '/usr/bin/libreoffice',
                '/usr/local/bin/libreoffice',
                '/snap/bin/libreoffice',
                'libreoffice',
                'soffice'
            ]
        
        libreoffice_cmd = None
        for path in libreoffice_paths:
            try:
                result = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    libreoffice_cmd = path
                    logger.info(f"LibreOffice: 找到可执行文件 {path}")
                    break
            except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
                continue
        
        if not libreoffice_cmd:
            logger.warning("LibreOffice: 未安装或无法找到")
            return False
        
        # 获取输出目录
        output_dir = os.path.dirname(pdf_path)
        if not output_dir:
            output_dir = "."
        
        # 删除已存在的输出文件
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        
        # 执行转换
        logger.info(f"LibreOffice: 开始转换 {docx_path} -> {pdf_path}")
        
        cmd = [
            libreoffice_cmd,
            '--headless',
            '--convert-to',
            'pdf',
            '--outdir',
            output_dir,
            docx_path
        ]
        
        # 在Windows上需要特殊处理路径
        if system == 'Windows':
            cmd = [arg.replace('/', '\\') for arg in cmd]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        if result.returncode == 0:
            # LibreOffice 生成的文件名可能与预期不同
            expected_pdf = os.path.join(output_dir, os.path.splitext(os.path.basename(docx_path))[0] + '.pdf')
            
            if os.path.exists(expected_pdf):
                # 如果生成的文件路径与预期不同，重命名
                if expected_pdf != pdf_path:
                    if os.path.exists(pdf_path):
                        os.remove(pdf_path)
                    os.rename(expected_pdf, pdf_path)
                
                if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                    logger.info(f"LibreOffice: 转换成功，文件大小: {os.path.getsize(pdf_path)} 字节")
                    return True
                else:
                    logger.warning("LibreOffice: 转换完成但输出文件为空")
                    return False
            else:
                logger.warning("LibreOffice: 转换完成但找不到输出文件")
                return False
        else:
            logger.warning(f"LibreOffice: 转换失败 - {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.warning("LibreOffice: 转换超时")
        return False
    except Exception as e:
        logger.warning(f"LibreOffice: 转换失败 - {str(e)}")
        return False

def _try_microsoft_office_conversion(docx_path: str, pdf_path: str) -> bool:
    """
    使用 Microsoft Office 进行转换（仅限 Windows）
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        # 检查是否在 Windows 系统上
        if platform.system() != 'Windows':
            logger.warning("Microsoft Office: 仅在 Windows 系统上可用")
            return False
        
        # 检查 Microsoft Office 是否可用
        office_paths = [
            'C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office16\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office16\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office16\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\root\\Office15\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office15\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office15\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office15\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\root\\Office14\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office14\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office14\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office14\\WINWORD.EXE',
            'WINWORD.EXE',
            'winword.exe'
        ]
        
        word_path = None
        for path in office_paths:
            try:
                if os.path.exists(path):
                    word_path = path
                    logger.info(f"Microsoft Office: 找到 Word 可执行文件 {path}")
                    break
            except:
                continue
        
        if not word_path:
            logger.warning("Microsoft Office: 未安装或无法找到 Microsoft Word")
            return False
        
        # 删除已存在的输出文件
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        
        # 创建 VBS 脚本来执行转换
        import tempfile
        
        # 处理路径中的反斜杠，避免f-string语法错误
        docx_path_escaped = docx_path.replace('\\', '\\\\')
        pdf_path_escaped = pdf_path.replace('\\', '\\\\')
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.vbs', delete=False, encoding='utf-8') as f:
            vbs_script = f'''
Set objWord = CreateObject("Word.Application")
objWord.Visible = False
objWord.DisplayAlerts = False

On Error Resume Next

Set objDoc = objWord.Documents.Open("{docx_path_escaped}")
If Err.Number <> 0 Then
    WScript.Echo "Error opening document: " & Err.Description
    objWord.Quit
    WScript.Quit 1
End If

objDoc.SaveAs "{pdf_path_escaped}", 17 ' 17 = PDF format
If Err.Number <> 0 Then
    WScript.Echo "Error saving as PDF: " & Err.Description
    objDoc.Close False
    objWord.Quit
    WScript.Quit 1
End If

objDoc.Close False
objWord.Quit
WScript.Echo "Conversion completed successfully"
'''
            f.write(vbs_script)
            vbs_file = f.name
        
        try:
            # 执行 VBS 脚本
            logger.info(f"Microsoft Office: 开始转换 {docx_path} -> {pdf_path}")
            
            result = subprocess.run(['cscript', '//NoLogo', vbs_file], 
                                  capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0:
                if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                    logger.info(f"Microsoft Office: 转换成功，文件大小: {os.path.getsize(pdf_path)} 字节")
                    return True
                else:
                    logger.warning("Microsoft Office: 转换完成但输出文件为空或不存在")
                    return False
            else:
                logger.warning(f"Microsoft Office: 转换失败 - {result.stderr}")
                return False
                
        finally:
            # 清理临时文件
            try:
                os.remove(vbs_file)
            except:
                pass
                
    except subprocess.TimeoutExpired:
        logger.warning("Microsoft Office: 转换超时")
        return False
    except Exception as e:
        logger.warning(f"Microsoft Office: 转换失败 - {str(e)}")
        return False

def convert_multiple_docx_to_pdf(docx_paths: List[str], output_dir: Optional[str] = None) -> List[str]:
    """
    批量将多个 docx 文件转换为 pdf 文件
    
    Args:
        docx_paths (List[str]): 输入的 docx 文件路径列表
        output_dir (str, optional): 输出目录，如果不提供则使用各自的目录
        
    Returns:
        List[str]: 成功生成的 pdf 文件路径列表
    """
    pdf_paths = []
    
    for docx_path in docx_paths:
        if output_dir:
            # 如果提供了输出目录，使用该目录
            filename = os.path.basename(docx_path)
            pdf_filename = os.path.splitext(filename)[0] + '.pdf'
            pdf_path = os.path.join(output_dir, pdf_filename)
        else:
            # 否则使用相同目录
            pdf_path = None
        
        result = convert_docx_to_pdf(docx_path, pdf_path)
        if result:
            pdf_paths.append(result)
    
    return pdf_paths

def cleanup_temp_docx_files(docx_paths: List[str]) -> None:
    """
    清理临时的 docx 文件
    
    Args:
        docx_paths (List[str]): 要清理的 docx 文件路径列表
    """
    for docx_path in docx_paths:
        try:
            if os.path.exists(docx_path):
                os.remove(docx_path)
                logger.info(f"已清理临时文件: {docx_path}")
        except Exception as e:
            logger.error(f"清理临时文件失败 {docx_path}: {str(e)}")

def check_conversion_capabilities() -> dict:
    """
    检查各种转换方法的可用性
    
    Returns:
        dict: 各种转换方法的可用性状态
    """
    capabilities = {
        'microsoft_office': False,
        'libreoffice': False,
        'pypandoc': False
    }
    
    system = platform.system()
    
    # 检查 Microsoft Office (仅限 Windows)
    if system == 'Windows':
        office_paths = [
            'C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office16\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office16\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office16\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\root\\Office15\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office15\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office15\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office15\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\root\\Office14\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office14\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office14\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office14\\WINWORD.EXE',
            'WINWORD.EXE',
            'winword.exe'
        ]
        
        for path in office_paths:
            try:
                if os.path.exists(path):
                    capabilities['microsoft_office'] = True
                    break
            except:
                continue
    
    # 检查 pypandoc
    try:
        import pypandoc
        try:
            pypandoc.get_pandoc_version()
            capabilities['pypandoc'] = True
        except:
            # 如果pandoc不可用，尝试自动安装
            try:
                pypandoc.download_pandoc()
                capabilities['pypandoc'] = True
            except:
                pass
    except ImportError:
        pass
    
    # 检查 LibreOffice
    libreoffice_paths = []
    
    if system == 'Darwin':  # macOS
        libreoffice_paths = [
            '/Applications/LibreOffice.app/Contents/MacOS/soffice',
            '/opt/homebrew/bin/soffice',
            '/usr/local/bin/soffice'
        ]
    elif system == 'Windows':  # Windows
        libreoffice_paths = [
            'C:\\Program Files\\LibreOffice\\program\\soffice.exe',
            'C:\\Program Files (x86)\\LibreOffice\\program\\soffice.exe',
            'soffice.exe',
            'soffice'
        ]
    else:  # Linux
        libreoffice_paths = [
            '/usr/bin/libreoffice',
            '/usr/local/bin/libreoffice',
            '/snap/bin/libreoffice',
            'libreoffice',
            'soffice'
        ]
    
    for path in libreoffice_paths:
        try:
            result = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                capabilities['libreoffice'] = True
                break
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            continue
    
    return capabilities 