import pandas as pd
import os
import numpy as np
from pathlib import Path

def calculate_statistics(fps_data):
    """
    计算FPS数据的统计量
    :param fps_data: FPS数据列表
    :return: 包含统计量的字典
    """
    # 计算统计量
    q1 = np.percentile(fps_data, 25)
    q2 = np.percentile(fps_data, 50)
    q3 = np.percentile(fps_data, 75)
    mean = np.mean(fps_data)
    variance = np.var(fps_data)
    std_dev = np.std(fps_data)
    min_val = np.min(fps_data)
    max_val = np.max(fps_data)
    count = len(fps_data)

    return {
        'Q1': q1,
        'Q2 (中位数)': q2,
        'Q3': q3,
        '平均值': mean,
        '方差': variance,
        '标准差': std_dev,
        '最小值': min_val,
        '最大值': max_val,
        '数据点数': count
    }


def process_csv_file(file_path):
    """
    处理单个CSV文件
    :param file_path: CSV文件路径
    :return: 文件名和统计结果字典
    """
    try:
        # 读取CSV文件
        # 假设CSV文件没有表头，且第一列是Time(s)，第二列是FPS
        df = pd.read_csv(file_path, header=None, names=['Time(s)', 'FPS'])

        # 尝试将'Time(s)'列转换为数值类型
        try:
            df['Time(s)'] = pd.to_numeric(df['Time(s)'], errors='coerce')
            # 尝试将'FPS'列转换为数值类型
            df['FPS'] = pd.to_numeric(df['FPS'], errors='coerce')
            # 移除转换失败的行
            df = df.dropna(subset=['Time(s)', 'FPS'])
        except Exception as e:
            print(f"转换文件 {file_path} 的列到数值类型时出错: {str(e)}")
            return os.path.basename(file_path), None

        # 筛选20秒到120秒之间的数据
        filtered_df = df[(df['Time(s)'] >= 20) & (df['Time(s)'] <= 120)]

        if filtered_df.empty:
            return os.path.basename(file_path), None

        # 提取FPS数据
        fps_data = filtered_df['FPS'].values

        # 计算统计量
        statistics = calculate_statistics(fps_data)

        return os.path.basename(file_path), statistics

    except Exception as e:
        print(f"处理文件 {file_path} 时出错: {str(e)}")
        return os.path.basename(file_path), None


def process_folder(folder_path):
    """
    处理文件夹中的所有CSV文件
    :param folder_path: 文件夹路径
    :return: 包含所有文件统计结果的字典
    """
    results = {}

    # 遍历文件夹中的所有CSV文件
    for file_name in os.listdir(folder_path):
        if file_name.lower().endswith('.csv'):
            file_path = os.path.join(folder_path, file_name)
            file_base_name, stats = process_csv_file(file_path)
            if stats:
                results[file_base_name] = stats

    return results


def main():
    # 设置文件夹路径
    # 默认使用当前脚本所在目录，可根据需要修改
    script_dir = os.path.dirname(os.path.abspath(__file__))
    folder_path = script_dir

    # 处理文件夹中的所有CSV文件
    results = process_folder(folder_path)

    if not results:
        print("没有找到有效的CSV文件或所有文件中没有20-120秒的数据。")
        return

    # 创建结果DataFrame
    results_df = pd.DataFrame.from_dict(results, orient='index')

    # 打印结果
    print("FPS统计结果 (20秒到120秒):")
    print(results_df)

    # 输出到新文件
    output_file = os.path.join(script_dir, 'fps_statistics_summary.csv')
    results_df.to_csv(output_file)
    print(f"\n结果已保存到: {output_file}")


if __name__ == "__main__":
    main()