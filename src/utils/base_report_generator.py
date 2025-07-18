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
from .resource_manager import get_resource_path, get_report_template_path, verify_resource_exists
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
        # logger.info(f"设置当前样品ID: {sample_id}")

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
            logger.info(f"开始获取样品信息，当前样品ID: {self.current_sample_id}")
            if self.current_sample_id is not None:
                from models.sample_data import SampleData
                sample_data_mgr = SampleData()
                sample = sample_data_mgr.get_sample(self.current_sample_id)

                logger.info(f"从数据库获取的原始样品数据: {sample}")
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
                    
                    logger.info(f"成功更新样品信息，包含 {len([k for k, v in sample_info.items() if v])} 个非空字段")
                    return sample_info
                else:
                    logger.warning(f"未找到样品ID {self.current_sample_id} 对应的样品数据")
            else:
                logger.warning("当前样品ID为None，无法获取样品信息")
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
                                logger.debug(f"填充样品信息: {table_field} -> '{info_value}'")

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

    def _replace_conclusion_placeholders(self, doc):
        """替换实验结论中的占位符"""
        try:
            logger.info("开始替换实验结论中的占位符")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过实验结论占位符替换")
                return
            
            # 计算统计数据
            stats = self._calculate_conclusion_statistics()
            logger.info(f"计算得到的结论统计数据: {stats}")
            
            # 遍历文档中的所有段落
            for paragraph in doc.paragraphs:
                original_text = paragraph.text
                if any(placeholder in original_text for placeholder in ['#峰号#', '#Sum(', '#%']):
                    logger.info(f"找到包含占位符的段落: {original_text[:100]}...")
                    
                    # 替换文本中的占位符
                    new_text = self._replace_text_placeholders(original_text, stats)
                    
                    if new_text != original_text:
                        # 更新段落文本
                        paragraph.clear()
                        run = paragraph.add_run(new_text)
                        logger.info(f"已替换占位符: {original_text[:50]}... -> {new_text[:50]}...")
            
            logger.info("实验结论占位符替换完成")
            
        except Exception as e:
            logger.error(f"替换实验结论占位符失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
    
    def _calculate_conclusion_statistics(self):
        """计算实验结论所需的统计数据"""
        try:
            if self.analysis_results is None:
                return {}
            
            # 基础统计
            total_peaks = len(self.analysis_results)
            
            # 计算定性峰数量和面积占比
            qualitative_stats = self._calculate_qualitative_analysis_statistics()
            identified_peak_count = qualitative_stats.get('identified_peak_count', 0)
            identified_area_ratio = qualitative_stats.get('identified_area_ratio', 0.0)
            
            # 计算PONA组分的质量占比
            pona_distribution = self._calculate_total_distribution_by_secondary_category()
            
            stats = {
                'total_peaks': total_peaks,
                'identified_peaks': identified_peak_count, 
                'identified_area_ratio': identified_area_ratio,
                'sum_nP': pona_distribution.get('nP', 0.0),
                'sum_iP': pona_distribution.get('iP', 0.0),
                'sum_O': pona_distribution.get('O', 0.0),
                'sum_N': pona_distribution.get('N', 0.0),
                'sum_A': pona_distribution.get('A', 0.0),
                'sum_others': pona_distribution.get('Other', 0.0)
            }
            
            logger.info(f"计算完成的结论统计数据: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"计算结论统计数据失败: {str(e)}")
            return {}
    
    def _replace_text_placeholders(self, text, stats):
        """替换文本中的占位符"""
        try:
            # 定义占位符映射
            placeholder_mapping = {
                '#Sum(nP)#': f"{stats.get('sum_nP', 0.0):.2f}",
                '#Sum(iP)#': f"{stats.get('sum_iP', 0.0):.2f}",
                '#Sum(O)#': f"{stats.get('sum_O', 0.0):.2f}",
                '#Sum(N)#': f"{stats.get('sum_N', 0.0):.2f}",
                '#Sum(A)#': f"{stats.get('sum_A', 0.0):.2f}",
                '#Sum(others)#': f"{stats.get('sum_others', 0.0):.2f}"
            }
            
            new_text = text
            
            # 首先处理特殊的面积占比占位符（"占峰面积#峰号#%"）
            import re
            area_ratio_pattern = r'占峰面积#峰号#%'
            if re.search(area_ratio_pattern, new_text):
                area_ratio_value = f"{stats.get('identified_area_ratio', 0.0):.2f}"
                new_text = re.sub(area_ratio_pattern, f'占峰面积{area_ratio_value}%', new_text)
                logger.info(f"替换面积占比占位符为: 占峰面积{area_ratio_value}%")
            
            # 处理剩余的#峰号#占位符 - 需要根据上下文判断
            peak_placeholders = []
            peak_matches = list(re.finditer(r'#峰号#', new_text))
            
            for i, match in enumerate(peak_matches):
                start = max(0, match.start() - 50)
                end = min(len(new_text), match.end() + 50)
                context = new_text[start:end]
                
                if i == 0:  # 第一个#峰号# - 总峰数
                    value = str(stats.get('total_peaks', 0))
                elif i == 1:  # 第二个#峰号# - 定性峰数
                    value = str(stats.get('identified_peaks', 0))
                else:  # 其他情况，根据上下文判断
                    if any(keyword in context for keyword in ['定性', 'identified', '成功']):
                        value = str(stats.get('identified_peaks', 0))
                    else:
                        value = str(stats.get('total_peaks', 0))
                
                peak_placeholders.append(value)
                logger.info(f"#峰号#{i+1} 上下文: {context}, 替换为: {value}")
            
            # 替换#峰号#占位符
            for i, value in enumerate(peak_placeholders):
                new_text = new_text.replace('#峰号#', value, 1)
            
            # 替换其他占位符
            for placeholder, value in placeholder_mapping.items():
                if placeholder in new_text:
                    new_text = new_text.replace(placeholder, value)
                    logger.info(f"替换占位符 {placeholder} 为: {value}")
            
            return new_text
            
        except Exception as e:
            logger.error(f"替换文本占位符失败: {str(e)}")
            return text

    def _populate_physical_properties_table(self, table):
        """填充物性计算结果表格"""
        try:
            logger.info("开始填充物性计算结果表格")
            
            if self.analysis_results is None:
                logger.warning("没有分析结果数据，跳过物性计算结果表格填充")
                return

            # 计算物性参数
            physical_properties = self._calculate_physical_properties()
            logger.info(f"计算得到的物性参数: {physical_properties}")
            
            # 定义物性参数映射
            property_mapping = {
                "研究法辛烷值(RON)": physical_properties.get("ron", ""),
                "马达法辛烷值(MON)": physical_properties.get("mon", ""),
                "密度(g/cm³)": physical_properties.get("density", ""),
                "芳潜含量(m%)": physical_properties.get("aromatic_potential", ""),
                "碳元素含量(C, m%)": physical_properties.get("carbon_content", ""),
                "氢元素含量(H, m%)": physical_properties.get("hydrogen_content", ""),
                "碳氢比计算值": physical_properties.get("carbon_hydrogen_ratio", "")
            }
            
            # 打印表格结构用于调试
            # logger.info(f"物性表格行数: {len(table.rows)}")
            # for i, row in enumerate(table.rows):
            #     row_text = [cell.text.strip() for cell in row.cells]
            #     logger.info(f"第{i+1}行: {row_text}")
            
            # 遍历表格，根据内容填充数据
            filled_count = 0
            for i, row in enumerate(table.rows):
                cells = row.cells
                
                # 处理左侧的参数（第0列和第1列）
                if len(cells) >= 2:
                    property_name = cells[0].text.strip()
                    logger.info(f"检查左侧物性参数: '{property_name}'")
                    
                    # 查找匹配的物性参数
                    matched = False
                    for key, value in property_mapping.items():
                        if key in property_name or property_name in key:
                            old_value = cells[1].text.strip()
                            cells[1].text = str(value)
                            filled_count += 1
                            matched = True
                            logger.info(f"✅ 填充左侧物性参数 '{property_name}': '{old_value}' -> '{value}'")
                            break
                    
                    if not matched:
                        # 如果没有直接匹配，尝试关键词匹配
                        if any(keyword in property_name for keyword in ["研究法", "RON"]):
                            cells[1].text = str(physical_properties.get("ron", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充RON: '{cells[1].text}'")
                        elif any(keyword in property_name for keyword in ["马达法", "MON"]):
                            cells[1].text = str(physical_properties.get("mon", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充MON: '{cells[1].text}'")
                        elif "密度" in property_name:
                            cells[1].text = str(physical_properties.get("density", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充密度: '{cells[1].text}'")
                        elif "芳潜" in property_name:
                            cells[1].text = str(physical_properties.get("aromatic_potential", ""))
                            filled_count += 1
                            logger.info(f"✅ 通过关键词匹配填充芳潜含量: '{cells[1].text}'")
                
                # 处理右侧的参数（第2列和第3列）
                if len(cells) >= 4:
                    property_name_right = cells[2].text.strip()
                    logger.info(f"检查右侧物性参数: '{property_name_right}'")
                    
                    # 只处理非空的参数名称
                    if property_name_right and property_name_right != '':
                        # 查找匹配的物性参数
                        matched_right = False
                        for key, value in property_mapping.items():
                            if key in property_name_right or property_name_right in key:
                                old_value = cells[3].text.strip()
                                if value != "":  # 只填充有值的数据
                                    cells[3].text = str(value)
                                    filled_count += 1
                                    matched_right = True
                                    logger.info(f"✅ 填充右侧物性参数 '{property_name_right}': '{old_value}' -> '{value}'")
                                break
                        
                        if not matched_right:
                            # 如果没有直接匹配，尝试关键词匹配
                            if "碳元素" in property_name_right or "碳含量" in property_name_right:
                                carbon_value = physical_properties.get("carbon_content", "")
                                if carbon_value != "":
                                    cells[3].text = str(carbon_value)
                                    filled_count += 1
                                    logger.info(f"✅ 通过关键词匹配填充碳元素含量: '{carbon_value}'")
                            elif "氢元素" in property_name_right or "氢含量" in property_name_right:
                                hydrogen_value = physical_properties.get("hydrogen_content", "")
                                if hydrogen_value != "":
                                    cells[3].text = str(hydrogen_value)
                                    filled_count += 1
                                    logger.info(f"✅ 通过关键词匹配填充氢元素含量: '{hydrogen_value}'")
                            elif "碳氢比" in property_name_right:
                                ratio_value = physical_properties.get("carbon_hydrogen_ratio", "")
                                if ratio_value != "":
                                    cells[3].text = str(ratio_value)
                                    filled_count += 1
                                    logger.info(f"✅ 通过关键词匹配填充碳氢比: '{ratio_value}'")

            logger.info(f"物性计算结果表格填充完成，共填充 {filled_count} 个参数")
        except Exception as e:
            logger.error(f"填充物性计算结果表格失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")

    def _calculate_physical_properties(self):
        """计算物性参数"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找相关列
            mass_percent_column = self._find_column(['质量百分比(m%)', '质量百分比', 'Mass Percent'])
            ron_column = self._find_column(['RON', '研究法辛烷值'])
            mon_column = self._find_column(['MON', '马达法辛烷值'])
            density_column = self._find_column(['密度（g/cm3）', '密度', 'Density'])
            aromatic_potential_column = self._find_column(['芳潜转化系数', '芳潜系数', 'Aromatic Potential'])
            carbon_content_column = self._find_column(['样品碳含量(C%)', '碳含量', 'Carbon Content'])
            hydrogen_content_column = self._find_column(['样品氢含量(H%)', '氢含量', 'Hydrogen Content'])
            
            logger.info(f"找到的列: 质量百分比={mass_percent_column}, RON={ron_column}, MON={mon_column}, "
                       f"密度={density_column}, 芳潜={aromatic_potential_column}, "
                       f"碳含量={carbon_content_column}, 氢含量={hydrogen_content_column}")

            # 筛选有效数据行
            valid_rows = []
            for idx, row in self.analysis_results.iterrows():
                # 检查是否有匹配的化合物
                match_result = str(row.get('匹配结果', '')).strip()
                match_status = str(row.get('匹配状态', '')).strip()
                
                # 有效行条件：有匹配结果且匹配状态为成功
                if (match_result and match_result != '' and match_result != '请选择...' and
                    match_status in ['匹配成功', '匹配完成', '参考峰', '校正匹配成功']):
                    valid_rows.append(idx)
            
            if not valid_rows:
                logger.warning("没有找到有效的匹配数据行")
                return {}
            
            logger.info(f"找到 {len(valid_rows)} 行有效数据")

            # 计算加权平均值
            properties = {}
            
            # 1. 计算研究法辛烷值(RON) - 基于质量百分比的加权平均
            if mass_percent_column and ron_column:
                total_weight = 0.0
                weighted_ron = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    ron_value = pd.to_numeric(self.analysis_results.loc[idx, ron_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(ron_value) and mass_percent > 0:
                        weighted_ron += ron_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['ron'] = f"{(weighted_ron / total_weight):.2f}"
                    logger.info(f"计算RON: {weighted_ron:.4f} / {total_weight:.4f} = {properties['ron']}")
                else:
                    properties['ron'] = ""
                    logger.warning("无法计算RON，总权重为0")
            else:
                properties['ron'] = ""
                logger.warning(f"缺少RON计算所需列: 质量百分比={mass_percent_column}, RON={ron_column}")

            # 2. 计算马达法辛烷值(MON) - 基于质量百分比的加权平均
            if mass_percent_column and mon_column:
                total_weight = 0.0
                weighted_mon = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    mon_value = pd.to_numeric(self.analysis_results.loc[idx, mon_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(mon_value) and mass_percent > 0:
                        weighted_mon += mon_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['mon'] = f"{(weighted_mon / total_weight):.2f}"
                    logger.info(f"计算MON: {weighted_mon:.4f} / {total_weight:.4f} = {properties['mon']}")
                else:
                    properties['mon'] = ""
                    logger.warning("无法计算MON，总权重为0")
            else:
                properties['mon'] = ""
                logger.warning(f"缺少MON计算所需列: 质量百分比={mass_percent_column}, MON={mon_column}")

            # 3. 计算密度 - 基于质量百分比的加权平均
            if mass_percent_column and density_column:
                total_weight = 0.0
                weighted_density = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    density_value = pd.to_numeric(self.analysis_results.loc[idx, density_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(density_value) and mass_percent > 0:
                        weighted_density += density_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['density'] = f"{(weighted_density / total_weight):.4f}"
                    logger.info(f"计算密度: {weighted_density:.6f} / {total_weight:.4f} = {properties['density']}")
                else:
                    properties['density'] = ""
                    logger.warning("无法计算密度，总权重为0")
            else:
                properties['density'] = ""
                logger.warning(f"缺少密度计算所需列: 质量百分比={mass_percent_column}, 密度={density_column}")

            # 4. 计算芳潜含量 - 基于质量百分比的加权平均
            if mass_percent_column and aromatic_potential_column:
                total_weight = 0.0
                weighted_aromatic = 0.0
                
                for idx in valid_rows:
                    mass_percent = pd.to_numeric(self.analysis_results.loc[idx, mass_percent_column], errors='coerce')
                    aromatic_value = pd.to_numeric(self.analysis_results.loc[idx, aromatic_potential_column], errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(aromatic_value) and mass_percent > 0:
                        weighted_aromatic += aromatic_value * mass_percent
                        total_weight += mass_percent
                
                if total_weight > 0:
                    properties['aromatic_potential'] = f"{(weighted_aromatic / total_weight):.2f}"
                    logger.info(f"计算芳潜含量: {weighted_aromatic:.4f} / {total_weight:.4f} = {properties['aromatic_potential']}")
                else:
                    properties['aromatic_potential'] = ""
                    logger.warning("无法计算芳潜含量，总权重为0")
            else:
                properties['aromatic_potential'] = ""
                logger.warning(f"缺少芳潜含量计算所需列: 质量百分比={mass_percent_column}, 芳潜={aromatic_potential_column}")

            # 5. 碳元素含量 - 优先使用原始数据，然后使用计算值
            carbon_content_value = None
            
            # 方法1：尝试从原始数据中获取整体样品的碳含量
            if hasattr(self, 'original_results_data') and self.original_results_data is not None:
                logger.info(f"原始数据列: {list(self.original_results_data.columns)}")
                for col in self.original_results_data.columns:
                    if '碳' in str(col) and ('含量' in str(col) or '%' in str(col)):
                        try:
                            # 查找第一个有效的碳含量值
                            for i in range(len(self.original_results_data)):
                                carbon_content_value = pd.to_numeric(self.original_results_data[col].iloc[i], errors='coerce')
                                if pd.notna(carbon_content_value) and carbon_content_value > 0:
                                    logger.info(f"从原始数据第{i+1}行获取碳元素含量: {carbon_content_value}")
                                    break
                            if pd.notna(carbon_content_value) and carbon_content_value > 0:
                                break
                        except (IndexError, TypeError):
                            continue
            
            # 方法2：尝试从处理后数据中获取碳含量
            if (carbon_content_value is None or pd.isna(carbon_content_value) or carbon_content_value <= 0) and carbon_content_column:
                logger.info(f"尝试从处理后数据获取碳含量，列名: {carbon_content_column}")
                for idx in valid_rows:
                    carbon_content_value = pd.to_numeric(self.analysis_results.loc[idx, carbon_content_column], errors='coerce')
                    if pd.notna(carbon_content_value) and carbon_content_value > 0:
                        logger.info(f"从处理后数据第{idx}行获取碳元素含量: {carbon_content_value}")
                        break
            
            # 方法3：基于分子式计算整体样品的碳含量
            if carbon_content_value is None or pd.isna(carbon_content_value) or carbon_content_value <= 0:
                logger.info("尝试基于分子式计算碳含量")
                total_carbon_mass = 0.0
                total_sample_mass = 0.0
                atomic_weight_carbon = 12.01
                
                for idx in valid_rows:
                    row = self.analysis_results.loc[idx]
                    mass_percent = pd.to_numeric(row.get(mass_percent_column, 0), errors='coerce') / 100
                    carbon_count = pd.to_numeric(row.get('碳数', 0), errors='coerce')
                    molecular_weight = pd.to_numeric(row.get('分子量  （四位小数）', 0), errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(carbon_count) and pd.notna(molecular_weight) and mass_percent > 0 and molecular_weight > 0:
                        # 计算该化合物的碳质量贡献
                        carbon_mass_in_compound = carbon_count * atomic_weight_carbon
                        carbon_mass_fraction = carbon_mass_in_compound / molecular_weight
                        carbon_contribution = mass_percent * carbon_mass_fraction
                        
                        total_carbon_mass += carbon_contribution
                        total_sample_mass += mass_percent
                        
                        logger.debug(f"行{idx}: 质量%={mass_percent:.4f}, 碳数={carbon_count}, 分子量={molecular_weight}, 碳贡献={carbon_contribution:.6f}")
                
                if total_sample_mass > 0:
                    carbon_content_value = (total_carbon_mass / total_sample_mass) * 100
                    logger.info(f"基于分子式计算碳含量: {total_carbon_mass:.6f} / {total_sample_mass:.6f} = {carbon_content_value:.4f}%")
            
            if pd.notna(carbon_content_value) and carbon_content_value > 0:
                properties['carbon_content'] = f"{carbon_content_value:.2f}"
                logger.info(f"最终碳元素含量: {properties['carbon_content']}")
            else:
                properties['carbon_content'] = ""
                logger.warning("碳元素含量数据无效或为零")

            # 6. 氢元素含量 - 优先使用原始数据，然后使用计算值
            hydrogen_content_value = None
            
            # 方法1：尝试从原始数据中获取整体样品的氢含量
            if hasattr(self, 'original_results_data') and self.original_results_data is not None:
                for col in self.original_results_data.columns:
                    if '氢' in str(col) and ('含量' in str(col) or '%' in str(col)):
                        try:
                            # 查找第一个有效的氢含量值
                            for i in range(len(self.original_results_data)):
                                hydrogen_content_value = pd.to_numeric(self.original_results_data[col].iloc[i], errors='coerce')
                                if pd.notna(hydrogen_content_value) and hydrogen_content_value > 0:
                                    logger.info(f"从原始数据第{i+1}行获取氢元素含量: {hydrogen_content_value}")
                                    break
                            if pd.notna(hydrogen_content_value) and hydrogen_content_value > 0:
                                break
                        except (IndexError, TypeError):
                            continue
            
            # 方法2：尝试从处理后数据中获取氢含量
            if (hydrogen_content_value is None or pd.isna(hydrogen_content_value) or hydrogen_content_value <= 0) and hydrogen_content_column:
                logger.info(f"尝试从处理后数据获取氢含量，列名: {hydrogen_content_column}")
                for idx in valid_rows:
                    hydrogen_content_value = pd.to_numeric(self.analysis_results.loc[idx, hydrogen_content_column], errors='coerce')
                    if pd.notna(hydrogen_content_value) and hydrogen_content_value > 0:
                        logger.info(f"从处理后数据第{idx}行获取氢元素含量: {hydrogen_content_value}")
                        break
            
            # 方法3：基于分子式计算整体样品的氢含量
            if hydrogen_content_value is None or pd.isna(hydrogen_content_value) or hydrogen_content_value <= 0:
                logger.info("尝试基于分子式计算氢含量")
                total_hydrogen_mass = 0.0
                total_sample_mass = 0.0
                atomic_weight_hydrogen = 1.008
                
                for idx in valid_rows:
                    row = self.analysis_results.loc[idx]
                    mass_percent = pd.to_numeric(row.get(mass_percent_column, 0), errors='coerce') / 100
                    hydrogen_count = pd.to_numeric(row.get('氢数', 0), errors='coerce')
                    molecular_weight = pd.to_numeric(row.get('分子量  （四位小数）', 0), errors='coerce')
                    
                    if pd.notna(mass_percent) and pd.notna(hydrogen_count) and pd.notna(molecular_weight) and mass_percent > 0 and molecular_weight > 0:
                        # 计算该化合物的氢质量贡献
                        hydrogen_mass_in_compound = hydrogen_count * atomic_weight_hydrogen
                        hydrogen_mass_fraction = hydrogen_mass_in_compound / molecular_weight
                        hydrogen_contribution = mass_percent * hydrogen_mass_fraction
                        
                        total_hydrogen_mass += hydrogen_contribution
                        total_sample_mass += mass_percent
                        
                        logger.debug(f"行{idx}: 质量%={mass_percent:.4f}, 氢数={hydrogen_count}, 分子量={molecular_weight}, 氢贡献={hydrogen_contribution:.6f}")
                
                if total_sample_mass > 0:
                    hydrogen_content_value = (total_hydrogen_mass / total_sample_mass) * 100
                    logger.info(f"基于分子式计算氢含量: {total_hydrogen_mass:.6f} / {total_sample_mass:.6f} = {hydrogen_content_value:.4f}%")
            
            if pd.notna(hydrogen_content_value) and hydrogen_content_value > 0:
                properties['hydrogen_content'] = f"{hydrogen_content_value:.2f}"
                logger.info(f"最终氢元素含量: {properties['hydrogen_content']}")
            else:
                properties['hydrogen_content'] = ""
                logger.warning("氢元素含量数据无效或为零")

            # 7. 碳氢比计算值 - 碳元素含量/氢元素含量
            if properties.get('carbon_content') and properties.get('hydrogen_content'):
                try:
                    carbon_val = float(properties['carbon_content'])
                    hydrogen_val = float(properties['hydrogen_content'])
                    if hydrogen_val > 0:
                        carbon_hydrogen_ratio = carbon_val / hydrogen_val
                        properties['carbon_hydrogen_ratio'] = f"{carbon_hydrogen_ratio:.3f}"
                        logger.info(f"计算碳氢比: {carbon_val} / {hydrogen_val} = {properties['carbon_hydrogen_ratio']}")
                    else:
                        properties['carbon_hydrogen_ratio'] = ""
                        logger.warning("氢元素含量为0，无法计算碳氢比")
                except (ValueError, TypeError):
                    properties['carbon_hydrogen_ratio'] = ""
                    logger.warning("碳氢比计算失败，数据格式错误")
            else:
                properties['carbon_hydrogen_ratio'] = ""
                logger.warning("缺少碳或氢元素含量，无法计算碳氢比")

            logger.info(f"物性参数计算完成: {properties}")
            return properties

        except Exception as e:
            logger.error(f"计算物性参数失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _find_column(self, possible_names):
        """查找匹配的列名"""
        if self.analysis_results is None:
            return None
            
        for col_name in self.analysis_results.columns:
            for possible_name in possible_names:
                if possible_name in col_name:
                    return col_name
        return None

    def _calculate_carbon_distribution_by_secondary_category(self):
        """根据物质类别（二级分类）计算各碳数下各分类的质量占比"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找相关列
            carbon_column = self._find_column(['碳数', 'Carbon Number', 'C数'])
            area_column = self._find_column(['峰面积', 'Peak Area', '面积'])
            correction_factor_column = self._find_column(['质量校正因子', 'Mass Correction Factor', '校正因子'])
            secondary_category_column = self._find_column(['物质类别（二级分类）', '物质类别_二级', '二级分类'])
            
            logger.info(f"找到的列: 碳数={carbon_column}, 面积={area_column}, 校正因子={correction_factor_column}, 二级分类={secondary_category_column}")

            if not all([carbon_column, area_column, secondary_category_column]):
                logger.warning("缺少必需的列，无法计算碳数分布")
                return {}

            # 定义二级分类到PONA分类的映射
            category_mapping = {
                '正构烷烃': 'nP',
                '异构烷烃': 'iP',
                '链烯烃': 'O',
                '环烯烃': 'O',
                '环烷烃': 'N',
                '烷基苯': 'A',
                '一环芳烃': 'A',
                '多环芳烃': 'A',
                '醇类': 'Other',
                '酮类': 'Other',
                '酚类': 'Other',
                '醛类': 'Other',
                '酯类': 'Other',
                '酸类': 'Other',
                '腈类': 'Other',
                '吡咯类': 'Other',
                '苯胺类': 'Other',
                '吡啶类': 'Other',
                '硫醇类': 'Other',
                '炔类': 'Other',
                '其他化合物': 'Other'
            }

            # 计算各化合物的质量
            masses = []
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                
                if pd.isna(area) or pd.isna(correction_factor):
                    masses.append(0.0)
                else:
                    masses.append(area * correction_factor)
            
            self.analysis_results['计算质量'] = masses
            total_mass = sum(masses) if masses else 1.0  # 避免除零错误
            
            logger.info(f"总质量: {total_mass}")

            # 按碳数和分类统计
            carbon_stats = {}
            
            for _, row in self.analysis_results.iterrows():
                carbon_num = row.get(carbon_column)
                secondary_category = row.get(secondary_category_column)
                mass = row.get('计算质量', 0.0)
                
                if pd.isna(carbon_num) or pd.isna(secondary_category) or mass <= 0:
                    continue
                    
                try:
                    carbon_num = int(float(carbon_num))
                except (ValueError, TypeError):
                    continue
                
                # 映射二级分类到PONA分类
                pona_category = category_mapping.get(str(secondary_category).strip(), 'Other')
                
                if carbon_num not in carbon_stats:
                    carbon_stats[carbon_num] = {
                        'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 'Other': 0.0
                    }
                
                # 计算质量百分比
                mass_percent = (mass / total_mass) * 100
                carbon_stats[carbon_num][pona_category] += mass_percent

            logger.info(f"计算完成，共有 {len(carbon_stats)} 个碳数的分布数据")
            # for carbon_num, data in carbon_stats.items():
            #     logger.info(f"  C{carbon_num}: {data}")

            return carbon_stats
        except Exception as e:
            logger.error(f"计算碳数分布失败: {str(e)}")
            import traceback
            logger.error(f"详细错误信息: {traceback.format_exc()}")
            return {}

    def _calculate_total_distribution_by_secondary_category(self):
        """计算总的分类分布"""
        try:
            if self.analysis_results is None:
                return {}

            # 查找相关列
            area_column = self._find_column(['峰面积', 'Peak Area', '面积'])
            correction_factor_column = self._find_column(['质量校正因子', 'Mass Correction Factor', '校正因子'])
            secondary_category_column = self._find_column(['物质类别（二级分类）', '物质类别_二级', '二级分类'])
            
            if not all([area_column, secondary_category_column]):
                logger.warning("缺少必需的列，无法计算总分布")
                return {}

            # 定义二级分类到PONA分类的映射
            category_mapping = {
                '正构烷烃': 'nP',
                '异构烷烃': 'iP',
                '链烯烃': 'O',
                '环烯烃': 'O',
                '环烷烃': 'N',
                '烷基苯': 'A',
                '一环芳烃': 'A',
                '多环芳烃': 'A',
                '醇类': 'Other',
                '酮类': 'Other',
                '酚类': 'Other',
                '醛类': 'Other',
                '酯类': 'Other',
                '酸类': 'Other',
                '腈类': 'Other',
                '吡咯类': 'Other',
                '苯胺类': 'Other',
                '吡啶类': 'Other',
                '硫醇类': 'Other',
                '炔类': 'Other',
                '其他化合物': 'Other'
            }

            # 计算各化合物的质量
            total_mass_by_category = {
                'nP': 0.0, 'iP': 0.0, 'O': 0.0, 'N': 0.0, 'A': 0.0, 'Other': 0.0
            }
            
            total_mass = 0.0
            
            for _, row in self.analysis_results.iterrows():
                area = pd.to_numeric(row.get(area_column, 0), errors='coerce')
                correction_factor = pd.to_numeric(row.get(correction_factor_column, 1), errors='coerce') if correction_factor_column else 1.0
                secondary_category = row.get(secondary_category_column)
                
                if pd.isna(area) or pd.isna(correction_factor) or pd.isna(secondary_category):
                    continue
                
                mass = area * correction_factor
                total_mass += mass
                
                # 映射二级分类到PONA分类
                pona_category = category_mapping.get(str(secondary_category).strip(), 'Other')
                total_mass_by_category[pona_category] += mass

            # 计算百分比
            if total_mass > 0:
                for category in total_mass_by_category:
                    total_mass_by_category[category] = (total_mass_by_category[category] / total_mass) * 100

            logger.info(f"总分布计算完成: {total_mass_by_category}")
            return total_mass_by_category
        except Exception as e:
            logger.error(f"计算总分布失败: {str(e)}")
            return {}
