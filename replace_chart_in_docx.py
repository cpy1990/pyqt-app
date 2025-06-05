"""
Replace the chart image in the Word document with the generated PONA chart.
"""
import os
from docx import Document
from docx.shared import Inches
import shutil

def replace_chart_in_docx(docx_path, new_chart_path, output_path=None):
    """
    Replace the chart image in a Word document with a new chart.
    
    Args:
        docx_path: Path to the original Word document
        new_chart_path: Path to the new chart image
        output_path: Path for the output document (if None, overwrites original)
    """
    
    if not os.path.exists(docx_path):
        print(f"错误: Word文档不存在: {docx_path}")
        return False
    
    if not os.path.exists(new_chart_path):
        print(f"错误: 图表文件不存在: {new_chart_path}")
        return False
    
    try:
        # Load the document
        print(f"正在加载Word文档: {docx_path}")
        doc = Document(docx_path)
        
        replaced_count = 0
        
        # Method 1: Look for images in paragraphs
        print("正在查找段落中的图片...")
        for i, paragraph in enumerate(doc.paragraphs):
            for run in paragraph.runs:
                # Check for embedded images using different methods
                if (hasattr(run, '_element') and 
                    (run._element.xpath('.//a:blip') or 
                     run._element.xpath('.//pic:pic') or
                     run._element.xpath('.//w:drawing'))):
                    print(f"在段落 {i} 中找到图片，正在替换...")
                    # Clear the run and add new image
                    run.clear()
                    run.add_picture(new_chart_path, width=Inches(6.5))
                    replaced_count += 1
                    print(f"成功替换第 {replaced_count} 个图片")
                    break
        
        # Method 2: Look for images in tables
        print("正在查找表格中的图片...")
        for table_idx, table in enumerate(doc.tables):
            for row_idx, row in enumerate(table.rows):
                for cell_idx, cell in enumerate(row.cells):
                    for para_idx, paragraph in enumerate(cell.paragraphs):
                        for run in paragraph.runs:
                            if (hasattr(run, '_element') and 
                                (run._element.xpath('.//a:blip') or 
                                 run._element.xpath('.//pic:pic') or
                                 run._element.xpath('.//w:drawing'))):
                                print(f"在表格 {table_idx} 行 {row_idx} 列 {cell_idx} 段落 {para_idx} 中找到图片，正在替换...")
                                run.clear()
                                run.add_picture(new_chart_path, width=Inches(6.0))
                                replaced_count += 1
                                print(f"成功替换第 {replaced_count} 个图片")
                                break
        
        # Method 3: Look for paragraphs containing chart-related keywords and add image nearby
        if replaced_count == 0:
            print("未找到现有图片，查找图表相关文本...")
            chart_keywords = ['图', 'chart', '色谱', '峰', '柱状图', '色谱峰', '峰柱状图']
            
            for i, paragraph in enumerate(doc.paragraphs):
                para_text = paragraph.text.lower()
                if any(keyword in para_text for keyword in chart_keywords):
                    print(f"在段落 {i} 找到图表相关文本: '{paragraph.text[:50]}...'")
                    # Add image after this paragraph
                    if i + 1 < len(doc.paragraphs):
                        # Insert in next paragraph if it's empty
                        next_para = doc.paragraphs[i + 1]
                        if not next_para.text.strip():
                            run = next_para.runs[0] if next_para.runs else next_para.add_run()
                            run.add_picture(new_chart_path, width=Inches(6.5))
                            replaced_count += 1
                            print(f"在段落 {i+1} 添加了图片")
                            break
                    
                    # If no suitable next paragraph, create a new one
                    if replaced_count == 0:
                        # This is more complex with python-docx, so we'll add at the end
                        new_paragraph = doc.add_paragraph()
                        new_paragraph.add_run().add_text("更新的PONA分析色谱峰柱状图：")
                        new_paragraph = doc.add_paragraph()
                        new_run = new_paragraph.add_run()
                        new_run.add_picture(new_chart_path, width=Inches(6.5))
                        replaced_count += 1
                        print(f"在文档末尾添加了图片")
                        break
        
        # Method 4: If still no images found, add at the end
        if replaced_count == 0:
            print("未找到现有图片或相关文本，将在文档末尾添加新图表...")
            new_paragraph = doc.add_paragraph()
            new_paragraph.add_run().add_text("更新的PONA分析色谱峰柱状图：")
            new_paragraph = doc.add_paragraph()
            new_run = new_paragraph.add_run()
            new_run.add_picture(new_chart_path, width=Inches(6.5))
            replaced_count += 1
        
        # Save the document
        if output_path is None:
            output_path = docx_path
        
        print(f"正在保存文档到: {output_path}")
        doc.save(output_path)
        
        print(f"成功处理了 {replaced_count} 个图片")
        return True
        
    except Exception as e:
        print(f"处理Word文档时出错: {e}")
        import traceback
        traceback.print_exc()
        return False

def backup_original_docx(docx_path):
    """Create a backup of the original document."""
    backup_path = docx_path.replace('.docx', '_backup.docx')
    if not os.path.exists(backup_path):
        shutil.copy2(docx_path, backup_path)
        print(f"已创建备份文件: {backup_path}")
    return backup_path

if __name__ == "__main__":
    # Paths
    docx_file = "resources/PONA 分析报告-单体分析报告.docx"
    chart_file = "retention_time_pona_chart.png"
    
    print("正在替换Word文档中的图表...")
    
    # Create backup
    backup_path = backup_original_docx(docx_file)
    
    # Replace the chart
    success = replace_chart_in_docx(docx_file, chart_file)
    
    if success:
        print("图表替换完成！")
        print(f"原始文档已备份为: {backup_path}")
        print(f"更新后的文档: {docx_file}")
    else:
        print("图表替换失败") 