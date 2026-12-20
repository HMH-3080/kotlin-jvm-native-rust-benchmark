# Kotlin/JVM vs Kotlin/Native vs Rust — Benchmark Report

**Date:** 2026-12-20  
**Machine:** AMD Ryzen 5 4600G (6 cores / 12 threads), 13.53 GiB RAM, Omarchy 4.0.4 / Linux 7.2.3, `x86_64`  
**Toolchains:** Kotlin/JVM 2.3.21 on Corretto JDK 24.0.2, Kotlin/Native 2.3.21, Rust 1.100.1 (LLVM 23.1.5)  
**Raw data:** 939 benchmark samples (702 steady-state, 162 cold-JVM, 75 startup) plus the separate GC analysis  
**Checksum validation:** **PASS** for every case, mode, and technology

Companion documents: [Environment Inventory](ENVIRONMENT.md), [Methodology](METHODOLOGY.md),
[Generated Tables](RESULTS_TABLES.md), [Project README](../README.md).

> **Follow-up:** a separate optimization round with JVM GC/heap settings, OpenJDK 25/26, Kotlin 2.5.0,
> and Kotlin/Native 2.5.0 is documented in [OPTIMIZATION_REPORT.md](OPTIMIZATION_REPORT.md). This file
> remains the report for the preserved 13-sample baseline.

---

## 1. Executive Summary

- **Rust was the fastest technology overall**, winning **13 of 18** steady-state cases: all 5 CPU cases,
  3 of 6 memory cases, and 5 of 7 concurrency cases. Its geometric-mean time relative to the fastest
  technology per case was **1.259×**, versus **1.804×** for Kotlin/JVM and **2.283×** for Kotlin/Native.
- **Kotlin/Native is not uniformly faster than Kotlin/JVM.** It beat the JVM in 8 cases (fib, primes,
  all five parallel-CPU worker counts, and shared workload), lost in 9 (matmul, sort, all six memory
  cases, and producer/consumer), and tied in 1 (hashing). Its advantages are low baseline memory and
  fast startup; its disadvantages are allocation throughput, some compute paths, and collection costs.
- **JIT compilation materially changes JVM results.** Warmed JVM was faster than cold JVM by a median
  factor of **1.15×** and a geometric-mean factor of **1.38×**, reaching **2.46×** on object-graph
  traversal, **1.90×** on object allocation, **1.59×** on memory retention, **1.47×** on matrix
  multiplication, and **10.05×** on producer/consumer.
- **Rust dominates allocation-heavy workloads** (object allocation 5.05× faster than JVM and 8.08×
  faster than Native; large collections 13.09× and 15.69× faster; GC stress 7.48× and 11.35× faster)
  and has the lowest peak RSS in every memory case. Two caveats are essential: Rust uses contiguous
  value storage rather than boxed/reference objects in those tests, and Rust's deterministic
  deallocation is included inside its measured region.
- **The JVM wins several memory and synchronization cases despite its runtime.** It is fastest in
  primitive array fill, object-graph traversal, memory retention, and producer/consumer. It beats
  Kotlin/Native in all six memory cases; on object-graph traversal and retention it also beats Rust
  (2.81× and 1.06× respectively), and in producer/consumer it beats Native by 7.46× and Rust by 18.81×.
- **Startup:** Rust **1.339 ms** median, Kotlin/Native **2.040 ms**, Kotlin/JVM **36.207 ms**.
  The JVM is 27.0× slower to start than Rust and 17.7× slower than Kotlin/Native.
- **Artifacts:** Kotlin/JVM fat JAR **1,807,499 B**, Kotlin/Native executable **574,696 B**, Rust
  executable **446,872 B**. The JVM additionally needs a JVM runtime: **403.9 MB** for the installed JDK,
  or **42.2 MB** for a minimal jlink image. Kotlin/Native and Rust need only preinstalled system libraries
  listed by `ldd` (4.24 MB and 2.66 MB of resolved shared objects respectively).
- **GC behavior differs qualitatively:** JVM G1 spends a large share of the allocation stress in GC
  (57.6% of measured wall time in the constrained-heap GC analysis), with pauses up to 87.6 ms; ZGC is
  fastest on GC stress (203.8 ms) but worse under the same heap on allocation/collections. Kotlin/Native
  has very short stop-the-world pauses (max 0.314 ms) but substantial cooperative mutator marking work.
  Rust has no GC; in the counting-allocator analysis it allocates and frees identically (1,152 MB each
  in GC stress) at ~5.5 GB/s with 17.3 MiB RSS.

---

## 2. Environment and Methodology

Measurements were taken on a live desktop system with background processes. Full details are in
[ENVIRONMENT.md](ENVIRONMENT.md) and [METHODOLOGY.md](METHODOLOGY.md); the short version:

| Aspect | Setting |
|---|---|
| Kotlin/JVM | Kotlin 2.3.21, JVM target 24, Corretto JDK 24.0.2, `-Xms512m -Xmx2g -XX:+UseG1GC`; direct cached compiler, no Gradle |
| Kotlin/Native | Kotlin/Native 2.3.21, `-opt -produce program`, target `linux_x64`, default GC/allocator; POSIX pthreads + `AtomicLong` |
| Rust | rustc/Cargo 1.100.1, `opt-level=3`, fat LTO, `codegen-units=1`, `panic=abort`, zero external crates; `std` threads + `Mutex`/`Condvar` + `AtomicU64` (`SeqCst`) |
| Samples | Steady: 13 per (case × tech); Cold JVM: 9 per case; Startup: 25 per tech |
| Warm-up | 5 workload runs for JVM, 3 for Kotlin/Native and Rust; one measured invocation per fresh process |
| Timing | Internal monotonic clock around the workload only; external wall time, peak RSS (`ru_maxrss`), and CPU time (`utime/stime`) via `os.wait4` |
| Ordering | Technology order rotated per sample; all heavy runs sequential; no CPU pinning |
| Statistics | Median, mean, min, max, P95 (linear interpolation), sample stdev; every reported number is an aggregate |
| Validation | Every checksum constant within each group and identical across all three languages |

**Important measurement notes**

1. **Timing boundary and deallocation:** each measured region ends when the workload function returns.
   Rust local containers and trees are dropped at function exit, so their deterministic deallocation
   cost is **inside** Rust's measured time for allocation-heavy cases. JVM and Kotlin/Native
   reclamation is largely deferred to GC and is quantified separately in the GC analysis and RSS data.
   This is conservative for Rust but means steady-state timings alone do not represent the full
   lifecycle cost for every technology.
2. **`alloc_objects` and `collections` compare language models, not identical memory layouts.**
   Kotlin stores boxed objects/references (`Array<Point>`, `ArrayList<Long>`); Rust stores contiguous
   values (`Vec<Point>`, `Vec<u64>`). The `array_primitive` test is the closest like-for-like memory test.
3. **GC analysis is a separate mode.** It uses a fixed 256m–1g heap for JVM, a Kotlin/Native binary
   built with `-Xruntime-logs=gc=info`, and a Rust binary with a counting `GlobalAlloc`. Logging and
   atomic counter overhead make these analysis timings unsuitable for direct comparison with the main
   benchmark table.
4. **No build-time or environment changes were applied** during or between tests. System load during
   steady runs had a median 1-minute load average of 2.74 and a maximum of 4.85 on 12 logical CPUs;
   background processes were not killed.

---

## 3. Steady-State Results

Values are milliseconds: **median** with **P95** in parentheses. Full mean/min/max/stdev/P95 tables are
in [RESULTS_TABLES.md](RESULTS_TABLES.md) and `results/summary.csv`.

### 3.1 CPU Performance

| Case | Kotlin/JVM | Kotlin/Native | Rust | Fastest |
|---|---:|---:|---:|---|
| `fib` — recursive `fib(40)` | 491.93 (493.11) | 305.17 (308.24) | **241.09 (257.42)** | Rust |
| `primes` — sieve to 30M | 269.20 (300.42) | 255.90 (284.50) | **236.85 (250.44)** | Rust |
| `matmul` — 1024² wrapping `Int32` | 295.74 (312.74) | 805.50 (809.12) | **240.92 (269.28)** | Rust |
| `sort` — identical quicksort, 2M ints | 132.77 (133.83) | 141.74 (142.44) | **127.71 (128.19)** | Rust |
| `hash` — FNV-1a 64-bit, 256 MiB | 251.75 (253.56) | 252.00 (253.81) | **251.52 (251.76)** | Rust (tie within 0.2%) |

**Analysis**

- Rust wins all five CPU cases. Its margins are largest on `fib` (2.04× over JVM, 1.27× over Native)
  and `matmul` (1.23× over JVM, 3.34× over Native); `primes` (1.14× / 1.08×) and `sort`
  (1.04× / 1.11×) are much closer; `hash` is effectively identical across all three (251.5–252.0 ms),
  confirming this memory-bound loop is insensitive to runtime.
- Kotlin/JVM is **2.72× faster than Kotlin/Native on `matmul`** (295.7 vs 805.5 ms). The JVM's C2
  output handles this wrapping 32-bit loop far better than the Kotlin/Native LLVM output on this
  workload. The same pattern is milder on `sort` (JVM 6.8% faster than Native).
- Kotlin/Native is faster than the JVM on `fib` (1.61×) and slightly faster on `primes` (4.9%), but it
  does not dominate compute: JVM wins 2 of 5 CPU cases against Native, Native wins 2, and `hash` ties.
- Dispersion is small for most cells (stdev mostly 0.1–16 ms); the slightly elevated P95 on `primes`
  and `matmul` for all technologies reflects ordinary scheduler/background noise (see full table).

### 3.2 Memory Performance

| Case | Kotlin/JVM | Kotlin/Native | Rust | Fastest |
|---|---:|---:|---:|---|
| `alloc_objects` — 10M `Point` objects | 204.76 (219.79) | 327.83 (331.86) | **40.57 (41.42)** | Rust |
| `collections` — 10M boxed `Long` vs `Vec<u64>` | 262.28 (368.97) | 314.37 (372.09) | **20.03 (39.15)** | Rust |
| `array_primitive` — 16M `Long`/`i64` | **26.66 (28.29)** | 55.17 (68.87) | 28.12 (31.84) | Kotlin/JVM |
| `object_graph` — 2,097,151-node tree | **33.51 (39.96)** | 130.27 (163.07) | 94.20 (96.76) | Kotlin/JVM |
| `retention` — 96 MiB live chunks | **60.81 (61.82)** | 130.70 (136.45) | 64.24 (68.26) | Kotlin/JVM |
| `gc_stress` — 24M short-lived objects | 532.27 (615.97) | 808.33 (848.22) | **71.21 (73.75)** | Rust |

| Peak RSS median (MiB) | Kotlin/JVM | Kotlin/Native | Rust |
|---|---:|---:|---:|
| `alloc_objects` | 1,395.4 | 461.9 | **154.7** |
| `collections` | 893.6 | 488.6 | **78.4** |
| `array_primitive` | 182.9 | 248.1 | **124.2** |
| `object_graph` | 335.7 | 115.0 | **66.1** |
| `retention` | 290.9 | 132.0 | **98.2** |
| `gc_stress` | 1,170.2 | 71.3 | **18.2** |

**Analysis**

- **Rust's largest advantages** are `alloc_objects` (5.05× faster than JVM, 8.08× faster than Native),
  `collections` (13.09× / 15.69×), and `gc_stress` (7.48× / 11.35×). These reflect contiguous value
  storage, no per-element allocation for `Vec<Point>`/`Vec<u64>`, bulk allocation/free, and no GC.
  The comparison is intentionally not a like-for-like internal layout for the first two cases.
- **Kotlin/JVM wins three memory cases** against both competitors: `array_primitive` narrowly beats
  Rust (26.66 vs 28.12 ms, 5.5%), while `object_graph` (33.51 vs 94.20 ms) and `retention`
  (60.81 vs 64.24 ms) are clearer wins over Rust. On `object_graph`, JIT-compiled code plus TLAB bump
  allocation makes 2M object allocations and traversal cheap for the mutator; Rust's timed region
  also includes immediate deallocation of 2M `Box` nodes, and Native pays individual allocation plus
  GC costs. On `gc_stress`, the deferred GC bill for the JVM is visible in both time (532 ms) and RSS
  (1,170 MiB).
- **Kotlin/Native loses all six memory cases to the JVM** (by 1.20× on collections up to 3.89× on the
  object graph). Its heap stays compact (71.3 MiB RSS in `gc_stress`, versus 1,170 MiB for the JVM),
  but allocation throughput and GC mutator work cost more time.
- **Peak RSS:** Rust is lowest in **all six** memory cases. Kotlin/Native is lower than the JVM in five
  of six (`array_primitive` is the exception: 248.1 vs 182.9 MiB). Across all 18 steady cases, median
  peak RSS is **97.9 MiB** (JVM), **23.4 MiB** (Native), and **18.2 MiB** (Rust); maximum values are
  **1,395.4**, **488.6**, and **154.7 MiB** respectively.

### 3.3 Concurrency

| Case | Kotlin/JVM | Kotlin/Native | Rust | Fastest |
|---|---:|---:|---:|---|
| `parallel_cpu_w1` | 860.95 (865.76) | 532.94 (536.53) | **426.70 (441.20)** | Rust |
| `parallel_cpu_w2` | 530.17 (532.96) | 330.14 (331.33) | **259.33 (278.32)** | Rust |
| `parallel_cpu_w4` | 266.17 (267.19) | 165.51 (166.49) | **129.57 (136.69)** | Rust |
| `parallel_cpu_w6` | 177.74 (183.26) | 110.92 (120.67) | **91.75 (104.43)** | Rust |
| `parallel_cpu_w8` | 144.96 (149.96) | 108.77 (111.35) | **88.57 (90.35)** | Rust |
| `producer_consumer` | **10.16 (10.63)** | 75.80 (78.48) | 191.09 (207.42) | Kotlin/JVM |
| `shared_workload` | 110.53 (110.81) | **106.24 (106.95)** | 113.20 (115.05) | Kotlin/Native |

**Analysis**

- **Parallel CPU:** Rust is fastest at every worker count, 1.64–2.05× faster than the JVM and
  1.21–1.28× faster than Kotlin/Native. Scaling from 1 to 8 workers is **5.94×** for JVM,
  **4.90×** for Native, and **4.82×** for Rust. Gains flatten above 6 workers on this 6-core/12-thread
  CPU (6→8 workers: Native +2%, Rust +3.6%, JVM +18.4% from a slower starting point).
- **Producer/consumer:** Kotlin/JVM is dramatically faster: **10.16 ms** versus **75.80 ms**
  (Native, 7.46× slower) and **191.09 ms** (Rust, 18.81× slower). All three use the same logical
  one-item-at-a-time bounded queue with lock + condition variable; the gap is the cost of the actual
  synchronization runtime (JVM `ReentrantLock`/`Condition` vs glibc pthreads vs Rust `std` futex
  condvar), not a different queue algorithm. The Rust result should not be generalized to batched or
  lock-free designs, where the balance can change.
- **Shared atomic workload:** all three are within 6.5% (106.2–113.2 ms), with Kotlin/Native
  marginally fastest. Contended atomic increment throughput is effectively equivalent here.

---

## 4. Kotlin/JVM Cold vs Warmed (JIT Impact)

Cold JVM samples are fresh processes with no warm-up before the measured first invocation. They share
the same production JVM flags; process startup is measured separately in Section 6.

| Case | Cold median (ms) | Warmed median (ms) | Warmed speedup |
|---|---:|---:|---:|
| `fib` | 492.42 | 491.93 | 1.00× |
| `primes` | 252.44 | 269.20 | 0.94× |
| `matmul` | 433.38 | 295.74 | 1.47× |
| `sort` | 160.51 | 132.77 | 1.21× |
| `hash` | 258.49 | 251.75 | 1.03× |
| `alloc_objects` | 389.65 | 204.76 | 1.90× |
| `collections` | 309.83 | 262.28 | 1.18× |
| `array_primitive` | 35.71 | 26.66 | 1.34× |
| `object_graph` | 82.44 | 33.51 | 2.46× |
| `retention` | 96.85 | 60.81 | 1.59× |
| `gc_stress` | 669.74 | 532.27 | 1.26× |
| `parallel_cpu_w1` | 863.86 | 860.95 | 1.00× |
| `parallel_cpu_w2` | 533.95 | 530.17 | 1.01× |
| `parallel_cpu_w4` | 270.66 | 266.17 | 1.02× |
| `parallel_cpu_w6` | 187.06 | 177.74 | 1.05× |
| `parallel_cpu_w8` | 147.01 | 144.96 | 1.01× |
| `producer_consumer` | 102.05 | 10.16 | **10.05×** |
| `shared_workload` | 122.91 | 110.53 | 1.11× |

**Analysis**

- Across all 18 cases, the median cold/warmed ratio is **1.147×** and the geometric mean is **1.376×**.
  JIT warm-up matters most where the workload invokes many small methods or allocation/lock paths:
  producer/consumer (10.05×), object graph (2.46×), object allocation (1.90×), retention (1.59×),
  matmul (1.47×), primitive array (1.34×), GC stress (1.26×), sort (1.21×), and collections (1.18×).
- Pure recursive `fib` and the parallel-CPU tasks show ~1.00–1.05×. Long-running first invocations
  trigger OSR/compilation early enough that the remaining work runs compiled; the cold penalty is
  diluted. Hashing is flat (1.03×). The 0.94× `primes` reading is within run-to-run variance
  (cold and warmed distributions overlap); it is not evidence that JIT hurts.
- Cold JVM still outperforms Rust in `object_graph` (82.4 vs 94.2 ms) and `producer_consumer`
  (102.1 vs 191.1 ms), showing those wins do not depend on a warmed JIT. In most allocation-heavy
  cases, however, cold JVM is far behind Rust, and even warmed JVM loses 5–13× where memory layout
  and GC dominate.
- Cold samples also show lower RSS in several cases (e.g., `alloc_objects` 491.9 vs 1,395.4 MiB;
  `collections` 405.7 vs 893.6 MiB; `gc_stress` 787.2 vs 1,170.2 MiB) because the heap has not yet
  expanded and old objects have not accumulated across warm-up runs. These RSS numbers must not be
  read as steady-state footprint.

---

## 5. Memory Footprint (Peak RSS, All Cases)

Median of per-process peak RSS (`ru_maxrss`) in MiB:

| Case | Kotlin/JVM | Kotlin/Native | Rust |
|---|---:|---:|---:|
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

- Native and Rust share an ~18.2 MiB process baseline; JVM is ~57 MiB before heap expansion.
- Rust has the lowest or tied-lowest RSS in every case and never exceeds 154.7 MiB.
- Kotlin/Native keeps a compact heap under allocation stress (`gc_stress` 71.3 MiB versus JVM
  1,170.2 MiB), but it is not universally smaller than the JVM (`array_primitive` 248.1 vs 182.9 MiB).
- The JVM's heap grows aggressively with allocation rate under its 2 GiB ceiling; this buys fast
  mutator allocation but costs footprint and later GC work.

---

## 6. GC and Allocation-Cost Analysis

This section uses the dedicated analysis mode: a separate process per case/collector, fixed JVM heap
of `-Xms256m -Xmx1g`, `--warmup 1 --iters 3`, and the analysis binaries described in Methodology.
Analysis-mode timings include logging/counter overhead and must not be compared numerically with the
main steady-state table.

### 6.1 Kotlin/JVM (G1, ZGC, SerialGC) — `gc_stress`

| Collector | Mean measured ms | Alloc/iter MB | Alloc rate MB/s | GC count Δ (3 iters) | GC time Δ ms | GC time / wall | Log entries | Logged duration total / max ms | Max heap after MB | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G1 | 488.9 | 864 | 1,767 | 52 | 845 | 57.6% | 92 | 1,411.4 / 87.59 | 483 | 721 |
| ZGC | **203.8** | 960 | 4,712 | 24 | 66 | 10.8% | 9 | 143.0 / 37.00* | 96 | 655 |
| SerialGC | 301.2 | 864 | 2,869 | 36 | 471 | 52.1% | 48 | 696.0 / 21.58 | 560 | 683 |

\* For ZGC, `-Xlog:gc` summary entries report whole collection-cycle durations, not stop-the-world
pause times; actual ZGC pauses are not isolated by this log configuration. G1/Serial entries are pause
events. For concurrent ZGC cycles, MXBean collection time can also include concurrent worker time.

**Other cases under the same fixed 1 GiB heap (analysis-mode means, ms):**

| Case | G1 | ZGC | SerialGC | G1 max logged pause | Serial max logged pause |
|---|---:|---:|---:|---:|---:|
| `alloc_objects` | **256.2** | 422.5 | 335.8 | 177.80 | 171.58 |
| `collections` | **221.4** | 330.9 | 609.1 | 149.16 | 301.70 |
| `retention` | 99.5 | 98.6 | **73.9** | 4.89 | 14.33 |

- Under GC stress with a small 1 GiB heap, **ZGC is fastest** (203.8 ms vs G1 488.9 ms and Serial
  301.2 ms) and reports the least GC time, but it also shows the highest allocation-rate figure
  (main-thread allocated bytes / measured time) and a 655 MiB RSS. Serial has the lowest max pause in
  this run (21.58 ms).
- The result is workload- and heap-dependent: on `alloc_objects` and `collections`, G1 is faster than
  ZGC under the same 1 GiB cap, and ZGC's MXBean GC time exceeds measured wall time because concurrent
  GC threads run in parallel (174.6% and 176.6% in those cases); this is not a stop-the-world pause
  percentage. G1/Serial pause percentages are more directly comparable. ZGC peaks at 1,126 MiB RSS
  on `alloc_objects` and 1,108 MiB on `collections`.
- The primary benchmark uses default G1 with a 2 GiB cap. There, `gc_stress` takes 532.3 ms and
  `alloc_objects` 204.8 ms, with peak RSS up to 1.17 GiB. Collector choice should be matched to heap
  budget and latency goals; there is no universal GC winner.

### 6.2 Kotlin/Native — Runtime GC Logs

Logging binary (`-Xruntime-logs=gc=info`), `--warmup 1 --iters 3`; counts/times span the whole process
(one warm-up plus three measured invocations). “Mean measured ms” is the per-iteration average with
logging enabled.

| Case | Mean measured ms | GC epochs | Total epoch GC ms | Max STW pause ms | Total mutator pause ms | Max mutator pause ms | Heap before max MB | Heap after max MB | RSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `gc_stress` | 928.2 | 234 | 1,947.1 | 0.314 | 1,090.5 | 9.21 | 73.1 | 65.1 | 73 |
| `alloc_objects` | 418.4 | 12 | 640.5 | 0.199 | 379.9 | 45.42 | 481.8 | 401.9 | 463 |
| `collections` | 384.9 | 8 | 510.9 | 0.025 | 292.5 | 51.56 | 510.2 | 430.4 | 490 |
| `retention` | 136.3 | 12 | 39.1 | 0.002 | 0.5 | 0.11 | 135.7 | 74.5 | 133 |

- Kotlin/Native's stop-the-world pauses are very short (sub-millisecond: max 0.314 ms in GC stress),
  but much GC work is cooperative and performed by mutator threads: in `gc_stress`, total epoch GC
  time is 1,947 ms and mutator pauses total 1,091 ms over the process, with a maximum mutator pause of
  9.21 ms. The logging run (928 ms/iter) is ~15% slower than the non-logging benchmark (808 ms/iter).
- The collector keeps the live heap compact (GC-stress heap 65–73 MB; after-GC minimum 10 MB), which
  explains its low RSS (71–73 MiB). It sweeps a very large object volume (95 million objects across
  the process in GC stress), reflecting high allocation churn.
- On `alloc_objects`/`collections`, the post-GC heap still reaches ~400–430 MB because the live array
  is large; `retention` triggers few, cheap collections (0.002 ms max STW pause) while keeping 96 MiB
  live.

### 6.3 Rust — Counting Allocator (No GC)

Counting `GlobalAlloc` binary (`--features alloc-stats`), `--warmup 1 --iters 3`. Byte totals and call
counts are for the three measured iterations; mean ms is per iteration with counter overhead.

| Case | Mean measured ms | Alloc total MB | Dealloc total MB | Alloc rate MB/s | Dealloc rate MB/s | Alloc / dealloc calls | Peak live MB | RSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `gc_stress` | 69.9 | 1,152 | 1,152 | 5,492 | 5,492 | 75 / 72 | 16.0 | 17 |
| `alloc_objects` | 40.4 | 480 | 480 | 3,956 | 3,956 | 6 / 3 | 160.0 | 155 |
| `collections` | 19.6 | 240 | 240 | 4,081 | 4,081 | 6 / 3 | 80.0 | 78 |
| `retention` | 64.9 | 302 | 302 | 1,551 | 1,551 | 150 / 147 | 100.7 | 98 |

- Rust has **no GC pauses**: allocation and deallocation bytes balance exactly in every case.
  `gc_stress` allocates/frees 1,152 MB over three iterations = 384 MB per iteration, matching
  24M `Point` values × 16 bytes exactly; peak live is one round’s 16 MB.
- `alloc_objects` and `collections` perform only 6 allocations per three measured iterations — two per
  iteration (one large contiguous `Vec` allocation of 160 MB or 80 MB, plus a short result string).
  Their deallocation is deterministic; deallocation is not free in wall time, but it is predictable,
  scales with allocation size rather than object count, and leaves no GC pause or heap-growth debt
  (RSS 78–155 MiB versus 462–1,395 MiB for the managed runtimes).
- The absence of GC is not automatically a total-cost advantage in every scenario: its cost appears as
  explicit `free` work in Rust's measured region, and the contiguous representation differs from
  boxed Kotlin collections. Within the same model, `gc_stress` shows Rust's combined
  allocation+deallocation cycle outperforming both managed collectors by 7.5× (JVM) and 11.4× (Native).

---

## 7. Startup Performance

Measured from immediately before process spawn until the parent reads the first `READY 196418` line,
with explicit stdout flush; default JVM flags (no heap/GC tuning).

| Tech | Median ms | Mean | Min | Max | P95 | Stdev | Total process median ms | Mean max RSS MiB | Mean CPU user/sys ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Kotlin/JVM | 36.207 | 36.414 | 35.284 | 39.056 | 37.966 | 0.889 | 40.580 | 44.8 | 40.03 / 20.74 |
| Kotlin/Native | 2.040 | 2.130 | 1.910 | 4.041 | 2.253 | 0.409 | 2.387 | 18.4 | 0.74 / 1.58 |
| Rust | **1.339** | 1.336 | 1.190 | 1.550 | 1.495 | 0.099 | 1.446 | 18.4 | 0.64 / 0.66 |

- Rust starts **27.0× faster than the JVM** and **1.52× faster than Kotlin/Native**.
- Kotlin/Native starts **17.7× faster than the JVM** and uses less than half the startup RSS
  (18.4 vs 44.8 MiB).
- JVM startup also consumes far more CPU time (40.03 ms user + 20.74 ms system versus sub-2 ms for both
  native executables), reflecting class loading, runtime initialization, and JIT/compiler threads.
- For short-lived CLI workloads, the JVM's ~36 ms fixed startup cost can dominate total execution time.
  This is a different question from warm-up JIT cost in Section 4 and is reported separately.

---

## 8. Build Time and Artifact Size

| Metric | Kotlin/JVM | Kotlin/Native | Rust |
|---|---:|---:|---:|
| Clean build median (min–max) | 5.662 s (5.654–6.144) | 17.276 s (16.964–17.407) | **2.856 s (2.834–3.245)** |
| Primary artifact | 1,807,499 B fat JAR | 574,696 B `.kexe` | **446,872 B executable** |
| Secondary size | 13,700 B thin JAR (+ 1,804,721 B stdlib) | 420,528 B stripped | 355,944 B stripped |
| Runtime dependency | JVM: 403,908,435 B installed JDK or 42,236,336 B minimal jlink image | Linux loader + 10 system libraries (4,244,952 B on disk) | Linux loader + 3 system libraries (2,660,736 B on disk) |

- **Rust produces the smallest binary** (0.427 MiB unstripped; 0.339 MiB stripped). The Kotlin/Native
  executable is 1.29× larger unstripped and 1.18× larger stripped. The Kotlin/JVM fat JAR is 3.14× the
  Native executable and 4.04× the Rust executable; 99.8% of the fat JAR is `kotlin-stdlib`.
- The JVM's true runtime dependency is not the JAR but the JVM. Even a minimal `jlink` image
  (`java.base`, `java.management`, `jdk.management`) is **42.2 MB** — about 74× the Native executable
  and 95× the Rust executable — and the measurement environment actually used the full **403.9 MB**
  installed JDK. The `jlink` image was built for reporting only and was not used for benchmark runs.
- Kotlin/Native and Rust both dynamically depend on system libraries already present on Linux
  (loader, libc, libgcc_s, etc.); they do not bundle a runtime. Kotlin/Native needs more libraries
  (10 entries including `libresolv`, `libm`, `libpthread`, `libutil`, `libcrypt`, `librt`, `libdl`,
  `libgcc_s`, `libc`, loader) than Rust (3 entries: `libgcc_s.so.1`, `libc.so.6`, loader). Those
  library bytes are shared system dependencies, not per-application payload.
- **Build time:** Rust is fastest (2.856 s), Kotlin/JVM 5.662 s, Kotlin/Native 17.276 s. These include
  different toolchains and packaging steps and are not a normalized measure of language compile
  speed. Rust's build uses fat LTO and no dependencies; Kotlin/Native runs LLVM LTO and linking; the
  JVM build includes compiler JVM startup and JAR packaging.

---

## 9. Final Comparison Matrix and Technology Wins

| Dimension | Kotlin/JVM | Kotlin/Native | Rust |
|---|---:|---:|---:|
| CPU cases won (of 5) | 0 | 0 | **5** |
| Memory cases won (of 6) | 3 | 0 | **3** |
| Concurrency cases won (of 7) | 1 | 1 | **5** |
| **Total steady cases won (of 18)** | 4 | 1 | **13** |
| Geometric-mean relative time, all cases (lower is better) | 1.804× | 2.283× | **1.259×** |
| CPU geomean relative | 1.243× | 1.384× | **1.000×** |
| Memory geomean relative | 2.812× | 5.404× | **1.210×** |
| Concurrency geomean relative | 1.609× | 1.560× | **1.535×** |
| Startup median | 36.207 ms | 2.040 ms | **1.339 ms** |
| Startup mean RSS | 44.8 MiB | 18.4 MiB | **18.4 MiB** |
| Median peak RSS across 18 steady cases | 97.9 MiB | 23.4 MiB | **18.2 MiB** |
| Maximum peak RSS | 1,395.4 MiB | 488.6 MiB | **154.7 MiB** |
| Clean build median | 5.662 s | 17.276 s | **2.856 s** |
| Primary artifact size | 1,807,499 B (JAR) | 574,696 B | **446,872 B** |
| Runtime payload | JVM: 42.2 MB minimal / 403.9 MB JDK | system libs: 4.24 MB (10) | **system libs: 2.66 MB (3)** |
| Checksum validation | PASS | PASS | PASS |

Geometric-mean relative time is the geometric mean of `median(case, tech) / min_tech(median(case, tech))`
over the relevant cases; 1.000× means fastest in every case. It is a compact summary and does not
replace per-case results (it is strongly affected by the large allocation-model differences).

### Where each technology excelled

**Rust (13/18 steady wins)**
- All five CPU tests: `fib`, `primes`, `matmul`, `sort`, `hash`.
- Allocation-heavy memory tests: `alloc_objects`, `collections`, `gc_stress`.
- All five parallel CPU worker configurations (`w1`–`w8`).
- Fastest startup (1.339 ms), lowest startup RSS (18.4 MiB, tied with Native), lowest or tied-lowest peak RSS
  in every steady case, smallest executable, fastest clean build.

**Kotlin/JVM (4/18 steady wins)**
- Memory: `array_primitive`, `object_graph`, `retention` (the last two beat Rust as well as Native).
- Concurrency: `producer_consumer` (10.16 ms versus 75.80 ms Native and 191.09 ms Rust).
- Beats Kotlin/Native in 9 of 18 steady cases (matmul, sort, all six memory cases, producer/consumer);
  reliably beats Native in low-level C2-friendly compute and heap-allocation-heavy mutator paths.

**Kotlin/Native (1/18 steady wins)**
- Concurrency: `shared_workload` (106.24 ms, 4.0% faster than JVM and 6.5% faster than Rust; small
  margin).
- Also faster than JVM in `fib` (1.61×), `primes` (1.05×), all five parallel-CPU cases (1.33–1.62×),
  and startup (17.7× faster); much lower baseline RSS than the JVM (18.2 vs ~57 MiB).

---

## 10. Answers to the Required Questions

**1. Is Kotlin/Native actually faster than Kotlin/JVM?**  
Only on some workloads. Across 18 steady cases, Kotlin/Native wins 8 (fib, primes, parallel CPU at all
five worker counts, shared workload), the JVM wins 9 (matmul, sort, all six memory cases,
producer/consumer), and hashing ties. Native is 1.61× faster on fib, 1.05× on primes, 1.33–1.62× on
parallel CPU, and 1.04× on shared atomics. It is 2.72× slower on matmul, 1.07× slower on sort,
1.20–3.89× slower across memory cases, and 7.46× slower on producer/consumer. Native compilation does
not make Kotlin faster than JVM uniformly.

**2. How much does JIT affect JVM performance?**  
Warmed JVM versus cold first invocation: median **1.15×**, geometric mean **1.38×** across 18 cases.
Effects reach **10.05×** on producer/consumer, **2.46×** on object graph, **1.90×** on object
allocation, **1.59×** on retention, **1.47×** on matmul, **1.34×** on primitive arrays, **1.26×** on
GC stress, **1.21×** on sort, and **1.18×** on collections. `fib`, parallel CPU, and hashing are
nearly JIT-insensitive (1.00–1.05×), because long first calls enter compiled code quickly or are
dominated by work that compiles similarly.

**3. Does Kotlin/Native consume less memory?**  
Yes relative to Kotlin/JVM in most cases, though not universally. Baseline RSS is 18.2 MiB vs ~57 MiB
for JVM; GC-stress peak is 71.3 MiB vs 1,170.2 MiB; Native has lower RSS in 5 of 6 memory cases (the
exception is `array_primitive`: 248.1 vs 182.9 MiB). Median peak RSS is 23.4 MiB vs 97.9 MiB, maximum
488.6 MiB vs 1,395.4 MiB. Rust is still lower than Kotlin/Native in every memory case (median 18.2 MiB,
maximum 154.7 MiB).

**4. Does Rust excel at allocation and memory management?**  
Yes, strongly, with the model caveat. Rust is 5.05× faster than JVM and 8.08× faster than Native on
`alloc_objects`, 13.09× and 15.69× faster on `collections`, 7.48× and 11.35× faster on `gc_stress`,
and lowest RSS in every memory case. Counting-allocator data shows exact alloc/dealloc balance
(1,152 MB each in GC stress), 1.55–5.49 GB/s allocation/deallocation throughput, and no GC pauses.
Caveat: Rust's contiguous value representation differs from Kotlin's boxed/reference objects in the
first two tests, and its deterministic deallocation is inside the measured region. In the like-for-like
`array_primitive` test the JVM is marginally faster (26.66 vs 28.12 ms), and in `object_graph` and
`retention` the JVM is faster (33.51 vs 94.20 ms; 60.81 vs 64.24 ms).

**5. What is the startup difference?**  
Median spawn-to-first-result: Rust **1.339 ms**, Kotlin/Native **2.040 ms**, Kotlin/JVM **36.207 ms**.
JVM is 27.0× slower than Rust and 17.7× slower than Native; Native is 1.52× slower than Rust. Total
process median: 1.446 ms / 2.387 ms / 40.580 ms respectively. Startup mean RSS: 18.4 / 18.4 / 44.8 MiB.
JVM startup also consumes 60.8 ms total CPU time versus 1.3 ms (Rust) and 2.3 ms (Native).

**6. What is the artifact-size difference?**  
Fat JAR: 1,807,499 B (thin JAR 13,700 B plus 1,804,721 B stdlib). Kotlin/Native executable 574,696 B
(420,528 B stripped). Rust executable 446,872 B (355,944 B stripped). The JAR is 3.14× Native and
4.04× Rust; Native is 1.29× Rust unstripped (1.18× stripped). Runtime dependencies differ far more:
the JVM needs 42.2 MB minimum (jlink image; 403.9 MB installed JDK), while Native and Rust depend on
preinstalled system libraries totaling 4.24 MB and 2.66 MB on disk.

**7. What is the runtime cost of each technology?**  
- **JVM:** pays ~36 ms startup, ~40–60 MiB baseline RSS, JIT warm-up (up to 10× first-run penalties
  in lock-heavy code), and GC (57.6% of wall under the constrained-heap G1 GC-stress run; 1.17 GiB peak
  RSS in the main run). In return it gets strong optimized throughput in matmul, object graph,
  retention, and producer/consumer. A minimal runtime payload still costs 42.2 MB.
- **Kotlin/Native:** ~575 KB binary embeds a runtime and GC, startup ~2 ms, baseline RSS 18 MiB.
  Cost appears as GC epoch work and cooperative mutator pauses (1,947 ms epoch GC and 1,091 ms
  mutator pause over the GC-stress analysis process), weaker allocation throughput and matmul speed,
  and more system library dependencies (10).
- **Rust:** no GC runtime, ~447 KB binary, 1.3 ms startup, 18 MiB baseline, 3 system libraries. Cost
  is deterministic deallocation work and, in the tested synchronization path, a much more expensive
  per-item condvar handoff (191 ms producer/consumer versus 10 ms for JVM). Runtime absence is not
  free; it moves cost into ownership/free operations and library synchronization choices.

**8. Is native compilation alone enough for Kotlin to compete in systems programming?**  
Not by itself, based on these measurements. Kotlin/Native delivers real systems-relevant gains:
17.7× faster startup than JVM, ~3× lower baseline RSS, a compact GC heap under allocation stress,
and 1.33–1.62× faster parallel CPU than JVM. But it still trails Rust in all five CPU cases, all
allocation-heavy memory cases and RSS, has only 1 outright steady win (`shared_workload` by 4%),
produces a 1.29× larger unstripped executable, retains a tracing GC, and inherits boxed collection
costs. It is a strong improvement for JVM-centric code that needs low startup and footprint, but
native compilation alone does not close the systems-programming gap with Rust across allocation,
memory, and sustained compute.

**9. Which tests show the JVM delivering better performance despite the runtime?**  
The JVM wins 9 cases against Kotlin/Native: `matmul` (295.7 vs 805.5 ms; 2.72× faster), `sort`
(132.8 vs 141.7 ms), `alloc_objects` (204.8 vs 327.8 ms), `collections` (262.3 vs 314.4 ms),
`array_primitive` (26.66 vs 55.17 ms), `object_graph` (33.51 vs 130.27 ms), `retention` (60.81 vs
130.70 ms), `gc_stress` (532.3 vs 808.3 ms), and `producer_consumer` (10.16 vs 75.80 ms; 7.46× faster).
It also beats Rust in `array_primitive`, `object_graph`, `retention`, and `producer_consumer` — the
clearest evidence that runtime-managed optimization can outperform native compilation on specific
mutator and synchronization workloads. The JVM's costs are paid in startup, footprint, and deferred
GC work rather than disappearing.

**10. How different are cold start and steady state?**  
They answer different questions and differ by up to three orders of magnitude in scope. Process
startup alone is 36.2 ms (JVM) vs 2.04 ms (Native) vs 1.34 ms (Rust) for a tiny `fib(27)` task. Inside
a JVM process, the first no-warm-up invocation versus warmed steady state is 1.147× slower at the
median and 1.376× at the geometric mean, with peaks of 10.05× (producer/consumer), 2.46×
(object_graph), and 1.90× (alloc_objects). For a one-shot short-lived JVM command, startup plus cold
JIT can make total latency far larger than steady-state numbers suggest; for long-running services,
steady-state throughput with JIT and GC tuning dominates.

---

## 11. Limitations and Reproducibility

**Limitations**

- Results are from one desktop (Ryzen 5 4600G, 6 cores/12 threads), SMT enabled, no CPU pinning, live
  desktop and background processes; steady-state load average ranged up to 4.85 and available memory
  was as low as ~3.66 GiB. Memory-bound cases could be affected by background contention, and values
  should not be generalized to servers or other architectures.
- `alloc_objects` and `collections` measure different internal representations and are not like-for-like
  memory-layout benchmarks; they are included because they reflect how real code in each language
  expresses these tasks. `array_primitive` is the fair primitive-memory comparison.
- Rust measured times include deterministic deallocation at function exit; JVM/Native cleanup is
  partly deferred. The separate GC analysis and RSS measurements are required to compare total cost.
- GC analysis uses logging/counting builds and fixed 1 GiB JVM heap; its timings include instrumentation
  overhead. ZGC logs do not isolate stop-the-world pauses in this configuration, and concurrent GC
  MXBean time is not wall-pause time.
- Build times reflect different compiler toolchains and packaging; no cross-language compiler
  efficiency claim is made.
- `producer_consumer` uses one lock/condition acquisition per item in all languages; the result
  reflects the runtime primitives chosen, not all possible concurrent queue designs.

**Reproducibility**

```bash
cd kotlin-runtime-benchmark
./scripts/run_all.sh                          # inventory + clean build + verify + all tests + GC + analysis
./scripts/rerun_benchmarks.sh                 # rerun measurements against existing artifacts
python3 scripts/verify_checksums.py           # quick cross-language checksum verification
python3 scripts/run_benchmarks.py --samples 13 --cold-samples 9 --startup-runs 25
python3 scripts/gc_analysis.py
python3 scripts/analyze.py
```

Key outputs: `results/raw/steady.jsonl` (702 rows), `results/raw/cold_jvm.jsonl` (162 rows),
`results/raw/startup.jsonl` (75 rows), `results/summary.json`, `results/summary.csv`,
`results/checksum_verify.json`, `results/checksum_validation.json`, `results/build_metrics.json`,
`results/gc/gc_summary.json`, and logs under `results/gc/`. Every checksum in all 939 samples matched
(`all_match=true`), and the verification run in `results/checksum_verify.json` also reports
`all_match=true`.
