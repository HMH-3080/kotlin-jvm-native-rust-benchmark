# Tuning Round — Generated Tables

Generated: 2026-12-20T12:06:23.485267+00:00

Values are milliseconds unless noted. Baseline = original 13-sample run; tuning final suite = 7 fresh-process samples per case/profile, same warm-up counts (5 JVM, 3 Native). Positive Δ% means faster than baseline. `Flags-G1` and `Modern-*` are compared against the historical baseline and (in the JSON/CSV) against the same-session baseline rerun.

**Checksum validation:** PASS

## 1. Aggregate Summary

| Profile | Description | Geomean time vs baseline (speed) | Geomean vs same-session control | Improved / Regressed / Neutral (>±1%) | Beats Rust |
|---|---|---|---|---|---|
| Baseline rerun | JVM baseline: Kotlin 2.3.21, JDK 24, G1, 512m-2g | 0.9575× (+4.4%) | control | 7 / 3 / 8 | 5 / 18 |
| Flags-G1 (1g–3g) | JVM flags only: Kotlin 2.3.21, JDK 24, G1, 1g-3g adaptive | 0.9528× (+5.0%) | +0.5% | 7 / 2 / 9 | 6 / 18 |
| Modern-G1 (JDK26/KT2.5) | Modern balanced: Kotlin 2.5.0, JDK 26, G1, 512m-2g | 0.8581× (+16.5%) | +11.6% | 8 / 3 / 7 | 6 / 18 |
| Modern-Parallel (JDK26/KT2.5) | Modern throughput: Kotlin 2.5.0, JDK 26, ParallelGC, 3g fixed + AlwaysPreTouch | 0.7239× (+38.1%) | +32.3% | 10 / 2 / 6 | 6 / 18 |
| K/N baseline rerun | Kotlin/Native baseline 2.3.21, -opt | 0.9611× (+4.0%) | control | 4 / 1 / 13 | 4 / 18 |
| K/N 2.5.0 | Kotlin/Native 2.5.0, -opt | 0.9049× (+10.5%) | +6.2% | 10 / 2 / 6 | 4 / 18 |

## 2. JVM Steady-State — Median and Δ% vs Baseline

| Case | Baseline | Baseline rerun | Flags-G1 | Modern-G1 | Modern-Parallel | RSS Base | RSS Modern-G1 | RSS Mod-Par |
|---|---|---|---|---|---|---|---|---|
| `fib` | 491.928 | 491.844 (+0.0%) | 491.574 (+0.1%) | 492.713 (-0.2%) | 491.600 (+0.1%) | 55.8 | 54.1 | 3,126.8 |
| `primes` | 269.197 | 240.332 (+10.7%) | 242.319 (+10.0%) | 239.382 (+11.1%) | 231.397 (+14.0%) | 238.3 | 230.3 | 3,128.7 |
| `matmul` | 295.738 | 283.311 (+4.2%) | 287.618 (+2.7%) | 81.347 (+72.5%) | 140.153 (+52.6%) | 148.7 | 147.2 | 3,129.4 |
| `sort` | 132.771 | 132.703 (+0.1%) | 132.812 (-0.0%) | 131.851 (+0.7%) | 131.339 (+1.1%) | 106.2 | 104.2 | 3,128.6 |
| `hash` | 251.747 | 251.736 (+0.0%) | 251.652 (+0.0%) | 251.682 (+0.0%) | 251.586 (+0.1%) | 89.7 | 87.1 | 3,127.0 |
| `alloc_objects` | 204.763 | 147.288 (+28.1%) | 243.598 (-19.0%) | 169.770 (+17.1%) | 55.112 (+73.1%) | 1,431.8 | 1,753.2 | 3,127.1 |
| `collections` | 262.281 | 242.417 (+7.6%) | 147.061 (+43.9%) | 150.495 (+42.6%) | 46.001 (+82.5%) | 1,232.2 | 1,388.1 | 3,127.9 |
| `array_primitive` | 26.656 | 25.898 (+2.8%) | 24.207 (+9.2%) | 24.562 (+7.9%) | 23.381 (+12.3%) | 183.2 | 180.7 | 3,128.4 |
| `object_graph` | 33.507 | 24.397 (+27.2%) | 24.257 (+27.6%) | 26.456 (+21.0%) | 23.497 (+29.9%) | 336.7 | 458.5 | 3,126.6 |
| `retention` | 60.807 | 61.849 (-1.7%) | 60.932 (-0.2%) | 61.565 (-1.2%) | 59.986 (+1.4%) | 290.7 | 288.3 | 3,127.6 |
| `gc_stress` | 532.266 | 596.138 (-12.0%) | 510.955 (+4.0%) | 366.480 (+31.1%) | 137.700 (+74.1%) | 1,179.8 | 2,014.9 | 3,127.6 |
| `parallel_cpu_w1` | 860.945 | 860.618 (+0.0%) | 860.534 (+0.0%) | 860.883 (+0.0%) | 860.903 (+0.0%) | 57.4 | 57.3 | 3,128.0 |
| `parallel_cpu_w2` | 530.171 | 530.207 (-0.0%) | 530.038 (+0.0%) | 529.898 (+0.1%) | 530.205 (-0.0%) | 57.8 | 57.4 | 3,127.9 |
| `parallel_cpu_w4` | 266.174 | 265.765 (+0.2%) | 265.761 (+0.2%) | 265.990 (+0.1%) | 266.056 (+0.0%) | 59.0 | 57.4 | 3,127.9 |
| `parallel_cpu_w6` | 177.738 | 177.862 (-0.1%) | 177.800 (-0.0%) | 178.430 (-0.4%) | 177.838 (-0.1%) | 58.7 | 57.5 | 3,128.2 |
| `parallel_cpu_w8` | 144.956 | 145.781 (-0.6%) | 144.309 (+0.4%) | 151.077 (-4.2%) | 152.345 (-5.1%) | 61.4 | 57.5 | 3,128.2 |
| `producer_consumer` | 10.157 | 9.766 (+3.8%) | 11.717 (-15.4%) | 9.978 (+1.8%) | 9.111 (+10.3%) | 92.4 | 88.2 | 3,132.9 |
| `shared_workload` | 110.531 | 114.358 (-3.5%) | 109.419 (+1.0%) | 116.630 (-5.5%) | 117.170 (-6.0%) | 56.2 | 57.5 | 3,128.0 |

## 3. Kotlin/Native Steady-State — Median and Δ% vs Baseline

| Case | Baseline | K/N baseline rerun | K/N 2.5.0 | K/N 2.5.0 vs rerun | RSS K/N 2.5.0 |
|---|---|---|---|---|---|
| `fib` | 305.173 | 303.677 (+0.5%) | 283.868 (+7.0%) | +6.5% | 18.4 |
| `primes` | 255.904 | 256.305 (-0.2%) | 256.725 (-0.3%) | -0.2% | 61.5 |
| `matmul` | 805.497 | 810.571 (-0.6%) | 810.888 (-0.7%) | -0.0% | 27.7 |
| `sort` | 141.744 | 142.107 (-0.3%) | 146.333 (-3.2%) | -3.0% | 18.9 |
| `hash` | 252.002 | 251.891 (+0.0%) | 251.842 (+0.1%) | +0.0% | 36.6 |
| `alloc_objects` | 327.828 | 325.225 (+0.8%) | 226.714 (+30.8%) | +30.3% | 623.8 |
| `collections` | 314.365 | 305.034 (+3.0%) | 368.407 (-17.2%) | -20.8% | 695.7 |
| `array_primitive` | 55.167 | 39.204 (+28.9%) | 39.208 (+28.9%) | -0.0% | 248.0 |
| `object_graph` | 130.268 | 91.610 (+29.7%) | 61.803 (+52.6%) | +32.5% | 164.8 |
| `retention` | 130.697 | 131.366 (-0.5%) | 130.193 (+0.4%) | +0.9% | 132.0 |
| `gc_stress` | 808.329 | 792.208 (+2.0%) | 723.285 (+10.5%) | +8.7% | 89.5 |
| `parallel_cpu_w1` | 532.940 | 531.756 (+0.2%) | 499.466 (+6.3%) | +6.1% | 18.6 |
| `parallel_cpu_w2` | 330.143 | 329.205 (+0.3%) | 306.040 (+7.3%) | +7.0% | 18.6 |
| `parallel_cpu_w4` | 165.505 | 165.159 (+0.2%) | 152.804 (+7.7%) | +7.5% | 18.6 |
| `parallel_cpu_w6` | 110.921 | 110.382 (+0.5%) | 103.269 (+6.9%) | +6.4% | 18.6 |
| `parallel_cpu_w8` | 108.770 | 109.163 (-0.4%) | 101.280 (+6.9%) | +7.2% | 18.6 |
| `producer_consumer` | 75.799 | 78.683 (-3.8%) | 76.349 (-0.7%) | +3.0% | 18.6 |
| `shared_workload` | 106.245 | 106.120 (+0.1%) | 106.430 (-0.2%) | -0.3% | 18.6 |

## 4. Startup (spawn → first READY), ms

| Profile | Description | Median | Mean | P95 | Δ vs baseline | Δ vs control | RSS MiB |
|---|---|---|---|---|---|---|---|
| Baseline rerun | JVM baseline: Kotlin 2.3.21, JDK 24, G1, 512m-2g | 36.515 | 36.705 | 38.530 | -0.8% | +0.0% | 44.8 |
| Modern-G1 (JDK26/KT2.5) | Modern balanced: Kotlin 2.5.0, JDK 26, G1, 512m-2g | 32.634 | 32.689 | 33.593 | +9.9% | +10.6% | 43.6 |
| jvm_jdk25_base | JVM baseline jar on Temurin JDK 25.0.5 LTS, baseline flags | 35.266 | 36.234 | 37.143 | +2.6% | +3.4% | 46.7 |
| jvm_jdk26_base | JVM baseline jar on OpenJDK 26.0.2.1, baseline flags | 32.748 | 33.028 | 34.948 | +9.6% | +10.3% | 43.6 |
| K/N baseline rerun | Kotlin/Native baseline 2.3.21, -opt | 2.114 | 2.173 | 2.323 | -3.6% | +0.0% | 18.4 |
| K/N 2.5.0 | Kotlin/Native 2.5.0, -opt | 1.972 | 2.011 | 2.174 | +3.3% | +6.7% | 18.4 |
| rust_base | Rust 1.100.1 baseline release + fat LTO | 1.405 | 1.444 | 1.537 | -4.9% | +0.0% | 18.4 |

## 5. Build and Artifacts (tuning additions)

| Build | Clean build | Primary artifact |
|---|---|---|
| Kotlin/JVM 2.4.21 | 5.694 s (single) | 1,855,917 B |
| Kotlin/JVM 2.5.0 | 5.422 s (3-build median) | 1,909,012 B |
| Kotlin/Native 2.5.0 | 16.236 s (3-build median) | 612,160 B |
| Baseline Kotlin/JVM 2.3.21 | 5.662 s | 1,807,499 B |
| Baseline Kotlin/Native 2.3.21 | 17.276 s | 574,696 B |

