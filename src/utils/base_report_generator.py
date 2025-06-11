"""
PONA分析报告生成器基类

该模块包含所有报告生成器的公共功能：
1. 样品基本信息获取和填充逻辑
2. 色谱峰柱状图生成和插入逻辑
3. 通用的文档处理方法

所有具体的报告生成器都应该继承此基类
"""

import os
import pandas as pd
from datetime import datetime
from PyQt5.QtCore import QObject, pyqtSignal
from .logger import get_logger
import docx
from docx.shared import Pt, Inches
import tempfile

logger = get_logger(__name__)


class BaseReportGenerator(QObject):
    """报告生成器基类"""

    # 信号定义
    progress_updated = pyqtSignal(int, str)  # 进度更新信号 (百分比, 状态信息)
    report_completed = pyqtSignal(object)  # 报告完成信号 (文件路径)
    error_occurred = pyqtSignal(str)  # 错误信号 (错误信息)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_sample_id = None
        self.analysis_results = None
        self.standard_library_data = None
        self.original_results_data = None  # 保存原始数据的引用
        self.data_processor = None  # 数据处理器引用
        
        # 共享资源
        self._shared_chart_path = None  # 共享的图表路径（由协调器设置）

    def set_current_sample_id(self, sample_id):
        """设置当前样品ID"""
        self.current_sample_id = sample_id
        logger.info(f"设置当前样品ID: {sample_id}")

    def set_analysis_data(self, analysis_results, standard_library_data=None):
        """设置分析数据"""
        self.analysis_results = analysis_results
        self.standard_library_data = standard_library_data
        
        # 保存原始数据的副本，用于获取碳氢含量等原始值
        if analysis_results is not None:
            self.original_results_data = analysis_results.copy()
        else:
            self.original_results_data = None
            
        logger.info(f"设置分析数据，共 {len(analysis_results)} 行数据")

    def set_data_processor(self, data_processor):
        """
        设置数据处理器
        
        Args:
            data_processor (PONADataProcessor): 数据处理器实例
        """
        self.data_processor = data_processor
        
        # 从数据处理器获取数据
        if data_processor:
            self.original_results_data = data_processor.get_original_results()
            self.analysis_results = data_processor.get_processed_results()
            self.standard_library_data = data_processor.get_standard_library_data()
            logger.info(f"从数据处理器设置分析数据，原始数据 {len(self.original_results_data) if self.original_results_data is not None else 0} 行，"
                       f"处理后数据 {len(self.analysis_results) if self.analysis_results is not None else 0} 行")

    def _get_sample_info(self):
        """从当前分析环境中获取样品信息（公共逻辑）"""
        sample_info = {
            "样品名称": "",
            "样品类型": "",
            "送样单位": "",
            "送样人": "",
            "接收日期": "",
            "进样时间": "",
            "进样日期": "",
            "数据文件": "",
            "分析仪器": "",
            "检测器": "",
            "测试方法": "",
            "载气": "",
            "进样量": "",
            "甲烷出峰时间": "",
            "色谱柱": "",
            "色谱处理软件": "",
            "分析员": "",
            "审核人": "",
            "批准人": "",
            "分析日期": ""
        }

        try:
            if self.current_sample_id is not None:
                from src.models.sample_data import SampleData
                sample_data_mgr = SampleData()
                sample = sample_data_mgr.get_sample(self.current_sample_id)

                if sample:
                    # 处理导入日期字段
                    import_date = str(sample.get("import_date", "")).strip()
                    receive_date = str(sample.get("receive_date", "")).strip()
                    injection_date = str(sample.get("injection_date", "")).strip()
                    injection_time = str(sample.get("injection_time", "")).strip()
                    analysis_date = str(sample.get("analysis_date", "")).strip()
                    
                    if not receive_date and import_date:
                        receive_date = import_date.split(" ")[0] if " " in import_date else import_date
                    if not injection_date and import_date:
                        injection_date = import_date.split(" ")[0] if " " in import_date else import_date
                    if not injection_time and import_date:
                        injection_time = import_date.split(" ")[1] if " " in import_date else ""
                    if not analysis_date:
                        analysis_date = datetime.now().strftime("%Y/%m/%d")

                    data_file = str(sample.get("data_file", "")).strip()
                    if not data_file:
                        file_path = str(sample.get("file_path", "")).strip()
                        if file_path:
                            data_file = os.path.basename(file_path)

                    sample_info.update({
                        "样品名称": str(sample.get("name", "")).strip(),
                        "样品类型": str(sample.get("sample_type", "")).strip(),
                        "送样单位": str(sample.get("submitting_unit", "")).strip(),
                        "送样人": str(sample.get("submitter", "")).strip(),
                        "接收日期": receive_date,
                        "进样日期": injection_date,
                        "进样时间": injection_time,
                        "数据文件": data_file,
                        "分析仪器": str(sample.get("instrument", "")).strip(),
                        "检测器": str(sample.get("detector", "")).strip(),
                        "测试方法": str(sample.get("test_method", "")).strip(),
                        "载气": str(sample.get("carrier_gas", "")).strip(),
                        "进样量": str(sample.get("injection_volume", "")).strip(),
                        "甲烷出峰时间": str(sample.get("methane_time", "")).strip(),
                        "色谱柱": str(sample.get("column", "")).strip(),
                        "色谱处理软件": str(sample.get("chroma_software", "")).strip(),
                        "分析员": str(sample.get("analyst", "")).strip(),
                        "审核人": str(sample.get("reviewer", "")).strip(),
                        "批准人": str(sample.get("approver", "")).strip(),
                        "分析日期": analysis_date
                    })
                    
                    return sample_info
        except Exception as e:
            logger.error(f"获取样品信息失败: {str(e)}")

        return sample_info

    def _populate_sample_info_table(self, table, sample_info):
        """填充样品基本信息表格（公共逻辑）"""
        try:
            field_mapping = {
                "样品名称": "样品名称",
                "样品类型": "样品类型",
                "接收日期": "接收日期",
                "送样人": "送样人",
                "送样单位": "送样单位",
                "进样日期": "进样日期",
                "进样时间": "进样时间",
                "数据文件": "数据文件",
                "分析仪器": "分析仪器",
                "测试方法": "测试方法",
                "进样量": "进样量",
                "色谱柱": "色谱柱",
                "检测器": "检测器",
                "载气": "载气",
                "甲烷出峰时间": "甲烷出峰时间",
                "色谱处理软件": "色谱处理软件",
                "分析员": "分析员",
                "审核人": "审核人",
                "批准人": "批准人",
                "分析日期": "分析日期"
            }

            for row in table.rows:
                for i, cell in enumerate(row.cells):
                    cell_text = cell.text.strip()
                    for field_name, table_field in field_mapping.items():
                        if table_field in cell_text:
                            info_value = str(sample_info.get(field_name, "")).strip()
                            if info_value and i + 1 < len(row.cells):
                                target_cell = row.cells[i + 1]
                                for paragraph in target_cell.paragraphs:
                                    paragraph.clear()
                                target_cell.paragraphs[0].add_run(info_value)
                                logger.info(f"填充样品信息: {table_field} -> '{info_value}'")

            logger.info("样品基本信息表格填充完成")
        except Exception as e:
            logger.error(f"填充样品信息表格失败: {str(e)}")

    def _safe_float(self, value, default=0.0):
        """安全转换为浮点数（公共逻辑）"""
        try:
            if pd.isna(value) or value == '' or value is None:
                return default
            return float(str(value).strip())
        except (ValueError, TypeError):
            return default

    def _get_valid_rows_with_library_data(self, enriched_data):
        """
        获取有标准库数据的有效行索引
        
        Args:
            enriched_data: DataFrame，包含分析结果
            
        Returns:
            list: 有效行的索引列表
        """
        try:
            valid_rows = []
            
            for idx, row in enriched_data.iterrows():
                # 检查关键字段是否有有效值
                molecular_weight = self._safe_float(row.get('分子量  （四位小数）', 0))
                carbon_count = self._safe_float(row.get('碳数', 0))
                hydrogen_count = self._safe_float(row.get('氢数', 0))
                
                # 至少有一个关键参数大于0，认为是有效行
                if molecular_weight > 0 or carbon_count > 0 or hydrogen_count > 0:
                    valid_rows.append(idx)
            
            logger.info(f"找到 {len(valid_rows)} 行有效的标准库数据")
            return valid_rows
            
        except Exception as e:
            logger.error(f"获取有效行失败: {str(e)}")
            return []

    def _generate_pona_chart(self, output_dir=None):
        """生成PONA分类柱状图（公共逻辑）- 支持共享图表"""
        try:
            # 如果有共享图表路径，直接使用
            if self._shared_chart_path and os.path.exists(self._shared_chart_path):
                logger.info(f"🔗 使用共享图表: {self._shared_chart_path}")
                return self._shared_chart_path
            
            logger.info("开始生成PONA分类柱状图")

            if self.analysis_results is None or len(self.analysis_results) == 0:
                logger.warning("没有分析结果数据，无法生成图表")
                return None

            # 智能检测列名
            retention_time_col = None
            peak_area_col = None
            category_col = None

            for col in self.analysis_results.columns:
                col_lower = str(col).lower()
                if any(keyword in col_lower for keyword in ['保留时间', 'retention', 'time', 'rt']):
                    retention_time_col = col
                    break

            for col in self.analysis_results.columns:
                col_lower = str(col).lower()
                if any(keyword in col_lower for keyword in ['峰面积', 'peak', 'area', 'signal']):
                    peak_area_col = col
                    break

            for col in self.analysis_results.columns:
                if '物质类别（一级分类）' in str(col) or '物质类别' in str(col):
                    category_col = col
                    break

            if not retention_time_col or not peak_area_col:
                logger.error("未找到必需的保留时间或峰面积列")
                return None

            # 准备图表数据
            chart_data = []
            for idx, row in self.analysis_results.iterrows():
                retention_time = self._safe_float(row.get(retention_time_col, 0))
                peak_area = self._safe_float(row.get(peak_area_col, 0))
                category = str(row.get(category_col, '')).strip() if category_col else '未知'

                if retention_time > 0 and peak_area > 0:
                    chart_data.append({
                        'retention_time': retention_time,
                        'peak_area': peak_area,
                        'category': category if category and category != 'nan' else '未知'
                    })

            if len(chart_data) == 0:
                logger.warning("没有有效的图表数据点")
                return None

            if output_dir is None:
                output_dir = "resources"
            
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            chart_filename = f"pona_chart_{timestamp}.png"
            chart_path = os.path.join(output_dir, chart_filename)
            
            success = self._create_pona_chart(chart_data, chart_path, retention_time_col, peak_area_col)
            
            if success and os.path.exists(chart_path):
                logger.info(f"PONA图表生成成功: {chart_path}")
                return chart_path
            else:
                logger.error("图表生成失败")
                return None

        except Exception as e:
            logger.error(f"生成PONA图表时发生错误: {str(e)}")
            return None

    def _generate_composition_distribution_chart(self, output_dir=None):
        """生成族组成条形分布图（基于碳数分布的PONA分类图）"""
        try:
            logger.info("开始生成族组成条形分布图")

            if self.analysis_results is None or len(self.analysis_results) == 0:
                logger.warning("没有分析结果数据，无法生成族组成条形分布图")
                return None

            # 计算碳数分布数据（基于二级分类）
            carbon_distribution_stats = self._calculate_carbon_distribution_by_secondary_category()
            
            if not carbon_distribution_stats:
                logger.warning("没有碳数分布数据，无法生成族组成条形分布图")
                return None

            # 设置中文字体
            import matplotlib.pyplot as plt
            import matplotlib.font_manager as fm
            import platform
            
            system = platform.system()
            if system == "Darwin":  # macOS
                chinese_fonts = ['PingFang SC', 'Hiragino Sans GB', 'STHeiti', 'Arial Unicode MS']
            elif system == "Windows":
                chinese_fonts = ['SimHei', 'Microsoft YaHei', 'SimSun']
            else:  # Linux
                chinese_fonts = ['WenQuanYi Micro Hei', 'DejaVu Sans']
            
            # 查找可用字体
            available_font = None
            for font_name in chinese_fonts:
                try:
                    font_files = fm.findSystemFonts()
                    for font_file in font_files:
                        try:
                            font_prop = fm.FontProperties(fname=font_file)
                            if font_name.lower() in font_prop.get_name().lower():
                                available_font = font_name
                                break
                        except:
                            continue
                    if available_font:
                        break
                except:
                    continue
            
            if not available_font:
                available_font = 'Arial Unicode MS' if system == "Darwin" else 'DejaVu Sans'
            
            plt.rcParams['font.sans-serif'] = [available_font, 'Arial', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            plt.rcParams['font.size'] = 10

            # 准备数据
            carbon_numbers = list(range(2, 16))  # C2-C15
            categories = ['nP', 'iP', 'O', 'N', 'A']
            
            # 定义颜色
            colors = {
                'nP': '#2E8B57',    # 深绿色 (正构烷烃)
                'iP': '#90EE90',    # 浅绿色 (异构烷烃)
                'O': '#FFD700',     # 黄色 (烯烃)
                'N': '#4169E1',     # 蓝色 (环烷烃)
                'A': '#DC143C'      # 红色 (芳烃)
            }
            
            # 组织数据
            data = {category: [] for category in categories}
            for carbon_num in carbon_numbers:
                stats = carbon_distribution_stats.get(carbon_num, {})
                for category in categories:
                    data[category].append(stats.get(category, 0.0))
            
            # 创建图表
            fig, ax = plt.subplots(figsize=(14, 8))
            
            # 设置柱子宽度和位置
            bar_width = 0.15
            x_positions = range(len(carbon_numbers))
            
            # 绘制每个类别的柱子
            for i, category in enumerate(categories):
                x_offset = [x + (i - 2) * bar_width for x in x_positions]
                bars = ax.bar(x_offset, data[category], bar_width, 
                             color=colors[category], label=category, alpha=0.8)
                
                # 在柱子上方添加数值标签（只显示大于0.5的值）
                for j, (x, value) in enumerate(zip(x_offset, data[category])):
                    if value > 0.5:  # 只标注大于0.5%的值
                        ax.text(x, value + max(max(data[cat]) for cat in categories) * 0.01, f'{value:.1f}', 
                               ha='center', va='bottom', fontsize=8)

            # 设置标题和标签
            ax.set_title('族组成条形分布图', fontsize=16, fontweight='bold', pad=20)
            ax.set_xlabel('碳数', fontsize=14, fontweight='bold')
            ax.set_ylabel('含量(m%)', fontsize=14, fontweight='bold')
            
            # 设置x轴标签
            ax.set_xticks(x_positions)
            ax.set_xticklabels([str(i) for i in carbon_numbers])
            
            # 设置y轴范围，确保显示所有数据
            max_value = max(max(data[cat]) for cat in categories) if any(data[cat] for cat in categories) else 1
            if max_value > 0:
                ax.set_ylim(0, max_value * 1.15)
            
            # 添加网格
            ax.grid(True, alpha=0.3, linestyle='--')
            ax.set_axisbelow(True)
            
            # 添加图例
            legend_labels = {
                'nP': '正构烷烃',
                'iP': '异构烷烃', 
                'O': '烯烃',
                'N': '环烷烃',
                'A': '芳烃'
            }
            handles = [plt.Rectangle((0,0),1,1, facecolor=colors[cat], alpha=0.8) for cat in categories]
            labels = [legend_labels[cat] for cat in categories]
            ax.legend(handles, labels, loc='upper right', fontsize=10)
            
            # 调整布局
            plt.tight_layout()

            # 生成输出文件名
            if output_dir is None:
                output_dir = "resources"
            
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            chart_filename = f"composition_distribution_{timestamp}.png"
            chart_path = os.path.join(output_dir, chart_filename)
            
            # 保存图表
            plt.savefig(chart_path, dpi=300, bbox_inches='tight', 
                       facecolor='white', edgecolor='none')
            plt.close()
            
            logger.info(f"族组成条形分布图已保存到: {chart_path}")
            logger.info(f"族组成条形分布图生成成功: {chart_path}")
            
            return chart_path

        except Exception as e:
            logger.error(f"生成族组成条形分布图失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return None

    def _create_pona_chart(self, chart_data, output_path, retention_time_col, peak_area_col):
        """创建PONA分类柱状图（公共逻辑）"""
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            import platform

            def setup_chinese_font():
                system = platform.system()
                if system == "Darwin":
                    chinese_fonts = ['PingFang SC', 'Hiragino Sans GB', 'STHeiti', 'Arial Unicode MS']
                elif system == "Windows":
                    chinese_fonts = ['SimHei', 'Microsoft YaHei', 'SimSun']
                else:
                    chinese_fonts = ['WenQuanYi Micro Hei', 'DejaVu Sans']

                available_font = 'Arial Unicode MS' if system == "Darwin" else 'DejaVu Sans'
                plt.rcParams['font.sans-serif'] = [available_font] + ['Arial', 'DejaVu Sans']
                plt.rcParams['axes.unicode_minus'] = False
                plt.rcParams['font.size'] = 12
                return available_font

            def get_pona_classification(category):
                if not category or category == '未知':
                    return 'Other'
                category_str = str(category).strip()
                if category_str in ['正构烷烃', '异构烷烃', '链烷烃', '石蜡烷']:
                    return 'P'
                elif category_str in ['链烯烃', '环烯烃', '烯烃']:
                    return 'O'
                elif category_str in ['环烷烃']:
                    return 'N'
                elif category_str in ['烷基苯', '一环芳烃', '多环芳烃', '芳烃']:
                    return 'A'
                else:
                    return 'Other'

            def get_pona_color(pona_type):
                color_map = {
                    'P': '#2E8B57',
                    'O': '#FFD700',
                    'N': '#4169E1',
                    'A': '#DC143C',
                    'Other': '#2F2F2F'
                }
                return color_map.get(pona_type, '#2F2F2F')

            font_name = setup_chinese_font()

            df = pd.DataFrame(chart_data)
            df['pona_type'] = df['category'].apply(get_pona_classification)
            df['color'] = df['pona_type'].apply(get_pona_color)

            plt.figure(figsize=(16, 8))
            ax = plt.subplot(111)

            bars = ax.bar(df['retention_time'], df['peak_area'],
                          color=df['color'], width=0.2, alpha=0.8)

            ax.set_xlabel(f'{retention_time_col}', fontsize=14, fontweight='bold')
            ax.set_ylabel(f'{peak_area_col}', fontsize=14, fontweight='bold')
            ax.set_title('色谱峰状图 - PONA分析结果',
                         fontsize=16, fontweight='bold', pad=20)

            ax.grid(True, alpha=0.3, linestyle='--')
            ax.set_axisbelow(True)

            plt.tight_layout()

            plt.savefig(output_path, dpi=300, bbox_inches='tight',
                        facecolor='white', edgecolor='none')

            plt.close()

            logger.info(f"图表已保存到: {output_path}")
            return True

        except Exception as e:
            logger.error(f"创建图表时发生错误: {str(e)}")
            return False

    def _insert_chart_into_document(self, doc, chart_path):
        """将图表插入到Word文档中（公共逻辑）"""
        try:
            logger.info(f"正在将图表插入文档: {chart_path}")

            if not os.path.exists(chart_path):
                logger.error(f"图表文件不存在: {chart_path}")
                return

            chart_inserted = False

            # 方法1: 查找特定的占位符
            placeholder_patterns = [
                "#色谱柱图片占位符#",
                "#族组成条形分布图#",
                "#PONA分类图表#",
                "#图表占位符#"
            ]
            
            for paragraph in doc.paragraphs:
                for pattern in placeholder_patterns:
                    if pattern in paragraph.text:
                        logger.info(f"找到图片占位符: {pattern}")
                        paragraph.clear()
                        run = paragraph.add_run()
                        run.add_picture(chart_path, width=Inches(6.5))
                        paragraph.alignment = 1
                        logger.info("图表已成功替换占位符")
                        chart_inserted = True
                        break
                if chart_inserted:
                    break

            # 方法2: 查找包含图片关键词的段落
            if not chart_inserted:
                for paragraph in doc.paragraphs:
                    paragraph_text = paragraph.text.strip().lower()
                    if any(keyword in paragraph_text for keyword in
                           ['图', '图表', '图片', 'chart', 'figure', '分布图', '柱状图', '峰状图']):
                        paragraph.clear()
                        run = paragraph.add_run()
                        run.add_picture(chart_path, width=Inches(6.5))
                        paragraph.alignment = 1
                        logger.info(f"图表已插入到包含关键词的段落中: '{paragraph_text}'")
                        chart_inserted = True
                        break

            # 方法3: 在文档末尾添加图表
            if not chart_inserted:
                chart_title_paragraph = doc.add_paragraph()
                chart_title_run = chart_title_paragraph.add_run("图1 色谱峰状图")
                chart_title_run.font.size = Pt(14)
                chart_title_run.font.bold = True
                chart_title_paragraph.alignment = 1

                chart_paragraph = doc.add_paragraph()
                chart_run = chart_paragraph.add_run()
                chart_run.add_picture(chart_path, width=Inches(6.5))
                chart_paragraph.alignment = 1

                logger.info("图表已添加到文档末尾")
                chart_inserted = True

            if chart_inserted:
                logger.info("图表插入成功")
            else:
                logger.warning("图表插入失败")

        except Exception as e:
            logger.error(f"插入图表到文档时发生错误: {str(e)}")

    def _populate_signature_table(self, table, sample_info):
        """填充报告签发信息表格（公共逻辑）"""
        try:
            logger.info("开始填充报告签发信息表格")
            
            current_date = datetime.now().strftime("%Y/%m/%d")
            
            signature_fields = {
                "分析员": sample_info.get("分析员", ""),
                "审核人": sample_info.get("审核人", ""), 
                "批准人": sample_info.get("批准人", ""),
                "分析日期": sample_info.get("分析日期", current_date)
            }
            
            for i, row in enumerate(table.rows):
                for j, cell in enumerate(row.cells):
                    cell_text = cell.text.strip()
                    
                    for field_name, field_value in signature_fields.items():
                        if field_name in cell_text:
                            if j + 1 < len(row.cells):
                                row.cells[j + 1].text = field_value
                            elif i + 1 < len(table.rows) and j < len(table.rows[i + 1].cells):
                                table.rows[i + 1].cells[j].text = field_value
                            logger.info(f"填充签发信息 '{field_name}': '{field_value}'")
                            break

            logger.info("报告签发信息表格填充完成")
        except Exception as e:
            logger.error(f"填充报告签发信息表格失败: {str(e)}")

    def _generate_summary_statistics(self):
        """生成汇总统计信息（基础版本，子类可重写）"""
        if self.analysis_results is None:
            return {}

        total_compounds = len(self.analysis_results)
        
        return {
            '化合物总数': total_compounds
        }
