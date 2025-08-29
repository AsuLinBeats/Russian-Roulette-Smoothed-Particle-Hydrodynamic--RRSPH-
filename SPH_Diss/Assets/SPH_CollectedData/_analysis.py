import pandas as pd
import numpy as np
import os
from pathlib import Path
from io import StringIO
from tqdm import tqdm

def read_particle_csv(file_path: Path) -> tuple[pd.DataFrame, dict]:
    """
    读取 SPH CSV 文件，自动跳过注释，并解析元数据和列名。
    
    Args:
        file_path (Path): CSV 文件的路径对象。

    Returns:
        tuple[pd.DataFrame, dict]: 包含粒子数据的 DataFrame 和包含模拟参数的元数据字典。
    """
    meta = {}
    header_line_num = -1
    comment_lines = 0
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f):
            if line.startswith("#"):
                comment_lines += 1
                if "=" in line:
                    key_val = line[1:].strip().split("=", 1)
                    if len(key_val) == 2:
                        key, val = key_val
                        # 尝试将元数据转换为数值类型
                        try:
                            meta[key.strip()] = float(val.strip())
                        except ValueError:
                            meta[key.strip()] = val.strip()
            # 假设第一个非注释行就是列标题
            elif header_line_num == -1:
                header_line_num = i
                break
    
    if header_line_num == -1:
        raise ValueError(f"在文件 {file_path} 中找不到列标题行。")

    # 使用 pandas 的 skiprows 功能，更高效地读取数据
    df = pd.read_csv(file_path, sep='/t', skiprows=header_line_num)
    
    # 清理可能存在的列名问题 (例如，# 开头的列名)
    df.columns = [col.strip().replace('#', '') for col in df.columns]

    return df, meta

def analyze_frame(df: pd.DataFrame) -> dict:
    """
    分析单帧数据，计算速度和力的统计信息。

    Args:
        df (pd.DataFrame): 包含单帧粒子数据的 DataFrame。

    Returns:
        dict: 包含该帧统计数据的字典。
    """
    # 计算速度大小和力大小 (如果列存在)
    if all(col in df.columns for col in ["vx", "vy", "vz"]):
        df["v_mag"] = np.sqrt(df["vx"]**2 + df["vy"]**2 + df["vz"]**2)
        v_stats = {
            "v_max": df["v_mag"].max(),
            "v_min": df["v_mag"].min(),
            "v_mean": df["v_mag"].mean(),
            "v_std": df["v_mag"].std(),
        }
    else:
        v_stats = {}

    if all(col in df.columns for col in ["fx", "fy", "fz"]):
        df["f_mag"] = np.sqrt(df["fx"]**2 + df["fy"]**2 + df["fz"]**2)
        f_stats = {
            "f_max": df["f_mag"].max(),
            "f_min": df["f_mag"].min(),
            "f_mean": df["f_mag"].mean(),
            "f_std": df["f_mag"].std(),
        }
    else:
        f_stats = {}

    stats = {
        "num_particles": len(df),
        **v_stats, # 合并字典
        **f_stats,
    }
    return stats

def save_distribution_data(df: pd.DataFrame, source_path: Path, output_dir: Path, bins: int = 50):
    """
    可选功能：计算并保存速度和力大小的分布数据。

    Args:
        df (pd.DataFrame): 已计算大小的粒子数据 DataFrame。
        source_path (Path): 原始文件路径，用于生成输出文件名。
        output_dir (Path): 保存分布数据的目标文件夹。
        bins (int): 直方图的箱数。
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    dist_data = {}
    
    if "v_mag" in df.columns:
        counts, bin_edges = np.histogram(df['v_mag'], bins=bins)
        dist_data['v_bin_centers'] = (bin_edges[:-1] + bin_edges[1:]) / 2
        dist_data['v_counts'] = counts

    if "f_mag" in df.columns:
        counts, bin_edges = np.histogram(df['f_mag'], bins=bins)
        dist_data['f_bin_centers'] = (bin_edges[:-1] + bin_edges[1:]) / 2
        dist_data['f_counts'] = counts
        
    if dist_data:
        # 为了让所有列长度一致以便保存为CSV，需要进行处理
        dist_df = pd.DataFrame(dict([ (k,pd.Series(v)) for k,v in dist_data.items() ]))
        output_filename = source_path.stem + "_distribution.csv"
        output_path = output_dir / output_filename
        dist_df.to_csv(output_path, index=False)


def process_folder(input_dir: str, 
                   output_summary_path: str, 
                   generate_distributions: bool = False, 
                   dist_output_dir: str = "distributions",
                   dist_bins: int = 50):
    """
    批量处理文件夹下的所有 CSV 文件，生成汇总报告，并可选择性生成分布数据。

    Args:
        input_dir (str): 包含 SPH CSV 文件的输入文件夹路径。
        output_summary_path (str): 汇总 CSV 报告的输出路径。
        generate_distributions (bool): 是否为每个文件生成分布数据。
        dist_output_dir (str): (可选) 保存分布数据的文件夹路径。
        dist_bins (int): (可选) 分布数据直方图的箱数。
    """
    input_path = Path(input_dir)
    dist_path = input_path / dist_output_dir
    
    csv_files = sorted(list(input_path.glob("*.csv")))
    
    if not csv_files:
        print(f"在文件夹 '{input_dir}' 中没有找到任何 .csv 文件。")
        return

    all_stats = []
    
    print(f"找到 {len(csv_files)} 个 CSV 文件，开始处理...")
    
    for file_path in tqdm(csv_files, desc="Processing CSV files"):
        try:
            df, meta = read_particle_csv(file_path)
            stats = analyze_frame(df)
            
            # 组合元数据、统计数据和文件名
            frame_summary = {
                "source_file": file_path.name,
                **meta,
                **stats,
            }
            all_stats.append(frame_summary)
            
            # 如果需要，生成并保存分布数据
            if generate_distributions:
                save_distribution_data(df, file_path, dist_path, bins=dist_bins)

        except Exception as e:
            print(f"处理文件 {file_path.name} 时出错: {e}")

    if not all_stats:
        print("没有成功处理任何文件，无法生成汇总报告。")
        return

    # 创建并保存汇总 DataFrame
    summary_df = pd.DataFrame(all_stats)
    
    # 调整列顺序，使文件名和元数据在前
    meta_cols = list(all_stats[0].keys() if all_stats else [])
    stats_cols = list(stats.keys())
    
    # 简单的列排序逻辑
    ordered_cols = ([col for col in meta_cols if col not in stats_cols] + 
                    [col for col in stats_cols if col in meta_cols])
    
    # 确保所有列都存在
    ordered_cols = [col for col in ordered_cols if col in summary_df.columns]
    
    summary_df = summary_df[ordered_cols]
    
    summary_df.to_csv(output_summary_path, index=False, encoding='utf-8-sig')
    
    print("-" * 50)
    print(f"处理完成！")
    print(f"汇总报告已保存至: {output_summary_path}")
    if generate_distributions:
        print(f"分布数据已保存至文件夹: {dist_path}")

# --- 使用示例 ---
if __name__ == "__main__":
    # 1. 定义你的输入文件夹路径
    # 请确保将此路径更改为您的 CSV 文件所在的实际文件夹
    # 示例：
    # - Windows: "C:/Users/YourUser/Documents/sph_data"
    # - macOS/Linux: "/home/youruser/sph_data"
    INPUT_FOLDER = "D:/unity_proj/SPH_Diss/Assets/SPH_CollectedData"

    # 2. 定义汇总文件的输出路径
    OUTPUT_SUMMARY_CSV = "D:/unity_proj/SPH_Diss/Assets/SPH_CollectedData/output_folder/summary_report.csv"

    # 3. 设置选项
    # 是否要为每个文件生成速度/力的分布数据？
    GENERATE_DIST_DATA = True 
    # 如果上面为 True，分布数据将保存在输入文件夹下的 "distributions" 子文件夹中
    DISTRIBUTION_FOLDER = "distributions"


    # 运行主函数
    # 检查输入文件夹是否存在
    if not Path(INPUT_FOLDER).is_dir():
         print(f"错误：输入文件夹 '{INPUT_FOLDER}' 不存在。请修改 'INPUT_FOLDER' 变量。")
    else:
        process_folder(
            input_dir=INPUT_FOLDER,
            output_summary_path=OUTPUT_SUMMARY_CSV,
            generate_distributions=GENERATE_DIST_DATA,
            dist_output_dir=DISTRIBUTION_FOLDER
        )