# Generated Benchmark Tables

Generated: 2026-12-20T10:23:13.323394+00:00

All timings are milliseconds (ms). `steady` = warmed JVM (5 warm-up runs), Kotlin/Native (3), Rust (3); one measured invocation per fresh process sample. P95 uses linear interpolation (Hyndman-Fan type 7). `stdev` is sample standard deviation.

## 1. Steady-State — Median Time (ms)

| Case | Kotlin/JVM | Kotlin/Native | Rust | Fastest |
|---|---|---|---|---|
| `fib` | 491.928 | 305.173 | 241.087 🏆 | Rust |
| `primes` | 269.197 | 255.904 | 236.852 🏆 | Rust |
| `matmul` | 295.738 | 805.497 | 240.918 🏆 | Rust |
| `sort` | 132.771 | 141.744 | 127.714 🏆 | Rust |
| `hash` | 251.747 | 252.002 | 251.521 🏆 | Rust |
| `alloc_objects` | 204.763 | 327.828 | 40.567 🏆 | Rust |
| `collections` | 262.281 | 314.365 | 20.033 🏆 | Rust |
| `array_primitive` | 26.656 🏆 | 55.167 | 28.118 | Kotlin/JVM |
| `object_graph` | 33.507 🏆 | 130.268 | 94.198 | Kotlin/JVM |
| `retention` | 60.807 🏆 | 130.697 | 64.240 | Kotlin/JVM |
| `gc_stress` | 532.266 | 808.329 | 71.209 🏆 | Rust |
| `parallel_cpu_w1` | 860.945 | 532.940 | 426.703 🏆 | Rust |
| `parallel_cpu_w2` | 530.171 | 330.143 | 259.325 🏆 | Rust |
| `parallel_cpu_w4` | 266.174 | 165.505 | 129.570 🏆 | Rust |
| `parallel_cpu_w6` | 177.738 | 110.921 | 91.749 🏆 | Rust |
| `parallel_cpu_w8` | 144.956 | 108.770 | 88.567 🏆 | Rust |
| `producer_consumer` | 10.157 🏆 | 75.799 | 191.085 | Kotlin/JVM |
| `shared_workload` | 110.531 | 106.245 🏆 | 113.196 | Kotlin/Native |

## 2. Steady-State — P95 Time (ms)

| Case | Kotlin/JVM | Kotlin/Native | Rust |
|---|---|---|---|
| `fib` | 493.113 | 308.241 | 257.420 |
| `primes` | 300.419 | 284.502 | 250.435 |
| `matmul` | 312.735 | 809.119 | 269.280 |
| `sort` | 133.828 | 142.438 | 128.192 |
| `hash` | 253.561 | 253.809 | 251.762 |
| `alloc_objects` | 219.791 | 331.859 | 41.415 |
| `collections` | 368.967 | 372.086 | 39.148 |
| `array_primitive` | 28.291 | 68.872 | 31.835 |
| `object_graph` | 39.961 | 163.071 | 96.757 |
| `retention` | 61.823 | 136.450 | 68.259 |
| `gc_stress` | 615.965 | 848.220 | 73.753 |
| `parallel_cpu_w1` | 865.761 | 536.526 | 441.203 |
| `parallel_cpu_w2` | 532.962 | 331.334 | 278.321 |
| `parallel_cpu_w4` | 267.192 | 166.490 | 136.689 |
| `parallel_cpu_w6` | 183.263 | 120.673 | 104.426 |
| `parallel_cpu_w8` | 149.961 | 111.354 | 90.349 |
| `producer_consumer` | 10.630 | 78.475 | 207.419 |
| `shared_workload` | 110.814 | 106.947 | 115.053 |

## 3. Steady-State — Full Statistics (median / mean / min / max / stdev / P95, ms)

| Case | Tech | Median | Mean | Min | Max | Stdev | P95 |
|---|---|---|---|---|---|---|---|
| `fib` | Kotlin/JVM | 491.928 | 492.002 | 491.181 | 493.223 | 0.680 | 493.113 |
| `fib` | Kotlin/Native | 305.173 | 305.557 | 303.435 | 309.925 | 1.752 | 308.241 |
| `fib` | Rust | 241.087 | 243.692 | 237.103 | 261.612 | 7.265 | 257.420 |
| `primes` | Kotlin/JVM | 269.197 | 274.063 | 256.970 | 313.129 | 15.857 | 300.419 |
| `primes` | Kotlin/Native | 255.904 | 260.738 | 244.185 | 284.862 | 14.022 | 284.502 |
| `primes` | Rust | 236.852 | 237.409 | 224.768 | 264.061 | 9.450 | 250.435 |
| `matmul` | Kotlin/JVM | 295.738 | 297.029 | 282.139 | 313.067 | 9.927 | 312.735 |
| `matmul` | Kotlin/Native | 805.497 | 805.517 | 800.953 | 811.223 | 2.790 | 809.119 |
| `matmul` | Rust | 240.918 | 245.819 | 230.267 | 272.735 | 14.289 | 269.280 |
| `sort` | Kotlin/JVM | 132.771 | 132.389 | 129.451 | 133.850 | 1.354 | 133.828 |
| `sort` | Kotlin/Native | 141.744 | 141.860 | 141.486 | 142.501 | 0.346 | 142.438 |
| `sort` | Rust | 127.714 | 127.818 | 127.244 | 128.198 | 0.296 | 128.192 |
| `hash` | Kotlin/JVM | 251.747 | 252.070 | 251.490 | 253.619 | 0.735 | 253.561 |
| `hash` | Kotlin/Native | 252.002 | 252.255 | 251.805 | 253.850 | 0.701 | 253.809 |
| `hash` | Rust | 251.521 | 251.564 | 251.370 | 251.815 | 0.131 | 251.762 |
| `alloc_objects` | Kotlin/JVM | 204.763 | 196.048 | 123.162 | 226.893 | 32.980 | 219.791 |
| `alloc_objects` | Kotlin/Native | 327.828 | 327.544 | 320.107 | 331.987 | 3.548 | 331.859 |
| `alloc_objects` | Rust | 40.567 | 40.661 | 39.730 | 41.588 | 0.550 | 41.415 |
| `collections` | Kotlin/JVM | 262.281 | 261.245 | 184.256 | 410.503 | 62.981 | 368.967 |
| `collections` | Kotlin/Native | 314.365 | 326.778 | 302.009 | 389.587 | 26.424 | 372.086 |
| `collections` | Rust | 20.033 | 23.101 | 18.631 | 54.026 | 9.694 | 39.148 |
| `array_primitive` | Kotlin/JVM | 26.656 | 26.875 | 25.671 | 28.365 | 0.969 | 28.291 |
| `array_primitive` | Kotlin/Native | 55.167 | 55.357 | 39.247 | 69.134 | 8.702 | 68.872 |
| `array_primitive` | Rust | 28.118 | 28.564 | 26.165 | 33.016 | 1.784 | 31.835 |
| `object_graph` | Kotlin/JVM | 33.507 | 31.949 | 22.811 | 43.594 | 6.163 | 39.961 |
| `object_graph` | Kotlin/Native | 130.268 | 122.782 | 92.307 | 171.651 | 27.046 | 163.071 |
| `object_graph` | Rust | 94.198 | 94.487 | 92.348 | 98.485 | 1.607 | 96.757 |
| `retention` | Kotlin/JVM | 60.807 | 60.974 | 60.231 | 62.166 | 0.575 | 61.823 |
| `retention` | Kotlin/Native | 130.697 | 132.233 | 129.626 | 136.577 | 2.693 | 136.450 |
| `retention` | Rust | 64.240 | 64.113 | 60.472 | 71.922 | 2.882 | 68.259 |
| `gc_stress` | Kotlin/JVM | 532.266 | 540.237 | 486.279 | 626.365 | 39.982 | 615.965 |
| `gc_stress` | Kotlin/Native | 808.329 | 810.875 | 769.165 | 865.962 | 25.692 | 848.220 |
| `gc_stress` | Rust | 71.209 | 71.304 | 69.467 | 73.861 | 1.423 | 73.753 |
| `parallel_cpu_w1` | Kotlin/JVM | 860.945 | 861.961 | 860.223 | 866.731 | 2.194 | 865.761 |
| `parallel_cpu_w1` | Kotlin/Native | 532.940 | 533.342 | 531.097 | 536.793 | 1.994 | 536.526 |
| `parallel_cpu_w1` | Rust | 426.703 | 427.767 | 416.620 | 449.333 | 9.149 | 441.203 |
| `parallel_cpu_w2` | Kotlin/JVM | 530.171 | 530.943 | 529.707 | 533.019 | 1.324 | 532.962 |
| `parallel_cpu_w2` | Kotlin/Native | 330.143 | 329.919 | 328.590 | 332.416 | 1.044 | 331.334 |
| `parallel_cpu_w2` | Rust | 259.325 | 263.041 | 255.963 | 278.517 | 8.079 | 278.321 |
| `parallel_cpu_w4` | Kotlin/JVM | 266.174 | 266.218 | 264.988 | 267.239 | 0.725 | 267.192 |
| `parallel_cpu_w4` | Kotlin/Native | 165.505 | 165.611 | 164.479 | 166.520 | 0.667 | 166.490 |
| `parallel_cpu_w4` | Rust | 129.570 | 131.280 | 128.365 | 138.033 | 3.256 | 136.689 |
| `parallel_cpu_w6` | Kotlin/JVM | 177.738 | 178.665 | 177.344 | 187.447 | 2.761 | 183.263 |
| `parallel_cpu_w6` | Kotlin/Native | 110.921 | 112.537 | 109.665 | 133.939 | 6.463 | 120.673 |
| `parallel_cpu_w6` | Rust | 91.749 | 91.902 | 85.874 | 110.528 | 6.864 | 104.426 |
| `parallel_cpu_w8` | Kotlin/JVM | 144.956 | 145.448 | 141.078 | 156.203 | 3.492 | 149.961 |
| `parallel_cpu_w8` | Kotlin/Native | 108.770 | 107.140 | 96.586 | 111.466 | 4.341 | 111.354 |
| `parallel_cpu_w8` | Rust | 88.567 | 87.200 | 80.798 | 90.829 | 3.335 | 90.349 |
| `producer_consumer` | Kotlin/JVM | 10.157 | 10.127 | 9.280 | 10.744 | 0.411 | 10.630 |
| `producer_consumer` | Kotlin/Native | 75.799 | 75.849 | 70.662 | 79.248 | 2.172 | 78.475 |
| `producer_consumer` | Rust | 191.085 | 193.314 | 185.979 | 227.403 | 10.580 | 207.419 |
| `shared_workload` | Kotlin/JVM | 110.531 | 110.245 | 106.786 | 111.041 | 1.056 | 110.814 |
| `shared_workload` | Kotlin/Native | 106.245 | 106.041 | 101.989 | 107.268 | 1.265 | 106.947 |
| `shared_workload` | Rust | 113.196 | 112.395 | 109.032 | 116.143 | 2.188 | 115.053 |

## 4. Kotlin/JVM — Cold (no JIT warm-up) vs Warmed Steady State

Cold samples are fresh processes with `--warmup 0 --iters 1`; timings are the internal first invocation, excluding process startup (startup is measured separately). Values are medians in ms.

| Case | Cold JVM median | Warmed JVM median | Warmed speedup |
|---|---|---|---|
| `fib` | 492.420 | 491.928 | 1.00x |
| `primes` | 252.445 | 269.197 | 0.94x |
| `matmul` | 433.379 | 295.738 | 1.47x |
| `sort` | 160.508 | 132.771 | 1.21x |
| `hash` | 258.492 | 251.747 | 1.03x |
| `alloc_objects` | 389.648 | 204.763 | 1.90x |
| `collections` | 309.834 | 262.281 | 1.18x |
| `array_primitive` | 35.710 | 26.656 | 1.34x |
| `object_graph` | 82.436 | 33.507 | 2.46x |
| `retention` | 96.851 | 60.807 | 1.59x |
| `gc_stress` | 669.739 | 532.266 | 1.26x |
| `parallel_cpu_w1` | 863.860 | 860.945 | 1.00x |
| `parallel_cpu_w2` | 533.954 | 530.171 | 1.01x |
| `parallel_cpu_w4` | 270.663 | 266.174 | 1.02x |
| `parallel_cpu_w6` | 187.056 | 177.738 | 1.05x |
| `parallel_cpu_w8` | 147.006 | 144.956 | 1.01x |
| `producer_consumer` | 102.051 | 10.157 | 10.05x |
| `shared_workload` | 122.911 | 110.531 | 1.11x |

## 5. Peak RSS per Sample (MiB, median of per-process max RSS)

| Case | Kotlin/JVM | Kotlin/Native | Rust |
|---|---|---|---|
| `fib` | 57.5 | 18.2 | 18.2 |
| `primes` | 234.0 | 61.8 | 30.7 |
| `matmul` | 148.9 | 27.8 | 18.2 |
| `sort` | 106.5 | 19.1 | 18.2 |
| `hash` | 87.8 | 36.5 | 34.1 |
| `alloc_objects` | 1,395.4 | 461.9 | 154.7 |
| `collections` | 893.6 | 488.6 | 78.4 |
| `array_primitive` | 182.9 | 248.1 | 124.2 |
| `object_graph` | 335.7 | 115.0 | 66.1 |
| `retention` | 290.9 | 132.0 | 98.2 |
| `gc_stress` | 1,170.2 | 71.3 | 18.2 |
| `parallel_cpu_w1` | 57.2 | 18.2 | 18.2 |
| `parallel_cpu_w2` | 56.7 | 18.2 | 18.2 |
| `parallel_cpu_w4` | 58.9 | 18.2 | 18.2 |
| `parallel_cpu_w6` | 58.8 | 18.2 | 18.2 |
| `parallel_cpu_w8` | 60.7 | 18.2 | 18.2 |
| `producer_consumer` | 89.4 | 18.2 | 18.2 |
| `shared_workload` | 58.4 | 18.2 | 18.2 |

## 6. Startup Performance (ms)

Measured from immediately before spawning the process until the first `READY` line is read from stdout. Warmed steady state is not included. JVM startup uses default JVM flags.

| Tech | Startup median | Mean | Min | Max | P95 | Total process median | Mean max RSS (MiB) |
|---|---|---|---|---|---|---|---|
| Kotlin/JVM | 36.207 | 36.414 | 35.284 | 39.056 | 37.966 | 40.580 | 44.8 |
| Kotlin/Native | 2.040 | 2.130 | 1.910 | 4.041 | 2.253 | 2.387 | 18.4 |
| Rust | 1.339 | 1.336 | 1.190 | 1.550 | 1.495 | 1.446 | 18.4 |

## 7. Build Time and Artifact Size

| Tech | Clean build median | Artifact / runtime dependency |
|---|---|---|
| Kotlin/JVM | 5.66 s | 1,807,499 B fat JAR (+ JVM runtime) |
| Kotlin/Native | 17.28 s | 574,696 B exe (stripped 420,528 B) |
| Rust | 2.86 s | 446,872 B exe (stripped 355,944 B) |
| JVM runtime (installed JDK) | — | 403,908,435 B |
| JVM minimal jlink image | — | 42,236,336 B |

## 8. GC / Allocation Analysis (dedicated mode)

### Kotlin/JVM (`gc_stress`, 256m–1g heap, 3 measured iterations per collector)

| Collector | Measured mean ms | Alloc/iter MB | Alloc rate MB/s | GC count Δ | GC time Δ ms | GC % of wall | Log events | Log total pause ms | Log max pause ms |
|---|---|---|---|---|---|---|---|---|---|
| g1 | 488.884 | 864.0 | 1,767.3 | 52.0 | 845.0 | 57.61 | 92 | 1,411.4 | 87.587 |
| zgc | 203.757 | 960.0 | 4,711.5 | 24.0 | 66.0 | 10.80 | 9 | 143.0 | 37.000 |
| serial | 301.186 | 864.0 | 2,868.7 | 36.0 | 471.0 | 52.13 | 48 | 696.0 | 21.584 |

### Kotlin/Native (`gc_stress`, runtime GC logging binary; timings include logging overhead)

| Measured mean ms | GC epochs | Total epoch GC ms | Max pause ms | Mutator pause total ms | Max mutator pause ms | Heap before max MB | Heap after max MB | Objects swept total |
|---|---|---|---|---|---|---|---|---|
| 928.156 | 234 | 1,947.1 | 0.314 | 1,090.5 | 9.214 | 73.1 | 65.1 | 95,000,109 |

### Rust (`gc_stress`, counting `GlobalAlloc`; timings include atomic counters)

| Measured mean ms | Alloc total MB | Dealloc total MB | Alloc rate MB/s | Dealloc rate MB/s | Alloc calls | Dealloc calls | Peak live MB |
|---|---|---|---|---|---|---|---|
| 69.922 | 1,152.0 | 1,152.0 | 5,491.8 | 5,491.8 | 75 | 72 | 16.0 |

## 9. Winners and Relative Cost

Fastest technology per case by median steady-state time. Ties would be credited to each tied technology.

| Case | Group | Fastest | Kotlin/JVM rel. | Kotlin/Native rel. | Rust rel. |
|---|---|---|---|---|---|
| `fib` | CPU | Rust | 2.040x | 1.266x | 1.000x |
| `primes` | CPU | Rust | 1.137x | 1.080x | 1.000x |
| `matmul` | CPU | Rust | 1.228x | 3.343x | 1.000x |
| `sort` | CPU | Rust | 1.040x | 1.110x | 1.000x |
| `hash` | CPU | Rust | 1.001x | 1.002x | 1.000x |
| `alloc_objects` | Memory | Rust | 5.048x | 8.081x | 1.000x |
| `collections` | Memory | Rust | 13.092x | 15.692x | 1.000x |
| `array_primitive` | Memory | Kotlin/JVM | 1.000x | 2.070x | 1.055x |
| `object_graph` | Memory | Kotlin/JVM | 1.000x | 3.888x | 2.811x |
| `retention` | Memory | Kotlin/JVM | 1.000x | 2.149x | 1.056x |
| `gc_stress` | Memory | Rust | 7.475x | 11.351x | 1.000x |
| `parallel_cpu_w1` | Concurrency | Rust | 2.018x | 1.249x | 1.000x |
| `parallel_cpu_w2` | Concurrency | Rust | 2.044x | 1.273x | 1.000x |
| `parallel_cpu_w4` | Concurrency | Rust | 2.054x | 1.277x | 1.000x |
| `parallel_cpu_w6` | Concurrency | Rust | 1.937x | 1.209x | 1.000x |
| `parallel_cpu_w8` | Concurrency | Rust | 1.637x | 1.228x | 1.000x |
| `producer_consumer` | Concurrency | Kotlin/JVM | 1.000x | 7.463x | 18.814x |
| `shared_workload` | Concurrency | Kotlin/Native | 1.040x | 1.000x | 1.065x |

| Scope | Cases | JVM wins | Native wins | Rust wins | JVM geo-mean rel. | Native geo-mean rel. | Rust geo-mean rel. |
|---|---|---|---|---|---|---|---|
| CPU | 5 | 0 | 0 | 5 | 1.243x | 1.384x | 1.000x |
| Memory | 6 | 3 | 0 | 3 | 2.812x | 5.404x | 1.210x |
| Concurrency | 7 | 1 | 1 | 5 | 1.609x | 1.560x | 1.535x |
| All | 18 | 4 | 1 | 13 | 1.804x | 2.283x | 1.259x |

Geometric mean relative time is `median(case, tech) / min_tech(median(case, tech))` averaged in log space; 1.000x is the fastest time in every case. It is a compact summary only and does not replace per-case results.

## 10. Checksum Validation

All checksums match across languages/modes: **True**.

| Case | Match | Checksum |
|---|---|---|
| `fib` | ✅ | 102334155 |
| `primes` | ✅ | 1857859:26942805919966:30000000 |
| `matmul` | ✅ | 6694 |
| `sort` | ✅ | 5158018302696482617 |
| `hash` | ✅ | 86179d1e8d07b765 |
| `alloc_objects` | ✅ | 3133750222618395877 |
| `collections` | ✅ | 49999995000000 |
| `array_primitive` | ✅ | 17179863807842816 |
| `object_graph` | ✅ | 2199020109825 |
| `retention` | ✅ | 12834570240 |
| `gc_stress` | ✅ | -693351223566158875 |
| `parallel_cpu_w1` | ✅ | 179164224 |
| `parallel_cpu_w2` | ✅ | 179164224 |
| `parallel_cpu_w4` | ✅ | 179164224 |
| `parallel_cpu_w6` | ✅ | 179164224 |
| `parallel_cpu_w8` | ✅ | 179164224 |
| `producer_consumer` | ✅ | 19999900000:200000 |
| `shared_workload` | ✅ | 12000000 |
| `startup` | ✅ | 196418 |

