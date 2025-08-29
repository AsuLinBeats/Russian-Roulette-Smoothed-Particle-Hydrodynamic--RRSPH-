import os
import re
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import numpy as np
from collections import defaultdict

sns.set(style="whitegrid")

class FPSImageAnalyzer:
    def __init__(self, image_dir):
        self.image_dir = Path(image_dir)
        self.image_files = list(self.image_dir.glob("*.png"))
        self.data = []
        self.parameters = defaultdict(set)
        
    def extract_parameters_from_filename(self, filename):
        """从文件名中提取参数"""
        # 移除文件扩展名
        name = filename.stem
        
        # 初始化参数字典
        params = {
            'filename': name,
            'type': 'unknown',
            'pressure': 'unknown',
            'rr_probability': None,
            'importance_factor': None,
            'other_param': None
        }
        
        # 根据文件名模式提取参数
        if 'standardSPH' in name or 'SstandardSPH' in name:
            params['type'] = 'standardSPH'
            if 'HIGH' in name:
                params['pressure'] = 'high'
            elif 'LOW' in name:
                params['pressure'] = 'low'
        elif 'RR_SPH' in name:
            params['type'] = 'RR_SPH'
            # 提取压力级别
            if 'HIGH' in name:
                params['pressure'] = 'high'
            elif 'LOW' in name:
                params['pressure'] = 'low'
            # 提取RR概率
            match = re.search(r'RR_SPH_(HIGH|LOW)_([0-9.]+)', name)
            if match:
                params['rr_probability'] = float(match.group(2))
        elif 'IRR_SPH' in name:
            params['type'] = 'IRR_SPH'
            # 提取压力级别
            if 'HIGH' in name:
                params['pressure'] = 'high'
            elif 'LOW' in name:
                params['pressure'] = 'low'
            # 提取RR概率和重要性因子
            match = re.search(r'IRR_SPH_(HIGH|LOW)_([0-9.]+)_([0-9.]+)', name)
            if match:
                params['rr_probability'] = float(match.group(2))
                params['importance_factor'] = float(match.group(3))
        elif 'RRSPH' in name:
            params['type'] = 'RRSPH'
            # 提取压力级别
            if 'LOW' in name:
                params['pressure'] = 'low'
            # 提取RR概率
            match = re.search(r'RRSPH_(LOW)_([0-9.]+)', name)
            if match:
                params['rr_probability'] = float(match.group(2))
        elif 'fps_log' in name:
            params['type'] = 'fps_log'
            # 提取日志编号
            match = re.search(r'fps_log_?([0-9]*)', name)
            if match and match.group(1):
                params['log_number'] = int(match.group(1))
            else:
                params['log_number'] = 0
        
        # 记录所有参数值
        for key, value in params.items():
            if key not in ['filename', 'type'] and value is not None:
                self.parameters[key].add(value)
        
        return params
        
    def load_data(self):
        """加载图片文件数据"""
        for file in self.image_files:
            params = self.extract_parameters_from_filename(file)
            self.data.append(params)
        
        # 创建DataFrame
        self.df = pd.DataFrame(self.data)
        
        print(f"Loaded {len(self.image_files)} image files")
        print("Available parameters:")
        for key, values in self.parameters.items():
            print(f"  {key}: {sorted(values)}")
        
    def generate_summary_table(self):
        """生成汇总表格"""
        if not hasattr(self, 'df'):
            self.load_data()
        
        # 按类型、压力级别、RR概率等排序
        sorted_df = self.df.sort_values(by=['type', 'pressure', 'rr_probability', 'importance_factor'])
        
        # 保存为CSV
        output_file = self.image_dir.parent / 'fps_image_summary.csv'
        sorted_df.to_csv(output_file, index=False)
        
        print(f"Summary table saved to {output_file}")
        
        return sorted_df
        
    def visualize_fps_comparison(self):
        """可视化FPS比较"""
        if not hasattr(self, 'df'):
            self.load_data()
        
        # 创建输出目录
        output_dir = self.image_dir.parent / 'fps_analysis_results'
        output_dir.mkdir(exist_ok=True)
        
        # 1. 比较不同RR概率下的FPS (假设文件名中的参数与FPS相关)
        # 这里我们假设文件名中的参数可以反映FPS性能
        # 在实际应用中，您可能需要根据图片中的实际数据进行修改
        
        # 提取RR_SPH数据
        rr_sph_data = self.df[self.df['type'] == 'RR_SPH']
        
        if not rr_sph_data.empty:
            # 创建高压和低压的子图
            fig, axes = plt.subplots(1, 2, figsize=(16, 6))
            
            # 高压情况
            high_pressure = rr_sph_data[rr_sph_data['pressure'] == 'high']
            if not high_pressure.empty:
                sns.barplot(x='rr_probability', y='filename', data=high_pressure, ax=axes[0])
                axes[0].set_title('RR_SPH High Pressure FPS Comparison')
                axes[0].set_xlabel('Roulette Probability')
                axes[0].set_ylabel('File Name')
            
            # 低压情况
            low_pressure = rr_sph_data[rr_sph_data['pressure'] == 'low']
            if not low_pressure.empty:
                sns.barplot(x='rr_probability', y='filename', data=low_pressure, ax=axes[1])
                axes[1].set_title('RR_SPH Low Pressure FPS Comparison')
                axes[1].set_xlabel('Roulette Probability')
                axes[1].set_ylabel('File Name')
            
            plt.tight_layout()
            plt.savefig(output_dir / 'rr_sph_fps_comparison.png')
            plt.close()
        
        # 2. 比较不同类型SPH的FPS
        # 提取标准SPH和RR_SPH的高压数据
        sph_comparison = self.df[(
            (self.df['type'] == 'standardSPH') | 
            (self.df['type'] == 'RR_SPH') |
            (self.df['type'] == 'IRR_SPH')
        ) & (self.df['pressure'] == 'high')]
        
        if not sph_comparison.empty:
            plt.figure(figsize=(12, 6))
            sns.barplot(x='type', y='filename', hue='rr_probability', data=sph_comparison)
            plt.title('SPH Type Comparison (High Pressure)')
            plt.xlabel('SPH Type')
            plt.ylabel('File Name')
            plt.legend(title='Roulette Probability')
            
            plt.tight_layout()
            plt.savefig(output_dir / 'sph_type_comparison_high_pressure.png')
            plt.close()
        
        # 3. IRR_SPH参数比较
        irr_sph_data = self.df[self.df['type'] == 'IRR_SPH']
        
        if not irr_sph_data.empty:
            plt.figure(figsize=(12, 6))
            sns.scatterplot(x='importance_factor', y='filename', hue='rr_probability', data=irr_sph_data)
            plt.title('IRR_SPH Parameter Comparison')
            plt.xlabel('Importance Factor')
            plt.ylabel('File Name')
            plt.legend(title='Roulette Probability')
            
            plt.tight_layout()
            plt.savefig(output_dir / 'irr_sph_parameter_comparison.png')
            plt.close()
        
        print(f"Visualizations saved to {output_dir}")
        
    def run_analysis(self):
        """运行完整分析"""
        print("Starting FPS image analysis...")
        
        # 加载数据
        self.load_data()
        
        # 生成汇总表格
        self.generate_summary_table()
        
        # 可视化比较
        self.visualize_fps_comparison()
        
        print("Analysis completed. Results saved in output directory")
        
        # 提供分析建议
        print("\nAnalysis Suggestions:")
        print("1. Check the generated CSV file for a summary of all image parameters")
        print("2. Review the visualizations to compare FPS performance across different SPH types and parameters")
        print("3. For more detailed analysis, consider extracting actual FPS values from the images and adding them to the analysis")
        print("4. Pay special attention to the impact of Russian Roulette probability on performance")

if __name__ == "__main__":
    # 初始化分析器
    image_dir = r"d:\unity_proj\SPH_Diss\output\新建文件夹"
    analyzer = FPSImageAnalyzer(image_dir)
    
    # 运行分析
    analyzer.run_analysis()