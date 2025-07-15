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
            # Windows: 优先使用 Microsoft Office，然后嵌入式转换器，最后 LibreOffice 和 pypandoc
            conversion_methods = [
                ("Microsoft Office", _try_microsoft_office_conversion),
                ("嵌入式转换器", _try_embedded_converter),
                ("LibreOffice", _try_libreoffice_conversion),
                ("pypandoc", _try_pypandoc_conversion)
            ]
        else:
            # macOS/Linux: 优先使用 LibreOffice，然后嵌入式转换器，最后 pypandoc
            conversion_methods = [
                ("LibreOffice", _try_libreoffice_conversion),
                ("嵌入式转换器", _try_embedded_converter),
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

def _find_word_executable() -> Optional[str]:
    """
    查找Microsoft Word可执行文件
    使用多种方法定位Word安装路径，包括注册表查询
    
    Returns:
        str: Word可执行文件路径，如果未找到则返回None
    """
    try:
        # 方法1: 通过注册表查找Office安装路径
        try:
            import winreg
            
            # 查找Office安装路径的注册表项
            registry_paths = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Office\ClickToRun\Configuration"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Office\16.0\Common\InstallRoot"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Office\15.0\Common\InstallRoot"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Office\14.0\Common\InstallRoot"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Office\ClickToRun\Configuration"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Office\16.0\Common\InstallRoot"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Office\15.0\Common\InstallRoot"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Office\14.0\Common\InstallRoot"),
            ]
            
            for hkey, reg_path in registry_paths:
                try:
                    with winreg.OpenKey(hkey, reg_path) as key:
                        if "ClickToRun" in reg_path:
                            # Office 365/2019+ 使用 ClickToRun
                            try:
                                install_path = winreg.QueryValueEx(key, "InstallationPath")[0]
                                word_path = os.path.join(install_path, "Office16", "WINWORD.EXE")
                                if os.path.exists(word_path):
                                    logger.info(f"Microsoft Office: 通过注册表找到 Word (ClickToRun): {word_path}")
                                    return word_path
                            except FileNotFoundError:
                                pass
                        else:
                            # 传统Office安装
                            try:
                                install_path = winreg.QueryValueEx(key, "Path")[0]
                                word_path = os.path.join(install_path, "WINWORD.EXE")
                                if os.path.exists(word_path):
                                    logger.info(f"Microsoft Office: 通过注册表找到 Word (传统安装): {word_path}")
                                    return word_path
                            except FileNotFoundError:
                                pass
                except (FileNotFoundError, OSError):
                    continue
                    
        except ImportError:
            logger.warning("Microsoft Office: 无法导入winreg模块，跳过注册表查找")
        
        # 方法2: 硬编码路径查找 (扩展版本)
        office_paths = [
            # Office 365 / 2019+ (ClickToRun)
            'C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office16\\WINWORD.EXE',
            
            # Office 2016 传统安装
            'C:\\Program Files\\Microsoft Office\\Office16\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office16\\WINWORD.EXE',
            
            # Office 2013
            'C:\\Program Files\\Microsoft Office\\root\\Office15\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office15\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office15\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office15\\WINWORD.EXE',
            
            # Office 2010
            'C:\\Program Files\\Microsoft Office\\root\\Office14\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\root\\Office14\\WINWORD.EXE',
            'C:\\Program Files\\Microsoft Office\\Office14\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office14\\WINWORD.EXE',
            
            # Office 2007
            'C:\\Program Files\\Microsoft Office\\Office12\\WINWORD.EXE',
            'C:\\Program Files (x86)\\Microsoft Office\\Office12\\WINWORD.EXE',
            
            # 通用路径
            'WINWORD.EXE',
            'winword.exe'
        ]
        
        for path in office_paths:
            try:
                if os.path.exists(path):
                    logger.info(f"Microsoft Office: 找到 Word 可执行文件 {path}")
                    return path
            except:
                continue
        
        # 方法3: 通过where命令查找
        try:
            result = subprocess.run(['where', 'WINWORD.EXE'], capture_output=True, text=True)
            if result.returncode == 0:
                word_path = result.stdout.strip().split('\n')[0]
                if os.path.exists(word_path):
                    logger.info(f"Microsoft Office: 通过where命令找到 Word: {word_path}")
                    return word_path
        except:
            pass
            
        return None
        
    except Exception as e:
        logger.warning(f"Microsoft Office: 查找Word可执行文件时出错 - {str(e)}")
        return None


def _create_and_execute_vbs_script(docx_path: str, pdf_path: str) -> bool:
    """
    创建并执行VBS脚本来转换文档
    改进的VBS脚本具有更好的错误处理和路径处理
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        import tempfile
        
        # 转换为绝对路径并处理路径中的特殊字符
        docx_path = os.path.abspath(docx_path)
        pdf_path = os.path.abspath(pdf_path)
        
        # 创建改进的VBS脚本
        vbs_script = '''
Dim objWord, objDoc, objError
Set objWord = Nothing
Set objDoc = Nothing

On Error Resume Next

' 创建Word应用程序对象
Set objWord = CreateObject("Word.Application")
If Err.Number <> 0 Then
    WScript.Echo "ERROR: 无法创建Word应用程序对象: " & Err.Description
    WScript.Quit 1
End If

' 设置Word应用程序属性
objWord.Visible = False
objWord.DisplayAlerts = False

' 打开文档
Set objDoc = objWord.Documents.Open("''' + docx_path + '''")
If Err.Number <> 0 Then
    WScript.Echo "ERROR: 无法打开文档: " & Err.Description
    objWord.Quit
    WScript.Quit 1
End If

' 保存为PDF格式 (wdFormatPDF = 17)
objDoc.SaveAs "''' + pdf_path + '''", 17
If Err.Number <> 0 Then
    WScript.Echo "ERROR: 无法保存为PDF: " & Err.Description
    objDoc.Close False
    objWord.Quit
    WScript.Quit 1
End If

' 清理资源
objDoc.Close False
objWord.Quit
Set objDoc = Nothing
Set objWord = Nothing

WScript.Echo "SUCCESS: 转换成功完成"
WScript.Quit 0
'''
        
        # 创建临时VBS文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.vbs', delete=False, encoding='utf-8') as f:
            f.write(vbs_script)
            vbs_file = f.name
        
        try:
            # 执行VBS脚本
            logger.info(f"Microsoft Office VBS: 开始转换 {docx_path} -> {pdf_path}")
            
            result = subprocess.run(['cscript', '//NoLogo', vbs_file], 
                                  capture_output=True, text=True, timeout=120)
            
            # 分析输出
            if result.returncode == 0:
                if "SUCCESS" in result.stdout:
                    if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                        logger.info(f"Microsoft Office VBS: 转换成功，文件大小: {os.path.getsize(pdf_path)} 字节")
                        return True
                    else:
                        logger.warning("Microsoft Office VBS: 脚本报告成功但输出文件为空或不存在")
                        return False
                else:
                    logger.warning(f"Microsoft Office VBS: 转换未确认成功 - {result.stdout}")
                    return False
            else:
                error_msg = result.stdout.strip() if result.stdout else result.stderr.strip()
                logger.warning(f"Microsoft Office VBS: 转换失败 - {error_msg}")
                return False
                
        finally:
            # 清理临时文件
            try:
                os.remove(vbs_file)
            except:
                pass
                
    except subprocess.TimeoutExpired:
        logger.warning("Microsoft Office VBS: 转换超时")
        return False
    except Exception as e:
        logger.warning(f"Microsoft Office VBS: 转换失败 - {str(e)}")
        return False


def _try_office_com_conversion(docx_path: str, pdf_path: str) -> bool:
    """
    使用 COM 接口直接调用 Microsoft Word 进行转换
    这是最可靠的方法，不依赖可执行文件路径
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        # 尝试导入win32com
        try:
            import win32com.client
            import pythoncom
        except ImportError:
            logger.warning("Microsoft Office COM: 需要安装 pywin32 包 (pip install pywin32)")
            return False
        
        # 删除已存在的输出文件
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        
        # 转换为绝对路径
        docx_path = os.path.abspath(docx_path)
        pdf_path = os.path.abspath(pdf_path)
        
        logger.info(f"Microsoft Office COM: 开始转换 {docx_path} -> {pdf_path}")
        
        # 初始化COM
        pythoncom.CoInitialize()
        
        try:
            # 创建Word应用程序对象
            word_app = win32com.client.Dispatch("Word.Application")
            word_app.Visible = False
            word_app.DisplayAlerts = False
            
            try:
                # 打开文档
                doc = word_app.Documents.Open(docx_path)
                
                # 保存为PDF (wdFormatPDF = 17)
                doc.SaveAs(pdf_path, FileFormat=17)
                
                # 关闭文档
                doc.Close(SaveChanges=False)
                
                # 检查输出文件
                if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
                    logger.info(f"Microsoft Office COM: 转换成功，文件大小: {os.path.getsize(pdf_path)} 字节")
                    return True
                else:
                    logger.warning("Microsoft Office COM: 转换完成但输出文件为空或不存在")
                    return False
                    
            finally:
                # 确保关闭Word应用程序
                try:
                    word_app.Quit()
                except:
                    pass
                    
        finally:
            # 清理COM
            pythoncom.CoUninitialize()
            
    except Exception as e:
        logger.warning(f"Microsoft Office COM: 转换失败 - {str(e)}")
        return False


def _try_embedded_converter(docx_path: str, pdf_path: str) -> bool:
    """
    使用嵌入式转换器进行转换
    这是一个可以打包的转换解决方案，不依赖外部软件
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        # 方法1: 使用python-docx + reportlab直接转换
        try:
            return _convert_with_reportlab(docx_path, pdf_path)
        except Exception as e:
            logger.warning(f"嵌入式转换器 (reportlab): 转换失败 - {str(e)}")
        
        # 方法2: 使用docx2pdf（如果可用）
        try:
            return _convert_with_docx2pdf(docx_path, pdf_path)
        except Exception as e:
            logger.warning(f"嵌入式转换器 (docx2pdf): 转换失败 - {str(e)}")
        
        # 方法3: 使用python-docx + weasyprint
        try:
            return _convert_with_weasyprint(docx_path, pdf_path)
        except Exception as e:
            logger.warning(f"嵌入式转换器 (weasyprint): 转换失败 - {str(e)}")
        
        return False
        
    except Exception as e:
        logger.warning(f"嵌入式转换器: 转换失败 - {str(e)}")
        return False


def _convert_with_reportlab(docx_path: str, pdf_path: str) -> bool:
    """
    使用 python-docx + reportlab 进行转换
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        from docx import Document
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.lib import colors
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        import io
        
        logger.info(f"嵌入式转换器 (reportlab): 开始转换 {docx_path} -> {pdf_path}")
        
        # 加载docx文档
        doc = Document(docx_path)
        
        # 创建PDF文档
        pdf_doc = SimpleDocTemplate(pdf_path, pagesize=A4)
        
        # 获取样式
        styles = getSampleStyleSheet()
        
        # 尝试注册中文字体
        try:
            # 在Windows上尝试使用系统字体
            if platform.system() == 'Windows':
                font_paths = [
                    'C:/Windows/Fonts/simhei.ttf',  # 黑体
                    'C:/Windows/Fonts/simsun.ttc',  # 宋体
                    'C:/Windows/Fonts/msyh.ttc',    # 微软雅黑
                ]
                for font_path in font_paths:
                    if os.path.exists(font_path):
                        pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                        break
                        
            # 创建支持中文的样式
            chinese_style = ParagraphStyle(
                'ChineseStyle',
                parent=styles['Normal'],
                fontName='ChineseFont' if 'ChineseFont' in [f.fontName for f in pdfmetrics.getRegisteredFontNames()] else 'Helvetica',
                fontSize=12,
                spaceAfter=12,
            )
        except:
            chinese_style = styles['Normal']
        
        # 构建内容
        story = []
        
        # 处理段落
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                try:
                    p = Paragraph(paragraph.text, chinese_style)
                    story.append(p)
                    story.append(Spacer(1, 12))
                except:
                    # 如果中文处理失败，使用简化方式
                    p = Paragraph(paragraph.text.encode('utf-8', errors='ignore').decode('utf-8'), styles['Normal'])
                    story.append(p)
                    story.append(Spacer(1, 12))
        
        # 处理表格
        for table in doc.tables:
            try:
                table_data = []
                for row in table.rows:
                    row_data = []
                    for cell in row.cells:
                        row_data.append(cell.text)
                    table_data.append(row_data)
                
                if table_data:
                    t = Table(table_data)
                    t.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, 0), 14),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black)
                    ]))
                    story.append(t)
                    story.append(Spacer(1, 12))
            except:
                pass
        
        # 如果没有内容，添加默认内容
        if not story:
            story.append(Paragraph("文档转换完成", styles['Normal']))
        
        # 构建PDF
        pdf_doc.build(story)
        
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            logger.info(f"嵌入式转换器 (reportlab): 转换成功，文件大小: {os.path.getsize(pdf_path)} 字节")
            return True
        else:
            logger.warning("嵌入式转换器 (reportlab): 转换完成但输出文件为空或不存在")
            return False
            
    except ImportError:
        logger.warning("嵌入式转换器 (reportlab): 缺少必要的库 (python-docx, reportlab)")
        return False
    except Exception as e:
        logger.warning(f"嵌入式转换器 (reportlab): 转换失败 - {str(e)}")
        return False


def _convert_with_docx2pdf(docx_path: str, pdf_path: str) -> bool:
    """
    使用 docx2pdf 进行转换
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        from docx2pdf import convert
        
        logger.info(f"嵌入式转换器 (docx2pdf): 开始转换 {docx_path} -> {pdf_path}")
        
        # 删除已存在的输出文件
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        
        # 执行转换
        convert(docx_path, pdf_path)
        
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            logger.info(f"嵌入式转换器 (docx2pdf): 转换成功，文件大小: {os.path.getsize(pdf_path)} 字节")
            return True
        else:
            logger.warning("嵌入式转换器 (docx2pdf): 转换完成但输出文件为空或不存在")
            return False
            
    except ImportError:
        logger.warning("嵌入式转换器 (docx2pdf): docx2pdf 库未安装")
        return False
    except Exception as e:
        logger.warning(f"嵌入式转换器 (docx2pdf): 转换失败 - {str(e)}")
        return False


def _convert_with_weasyprint(docx_path: str, pdf_path: str) -> bool:
    """
    使用 python-docx + weasyprint 进行转换
    
    Args:
        docx_path (str): 输入的 docx 文件路径
        pdf_path (str): 输出的 pdf 文件路径
        
    Returns:
        bool: 是否成功转换
    """
    try:
        from docx import Document
        import weasyprint
        
        logger.info(f"嵌入式转换器 (weasyprint): 开始转换 {docx_path} -> {pdf_path}")
        
        # 加载docx文档
        doc = Document(docx_path)
        
        # 构建HTML内容
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body { font-family: Arial, sans-serif; margin: 1in; }
                p { margin-bottom: 12px; }
                table { border-collapse: collapse; width: 100%; margin-bottom: 12px; }
                th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
                th { background-color: #f2f2f2; }
            </style>
        </head>
        <body>
        """
        
        # 添加段落
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                html_content += f"<p>{paragraph.text}</p>\n"
        
        # 添加表格
        for table in doc.tables:
            html_content += "<table>\n"
            for i, row in enumerate(table.rows):
                html_content += "<tr>\n"
                for cell in row.cells:
                    tag = "th" if i == 0 else "td"
                    html_content += f"<{tag}>{cell.text}</{tag}>\n"
                html_content += "</tr>\n"
            html_content += "</table>\n"
        
        html_content += "</body></html>"
        
        # 转换为PDF
        html_doc = weasyprint.HTML(string=html_content)
        html_doc.write_pdf(pdf_path)
        
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            logger.info(f"嵌入式转换器 (weasyprint): 转换成功，文件大小: {os.path.getsize(pdf_path)} 字节")
            return True
        else:
            logger.warning("嵌入式转换器 (weasyprint): 转换完成但输出文件为空或不存在")
            return False
            
    except ImportError:
        logger.warning("嵌入式转换器 (weasyprint): 缺少必要的库 (python-docx, weasyprint)")
        return False
    except Exception as e:
        logger.warning(f"嵌入式转换器 (weasyprint): 转换失败 - {str(e)}")
        return False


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
        
        # 首先尝试使用COM接口进行转换
        try:
            return _try_office_com_conversion(docx_path, pdf_path)
        except Exception as com_error:
            logger.warning(f"Microsoft Office COM: 转换失败 - {com_error}")
        
        # 如果COM失败，尝试查找Word可执行文件
        word_path = _find_word_executable()
        
        if not word_path:
            logger.warning("Microsoft Office: 未安装或无法找到 Microsoft Word")
            return False
        
        # 删除已存在的输出文件
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
        
        # 创建改进的VBS脚本来执行转换
        return _create_and_execute_vbs_script(docx_path, pdf_path)
                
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
        # 首先检查COM接口是否可用
        try:
            import win32com.client
            import pythoncom
            pythoncom.CoInitialize()
            try:
                word_app = win32com.client.Dispatch("Word.Application")
                word_app.Quit()
                capabilities['microsoft_office'] = True
                logger.info("Microsoft Office: COM接口可用")
            except:
                # COM失败，尝试查找可执行文件
                word_path = _find_word_executable()
                if word_path:
                    capabilities['microsoft_office'] = True
                    logger.info(f"Microsoft Office: 找到可执行文件 {word_path}")
            finally:
                pythoncom.CoUninitialize()
        except ImportError:
            # 没有pywin32，只能通过可执行文件检查
            word_path = _find_word_executable()
            if word_path:
                capabilities['microsoft_office'] = True
                logger.info(f"Microsoft Office: 找到可执行文件 {word_path} (建议安装pywin32以获得更好的支持)")
        except:
            pass
    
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