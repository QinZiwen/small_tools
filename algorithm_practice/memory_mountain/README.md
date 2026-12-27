# 存储器山（Memory Mountain）

对应 CSAPP 第 6.6.1 节的存储器山实验：固定读取一个 `long` 数组，改变**工作集大小**（体现时间局部性）和**访问步长**（体现空间局部性），测量读吞吐量，并画出当前 Mac 的存储器山。

## 测试机与结果

- 机型：MacBook Air（Mac14,2），Apple M2，8 核（4 性能核 + 4 能效核），16 GB 统一内存
- macOS `sysctl hw.perflevel*` 报告的缓存：
  - P-core：L1I 192 KB，L1D 128 KB，L2 16 MB（4 核共享）
  - E-core：L1D 64 KB，L2 4 MB（4 核共享）
- 测试程序通过 `pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0)` 尽量调度到 P-core 上运行；macOS 不提供硬亲和性绑定。
- 测量日期：2026-12-27

![3D 存储器山](memory_mountain_3d.png)

![存储器山热力图](memory_mountain_heatmap.png)

两张图都来自同一份 `memory_mountain.csv`：3D 图的 Z 轴（高度）和颜色都是线性尺度的吞吐量，呈现经典的“山”形；热力图用对数色标，便于看清 L1 / L2 / DRAM 的平台和细节。

## 关键结果

吞吐量单位为 GB/s（1 GB/s = 1000 MB/s，按 1 MB = 10^6 B 计）。

### 时间局部性：固定 stride = 1（部分工作集大小）

| 工作集大小 | 所在层级（P-core） | 读吞吐量 (GB/s) |
|---|---|---:|
| 16 KB | L1D | 80.8（首个测量点，受频率爬升影响，复测约 83） |
| 64 KB | L1D | **109.2（峰值）** |
| 128 KB | L1D | 107.5 |
| 256 KB | L2 | 91.0 |
| 1 MB | L2 | 92.5 |
| 8 MB | L2 | 88.8 |
| 16 MB | L2 边界（开始溢出） | 86.0 |
| 32 MB | L2 → DRAM 过渡 | 72.7 |
| 64 MB | DRAM | 61.8 |
| 256 MB | DRAM | 61.8 |

- `16 KB–128 KB`：数据基本在 128 KB L1D 内，吞吐量最高（约 106–109 GB/s）。
- `256 KB–8 MB`：L1 未命中但数据在 16 MB L2 内，吞吐量平台约 89–93 GB/s。`16 MB` 时数组再加上程序/栈等占用已经超出 L2，性能开始回落，所以实际的 L2 边界落在 8 MB 与 16 MB 之间。
- `≥ 64 MB`：数据来自 DRAM，单核向量化顺序读稳定在约 62 GB/s。

### 空间局部性：固定工作集 256 MB（DRAM）

| 步长（long 个数） | 字节步长 | 读吞吐量 (GB/s) |
|---:|---:|---:|
| 1 | 8 B | 61.8 |
| 2 | 16 B | 20.4 |
| 4 | 32 B | 15.6 |
| 8 | 64 B | 7.8 |
| 16 | 128 B | 2.9 |
| 32 | 256 B | 2.6 |
| 64 | 512 B | 2.3 |

- 步长从 1 增加到 16 个 `long`（8 B → 128 B，正好是一个 cache line），每次访问能复用的空间局部性逐渐消失：吞吐量从 61.8 GB/s 跌到 2.9 GB/s。
- 步长 ≥ 16 后基本每次访问都落到新的 cache line 上，吞吐量在 2–3 GB/s 左右，受 DRAM 访问延迟和单核可维持的并发未命中数限制。
- 步长 2–4 时，硬件预取器仍然有效，在大工作集上仍能维持约 15–20 GB/s。

### 读图时的几点说明

1. **stride = 1 的高墙**：`-O2` 下编译器（Apple clang）会为 `stride == 1` 生成 NEON 向量化读取路径（每轮 64 B），而 `stride >= 2` 走标量循环。因此 stride 1 → 2 的巨大落差同时包含 cache/空间局部性因素和编译器向量化因素；这是该测试内核的真实表现。
2. **L2 区域的锯齿**：热力图中 stride 24、48、64 等竖条在 256 KB–16 MB 区间有明暗起伏（例如 256 KB 时 stride 24 约 26.6 GB/s，而 stride 32 约 13.7 GB/s）。这是 M2 硬件预取器对特定步长的响应以及 cache 组映射共同造成的，多次复测可复现，并非计时错误。
3. **吞吐量的定义**：与 CSAPP 一致，按“实际加载的有用字节数 / 时间”计算，即每次访问只记 8 B（`sizeof(long)`），而不是按整个 cache line 或数组大小记账。所以大步长下的数值会很低。
4. **复测稳定性**：用同一程序复跑一遍后，960 个点的吞吐量比值中位数为 1.003（10%–90% 分位约 0.97–1.03），峰值在 107–109 GB/s 之间；趋势和平台边界稳定，具体数值会有几个百分点的波动。
5. 本机 `sysctl` 没有单独暴露 SLC 大小，图中不再细分 SLC，只按 L1D / L2 / DRAM 三个主要平台解读。

## 测试方法

- 测试元素类型为 `long`（本机 8 字节）。
- 工作集大小：16 KB 到 256 MB，共 15 个 2 的幂；步长：1 到 64 个 `long`（8 B 到 512 B），共 64 个。合计 960 个 `(size, stride)` 组合。
- 每个组合：
  1. 先预热一遍；
  2. 动态校准 `passes`，使一次 trial 耗时约 8 ms（先保证测量至少 1 ms，再按比例放大，避免 `clock_gettime` 在极短时间内的量化误差）；
  3. 重复 3 次 trial，取最短时间；
  4. `throughput = loads_per_pass × 8 B × passes / best_time / 10^6`（MB/s）。
- 一次性分配并初始化 256 MB 缓冲区，各工作集大小复用同一个缓冲区的前缀；初始化时已触碰所有页，避免计时期间缺页。
- 用 `volatile` 汇变量 + 内联汇编内存屏障防止编译器消除读取循环；读取循环标记为 `noinline`，保证计时的就是访存代码。
- 程序中的可调参数位于 `memory_mountain.c` 顶部：`MIN_SIZE`、`MAX_SIZE`、`MAX_STRIDE`、`TRIALS`、`TARGET_TRIAL_SEC` 等。

### CSV 字段

| 列名 | 含义 |
|---|---|
| `size_bytes` | 工作集大小（字节） |
| `stride_elements` | 步长（`long` 元素个数） |
| `throughput_mb_s` | 读吞吐量（MB/s，1 MB = 10^6 B） |
| `passes` | 每次 trial 遍历数组的遍数 |
| `min_trial_ms` | 3 次 trial 中最短一次的耗时（毫秒，包含 `passes` 遍） |

## 文件

| 文件 | 说明 |
|---|---|
| `memory_mountain.c` | 基准测试程序 |
| `CMakeLists.txt` | CMake 目标（已挂到 `algorithm_practice/CMakeLists.txt`） |
| `plot_memory_mountain.py` | 读取 CSV，生成 3D 图和热力图 |
| `memory_mountain.csv` | 本次测量得到的 960 行原始数据 |
| `memory_mountain_3d.png` | 经典 3D 存储器山 |
| `memory_mountain_heatmap.png` | 对数色标热力图 |

## 编译与运行

### 直接编译

```bash
cd algorithm_practice/memory_mountain
cc -std=c11 -O2 -Wall -Wextra -o memory_mountain memory_mountain.c
./memory_mountain memory_mountain.csv
```

完整测试约需 25 秒，期间终端会输出进度。

### 使用仓库的 CMake

```bash
# 在仓库根目录执行
cmake -S . -B build
cmake --build build --target memory_mountain
./build/algorithm_practice/memory_mountain/memory_mountain \
    algorithm_practice/memory_mountain/memory_mountain.csv
```

### 重新绘图

需要 Python 3 + `numpy` + `matplotlib`。本机默认的 `/usr/bin/python3` 没装 matplotlib，可用 miniconda 里的 Python 3.12：

```bash
cd algorithm_practice/memory_mountain
~/miniconda3/bin/python3.12 plot_memory_mountain.py
# 也可以指定输入输出位置
~/miniconda3/bin/python3.12 plot_memory_mountain.py --csv memory_mountain.csv --out-dir .
```
