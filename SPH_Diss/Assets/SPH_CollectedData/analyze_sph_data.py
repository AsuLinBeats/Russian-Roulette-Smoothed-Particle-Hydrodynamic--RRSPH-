import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import re

sns.set(style="whitegrid")

class SPHDataAnalyzer:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.files = list(self.data_dir.glob("sph_data_*.csv"))
        self.parameters = {}
        self.all_data = {}
        
    def read_csv_file(self, file_path):
        """读取单个CSV文件，提取参数和数据"""
        # 读取文件内容
        with open(file_path, 'r', encoding='utf-8-sig') as f:
            lines = f.readlines()
        
        # 提取参数
        params = {}
        data_start_idx = 0
        
        for i, line in enumerate(lines):
            if line.startswith('#'):
                line = line.strip('#').strip()
                if '=' in line and not line.startswith('columns:'):
                    key_value = line.split('=', 1)
                    if len(key_value) == 2:
                        key, value = key_value
                        params[key.strip()] = value.strip()
                elif line.startswith('columns:'):
                    columns = line.replace('columns:', '').strip().split(',')
                    columns = [col.strip() for col in columns]
                    data_start_idx = i + 1
            else:
                break
        
        # 读取数据
        df = pd.read_csv(file_path, skiprows=data_start_idx)
        
        return params, df
        
    def load_all_data(self):
        """加载所有CSV文件的数据"""
        for file in self.files:
            file_name = file.name
            params, df = self.read_csv_file(file)
            
            # 提取文件编号
            match = re.search(r'sph_data_(\d{4})', file_name)
            file_id = int(match.group(1)) if match else 0
            
            self.parameters[file_id] = params
            self.all_data[file_id] = df
            
        # 按文件编号排序
        self.parameters = {k: v for k, v in sorted(self.parameters.items())}
        self.all_data = {k: v for k, v in sorted(self.all_data.items())}
        
        print(f"Loaded {len(self.files)} CSV files")
        
    def extract_global_parameters(self):
        """提取全局参数（假设所有文件参数一致）"""
        if not self.parameters:
            self.load_all_data()
        
        if self.parameters:
            return self.parameters[next(iter(self.parameters))]
        return {}
        
    def analyze_particle_properties(self):
        """分析粒子属性的统计特征"""
        if not self.all_data:
            self.load_all_data()
        
        # 创建输出目录
        output_dir = self.data_dir / 'output_folder'
        output_dir.mkdir(exist_ok=True)
        
        # 分析每个文件
        for file_id, df in self.all_data.items():
            # 计算基本统计量
            stats = df.describe()
            
            # 保存统计结果
            stats.to_csv(output_dir / f'stats_file_{file_id:04d}.csv')
            
            # 绘制位置分布
            plt.figure(figsize=(12, 10))
            
            plt.subplot(3, 1, 1)
            sns.histplot(df['px'], kde=True)
            plt.title(f'Position X Distribution - File {file_id}')
            plt.xlabel('X Position')
            
            plt.subplot(3, 1, 2)
            sns.histplot(df['py'], kde=True)
            plt.title(f'Position Y Distribution - File {file_id}')
            plt.xlabel('Y Position')
            
            plt.subplot(3, 1, 3)
            sns.histplot(df['pz'], kde=True)
            plt.title(f'Position Z Distribution - File {file_id}')
            plt.xlabel('Z Position')
            
            plt.tight_layout()
            plt.savefig(output_dir / f'position_distribution_file_{file_id:04d}.png')
            plt.close()
            
            # 绘制密度和压力分布
            plt.figure(figsize=(12, 5))
            
            plt.subplot(1, 2, 1)
            sns.histplot(df['density'], kde=True)
            plt.title(f'Density Distribution - File {file_id}')
            plt.xlabel('Density')
            
            plt.subplot(1, 2, 2)
            sns.histplot(df['pressure'], kde=True)
            plt.title(f'Pressure Distribution - File {file_id}')
            plt.xlabel('Pressure')
            
            plt.tight_layout()
            plt.savefig(output_dir / f'density_pressure_distribution_file_{file_id:04d}.png')
            plt.close()
            
            print(f'Analyzed file {file_id}')
        
    def analyze_russian_roulette_effect(self):
        """分析Russian Roulette对模拟的影响"""
        if not self.parameters:
            self.load_all_data()
        
        # 提取Russian Roulette参数
        rr_params = {}
        for file_id, params in self.parameters.items():
            for key, value in params.items():
                if 'roulette' in key.lower() or 'RR' in key:
                    if key not in rr_params:
                        rr_params[key] = {}
                    rr_params[key][file_id] = value
        
        # 创建输出目录
        output_dir = self.data_dir / 'output_folder'
        output_dir.mkdir(exist_ok=True)
        
        # 分析受力情况（因为applyRRinForce=True）
        force_stats = {}
        for file_id, df in self.all_data.items():
            force_magnitude = np.sqrt(df['fx']**2 + df['fy']**2 + df['fz']**2)
            force_stats[file_id] = {
                'mean': force_magnitude.mean(),
                'std': force_magnitude.std(),
                'max': force_magnitude.max(),
                'min': force_magnitude.min()
            }
        
        # 保存受力统计结果
        force_df = pd.DataFrame.from_dict(force_stats, orient='index')
        force_df.to_csv(output_dir / 'force_statistics.csv')
        
        # 绘制受力统计图表
        plt.figure(figsize=(12, 8))
        
        plt.subplot(2, 2, 1)
        plt.plot(force_df.index, force_df['mean'], marker='o')
        plt.title('Mean Force Magnitude Over Time')
        plt.xlabel('File ID')
        plt.ylabel('Mean Force')
        
        plt.subplot(2, 2, 2)
        plt.plot(force_df.index, force_df['std'], marker='o')
        plt.title('Standard Deviation of Force Over Time')
        plt.xlabel('File ID')
        plt.ylabel('Std Dev Force')
        
        plt.subplot(2, 2, 3)
        plt.plot(force_df.index, force_df['max'], marker='o')
        plt.title('Maximum Force Magnitude Over Time')
        plt.xlabel('File ID')
        plt.ylabel('Max Force')
        
        plt.subplot(2, 2, 4)
        plt.plot(force_df.index, force_df['min'], marker='o')
        plt.title('Minimum Force Magnitude Over Time')
        plt.xlabel('File ID')
        plt.ylabel('Min Force')
        
        plt.tight_layout()
        plt.savefig(output_dir / 'force_statistics_over_time.png')
        plt.close()
        
        print("Analyzed Russian Roulette effect on force")
        
    def analyze_particle_velocity(self):
        """分析粒子速度分布"""
        if not self.all_data:
            self.load_all_data()
        
        output_dir = self.data_dir / 'output_folder'
        output_dir.mkdir(exist_ok=True)
        
        velocity_stats = {}
        
        for file_id, df in self.all_data.items():
            # 计算速度大小
            velocity_magnitude = np.sqrt(df['vx']**2 + df['vy']**2 + df['vz']**2)
            
            velocity_stats[file_id] = {
                'mean': velocity_magnitude.mean(),
                'std': velocity_magnitude.std(),
                'max': velocity_magnitude.max(),
                'min': velocity_magnitude.min()
            }
            
            # 绘制速度分布
            plt.figure(figsize=(10, 6))
            sns.histplot(velocity_magnitude, kde=True)
            plt.title(f'Velocity Magnitude Distribution - File {file_id}')
            plt.xlabel('Velocity Magnitude')
            plt.ylabel('Frequency')
            
            plt.tight_layout()
            plt.savefig(output_dir / f'velocity_distribution_file_{file_id:04d}.png')
            plt.close()
        
        # 保存速度统计结果
        velocity_df = pd.DataFrame.from_dict(velocity_stats, orient='index')
        velocity_df.to_csv(output_dir / 'velocity_statistics.csv')
        
        # 绘制速度统计随时间变化
        plt.figure(figsize=(12, 6))
        plt.plot(velocity_df.index, velocity_df['mean'], marker='o', label='Mean')
        plt.plot(velocity_df.index, velocity_df['max'], marker='s', label='Max')
        plt.plot(velocity_df.index, velocity_df['min'], marker='^', label='Min')
        plt.title('Velocity Statistics Over Time')
        plt.xlabel('File ID')
        plt.ylabel('Velocity')
        plt.legend()
        
        plt.tight_layout()
        plt.savefig(output_dir / 'velocity_statistics_over_time.png')
        plt.close()
        
        print("Analyzed particle velocities")
        
    def run_full_analysis(self):
        """运行完整的分析流程"""
        print("Starting SPH data analysis...")
        
        # 加载数据
        self.load_all_data()
        
        # 打印全局参数
        global_params = self.extract_global_parameters()
        print("Global Parameters:")
        for key, value in global_params.items():
            print(f"  {key}: {value}")
        
        # 分析粒子属性
        self.analyze_particle_properties()
        
        # 分析Russian Roulette效果
        self.analyze_russian_roulette_effect()
        
        # 分析粒子速度
        self.analyze_particle_velocity()
        
        print("Analysis completed. Results saved in output_folder")

if __name__ == "__main__":
    # 初始化分析器
    analyzer = SPHDataAnalyzer(r"d:\unity_proj\SPH_Diss\Assets\SPH_CollectedData")
    
    # 运行完整分析
    analyzer.run_full_analysis()