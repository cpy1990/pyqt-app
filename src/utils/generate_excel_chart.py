"""
Generate a professional bar chart from Excel data using Seaborn with Chinese font support.
Color-coded by substance category (PONA classification).
"""
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import platform
import numpy as np

def setup_chinese_font():
    """Setup Chinese font support for matplotlib on different platforms."""
    system = platform.system()
    
    if system == "Darwin":  # macOS
        chinese_fonts = [
            'PingFang SC',
            'Hiragino Sans GB',
            'STHeiti',
            'Arial Unicode MS'
        ]
    elif system == "Windows":
        chinese_fonts = ['SimHei', 'Microsoft YaHei', 'SimSun']
    else:  # Linux
        chinese_fonts = ['WenQuanYi Micro Hei', 'DejaVu Sans']
    
    # Find the first available font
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
        if system == "Darwin":
            available_font = 'Arial Unicode MS'
        else:
            available_font = 'DejaVu Sans'
    
    print(f"使用字体: {available_font}")
    
    # Set matplotlib parameters
    plt.rcParams['font.sans-serif'] = [available_font] + ['Arial', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams['font.size'] = 12
    
    return available_font

def get_pona_classification(category):
    """Map substance category to PONA classification."""
    if pd.isna(category):
        return 'Other'
    
    category_str = str(category).strip()
    
    # P (Paraffins) - 正构烷烃、异构烷烃、链烷烃
    if category_str in ['正构烷烃', '异构烷烃', '链烷烃']:
        return 'P'
    
    # O (Olefins) - 链烯烃、环烯烃、烯烃
    elif category_str in ['链烯烃', '环烯烃', '烯烃']:
        return 'O'
    
    # N (Naphthenes) - 环烷烃
    elif category_str in ['环烷烃']:
        return 'N'
    
    # A (Aromatics) - 烷基苯、一环芳烃、多环芳烃、芳烃
    elif category_str in ['烷基苯', '一环芳烃', '多环芳烃', '芳烃']:
        return 'A'
    
    # Other - 其他所有类别（含氧类、含氮类、其他等）
    else:
        return 'Other'

def get_pona_color(pona_type):
    """Get color for PONA classification."""
    color_map = {
        'P': '#2E8B57',    # 绿色 (Sea Green)
        'O': '#FFD700',    # 黄色 (Gold)
        'N': '#4169E1',    # 蓝色 (Royal Blue)
        'A': '#DC143C',    # 红色 (Crimson)
        'Other': '#2F2F2F' # 黑色 (Dark Gray)
    }
    return color_map.get(pona_type, '#2F2F2F')

def read_excel_data(file_path):
    """Read data from Excel file and extract retention time, peak area, and category."""
    try:
        print(f"正在读取Excel文件: {file_path}")
        
        excel_file = pd.ExcelFile(file_path)
        print(f"Excel文件包含的工作表: {excel_file.sheet_names}")
        
        # Read the first sheet or find the one with data
        for sheet_name in excel_file.sheet_names:
            print(f"\n正在检查工作表: {sheet_name}")
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            print(f"工作表 '{sheet_name}' 的形状: {df.shape}")
            print(f"列名: {df.columns.tolist()}")
            
            # Look for required columns
            retention_cols = []
            area_cols = []
            category_cols = []
            
            for col in df.columns:
                col_lower = str(col).lower()
                if any(keyword in col_lower for keyword in ['时间', 'time', 'rt', 'retention']):
                    retention_cols.append(col)
                if any(keyword in col_lower for keyword in ['面积', 'area', 'peak', '峰']):
                    area_cols.append(col)
                if '物质类别（一级分类）' in str(col) or '物质类别' in str(col):
                    category_cols.append(col)
            
            print(f"可能的保留时间列: {retention_cols}")
            print(f"可能的峰面积列: {area_cols}")
            print(f"可能的物质类别列: {category_cols}")
            
            # If we found all required columns, use this sheet
            if retention_cols and area_cols:
                category_col = category_cols[0] if category_cols else None
                print(f"使用工作表 '{sheet_name}' 的数据")
                return df, retention_cols[0], area_cols[0], category_col, sheet_name
        
        # If no specific columns found, try the first sheet with numerical data
        df = pd.read_excel(file_path, sheet_name=0)
        return df, None, None, None, excel_file.sheet_names[0]
        
    except Exception as e:
        print(f"读取Excel文件时出错: {e}")
        return None, None, None, None, None

def generate_chart_from_excel(file_path):
    """Generate Seaborn bar chart from Excel data with PONA color coding."""
    
    # Setup Chinese font
    font_name = setup_chinese_font()
    
    # Read Excel data
    df, time_col, area_col, category_col, sheet_name = read_excel_data(file_path)
    
    if df is None:
        print("无法读取Excel文件")
        return
    
    print(f"\n使用工作表: {sheet_name}")
    
    # If we didn't automatically find the columns, let user choose or use defaults
    if time_col is None or area_col is None:
        print("\n自动检测列失败，显示所有列供选择:")
        for i, col in enumerate(df.columns):
            print(f"{i}: {col}")
        
        # Try to find numeric columns
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        print(f"\n数值列: {numeric_cols}")
        
        if len(numeric_cols) >= 2:
            time_col = numeric_cols[0]
            area_col = numeric_cols[1]
            print(f"默认使用: {time_col} (保留时间) 和 {area_col} (峰面积)")
        else:
            print("找不到足够的数值列")
            return
    
    # Extract the data
    try:
        retention_times = df[time_col].dropna().tolist()
        peak_areas = df[area_col].dropna().tolist()
        
        # Extract category data if available
        if category_col:
            categories = df[category_col].tolist()
            print(f"找到物质类别列: {category_col}")
            
            # Show unique categories
            unique_categories = df[category_col].value_counts()
            print(f"\n物质类别分布:")
            for cat, count in unique_categories.items():
                pona = get_pona_classification(cat)
                print(f"  {cat}: {count}个 -> PONA: {pona}")
        else:
            categories = ['未知'] * len(retention_times)
            print("未找到物质类别列，使用默认分类")
        
        # Make sure all lists have the same length
        min_length = min(len(retention_times), len(peak_areas), len(categories))
        retention_times = retention_times[:min_length]
        peak_areas = peak_areas[:min_length]
        categories = categories[:min_length]
        
        print(f"\n提取的数据:")
        print(f"数据点数量: {len(retention_times)}")
        print(f"保留时间范围: {min(retention_times):.3f} - {max(retention_times):.3f}")
        print(f"峰面积范围: {min(peak_areas):.3f} - {max(peak_areas):.3f}")
        
    except Exception as e:
        print(f"提取数据时出错: {e}")
        return
    
    # Create PONA classifications and colors
    pona_types = [get_pona_classification(cat) for cat in categories]
    colors = [get_pona_color(pona) for pona in pona_types]
    
    # Create DataFrame for plotting
    plot_df = pd.DataFrame({
        'retention_time': retention_times,
        'peak_area': peak_areas,
        'category': categories,
        'pona_type': pona_types,
        'color': colors
    })
    
    # Set seaborn style
    sns.set_style("whitegrid")
    
    # Create figure
    plt.figure(figsize=(20, 10))
    
    # Create bar plot with actual retention times on x-axis for consistent spacing
    ax = plt.subplot(111)
    bars = ax.bar(retention_times, peak_areas, 
                  color=colors, width=0.2)
    
    # Customize x-axis with fixed time intervals and consistent spacing
    min_time = min(retention_times)
    max_time = max(retention_times)
    
    # Set fixed time interval ticks (every 5 minutes)
    time_interval = 5  # minutes
    
    # Start from one interval before the first multiple that's >= min_time
    start_time = int(min_time // time_interval) * time_interval
    # Add one tick before the minimum value
    if start_time >= min_time:
        start_time -= time_interval
    
    # End at one interval after the last multiple that's <= max_time
    end_time = int(max_time // time_interval) * time_interval
    # Add one tick after the maximum value
    if end_time <= max_time:
        end_time += time_interval
    
    # Create time tick positions
    time_ticks = []
    current_time = start_time
    while current_time <= end_time:
        time_ticks.append(current_time)
        current_time += time_interval
    
    # Set the time ticks and labels
    ax.set_xticks(time_ticks)
    ax.set_xticklabels([f'{t:.0f}' for t in time_ticks], rotation=0, ha='center', fontsize=10)
    
    # Remove value labels on bars
    # max_area = max(peak_areas)
    # for i, (idx, area) in enumerate(zip(range(len(retention_times)), peak_areas)):
    #     if area > max_area * 0.5:  # Only label very significant peaks
    #         ax.text(retention_times[i], area + max_area * 0.01, f'{area:.0f}', 
    #                ha='center', va='bottom', fontsize=7, fontweight='bold')
    
    # Set titles and labels with explicit font
    # ax.set_title(f'保留时间 vs 峰面积 (PONA分类着色)', 
    #             fontsize=18, fontweight='bold', pad=25, fontfamily=font_name)
    ax.set_xlabel(f'{time_col}', 
                 fontsize=16, fontweight='bold', fontfamily=font_name)
    ax.set_ylabel(f'{area_col}', 
                 fontsize=16, fontweight='bold', fontfamily=font_name)
    
    # Improve the grid
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)
    
    # Calculate PONA counts for statistics (even though we don't show legend)
    pona_counts = plot_df['pona_type'].value_counts()
    
    # Remove legend for PONA classification
    # pona_counts = plot_df['pona_type'].value_counts()
    # legend_elements = []
    # for pona_type in ['P', 'O', 'N', 'A', 'Other']:
    #     if pona_type in pona_counts:
    #         count = pona_counts[pona_type]
    #         color = get_pona_color(pona_type)
    #         pona_names = {
    #             'P': 'P (烷烃)',
    #             'O': 'O (烯烃)',
    #             'N': 'N (环烷烃)',
    #             'A': 'A (芳烃)',
    #             'Other': 'Other (其他)'
    #         }
    #         label = f"{pona_names[pona_type]}: {count}"
    #         legend_elements.append(plt.Rectangle((0,0),1,1, facecolor=color, label=label))
    # 
    # ax.legend(handles=legend_elements, loc='upper right', fontsize=10)
    
    # Adjust layout
    plt.tight_layout()
    
    # Save with high DPI
    output_file = 'retention_time_pona_chart.png'
    plt.savefig(output_file, dpi=300, bbox_inches='tight', 
               facecolor='white', edgecolor='none')
    
    print(f"\nPONA分类图表已保存为: {output_file}")
    print(f"图表尺寸: {plt.gcf().get_size_inches()}")
    print(f"使用的字体: {font_name}")
    
    # Close the figure to free memory
    plt.close()
    
    return plot_df

if __name__ == "__main__":
    excel_file = "resources/PONA分析报告_20250606_000223.xlsx"
    print("正在从Excel文件生成PONA分类Seaborn图表...")
    result = generate_chart_from_excel(excel_file) 