/*
 * memory_mountain.c - CSAPP 6.6.1 的存储器山（Memory Mountain）测试程序。
 *
 * 固定读一个 long 数组，遍历不同的工作集大小（working set size）和步长（stride），
 * 测量每次访问真正读取到的字节数对应的吞吐量（MB/s，1 MB = 10^6 B）。
 *
 * 输出 CSV：
 *   size_bytes,stride_elements,throughput_mb_s,passes,min_trial_ms
 *
 * 用法：
 *   ./memory_mountain [output.csv]
 */

#ifdef __APPLE__
#define _DARWIN_C_SOURCE /* 让 pthread/qos.h 暴露 QOS_CLASS_* 等扩展接口 */
#endif
#define _POSIX_C_SOURCE 200809L

#ifdef __APPLE__
#include <pthread/qos.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define MIN_SIZE ((size_t)1 << 14) /* 16 KB */
#define MAX_SIZE ((size_t)1 << 28) /* 256 MB，覆盖 Apple M2 P-core 的 L1(128KB) 和 L2(16MB) */
#define MAX_STRIDE 64              /* 步长 1..64 个 long，即 8..512 字节 */
#define TRIALS 3                   /* 每个 (size, stride) 重复测量次数，取最小值 */
#define TARGET_TRIAL_SEC 0.008     /* 单次 trial 的目标耗时 */
#define MAX_PASSES 200000

static volatile long sink; /* 防止编译器把整个读取循环优化掉 */

static double now_seconds(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

/*
 * 对数组做 passes 遍步长为 stride 的读取并累加。
 * noinline 保证计时的就是这段访存循环。
 */
__attribute__((noinline))
static long read_strided(const long* data, size_t elems, size_t stride, size_t passes) {
    long result = 0;
    for (size_t p = 0; p < passes; p++) {
        for (size_t i = 0; i < elems; i += stride) {
            result += data[i];
        }
        /* 阻止编译器把多遍重复读取合并/消除 */
        __asm__ __volatile__("" : "+r"(result) : : "memory");
    }
    return result;
}

static double time_batch(const long* data, size_t elems, size_t stride, size_t passes) {
    double start = now_seconds();
    long result = read_strided(data, elems, stride, passes);
    double elapsed = now_seconds() - start;
    sink = result;
    return elapsed;
}

static void measure(size_t size, size_t stride, const long* data, FILE* out) {
    size_t elems = size / sizeof(long);
    size_t loads_per_pass = (elems + stride - 1) / stride;
    double bytes_per_pass = (double)loads_per_pass * (double)sizeof(long);

    /* 预热一遍，让数据进入对应层级的 cache，并让 CPU 进入稳定状态 */
    sink = read_strided(data, elems, stride, 1);

    /*
     * 校准 passes：
     * 1) 先让一批读取至少持续 1ms，避免 clock_gettime 在极短时间内的量化误差；
     * 2) 再按比例放大，使每次 trial 的耗时接近 TARGET_TRIAL_SEC。
     */
    size_t passes = 1;
    double elapsed = time_batch(data, elems, stride, passes);
    while (elapsed < 0.001 && passes < MAX_PASSES) {
        double ratio = elapsed > 0.0 ? (0.001 * 0.9 / elapsed) : 16.0;
        if (ratio < 2.0) {
            ratio = 2.0;
        }
        size_t next = (size_t)((double)passes * ratio) + 1;
        if (next > MAX_PASSES) {
            next = MAX_PASSES;
        }
        passes = next;
        elapsed = time_batch(data, elems, stride, passes);
    }
    if (elapsed > 0.0 && elapsed < TARGET_TRIAL_SEC) {
        size_t next = (size_t)((double)passes * (TARGET_TRIAL_SEC / elapsed) + 0.5);
        if (next > MAX_PASSES) {
            next = MAX_PASSES;
        }
        if (next < 1) {
            next = 1;
        }
        passes = next;
    }

    double best_sec = 1e30;
    for (int t = 0; t < TRIALS; t++) {
        elapsed = time_batch(data, elems, stride, passes);
        if (elapsed < best_sec) {
            best_sec = elapsed;
        }
    }

    double throughput_mb_s = bytes_per_pass * (double)passes / best_sec / 1e6;
    double trial_ms = best_sec * 1e3;

    fprintf(out, "%zu,%zu,%.2f,%zu,%.3f\n", size, stride, throughput_mb_s, passes, trial_ms);
}

int main(int argc, char** argv) {
#ifdef __APPLE__
    /* 尽量调度到性能核（P-core）上运行，避免测到 E-core 的 64KB L1 / 4MB L2 */
    pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0);
#endif

    FILE* out = stdout;
    if (argc > 1) {
        out = fopen(argv[1], "w");
        if (out == NULL) {
            perror("fopen");
            return 1;
        }
    }

    long* data = NULL;
    if (posix_memalign((void**)&data, 128, MAX_SIZE) != 0) {
        fprintf(stderr, "failed to allocate %zu bytes\n", MAX_SIZE);
        if (out != stdout) {
            fclose(out);
        }
        return 1;
    }

    /* 初始化全部元素，同时把 MAX_SIZE 的虚拟内存页实际映射到物理页，避免计时期间发生缺页 */
    size_t total_elems = MAX_SIZE / sizeof(long);
    for (size_t i = 0; i < total_elems; i++) {
        data[i] = (long)i;
    }

    fprintf(out, "size_bytes,stride_elements,throughput_mb_s,passes,min_trial_ms\n");
    for (size_t size = MIN_SIZE; size <= MAX_SIZE; size <<= 1) {
        for (size_t stride = 1; stride <= MAX_STRIDE; stride++) {
            measure(size, stride, data, out);
        }
        fflush(out);
        fprintf(stderr, "size %8zu bytes done\n", size);
    }

    free(data);
    if (out != stdout) {
        fclose(out);
    }
    return 0;
}
