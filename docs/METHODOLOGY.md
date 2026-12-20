# Benchmark Methodology

## 1. Scope

This benchmark compares three implementations of the same logical workloads:

- **Kotlin/JVM 2.3.21** on Corretto JDK 24.0.2 (HotSpot, G1 GC, C2 JIT)
- **Kotlin/Native 2.3.21** (LLVM backend, `-opt`, default Parallel Mark & Concurrent Sweep GC)
- **Rust 1.100.1** (LLVM 23, `opt-level=3`, fat LTO, `codegen-units=1`, `panic=abort`)

No implementation uses third-party algorithm libraries. Rust uses `std` only with no external crates;
Kotlin/JVM uses only the JDK and Kotlin standard libraries; Kotlin/Native uses the Kotlin standard
library plus POSIX pthreads exposed through `platform.posix`. There is no Compose Desktop, UI, or
network I/O in any measured workload.

## 2. Project Layout

```
kotlin-runtime-benchmark/
├── kotlin-jvm/src/Main.kt      # Kotlin/JVM implementation
├── kotlin-native/src/Main.kt   # Kotlin/Native implementation (pthreads + atomics)
├── rust/src/main.rs            # Rust implementation (std + optional counting allocator)
├── scripts/                    # Inventory, build, verification, runner, GC analysis, aggregation
├── results/                    # Raw JSONL/JSON/CSV results and GC logs
├── docs/                       # Environment, methodology, generated tables, final report
└── work/                       # Temporary build logs and jlink runtime (not core artifacts)
```

## 3. Build and Compilation

### Kotlin/JVM
- Direct invocation of `org.jetbrains.kotlin.cli.jvm.K2JVMCompiler` from the locally cached
  `kotlin-compiler-embeddable-2.3.21.jar`, with compiler dependencies resolved from the local Gradle cache.
- `-jvm-target 24`, no Gradle, no downloads.
- Output is packaged as a **fat JAR** containing the benchmark classes and `kotlin-stdlib-2.3.21` with
  `Main-Class: MainKt`. A **thin JAR** (benchmark classes only) is also produced for size comparison.
- Build time covers compiler invocation and JAR packaging; the median of three clean builds is reported.

### Kotlin/Native
- `kotlinc-native -opt -produce program -o build/bench-kotlin-native src/Main.kt`.
- A separate analysis binary, `bench-kotlin-native-gclog.kexe`, is built with `-Xruntime-logs=gc=info`
  and is used only for the separate GC analysis, never for primary performance numbers.
- No allocator or GC override is passed to the primary binary; the 2.3.21 distribution defaults are used.
- Build time is the median of three clean builds (output binary removed before each run).

### Rust
- `cargo build --release --offline` with `opt-level = 3`, `lto = "fat"`, `codegen-units = 1`,
  `panic = "abort"`, and no dependencies.
- The primary and analysis binaries are built in separate target directories. The analysis binary enables
  the optional `alloc-stats` feature (counting `GlobalAlloc`).
- Build time is the median of three clean builds (target directory removed before each run).

> **Fairness note:** Compilation times include different toolchains (a JVM-hosted Kotlin compiler, the
> Kotlin/Native compiler with LTO, and Cargo). They are reported for transparency and are kept strictly
> separate from execution time. They should not be interpreted as a pure language-speed metric.

## 4. Workloads and Parameters

The same constants appear verbatim in all three source files. Input sizes are identical across languages.

| ID | Group | Description | Size / parameters |
|---|---|---|---|
| `fib` | CPU | Recursive Fibonacci | `fib(40)` = 102,334,155 |
| `primes` | CPU | Sieve of Eratosthenes, count + sum | `limit = 30,000,000` |
| `matmul` | CPU | Naive i-k-j matrix multiplication, `Int32` wrapping arithmetic | `N = 1024` (≈1.07 billion multiply-adds) |
| `sort` | CPU | Identical iterative median-of-three quicksort with insertion cutoff 16 | `N = 2,000,000` `Int32` values from an LCG |
| `hash` | CPU | FNV-1a 64-bit, 8 passes over a pre-generated input | 32 MiB × 8 = 256 MiB |
| `alloc_objects` | Memory | Allocate `Point(x, y: Long)` objects into an array, then checksum | 10,000,000 objects |
| `collections` | Memory | `ArrayList<Long>` in Kotlin vs `Vec<u64>` in Rust | 10,000,000 appended elements, pre-sized capacity |
| `array_primitive` | Memory | Primitive `LongArray` / `Vec<i64>` filled and summed | 16,000,000 elements |
| `object_graph` | Memory | Build and recursively traverse a complete binary tree of objects | depth 20, 2,097,151 nodes |
| `retention` | Memory | Keep live chunks allocated while filling and checksumming | 48 × 2 MiB = 96 MiB |
| `gc_stress` | Memory/GC | Short-lived object allocation rounds | 24 rounds × 1,000,000 `Point` objects = 24M objects |
| `parallel_cpu_w1` | Concurrency | 24 independent Fibonacci tasks on 1 worker | `n = 34 + (task and 1)` |
| `parallel_cpu_w2` | Concurrency | Same workload on 2 workers | — |
| `parallel_cpu_w4` | Concurrency | Same workload on 4 workers | — |
| `parallel_cpu_w6` | Concurrency | Same workload on 6 workers | — |
| `parallel_cpu_w8` | Concurrency | Same workload on 8 workers | — |
| `producer_consumer` | Concurrency | 4 producers and 4 consumers over a bounded ring queue | capacity 1024, 200,000 `Long` items |
| `shared_workload` | Concurrency | 6 threads × 2,000,000 contended atomic increments | 12,000,000 updates |
| `startup` | Startup | Compute `fib(27) = 196,418`, print `READY`, exit | — |

### Algorithm Notes
- **Fibonacci:** identical recursive function in all three languages; no memoization, no tail-call optimization.
- **Primes:** identical `ByteArray`/`Vec<u8>` sieve (1 = candidate prime) and marking order.
- **Matmul:** identical i-k-j loop order and `A`/`B` generation formulas. All 32-bit integer operations
  wrap (`wrapping_mul`/`wrapping_add` in Rust, standard `Int` in Kotlin).
- **Sort:** a hand-written, logically identical iterative quicksort in all three sources (no library
  `sort()`), so the algorithm is the same. Input LCG: `state = state*1664525 + 1013904223`, value `state >>> 1`.
- **Hash:** standard FNV-1a 64-bit; final value printed as 16 lowercase hex digits. The 32 MiB input is
  generated with the same LCG **outside** the timed region.
- **Checksums** for sort, allocation, array, and graph workloads are deterministic hashes/sums over the
  complete output and are printed after timing, preventing dead-code elimination.

## 5. Memory and Concurrency Models — Declared Structural Differences

The following are real differences between the platforms, not hidden implementation choices:

1. **Object allocation**
   - Kotlin/JVM: `Array<Point>` is a reference array plus `Point` objects on the heap, allocated through
     TLABs and reclaimed by GC.
   - Kotlin/Native: `Array<Point>` is a reference array plus objects on the Native GC heap.
   - Rust: `Vec<Point>` stores `Point` values contiguously (16 bytes per element) with no per-element
     allocation. Its local container is dropped at function exit, so deterministic deallocation
     (`free` of the backing allocation, or recursive `Box` drops for the tree) occurs **inside** Rust's
     measured elapsed region for the allocation benchmarks. This is conservative for Rust and measures
     the real cost of its ownership/value model; JVM and Native reclamation is deferred to GC and is
     analyzed separately. This is still not an identical internal representation.
2. **`collections`**
   - Kotlin/JVM: `ArrayList<Long>` boxes every value (>127); memory includes boxed objects plus the
     reference array.
   - Kotlin/Native: `ArrayList<Long>` similarly boxes values.
   - Rust: `Vec<u64>` is contiguous with no boxing. This is an intrinsic language-model difference, not
     a difference in the logical algorithm.
3. **`array_primitive`** compares primitive storage directly and is the closest like-for-like memory test.
4. **Garbage collection**
   - JVM: G1 (JDK 24 default) with `-Xms512m -Xmx2g` for main measurements; separate analysis compares
     G1, ZGC, and SerialGC on a fixed `-Xms256m -Xmx1g` heap.
   - Kotlin/Native: default Parallel Mark & Concurrent Sweep GC; GC logs come from an analysis binary
     built with `-Xruntime-logs=gc=info`.
   - Rust: no GC; deallocation is deterministic via `Drop`/`free`. Allocation and deallocation traffic
     are measured with a counting allocator in a separate analysis binary (`--features alloc-stats`).
5. **Concurrency**
   - Kotlin/JVM: `Thread`, `ReentrantLock`/`Condition`, `AtomicLong`, and a shared `LongArray`.
   - Kotlin/Native: `pthread_create`/`pthread_join`, native-memory `pthread_mutex_t`/`pthread_cond_t`,
     and `kotlin.concurrent.AtomicLong` under the new memory model (no freezing).
   - Rust: `std::thread::scope`, `Mutex`/`Condvar`, `AtomicU64` with `SeqCst` ordering to match the strong
     atomic semantics used in Kotlin, and a shared `Vec` protected by the mutex.
   - These synchronization stacks are **not assumed to be internally equivalent**: the JVM uses monitor/
     lock machinery with park/unpark, Kotlin/Native calls glibc pthreads directly, and Rust uses its
     futex-based `std` primitives. Results reflect those actual runtime implementations.
6. **Worker counts** for `parallel_cpu` are 1, 2, 4, 6, and 8 on a 6-core/12-thread CPU. Heavy benchmarks
   are never run concurrently; every sample is a separate process run sequentially by the runner.

## 6. JVM Settings

- **Steady state and cold JVM:** `-Xms512m -Xmx2g -XX:+UseG1GC` with default tiered JIT compilation (C2).
  Interpreted-only mode and `-XX:TieredStopAtLevel=1` were not used.
- **Warm-up:** 5 full workload invocations per JVM sample, 3 for Kotlin/Native and Rust. Warm-up runs are
  not part of `elapsed_ns`, but are included in process `wall_ms`, CPU time, and peak RSS. The higher JVM
  count gives HotSpot time to complete JIT/OSR compilation before the single measured invocation.
- **Cold JVM:** `--warmup 0 --iters 1` in a fresh process with the same production flags. `elapsed_ns` is
  the first invocation with no JIT warm-up and excludes process startup (startup is measured separately).
- **Startup JVM:** `java -jar bench-jvm.jar startup` with default JVM flags (no heap/GC tuning) to measure
  an ordinary cold launch.
- **JVM GC analysis:** fixed 256m–1g heap, collectors G1, ZGC, and SerialGC, with `-Xlog:gc:file=...`
  and `--warmup 1 --iters 3` in one process per (case × collector). This is fully separate from the main
  benchmark results.

## 7. Measurement Protocol

- **Sample = fresh process:** each sample performs its warm-up count and then **one measured invocation**
  (`--iters 1`). This yields independent kernel `ru_maxrss`, `utime`, and `stime` per sample via
  `os.wait4`, prevents GC state accumulating across samples, and keeps JIT warm-up in the measured process.
- **Ordering:** within each sample index, technologies are rotated (`rotated`) so any time-varying or
  thermal drift is spread across languages rather than favoring a fixed technology.
- **Internal timing:** `System.nanoTime()` (JVM), `clock_gettime(CLOCK_MONOTONIC)` (Kotlin/Native), and
  `Instant::now()` (Rust) wrap only the workload call, after warm-up and before checksum printing.
- **External timing:** from before `Popen` until `wait4` returns (`wall_ms`); includes process startup,
  warm-up, measurement, and exit. It is reported for transparency, not substituted for internal timing.
- **Memory:** `ru_maxrss` in KiB on Linux (peak RSS of the process), converted to MiB in reports.
- **CPU:** `ru_utime` and `ru_stime` from `wait4`; includes all process threads (GC, JIT, compiler threads).
- **Startup:** from immediately before `Popen` until the parent reads the first `READY` line from stdout,
  with explicit flushing inside all three programs. Total time until process exit is also recorded.
- **Samples:**
  - Steady: 13 samples × 3 technologies per case (after 5/3/3 warm-ups).
  - Cold JVM: 9 fresh-process no-warm-up samples per case.
  - Startup: 25 samples per technology.
  - GC analysis: 3 measured invocations per (case × configuration).
- **Sequential execution:** no heavy benchmarks run in parallel. `loadavg` and `MemAvailable` are recorded
  per raw sample, with start/end snapshots in `results/system_state.json`.
- **Statistics:** every reported number is an aggregate over samples (median, mean, min, max, P95, sample
  standard deviation). P95 uses linear interpolation (Hyndman–Fan type 7); stdev is sample stdev (`n-1`).
  No single-run number is used as a final result.

## 8. Result Validation

- `scripts/verify_checksums.py` runs each case once per language and compares checksums; the result is
  written to `results/checksum_verify.json`.
- `scripts/analyze.py` additionally verifies that every checksum is constant within each
  (case × language × mode) group and identical across all three languages, including cold JVM and startup.
  Any mismatch makes the analysis exit with a non-zero status.
- Matching checksums prevent dead-code elimination. No measurement from a failed process or mismatched
  checksum is accepted.

## 9. Limitations and Threats to Validity

- One desktop machine (AMD Ryzen 5 4600G) with a live desktop and persistent background processes; results
  must not be generalized to all hardware or servers.
- No CPU pinning; the OS scheduler distributes threads across 12 logical CPUs, and SMT can affect worker
  counts above 6.
- Frequency scaling is partly controlled by the `performance` governor, but per-core frequency is not logged.
- **`collections` and `alloc_objects`** compare different language models (boxing/references vs contiguous
  values), as described above. Differences must not be read as identical internal representations.
- **GC analysis** uses logging or a counting allocator and therefore adds overhead. Analysis-binary timings
  are not compared directly with primary performance timings; they are used to study behavior and cost.
- `producer_consumer` uses one lock/condition acquisition per item in all three languages; the cost of
  `notify`/futex differs across the JVM runtime, glibc pthreads, and Rust `std`. This is part of the result.
- Build times cover different toolchains and are not a normalized language-speed metric.
- Startup results are not used to infer steady-state performance, and vice versa.

---

## 10. Optimization Round Addendum

The original measurements are preserved as the **baseline** snapshot in `results/baseline/` and were not
overwritten. A separate tuning round evaluates runtime settings and newer toolchains without changing
the benchmark source code:

- **JVM flag/version profiles (same `kotlin-jvm/src/Main.kt`):**
  - `jvm_base` — Kotlin 2.3.21, Corretto JDK 24.0.2, G1, `-Xms512m -Xmx2g` (same-session control).
  - `jvm_flags_g1` — Kotlin 2.3.21, JDK 24, G1, `-Xms1g -Xmx3g` (flags-only balanced profile).
  - `jvm_balanced` — Kotlin 2.5.0 JVM (compiled `-jvm-target 24`), OpenJDK 26.0.2.1, G1,
    `-Xms512m -Xmx2g`.
  - `jvm_throughput` — Kotlin 2.5.0 JVM, OpenJDK 26.0.2.1, ParallelGC,
    `-Xms3g -Xmx3g -XX:+AlwaysPreTouch`.
  - Intermediate screens also tested G1 3g, ZGC 2g, ParallelGC 2g, reduced GC threads,
    `UseCountedLoopSafepoints`/loop strip-mining combinations, JDK 25.0.5 LTS, and Kotlin 2.4.21;
    their raw JSONL files are retained in `results/tuned/raw/*screen*.jsonl` and summarized in the
    optimization report.
- **Kotlin/Native profiles (same `kotlin-native/src/Main.kt`):**
  - `kn_base` — Kotlin/Native 2.3.21, `-opt`, default GC/allocator (same-session control).
  - `kn_250` — Kotlin/Native 2.5.0, `-opt`, default GC/allocator. The 2.5.0 prebuilt was downloaded
    from Maven Central (`org.jetbrains.kotlin:kotlin-native-prebuilt:2.5.0`, classifier
    `linux-x86_64`) into `work/` only; its toolchain dependencies were isolated under
    `work/konan-data-2.5.0` via `KONAN_DATA_DIR`. Kotlin/Native 2.5.0 uses LLVM 21 versus LLVM 19 in
    the 2.3.21 prebuilt.
  - An attempt to pass `-march=native` through `-Xoverride-clang-options` was rejected because that
    flag replaces the required clang option list and breaks linking; it was not used. No architecture-
    specific flag was added to Rust either, so both native toolchains remain on their defaults.
- **Rust** is unchanged (`rust_base` is the original 1.100.1 release + fat LTO binary) and serves as an
  external reference point; no Rust code or flags were changed in this round. A 7-sample same-session
  Rust control (`results/tuned/raw/rust_control.jsonl`) is used for cross-language win counts, avoiding
  comparisons against historical Rust medians under different session drift.
- **Toolchains:** Kotlin 2.5.0 JVM compiler/stdlib came from the local Gradle cache; JDK 25.0.5 LTS
  and OpenJDK 26.0.2.1 were already installed locally. No system-wide installation or configuration
  change was made; downloaded Kotlin/Native files are under ignored `work/` directories.
- **Final tuning suite:** six profiles (`jvm_base`, `jvm_flags_g1`, `jvm_balanced`, `jvm_throughput`,
  `kn_base`, `kn_250`) × 18 cases × 7 fresh-process samples, rotated profile order, warm-ups 5 for JVM
  and 3 for Kotlin/Native, plus 25 startup runs per startup profile. The original 13-sample baseline is
  used for historical comparison, and the same-session `jvm_base`/`kn_base` reruns are used as drift
  controls. Median improvements are computed as `(baseline - new) / baseline × 100%`; positive means
  faster (or lower, for RSS/startup). Geometric-mean speedups are computed from per-case time ratios.
- **Checksums:** all final tuning samples must match the corresponding baseline checksum for the same
  case and technology; `scripts/tune_analyze.py` fails on any mismatch.
