# -*- coding: utf-8 -*-
"""
SPH per-frame CSV batch analyzer (Windows-safe paths & encodings)

Usage:
    python analyze_sph.py --folder r"D:\unity_proj\SPH_Diss\Assets\logs" --out r"D:\out"

It will:
  - scan all *.csv under --folder (non-recursive; use --recursive for subfolders)
  - skip header lines starting with '#'
  - detect the first non-# header line (starts with 'fileIndex' in your format)
  - detect delimiter (tab or whitespace)
  - concatenate all frames
  - compute time-series metrics and save CSVs (+ optional plots)
"""

import argparse
from pathlib import Path
import io
import re
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

def read_text_with_fallback(p: Path) -> str:
    encs = ["utf-8-sig", "utf-8", "gbk", "cp936", "latin-1"]
    last_err = None
    for enc in encs:
        try:
            return p.read_text(encoding=enc, errors="strict")
        except Exception as e:
            last_err = e
    # 最后兜底：忽略非法字节
    return p.read_text(encoding="utf-8", errors="ignore")

def parse_one_csv(p: Path) -> pd.DataFrame:
    text = read_text_with_fallback(p)
    # 去掉 Windows 文本的 \r
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    # 定位真正的表头（首个非空、非# 且包含我们字段的行）
    header_idx = None
    header_pattern = re.compile(r"\bfileIndex\b.*\bframe\b.*\btime\b", re.I)
    for i, line in enumerate(lines):
        ls = line.strip()
        if not ls or ls.startswith("#"):
            continue
        if header_pattern.search(ls):
            header_idx = i
            break
    if header_idx is None:
        # 退一步：第一行非 # 非空行当作表头
        for i, line in enumerate(lines):
            ls = line.strip()
            if ls and not ls.startswith("#"):
                header_idx = i
                break
    if header_idx is None:
        raise ValueError(f"Cannot find header line in file: {p}")

    header_line = lines[header_idx]
    # 分隔符判定：优先 \t，否则用任意空白
    if "\t" in header_line:
        sep = "\t"
        kwargs = dict(sep=sep, engine="python")
    else:
        # 空白分隔（多个空格）：
        kwargs = dict(delim_whitespace=True, engine="python")

    # 用 StringIO 只把“表头+数据”再喂给 pandas
    data_text = "\n".join(lines[header_idx:])
    df = pd.read_csv(io.StringIO(data_text), **kwargs, on_bad_lines="skip")

    # 统一列名（去首尾空格）
    df.columns = [str(c).strip() for c in df.columns]

    # 强制存在关键列
    required = ["frame", "time", "particleCount", "id", "px", "py", "pz", "vx", "vy", "vz", "density", "pressure"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns {missing} in file: {p}")

    # 数值列强制转换（不合法的置为 NaN）
    numeric_cols = [c for c in df.columns if c not in []]  # 全部尝试
    for c in numeric_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # 附带文件来源，方便追踪
    df["__source"] = str(p)
    return df

def load_folder(folder: Path, recursive: bool=False) -> pd.DataFrame:
    pattern = "**/*.csv" if recursive else "*.csv"
    files = sorted(folder.glob(pattern))
    if not files:
        raise FileNotFoundError(f"No CSV files found under: {folder}")

    dfs = []
    for f in files:
        try:
            df = parse_one_csv(f)
            dfs.append(df)
        except Exception as e:
            print(f"[WARN] Skip {f}: {e}")
    if not dfs:
        raise RuntimeError("No valid CSV parsed. Please check file format.")
    full = pd.concat(dfs, ignore_index=True)

    # 如果 time 缺失或异常，用 frame 排序；否则用 time 排序
    if "time" in full.columns and full["time"].notna().any():
        full = full.sort_values(["time", "frame", "id"]).reset_index(drop=True)
    else:
        full = full.sort_values(["frame", "id"]).reset_index(drop=True)
    return full

def compute_time_series(full: pd.DataFrame) -> pd.DataFrame:
    # 计算每帧/时间的指标
    if full["time"].notna().any():
        key = "time"
    else:
        key = "frame"

    # 动能（不含质量；如有 particleMass≠1，可乘以 m）
    v2 = full["vx"]**2 + full["vy"]**2 + full["vz"]**2
    full["kinetic_per_particle"] = 0.5 * v2

    grp = full.groupby(key)
    out = pd.DataFrame({
        "particleCount_mean": grp["particleCount"].mean(),
        "density_mean": grp["density"].mean(),
        "density_std": grp["density"].std(),
        "pressure_mean": grp["pressure"].mean(),
        "pressure_std": grp["pressure"].std(),
        "kinetic_mean": grp["kinetic_per_particle"].mean(),
        "kinetic_std": grp["kinetic_per_particle"].std(),
        "fx_mean": grp["fx"].mean() if "fx" in full.columns else np.nan,
        "fy_mean": grp["fy"].mean() if "fy" in full.columns else np.nan,
        "fz_mean": grp["fz"].mean() if "fz" in full.columns else np.nan,
    })
    out = out.reset_index().rename(columns={key: "t"})
    return out

def describe_run(full: pd.DataFrame) -> pd.DataFrame:
    """给出整体描述性统计，可直接放进论文附录/表格"""
    desc_cols = ["density", "pressure", "kinetic_per_particle", "vx", "vy", "vz", "fx", "fy", "fz"]
    desc_cols = [c for c in desc_cols if c in full.columns]
    return full[desc_cols].describe().T

def plot_quick(ts: pd.DataFrame, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.figure()
    plt.plot(ts["t"], ts["density_mean"])
    plt.xlabel("Time")
    plt.ylabel("Average Density")
    plt.title("Average Density over Time")
    plt.savefig(out_dir / "avg_density_over_time.png", dpi=160, bbox_inches="tight"); plt.close()

    plt.figure()
    plt.plot(ts["t"], ts["pressure_mean"])
    plt.xlabel("Time")
    plt.ylabel("Average Pressure")
    plt.title("Average Pressure over Time")
    plt.savefig(out_dir / "avg_pressure_over_time.png", dpi=160, bbox_inches="tight"); plt.close()

    plt.figure()
    plt.plot(ts["t"], ts["kinetic_mean"])
    plt.xlabel("Time")
    plt.ylabel("Average Kinetic Energy (per particle)")
    plt.title("Kinetic Energy over Time")
    plt.savefig(out_dir / "avg_kinetic_over_time.png", dpi=160, bbox_inches="tight"); plt.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True, help="Folder containing per-frame CSV files")
    ap.add_argument("--out", required=False, default=None, help="Output folder for CSV summaries and plots")
    ap.add_argument("--recursive", action="store_true", help="Scan subfolders recursively")
    args = ap.parse_args()

    folder = Path(args.folder)  # ✅ Windows 安全写法：传参时用 r'...' 或正斜杠
    out_dir = Path(args.out) if args.out else folder / "_analysis"

    full = load_folder(folder, recursive=args.recursive)
    ts = compute_time_series(full)
    desc = describe_run(full)

    out_dir.mkdir(parents=True, exist_ok=True)
    ts.to_csv(out_dir / "time_series_summary.csv", index=False)
    desc.to_csv(out_dir / "descriptive_stats.csv")

    plot_quick(ts, out_dir)

    print(f"[OK] Merged rows: {len(full)}")
    print(f"[OK] Time-series saved to: {out_dir / 'time_series_summary.csv'}")
    print(f"[OK] Descriptive stats saved to: {out_dir / 'descriptive_stats.csv'}")
    print(f"[OK] Plots saved under: {out_dir}")

if __name__ == "__main__":
    main()
