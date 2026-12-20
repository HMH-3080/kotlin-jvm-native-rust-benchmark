# Kotlin/JVM vs Kotlin/Native vs Rust — Performance Benchmark

A reproducible, hands-on benchmark comparing **Kotlin/JVM 2.3.21**, **Kotlin/Native 2.3.21**, and
**Rust 1.100.1** on identical algorithms and workload sizes. The project separates build time from
execution time, measures startup, steady-state latency, peak RSS, and CPU time, and includes a
separate GC/allocation-cost analysis.

## Results at a Glance

All steady-state values are **median milliseconds (lower is better)**, measured on an AMD Ryzen 5
4600G (6 cores / 12 threads, 13.53 GiB RAM) with Kotlin/JVM 2.3.21 on Corretto JDK 24.0.2,
Kotlin/Native 2.3.21, and Rust 1.100.1. Full P95/mean/min/max/stdev statistics, cold-JVM results,
GC analysis, and interpretation are in [docs/REPORT.md](docs/REPORT.md) and
[docs/RESULTS_TABLES.md](docs/RESULTS_TABLES.md).

| Group | Case | Kotlin/JVM | Kotlin/Native | Rust | Fastest |
|---|---|---:|---:|---:|---|
| CPU | `fib(40)` | 491.93 | 305.17 | **241.09** | Rust |
| CPU | `primes` (30M) | 269.20 | 255.90 | **236.85** | Rust |
| CPU | `matmul` (1024²) | 295.74 | 805.50 | **240.92** | Rust |
| CPU | `sort` (2M) | 132.77 | 141.74 | **127.71** | Rust |
| CPU | `hash` (256 MiB) | 251.75 | 252.00 | **251.52** | Rust (tie within 0.2%) |
| Memory | `alloc_objects` (10M objects) | 204.76 | 327.83 | **40.57** | Rust |
| Memory | `collections` (10M elements) | 262.28 | 314.37 | **20.03** | Rust |
| Memory | `array_primitive` (16M) | **26.66** | 55.17 | 28.12 | Kotlin/JVM |
| Memory | `object_graph` (2,097,151 nodes) | **33.51** | 130.27 | 94.20 | Kotlin/JVM |
| Memory | `retention` (96 MiB) | **60.81** | 130.70 | 64.24 | Kotlin/JVM |
| Memory | `gc_stress` (24M objects) | 532.27 | 808.33 | **71.21** | Rust |
| Concurrency | `parallel_cpu_w1` | 860.95 | 532.94 | **426.70** | Rust |
| Concurrency | `parallel_cpu_w2` | 530.17 | 330.14 | **259.33** | Rust |
| Concurrency | `parallel_cpu_w4` | 266.17 | 165.51 | **129.57** | Rust |
| Concurrency | `parallel_cpu_w6` | 177.74 | 110.92 | **91.75** | Rust |
| Concurrency | `parallel_cpu_w8` | 144.96 | 108.77 | **88.57** | Rust |
| Concurrency | `producer_consumer` | **10.16** | 75.80 | 191.09 | Kotlin/JVM |
| Concurrency | `shared_workload` | 110.53 | **106.24** | 113.20 | Kotlin/Native |

| Summary metric | Kotlin/JVM | Kotlin/Native | Rust |
|---|---:|---:|---:|
| Steady-state cases won (of 18) | 4 | 1 | **13** |
| Geometric-mean relative time, all cases (lower is better) | 1.804× | 2.283× | **1.259×** |
| Startup median (spawn → first `READY`) | 36.207 ms | 2.040 ms | **1.339 ms** |
| Peak RSS median across 18 steady cases | 97.9 MiB | 23.4 MiB | **18.2 MiB** |
| Peak RSS maximum | 1,395.4 MiB | 488.6 MiB | **154.7 MiB** |
| Clean build median (toolchains differ) | 5.662 s | 17.276 s | **2.856 s** |
| Primary artifact | 1,807,499 B fat JAR | 574,696 B executable | **446,872 B executable** |
| Runtime dependency | 42.2 MB jlink / 403.9 MB JDK | 4.24 MB system libs | **2.66 MB system libs** |
| Checksum validation | PASS | PASS | PASS |

Key findings:

- **Rust** won 13 of 18 steady-state cases: all 5 CPU cases, 3 memory cases, and 5 concurrency cases.
  Its largest wins are allocation-heavy workloads (`collections` 13.09× faster than JVM and 15.69×
  faster than Native; `alloc_objects` 5.05× / 8.08×; `gc_stress` 7.48× / 11.35×). Caveat:
  `alloc_objects` and `collections` compare contiguous values against boxed/reference objects, and
  Rust's deterministic deallocation is inside its measured region.
- **Kotlin/JVM** won 4 cases and beat Kotlin/Native in 9 of 18 cases. It was fastest in
  `array_primitive`, `object_graph`, `retention`, and `producer_consumer` (10.16 ms versus 75.80 ms
  Native and 191.09 ms Rust).
- **Kotlin/Native** won only `shared_workload` (by 4.0% over JVM), but it beat the JVM in 8 of 18 cases
  (including `fib` by 1.61× and all parallel-CPU cases) and starts 17.7× faster than the JVM with much
  lower baseline RSS. It is **not uniformly faster** than the JVM.
- **JIT impact:** warmed JVM vs cold first invocation has a 1.15× median / 1.38× geometric-mean
  speedup, peaking at 10.05× (`producer_consumer`), 2.46× (`object_graph`), 1.90× (`alloc_objects`),
  and 1.47× (`matmul`).
- **GC:** in the separate constrained-heap analysis, JVM `gc_stress` took 488.9 ms with G1 (GC time
  57.6% of wall, max pause 87.59 ms), 203.8 ms with ZGC, and 301.2 ms with SerialGC. Kotlin/Native had
  very short STW pauses (max 0.314 ms) but 1,947 ms total epoch GC and 1,091 ms mutator-pause work
  across the logging process. Rust allocated and freed exactly 1,152 MB each in GC stress at
  ~5.49 GB/s with no GC pauses.
- **Checksums:** all 939 raw samples (702 steady, 162 cold-JVM, 75 startup) passed cross-language
  checksum validation.

## Documentation

- [Environment Inventory](docs/ENVIRONMENT.md)
- [Methodology and Fairness](docs/METHODOLOGY.md)
- [Final Report](docs/REPORT.md)
- [Auto-generated Result Tables](docs/RESULTS_TABLES.md)
- Raw data: `results/raw/steady.jsonl`, `results/raw/cold_jvm.jsonl`, `results/raw/startup.jsonl`
- Aggregates: `results/summary.json`, `results/summary.csv`
- GC analysis: `results/gc/gc_summary.json`, `results/gc/*.log`, `results/gc/*.jsonl`
- Build and artifact metrics: `results/build_metrics.json`
- Checksum verification: `results/checksum_verify.json`, `results/checksum_validation.json`

## Layout

```
kotlin-jvm/        Kotlin/JVM implementation (single Main.kt + JAR build)
kotlin-native/     Kotlin/Native implementation (Main.kt + pthreads/atomics)
rust/              Rust implementation (Cargo.toml + src/main.rs, zero dependencies)
scripts/           Inventory, build, verification, runner, GC analysis, aggregation, shell wrappers
results/           Raw results, aggregates, GC logs, build metrics
docs/              English documentation and reports
```

## Quick Start

Prerequisites are the locally available tools documented in [Environment Inventory](docs/ENVIRONMENT.md).
The project performs no downloads, installations, or system changes.

```bash
# Full pipeline: inventory -> clean builds -> checksum verification ->
# steady/cold/startup benchmarks -> GC analysis -> aggregation and tables
./scripts/run_all.sh

# Re-run all measurements against existing release artifacts (no rebuild)
./scripts/rerun_benchmarks.sh

# Individual stages
./scripts/env_inventory.sh
./scripts/build_all.sh
python3 scripts/verify_checksums.py
python3 scripts/run_benchmarks.py --samples 13 --cold-samples 9 --startup-runs 25
python3 scripts/gc_analysis.py
python3 scripts/analyze.py
```

Fast sanity run (one sample per case; not suitable for final results):

```bash
python3 scripts/run_benchmarks.py --samples 1 --cold-samples 1 --startup-runs 3
```

## What Is Measured

- **CPU:** recursive Fibonacci, Sieve of Eratosthenes, 1024×1024 matrix multiplication, an identical
  hand-written quicksort on 2M integers, and FNV-1a hashing over 256 MiB.
- **Memory:** 10M object allocations, 10M-element collections, 16M-element primitive arrays, a 2M-node
  object tree, 96 MiB live retention, and a 24M-object allocation stress loop.
- **Concurrency:** parallel CPU tasks at 1, 2, 4, 6, and 8 workers, a bounded producer/consumer queue,
  and a contended atomic shared counter.
- **Startup:** from process spawn until the first `READY` result (`fib(27) = 196418`).
- **Artifacts:** fat JAR, thin JAR, Kotlin/Native executable, Rust executable, plus runtime dependencies
  (installed JDK size, minimal jlink runtime, and `ldd`-resolved native libraries).
- **GC:** JVM G1/ZGC/SerialGC with GC logs and MXBean counters, Kotlin/Native runtime GC logs, and a
  Rust counting allocator for allocation/deallocation traffic.

## Key Notes

- All results come from a single machine (AMD Ryzen 5 4600G, 13.5 GiB RAM) with a live desktop workload;
  they are not universal.
- Every sample is a fresh process that performs its warm-up then exactly one measured invocation. JVM
  steady-state samples use 5 warm-ups; Kotlin/Native and Rust use 3.
- "Cold JVM" means the first invocation in a fresh process with no JIT warm-up; it excludes process
  startup, which is measured separately.
- `collections` and `alloc_objects` reflect real language-model differences (boxing/reference objects vs
  contiguous values). These differences are explicit in the methodology, not hidden.
- Every checksum must match across all three languages; otherwise the analysis fails.
- No Docker, no Compose Desktop, and no external algorithm libraries are used.
