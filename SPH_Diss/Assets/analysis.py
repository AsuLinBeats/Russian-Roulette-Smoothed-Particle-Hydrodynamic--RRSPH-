import pandas as pd
import numpy as np
from pathlib import Path
import re

# --- 配置 ---
# 设置存放CSV文件的数据目录
DATA_DIRECTORY = Path("./SPH_CollectedData")

def parse_simulation_csv(file_path: Path):
    """
    解析单个SPH模拟的CSV文件。
    文件包含以'#'开头的参数行和粒子数据。
    
    Args:
        file_path (Path): CSV文件的路径。

    Returns:
        tuple: (params_dict, data_df)
               一个包含模拟参数的字典和一个包含粒子数据的Pandas DataFrame。
    """
    params = {}
    header_lines = 0
    
    # 1. 解析文件头部的参数
    with open(file_path, 'r', encoding='utf-8-sig') as f:
        for line in f:
            if line.startswith('#'):
                header_lines += 1
                # 使用正则表达式匹配 key=value 格式
                match = re.search(r'#\s*(\w+)\s*=\s*([\d\.\s-]+)', line)
                if match:
                    key = match.group(1).strip()
                    value_str = match.group(2).strip()
                    try:
                        # 尝试将值转换为浮点数，如果失败则保留为字符串
                        params[key] = float(value_str)
                    except ValueError:
                        params[key] = value_str
            else:
                # 碰到第一个非注释行就停止读取头部
                break
    
    # 2. 使用pandas读取主要数据，自动跳过注释行
    try:
        data_df = pd.read_csv(file_path, comment='#')
        # 清理列名中可能存在的空格
        data_df.columns = data_df.columns.str.strip()
    except Exception as e:
        print(f"无法读取文件 {file_path.name} 的数据部分: {e}")
        return None, None
        
    return params, data_df

def analyze_simulation_data(directory: Path):
    """
    分析指定目录中所有SPH模拟的CSV文件。
    """
    if not directory.is_dir():
        print(f"错误: 目录 '{directory}' 不存在。请创建该目录并将CSV文件放入其中。")
        return

    csv_files = sorted(list(directory.glob("*.csv")))
    if not csv_files:
        print(f"错误: 在目录 '{directory}' 中没有找到任何 .csv 文件。")
        return

    print(f"在 '{directory}' 目录中找到 {len(csv_files)} 个CSV文件。开始分析...\n")

    all_frames_data = []
    per_frame_summaries = []

    for file in csv_files:
        params, df = parse_simulation_csv(file)
        
        if df is None or df.empty:
            print(f"跳过空文件或无法解析的文件: {file.name}")
            continue

        # --- 1. 逐帧分析 ---
        frame_number = params.get('Frame', 'N/A')
        print(f"--- 分析帧: {frame_number} ({file.name}) ---")
        
        # .describe() 会计算 count, mean, std, min, 25%, 50%, 75%, max
        frame_summary = df.describe()
        print("本帧数据摘要:")
        print(frame_summary)
        print("-" * 50 + "\n")
        
        # 存储摘要用于后续展示
        summary_with_frame = frame_summary.reset_index()
        summary_with_frame['Frame'] = frame_number
        summary_with_frame = summary_with_frame.set_index(['Frame', 'index'])
        per_frame_summaries.append(summary_with_frame)

        # --- 2. 汇总所有数据用于全局分析 ---
        all_frames_data.append(df)

    if not all_frames_data:
        print("未能成功处理任何数据文件，无法生成总体分析。")
        return
        
    # --- 3. 总体分析 ---
    print("=" * 70)
    print("                整场模拟过程总体统计分析")
    print("=" * 70)

    # 将所有帧的DataFrame合并成一个大的DataFrame
    overall_df = pd.concat(all_frames_data, ignore_index=True)
    
    # 对所有粒子数据进行总体描述性统计
    overall_summary = overall_df.describe()
    
    print("所有帧合并后的数据摘要:")
    print(overall_summary)
    print("\n")
    
    # 举例：计算一些特定值的全局均值和标准差
    print("重点指标全局统计:")
    columns_to_highlight = ['density', 'pressure', 'vx', 'vy', 'vz', 'fx', 'fy', 'fz']
    for col in columns_to_highlight:
        if col in overall_df.columns:
            mean_val = overall_df[col].mean()
            std_val = overall_df[col].std()
            max_val = overall_df[col].max()
            min_val = overall_df[col].min()
            print(f"- {col:>10}: 平均值={mean_val:12.4f}, 标准差={std_val:12.4f}, "
                  f"范围=[{min_val:12.4f}, {max_val:12.4f}]")

if __name__ == "__main__":
    # 设置Pandas显示选项，以便能看到所有列
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 120)
    
    analyze_simulation_data(DATA_DIRECTORY)