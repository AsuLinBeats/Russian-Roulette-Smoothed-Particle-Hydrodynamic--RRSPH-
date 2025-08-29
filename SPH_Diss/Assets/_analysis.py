import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

def analyze_csv(file_path):
    """
    读取单个 CSV 文件并计算统计信息
    """
    # 读取粒子数据（跳过前面 # 开头的头部信息）
    df = pd.read_csv(file_path, comment='#', sep='\t')

    # 计算速度模长、力模长
    df["v_mag"] = np.sqrt(df["vx"]**2 + df["vy"]**2 + df["vz"]**2)
    df["f_mag"] = np.sqrt(df["fx"]**2 + df["fy"]**2 + df["fz"]**2)

    stats = {
        "file": os.path.basename(file_path),
        "particle_count": len(df),
        "density_mean": df["density"].mean(),
        "density_min": df["density"].min(),
        "density_max": df["density"].max(),
        "pressure_mean": df["pressure"].mean(),
        "pressure_min": df["pressure"].min(),
        "pressure_max": df["pressure"].max(),
        "velocity_mean": df["v_mag"].mean(),
        "velocity_max": df["v_mag"].max(),
        "force_mean": df["f_mag"].mean(),
        "force_max": df["f_mag"].max(),
        "kinetic_energy": 0.5 * (df["v_mag"]**2).sum()  # 默认粒子质量=1
    }
    return stats


def analyze_folder(folder_path, output_csv="summary.csv"):
    """
    批量分析一个文件夹中的所有 CSV 文件
    """
    all_stats = []
    for fname in sorted(os.listdir(folder_path)):
        if fname.endswith(".csv"):
            file_path = os.path.join(folder_path, fname)
            stats = analyze_csv(file_path)
            all_stats.append(stats)

    summary_df = pd.DataFrame(all_stats)
    summary_df.to_csv(output_csv, index=False)
    print(f"✅ 分析完成，结果已保存到 {output_csv}")
    return summary_df


def plot_summary(summary_df):
    """
    绘制统计结果随时间的变化
    """
    plt.figure(figsize=(10, 6))
    plt.plot(summary_df["density_mean"], label="Mean Density")
    plt.plot(summary_df["pressure_mean"], label="Mean Pressure")
    plt.plot(summary_df["velocity_mean"], label="Mean Velocity")
    plt.plot(summary_df["force_mean"], label="Mean Force")
    plt.xlabel("Frame Index")
    plt.ylabel("Value")
    plt.legend()
    plt.title("SPH Simulation Statistics Over Time")
    plt.show()


if __name__ == "__main__":
    folder = "SPH_CollectedData"  # 存放你保存的 csv 的文件夹
    summary = analyze_folder(folder, "SPH_summary.csv")
    plot_summary(summary)
