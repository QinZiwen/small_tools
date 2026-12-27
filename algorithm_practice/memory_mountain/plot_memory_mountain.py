#!/usr/bin/env python3
"""绘制 CSAPP 6.6.1 的存储器山（memory_mountain_3d.png 与 memory_mountain_heatmap.png）。

依赖：numpy、matplotlib。读取 memory_mountain 生成的 CSV。
用法：
    python3 plot_memory_mountain.py [--csv memory_mountain.csv] [--out-dir .]
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, LogNorm, Normalize
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator

# 顺序色带（单一蓝色，浅 -> 深，对应吞吐量低 -> 高）
BLUE_RAMP = [
    "#cde2fb",
    "#b7d3f6",
    "#9ec5f4",
    "#86b6ef",
    "#6da7ec",
    "#5598e7",
    "#3987e5",
    "#2a78d6",
    "#256abf",
    "#1c5cab",
    "#184f95",
    "#104281",
    "#0d366b",
]
CMAP = LinearSegmentedColormap.from_list("memory_blue", BLUE_RAMP, N=256)

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"


def setup_style():
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [
                "Hiragino Sans GB",
                "PingFang HK",
                "STHeiti",
                "Arial Unicode MS",
                "DejaVu Sans",
            ],
            "axes.unicode_minus": False,
            "figure.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "axes.facecolor": SURFACE,
            "text.color": INK,
            "axes.labelcolor": INK_SECONDARY,
            "axes.edgecolor": AXIS,
            "xtick.color": INK_MUTED,
            "ytick.color": INK_MUTED,
        }
    )


def format_size(size_bytes):
    """把 2 的幂字节数格式化成 16 KB / 1 MB 这类紧凑文本。"""
    if size_bytes >= 1 << 20:
        return f"{size_bytes >> 20} MB"
    return f"{size_bytes >> 10} KB"


def load_data(csv_path):
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit(f"CSV 为空：{csv_path}")

    sizes = sorted({int(r["size_bytes"]) for r in rows})
    strides = sorted({int(r["stride_elements"]) for r in rows})
    lookup = {
        (int(r["size_bytes"]), int(r["stride_elements"])): float(r["throughput_mb_s"]) / 1000.0
        for r in rows
    }

    grid = np.empty((len(sizes), len(strides)), dtype=float)
    for i, size in enumerate(sizes):
        for j, stride in enumerate(strides):
            key = (size, stride)
            if key not in lookup:
                raise SystemExit(f"CSV 缺少 (size={size}, stride={stride}) 的数据")
            grid[i, j] = lookup[key]
    return np.array(sizes), np.array(strides), grid


def plot_3d(sizes, strides, throughput, out_path):
    """经典存储器山：立体表面，高度和颜色都表示线性尺度的读吞吐量。"""
    log2_sizes = np.log2(sizes)
    x, y = np.meshgrid(strides, log2_sizes)

    z_max = np.ceil(throughput.max() / 10.0) * 10.0
    norm = Normalize(vmin=0.0, vmax=z_max)

    fig = plt.figure(figsize=(11.2, 7.8), facecolor=SURFACE)
    ax = fig.add_axes([0.02, 0.078, 0.77, 0.79], projection="3d")
    ax.set_facecolor(SURFACE)
    ax.set_box_aspect((1.35, 1.7, 0.95), zoom=1.15)

    surf = ax.plot_surface(
        x,
        y,
        throughput,
        cmap=CMAP,
        norm=norm,
        rcount=len(sizes),
        ccount=len(strides),
        linewidth=0,
        antialiased=True,
        shade=False,
    )

    # 挑选一半的大小作为 y 轴刻度，避免标签拥挤
    shown = list(range(0, len(sizes), 2))
    ax.set_yticks(log2_sizes[shown])
    ax.set_yticklabels([format_size(sizes[i]) for i in shown])
    ax.set_xticks([1, 8, 16, 32, 48])
    ax.set_xlim(1, strides.max())
    ax.set_ylim(log2_sizes.min(), log2_sizes.max())
    ax.set_zlim(0, z_max)
    ax.set_zticks(np.arange(0, z_max + 1, 20))

    ax.set_xlabel("步长（long 元素个数，1 long = 8 字节）", labelpad=8, fontsize=10)
    ax.set_ylabel("工作集大小", labelpad=14, fontsize=10)
    ax.set_zlabel("")  # 高度刻度由右侧色标统一标注，避免重复

    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color((0.988, 0.988, 0.984, 1.0))
        axis._axinfo["grid"].update(color=GRID, linewidth=0.6, linestyle="-")
        axis._axinfo["axisline"].update(color=AXIS, linewidth=0.8)
        axis._axinfo["tick"].update(color=AXIS)
        axis.label.set_color(INK_SECONDARY)
        axis.offsetText.set_color(INK_MUTED)

    ax.tick_params(axis="x", colors=INK_MUTED, labelsize=9, pad=2)
    ax.tick_params(axis="y", colors=INK_MUTED, labelsize=9, pad=4)
    ax.tick_params(axis="z", colors=INK_MUTED, labelsize=9, pad=4)
    ax.view_init(elev=32, azim=-52)

    cax = fig.add_axes([0.86, 0.31, 0.021, 0.38])
    cbar = fig.colorbar(surf, cax=cax)
    cbar.set_label("读吞吐量 (GB/s)", color=INK_SECONDARY, fontsize=10, labelpad=10)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=INK_MUTED, labelsize=9, length=0, pad=6)
    cbar.set_ticks(np.arange(0, z_max + 1, 20))

    fig.text(
        0.5,
        0.962,
        "Apple M2 存储器山",
        ha="center",
        va="top",
        fontsize=19,
        fontweight="bold",
        color=INK,
    )
    fig.text(
        0.5,
        0.920,
        "读取吞吐量随工作集大小与步长的变化 · P-core L1D 128 KB / L2 16 MB · 数据：memory_mountain.csv",
        ha="center",
        va="top",
        fontsize=9.5,
        color=INK_SECONDARY,
    )

    fig.savefig(out_path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def plot_heatmap(sizes, strides, throughput, out_path):
    """俯视热力图：颜色取对数尺度，便于看清 L1 / L2 / DRAM 的平台与空间局部性。"""
    n_sizes = len(sizes)
    n_strides = len(strides)

    vmin = max(throughput.min(), 1.0)
    vmax = throughput.max()
    norm = LogNorm(vmin=vmin, vmax=vmax)

    fig = plt.figure(figsize=(11.6, 7.4), facecolor=SURFACE)
    left, bottom, width, height = 0.105, 0.205, 0.70, 0.635
    ax = fig.add_axes([left, bottom, width, height])

    image = ax.imshow(
        throughput,
        origin="lower",
        aspect="auto",
        cmap=CMAP,
        norm=norm,
        interpolation="nearest",
        extent=[0.5, n_strides + 0.5, -0.5, n_sizes - 0.5],
    )

    ax.set_xticks([1, 4, 8, 12, 16, 24, 32, 48, 64])
    ax.set_yticks(np.arange(n_sizes))
    ax.set_yticklabels([format_size(s) for s in sizes])
    ax.set_xlabel("步长（long 元素个数，1 long = 8 字节）", fontsize=10.5, labelpad=9)
    ax.set_ylabel("工作集大小", fontsize=10.5, labelpad=10)
    ax.tick_params(axis="both", which="both", length=0, labelsize=9.5, colors=INK_SECONDARY, pad=6)
    for spine in ax.spines.values():
        spine.set_visible(False)

    # 在右侧标注两个 cache 容量边界（不遮挡热力图本身）
    x_edge = left + width
    boundaries = [
        (3.5, "P-core L1D 上限 128 KB"),
        (10.5, "P-core L2 上限 16 MB"),
    ]
    for row_boundary, label in boundaries:
        y_fig = bottom + height * ((row_boundary + 0.5) / n_sizes)
        fig.add_artist(
            Line2D(
                [x_edge + 0.006, x_edge + 0.020],
                [y_fig, y_fig],
                transform=fig.transFigure,
                color=AXIS,
                linewidth=0.8,
            )
        )
        fig.text(
            x_edge + 0.026,
            y_fig,
            label,
            va="center",
            ha="left",
            fontsize=9,
            color=INK_SECONDARY,
        )

    # 横向色标，放在热力图下方
    cax = fig.add_axes([left, 0.082, width, 0.020])
    cbar = fig.colorbar(image, cax=cax, orientation="horizontal")
    cbar.set_ticks([2, 5, 10, 20, 50, 100])
    cbar.set_ticklabels(["2", "5", "10", "20", "50", "100"])
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=INK_SECONDARY, labelsize=9, length=0, pad=5)
    cbar.ax.xaxis.set_minor_locator(NullLocator())
    cbar.set_label("读吞吐量 (GB/s，对数色标)", color=INK_SECONDARY, fontsize=9.5, labelpad=6)

    fig.text(
        left,
        0.955,
        "Apple M2 存储器山 · 热力图",
        ha="left",
        va="top",
        fontsize=17,
        fontweight="bold",
        color=INK,
    )
    fig.text(
        left,
        0.912,
        "颜色为对数尺度的读吞吐量；越靠左（步长越小）、越靠下（工作集越小），读吞吐量越高",
        ha="left",
        va="top",
        fontsize=9.5,
        color=INK_SECONDARY,
    )

    fig.savefig(out_path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    default_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="绘制 CSAPP 6.6.1 存储器山")
    parser.add_argument("--csv", type=Path, default=default_dir / "memory_mountain.csv", help="基准测试输出的 CSV")
    parser.add_argument("--out-dir", type=Path, default=default_dir, help="图片输出目录")
    args = parser.parse_args()

    setup_style()
    sizes, strides, throughput = load_data(args.csv)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    out_3d = args.out_dir / "memory_mountain_3d.png"
    out_heatmap = args.out_dir / "memory_mountain_heatmap.png"
    plot_3d(sizes, strides, throughput, out_3d)
    plot_heatmap(sizes, strides, throughput, out_heatmap)
    print(f"已生成：{out_3d}")
    print(f"已生成：{out_heatmap}")


if __name__ == "__main__":
    main()
