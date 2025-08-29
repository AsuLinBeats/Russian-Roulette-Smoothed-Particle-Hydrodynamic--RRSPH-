import os
import pandas as pd
import matplotlib.pyplot as plt

# ================= 配置部分 =================
input_folder = r"D:\unity_proj\SPH_Diss"   # 你的CSV文件夹路径
output_folder = r"D:\unity_proj\SPH_Diss\output"   # 输出图表的保存路径
time_min, time_max = 20,140       # 时间截取区间
# ===========================================

os.makedirs(output_folder, exist_ok=True)

# 遍历文件夹中的所有CSV
for file in os.listdir(input_folder):
    if file.endswith(".csv"):
        filepath = os.path.join(input_folder, file)
        
        try:
            # 读取csv
            df = pd.read_csv(filepath)
            
            # 截取区间
            df_cut = df[(df["Time(s)"] >= time_min) & (df["Time(s)"] <= time_max)]
            
            # 画图
            plt.figure(figsize=(8,4))
            plt.plot(df_cut["Time(s)"], df_cut["FPS"], marker="o", linewidth=1)
            plt.xlabel("Time(s)")
            plt.ylabel("FPS")
            plt.title(f"{file} (Time {time_min}~{time_max}s)")
            plt.grid(True)
            
            # 保存
            output_path = os.path.join(output_folder, file.replace(".csv", ".png"))
            plt.savefig(output_path, dpi=150, bbox_inches="tight")
            plt.close()
            
            print(f"✅ 已保存图表: {output_path}")
        
        except Exception as e:
            print(f"❌ 处理 {file} 出错: {e}")
