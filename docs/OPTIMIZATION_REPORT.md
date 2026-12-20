# Optimization Round — Kotlin/JVM and Kotlin/Native

**Date:** 2026-12-20  
**Baseline (preserved):** Kotlin/JVM 2.3.21 on Corretto JDK 24.0.2 (G1, `-Xms512m -Xmx2g`), Kotlin/Native 2.3.21 (`-opt`), Rust 1.100.1 (release + fat LTO)  
**Tuning suite:** 6 profiles × 18 cases × 7 fresh-process samples (756 rows) + 25 startup runs per startup profile (175 rows) + 7-sample Rust same-session control  
**Checksum validation:** **PASS** — every final tuning sample matches the original baseline checksum for its case and technology  
**Raw data:** `results/tuned/raw/`, aggregates in `results/tuned/comparison.json` and `results/tuned/comparison.csv`, auto-generated tables in [TUNING_TABLES.md](TUNING_TABLES.md)

---

## 1. Executive Summary

The optimization round tested two levers without changing benchmark source code: **JVM/GC settings** and
**newer toolchains** (OpenJDK 26, Kotlin/JVM 2.5.0, Kotlin/Native 2.5.0).

| Profile | Controlled geomean speedup vs same-session baseline | Speedup vs original baseline | Improved / Regressed / Neutral (>±1%) | Main outcome |
|---|---:|---:|---|---|
| **Modern JVM Throughput** — Kotlin 2.5.0, OpenJDK 26, ParallelGC, 3g fixed + AlwaysPreTouch | **+32.3%** | **+38.1%** | 10 / 2 / 6 | Huge GC/allocation/matmul gains; fixed ~3,128 MiB (~3.05 GiB) RSS for every workload |
| **Modern JVM Balanced** — Kotlin 2.5.0, OpenJDK 26, G1, 512m–2g | **+11.6%** | **+16.5%** | 8 / 3 / 7 | Very large matmul/collections/GC gains; alloc/object/parallel-w8 regressions; higher GC-case RSS |
| **JVM Flags-G1 only** — Kotlin 2.3.21, JDK 24, G1, 1g–3g adaptive | **+0.5%** | +5.0% | 7 / 2 / 9 | Collections/GC wins but severe `alloc_objects` and producer/consumer regressions; not a universal win |
| **Kotlin/Native 2.5.0** — `-opt`, default GC/allocator | **+6.2%** | +10.5% | 10 / 2 / 6 | Alloc/object-graph/parallel/fib/GC gains; collections regression; +20–42% RSS on allocation-heavy cases |

Key conclusions:

1. **OpenJDK 26 is the largest single JVM win.** It improves `matmul` by 71% (balanced profile:
   283.3 → 81.3 ms) and gives large gains in `collections` (+37.9%) and `gc_stress` (+38.5%) even with
   the original G1/heap settings. A flag ablation shows the matmul gain is driven by JDK 26 C2
   SuperWord/AVX2 vectorization: adding `-XX:-UseSuperWord` returns to 281 ms, while default is 84 ms.
2. **ParallelGC 3g + AlwaysPreTouch is the fastest overall configuration**, adding another jump on top
   of JDK 26: `collections` **+81.0%** (242.4 → 46.0 ms), `gc_stress` **+76.9%** (596.1 → 137.7 ms),
   `alloc_objects` **+62.6%** (147.3 → 55.1 ms), `matmul` **+50.5%** (283.3 → 140.2 ms). Its price is
   explicit: **~3,128 MiB (~3.05 GiB) RSS on every case**, including tiny CPU cases, plus small regressions on
   `parallel_cpu_w8` (−4.5%) and `shared_workload` (−2.5%).
3. **G1 heap tuning alone (1g–3g adaptive) is not a safe blanket optimization.** Overall it is +0.5%
   vs the same-session control; it improves `collections` (+39.3%) and `gc_stress` (+14.3%) but
   regresses `alloc_objects` (−65.4%) and `producer_consumer` (−20.0%) and increases RSS on several
   memory cases.
4. **Kotlin 2.5.0 JVM compiler contributes little to steady-state speed.** On JDK 24 it is mostly
   neutral/mixed, and on JDK 26 the balanced profile's gains are overwhelmingly attributable to JDK 26.
   Kotlin 2.5.0 is reasonable for currency/support, but JDK 26 is the performance lever.
5. **Kotlin/Native 2.5.0 is a real improvement for several allocation/graph workloads:** same-session
   gains of **+30.3%** on `alloc_objects`, **+32.5%** on `object_graph`, **+8.7%** on `gc_stress`,
   **+6.5%** on `fib`, and **+6.1–7.5%** across all parallel-CPU worker counts. It regresses
   `collections` by **20.8%** and `sort` by 3.0%, leaves `matmul` unchanged (~811 ms), and raises RSS in
   allocation-heavy cases (alloc +35%, collections +42%, object graph +20%, GC stress +24%).
6. **Startup:** OpenJDK 26 improves JVM startup by **~10.6%** (36.515 → 32.634 ms, balanced profile);
   Kotlin/Native 2.5.0 improves Native startup by **6.7%** (2.114 → 1.972 ms) vs the same-session control.
7. **Build/artifacts:** JVM 2.5.0 clean build 5.422 s vs 5.662 s baseline (−4.2% time), fat JAR +5.6%
   larger (1,909,012 vs 1,807,499 B); K/N 2.5.0 clean build 16.236 s vs 17.276 s (−6.0%), executable
   +6.5% larger (612,160 vs 574,696 B).
8. **Original baseline vs same-session control drift matters.** Re-running the untouched baseline in
   the same session made JVM 4.4% and Kotlin/Native 4.0% faster on geomean (e.g., JVM
   `alloc_objects` 204.8 → 147.3 ms; K/N `array_primitive` 55.2 → 39.2 ms). Therefore **controlled
   (same-session) comparisons are used as the primary evidence** below; the original-baseline delta is
   still shown for continuity with the previous report. For example, Modern-G1 `alloc_objects` looks
   +17.1% vs the original baseline but is actually **−15.3%** vs the same-session control.

---

## 2. Profiles and Method

All implementation source files are unchanged. Each tuning sample follows the baseline protocol:
fresh process, JVM warm-up 5 (warm-up 3 for Kotlin/Native), one measured invocation, internal monotonic
timing, external `wait4` RSS/CPU accounting, rotated profile order per sample, fully sequential runs.

### Final profiles

| Profile | Runtime / compiler | Flags / build | Purpose |
|---|---|---|---|
| `jvm_base` | Kotlin 2.3.21, Corretto JDK 24.0.2 | `-Xms512m -Xmx2g -XX:+UseG1GC` | Same-session baseline control |
| `jvm_flags_g1` | Kotlin 2.3.21, JDK 24 | `-Xms1g -Xmx3g -XX:+UseG1GC` | Flags-only, balanced adaptive heap |
| `jvm_balanced` | Kotlin 2.5.0 JVM, OpenJDK 26.0.2.1 | `-Xms512m -Xmx2g -XX:+UseG1GC` | Versions upgraded, conservative GC/heap |
| `jvm_throughput` | Kotlin 2.5.0 JVM, OpenJDK 26.0.2.1 | `-Xms3g -Xmx3g -XX:+UseParallelGC -XX:+AlwaysPreTouch` | Maximum steady-state throughput |
| `kn_base` | Kotlin/Native 2.3.21 | `-opt`, default GC/allocator | Same-session Kotlin/Native control |
| `kn_250` | Kotlin/Native 2.5.0 (LLVM 21) | `-opt`, default GC/allocator | Native toolchain refresh |
| `rust_base` | Rust 1.100.1 | release + fat LTO (unchanged) | Same-session external reference (7 samples) |

Kotlin 2.5.0 JVM was built from the locally cached `kotlin-compiler-embeddable-2.5.0.jar` / stdlib and
targeted JVM 24 so the same JAR can run on JDK 24/25/26. Kotlin/Native 2.5.0 was downloaded from Maven
Central into the ignored `work/` directory (no system installation; dependencies isolated by
`KONAN_DATA_DIR`). JDK 25.0.5 LTS and OpenJDK 26.0.2.1 were already installed locally.

**Percentage definition:** `Δ = (reference − new) / reference × 100%`; positive = faster (or lower
cost). `Δprev` compares the 7-sample tuning result to the **original 13-sample baseline**; `Δctrl`
compares to the same-session baseline rerun (`jvm_base` for JVM profiles, `kn_base` for Native).
`Δctrl` is the primary measure because it removes session drift.

Intermediate screens (retained in `results/tuned/raw/flags_screen*.jsonl`, `versions_screen.jsonl`,
`jdk26_screen.jsonl`, `kt250_screen.jsonl`; 4–5 samples per cell):

- JVM flags on JDK 24: G1 3g + pretouch, ParallelGC 3g + pretouch, ParallelGC 2g, ParallelGC with 6 GC
  threads, ZGC 2g, G1 2g, G1 3g without pretouch, G1 1g–3g adaptive, and loop-safepoint flag variants.
- JDK/compiler screen: JDK 25.0.5, OpenJDK 26.0.2.1, Kotlin 2.4.21, Kotlin 2.5.0, and combinations.

### Why the control rerun matters

| Technology control | Original baseline | Same-session rerun | Geomean difference |
|---|---:|---:|---:|
| JVM baseline (13 → 7 samples) | — | — | **+4.4% faster** |
| K/N baseline (13 → 7 samples) | — | — | **+4.0% faster** |

Per-case drift was large in noisy allocation cases: JVM `alloc_objects` 204.8 → 147.3 ms (+28.1%),
JVM `object_graph` 33.5 → 24.4 ms (+27.2%), K/N `array_primitive` 55.2 → 39.2 ms (+28.9%), K/N
`object_graph` 130.3 → 91.6 ms (+29.7%). Relying only on the historical baseline would materially
overstate several tuning gains (and hide some regressions).

---

## 3. JVM Flag Exploration

**Screen 1 — 5 samples, JDK 24, Kotlin 2.3.21, median ms (6 cases):**

| Case | G1 512m–2g (base) | G1 3g + pretouch | ParallelGC 3g + pretouch | ZGC 2g |
|---|---:|---:|---:|---:|
| `matmul` | 286.5 | 279.6 | 349.9 | 310.0 |
| `alloc_objects` | 205.2 | 150.0 | **54.9** | 84.2 |
| `collections` | 229.3 | 204.5 | 106.9 | **87.1** |
| `object_graph` | 24.6 | 23.5 | **23.2** | 57.6 |
| `retention` | 60.9 | 60.7 | **59.2** | 66.7 |
| `gc_stress` | 520.4 | 418.6 | **143.5** | 175.7 |

Observations:

- **ParallelGC** produced the largest throughput gains on allocation/GC workloads, but on JDK 24 it
  consistently slowed `matmul` by 22–25% (349.9 vs 286.5 ms). This persisted at 2g, without pretouch,
  with 6 GC threads, and with `UseCountedLoopSafepoints` + G1-style loop strip-mining flags.
- **ZGC 2g** was excellent on `alloc_objects`/`collections`/`gc_stress`, but its load barriers made
  `object_graph` 2.3× slower (57.6 vs 24.6 ms) and `matmul` ~8% slower.
- **G1 3g + pretouch** improved memory workloads without matmul regression (279.6 ms), but fixed
  `-Xmx3g -XX:+AlwaysPreTouch` raised RSS to ~3,191 MiB (~3.12 GiB) on every case.
- **G1 1g–3g adaptive** was chosen as the flags-only finalist to avoid fixed 3 GiB pre-touched RSS. In the final
  7-sample suite it was mixed (see next section): collections/GC improved, but `alloc_objects` and
  `producer_consumer` regressed markedly.

---

## 4. Version Exploration and JDK 26 Vectorization

**Version screen — 4 samples, baseline flags, baseline JAR (Kotlin 2.3.21), median ms:**

| Case | JDK 24 baseline | Temurin JDK 25.0.5 | OpenJDK 26.0.2.1 | Kotlin 2.5.0 on JDK 24 |
|---|---:|---:|---:|---:|
| `fib` | 491.5 | 491.3 | 492.5 | 492.4 |
| `matmul` | 288.9 | 284.3 | **84.7** | 286.2 |
| `sort` | 132.3 | 134.2 | 130.9 | 133.2 |
| `alloc_objects` | 226.9 | 241.8 | 222.8 | 197.7 |
| `collections` | 253.8 | 237.2 | **141.7** | 229.4 |
| `gc_stress` | 501.9 | 555.5 | **372.6** | 541.4 |
| `producer_consumer` | 9.6 | 10.0 | 9.9 | 10.6 |
| `retention` | 60.6 | 65.3 | 60.5 | 60.8 |

- **JDK 25 LTS** showed no steady-state JIT gain over JDK 24 in this screen (and `gc_stress` was worse
  in that sample). **OpenJDK 26** was dramatically better on `matmul` and `collections`, and
  moderately better on `gc_stress`.
- **Kotlin 2.5.0 compiler on JDK 24** was mostly neutral/mixed (one `alloc_objects` sample was better,
  `collections`/`gc_stress` not better). On JDK 26, the Kotlin 2.5.0 vs 2.3.21 screens were mixed and
  within a few percent; the JDK is the dominant factor.

**JDK 26 `matmul` mechanism (5 samples, baseline JAR, G1 512m–2g):**

| Variant | Median ms | Min / Max ms | Checksum |
|---|---:|---:|---|
| JDK 26 default (`UseSuperWord=true`, `UseAVX=2`, `MaxVectorSize=32`) | **84.36** | 82.71 / 90.46 | 6694 |
| JDK 26 + `-XX:-UseSuperWord` | 280.95 | 278.99 / 286.41 | 6694 |
| JDK 26 + `-XX:UseAVX=0` | 154.71 | 149.83 / 160.50 | 6694 |
| JDK 26 + `-XX:MaxVectorSize=16` | 144.64 | 142.69 / 152.70 | 6694 |

Disabling C2 SuperWord returns `matmul` to ~281 ms (the JDK 24 level), and reducing AVX/vector width
also removes most of the gain. The improvement is therefore attributable to JDK 26 C2
SuperWord/AVX2 auto-vectorization for the wrapping 32-bit matrix loop — not to a different algorithm.
The checksum is identical in all variants.

---

## 5. Final JVM Results

Per-case medians in ms. Each tuned cell shows **Δprev / Δctrl**. RSS columns are median per-process peak
RSS for the same-session control and Modern-Parallel profile.

| Case | Original baseline | Control rerun | Flags-G1 (Δprev / Δctrl) | Modern-G1 (Δprev / Δctrl) | Modern-Parallel (Δprev / Δctrl) | RSS ctrl / Mod-Par MiB |
|---|---:|---:|---:|---:|---:|---:|
| `fib` | 491.93 | 491.84 | 491.57 (+0.1% / +0.1%) | 492.71 (−0.2% / −0.2%) | 491.60 (+0.1% / +0.0%) | 56 / 3,127 |
| `primes` | 269.20 | 240.33 | 242.32 (+10.0% / −0.8%) | 239.38 (+11.1% / +0.4%) | 231.40 (+14.0% / +3.7%) | 238 / 3,129 |
| `matmul` | 295.74 | 283.31 | 287.62 (+2.7% / −1.5%) | 81.35 (+72.5% / +71.3%) | 140.15 (+52.6% / +50.5%) | 149 / 3,129 |
| `sort` | 132.77 | 132.70 | 132.81 (−0.0% / −0.1%) | 131.85 (+0.7% / +0.6%) | 131.34 (+1.1% / +1.0%) | 106 / 3,129 |
| `hash` | 251.75 | 251.74 | 251.65 (+0.0% / +0.0%) | 251.68 (+0.0% / +0.0%) | 251.59 (+0.1% / +0.1%) | 90 / 3,127 |
| `alloc_objects` | 204.76 | 147.29 | 243.60 (−19.0% / −65.4%) | 169.77 (+17.1% / −15.3%) | 55.11 (+73.1% / +62.6%) | 1,432 / 3,127 |
| `collections` | 262.28 | 242.42 | 147.06 (+43.9% / +39.3%) | 150.50 (+42.6% / +37.9%) | 46.00 (+82.5% / +81.0%) | 1,232 / 3,128 |
| `array_primitive` | 26.66 | 25.90 | 24.21 (+9.2% / +6.5%) | 24.56 (+7.9% / +5.2%) | 23.38 (+12.3% / +9.7%) | 183 / 3,128 |
| `object_graph` | 33.51 | 24.40 | 24.26 (+27.6% / +0.6%) | 26.46 (+21.0% / −8.4%) | 23.50 (+29.9% / +3.7%) | 337 / 3,127 |
| `retention` | 60.81 | 61.85 | 60.93 (−0.2% / +1.5%) | 61.57 (−1.2% / +0.5%) | 59.99 (+1.4% / +3.0%) | 291 / 3,128 |
| `gc_stress` | 532.27 | 596.14 | 510.95 (+4.0% / +14.3%) | 366.48 (+31.1% / +38.5%) | 137.70 (+74.1% / +76.9%) | 1,180 / 3,128 |
| `parallel_cpu_w1` | 860.95 | 860.62 | 860.53 (+0.0% / +0.0%) | 860.88 (+0.0% / −0.0%) | 860.90 (+0.0% / −0.0%) | 57 / 3,128 |
| `parallel_cpu_w2` | 530.17 | 530.21 | 530.04 (+0.0% / +0.0%) | 529.90 (+0.1% / +0.1%) | 530.20 (−0.0% / +0.0%) | 58 / 3,128 |
| `parallel_cpu_w4` | 266.17 | 265.76 | 265.76 (+0.2% / +0.0%) | 265.99 (+0.1% / −0.1%) | 266.06 (+0.0% / −0.1%) | 59 / 3,128 |
| `parallel_cpu_w6` | 177.74 | 177.86 | 177.80 (−0.0% / +0.0%) | 178.43 (−0.4% / −0.3%) | 177.84 (−0.1% / +0.0%) | 59 / 3,128 |
| `parallel_cpu_w8` | 144.96 | 145.78 | 144.31 (+0.4% / +1.0%) | 151.08 (−4.2% / −3.6%) | 152.34 (−5.1% / −4.5%) | 61 / 3,128 |
| `producer_consumer` | 10.16 | 9.77 | 11.72 (−15.4% / −20.0%) | 9.98 (+1.8% / −2.2%) | 9.11 (+10.3% / +6.7%) | 92 / 3,133 |
| `shared_workload` | 110.53 | 114.36 | 109.42 (+1.0% / +4.3%) | 116.63 (−5.5% / −2.0%) | 117.17 (−6.0% / −2.5%) | 56 / 3,128 |

**Geomean summary:** Flags-G1 **+0.5%** vs control (+5.0% vs original); Modern-G1 **+11.6%** vs control
(+16.5% vs original); Modern-Parallel **+32.3%** vs control (+38.1% vs original).

**RSS trade-offs (median peak RSS, MiB):**

| Case | Control (JDK24 G1 2g) | Flags-G1 (1g–3g) | Modern-G1 (G1 2g) | Modern-Parallel (3g fixed + pretouch) |
|---|---:|---:|---:|---:|
| `alloc_objects` | 1,432 | 1,429 | 1,753 (+22%) | 3,127 |
| `collections` | 1,232 | 1,423 (+15%) | 1,388 (+13%) | 3,128 |
| `array_primitive` | 183 | 438 (+139%) | 181 (0%) | 3,128 |
| `object_graph` | 337 | 343 (+2%) | 458 (+36%) | 3,127 |
| `retention` | 291 | 529 (+82%) | 288 (0%) | 3,128 |
| `gc_stress` | 1,180 | 1,594 (+35%) | 2,015 (+71%) | 3,128 |
| CPU / concurrency cases | 56–92 | 56–111 | 54–88 | **3,127–3,133** |

- Modern-G1 keeps RSS low on CPU/concurrency cases but expands the heap further than the JDK 24 control
  on GC-heavy workloads (+22–71%).
- Modern-Parallel has a constant `-Xms3g -XX:+AlwaysPreTouch` cost: **~3,128 MiB (~3.05 GiB) RSS for every case**,
  including `fib` and atomic workloads that otherwise use ~56 MiB. It is a throughput profile for
  memory-provisioned batch processes, not a general-purpose default.
- Flags-G1's odd RSS increases (`array_primitive` 183 → 438 MiB, `retention` 291 → 529 MiB) reflect the
  larger adaptive heap retaining more committed pages after warm-up, while its time result was mixed.

---

## 6. Final Kotlin/Native Results

| Case | Original baseline | Control rerun 2.3.21 | K/N 2.5.0 (Δprev / Δctrl) | RSS ctrl → 2.5.0 (MiB) |
|---|---:|---:|---:|---:|
| `fib` | 305.17 | 303.68 | 283.87 (+7.0% / +6.5%) | 18 → 18 |
| `primes` | 255.90 | 256.31 | 256.72 (−0.3% / −0.2%) | 62 → 62 |
| `matmul` | 805.50 | 810.57 | 810.89 (−0.7% / −0.0%) | 28 → 28 |
| `sort` | 141.74 | 142.11 | 146.33 (−3.2% / −3.0%) | 19 → 19 |
| `hash` | 252.00 | 251.89 | 251.84 (+0.1% / +0.0%) | 37 → 37 |
| `alloc_objects` | 327.83 | 325.23 | 226.71 (+30.8% / +30.3%) | 462 → 624 (+35%) |
| `collections` | 314.37 | 305.03 | 368.41 (−17.2% / −20.8%) | 489 → 696 (+42%) |
| `array_primitive` | 55.17 | 39.20 | 39.21 (+28.9% / −0.0%) | 248 → 248 |
| `object_graph` | 130.27 | 91.61 | 61.80 (+52.6% / +32.5%) | 138 → 165 (+20%) |
| `retention` | 130.70 | 131.37 | 130.19 (+0.4% / +0.9%) | 132 → 132 |
| `gc_stress` | 808.33 | 792.21 | 723.29 (+10.5% / +8.7%) | 72 → 89 (+24%) |
| `parallel_cpu_w1` | 532.94 | 531.76 | 499.47 (+6.3% / +6.1%) | 19 → 19 |
| `parallel_cpu_w2` | 330.14 | 329.21 | 306.04 (+7.3% / +7.0%) | 19 → 19 |
| `parallel_cpu_w4` | 165.51 | 165.16 | 152.80 (+7.7% / +7.5%) | 19 → 19 |
| `parallel_cpu_w6` | 110.92 | 110.38 | 103.27 (+6.9% / +6.4%) | 19 → 19 |
| `parallel_cpu_w8` | 108.77 | 109.16 | 101.28 (+6.9% / +7.2%) | 19 → 19 |
| `producer_consumer` | 75.80 | 78.68 | 76.35 (−0.7% / +3.0%) | 19 → 19 |
| `shared_workload` | 106.24 | 106.12 | 106.43 (−0.2% / −0.3%) | 19 → 19 |

- **Geomean:** +6.2% vs same-session control; +10.5% vs original baseline.
- **Real gains:** `alloc_objects` +30.3%, `object_graph` +32.5%, `gc_stress` +8.7%, `fib` +6.5%,
  parallel CPU +6.1–7.5%, `producer_consumer` +3.0% (small), `retention` +0.9%.
- **No real change:** `matmul` (~811 ms; K/N remains 3.3× slower than same-session Rust), `primes`, `hash`,
  `shared_workload`; `array_primitive` was already 39.2 ms in the same-session 2.3.21 rerun, so the
  apparent +28.9% vs the historical baseline was control drift, not a 2.5.0 benefit.
- **Regressions and costs:** `collections` −20.8% and +42% RSS; `sort` −3.0%; allocation/graph gains
  come with +20–42% RSS (`alloc_objects` 624 MiB, `collections` 696 MiB, `object_graph` 165 MiB,
  `gc_stress` 89 MiB). Kotlin/Native 2.5.0 trades memory for speed on allocation-heavy workloads and
  still has no answer for `matmul` or boxed-collection cost.

---

## 7. Startup Results

25 startup runs per profile; startup measures spawn → first `READY 196418` line, default JVM flags.

| Profile | Median ms | Mean | P95 | Δ vs original | Δ vs control | Mean RSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| `jvm_base` (Kotlin 2.3.21, JDK 24) | 36.515 | 36.705 | 38.530 | −0.8% | control | 44.8 |
| `jvm_jdk25_base` (Kotlin 2.3.21, JDK 25) | 35.266 | 36.234 | 37.143 | +2.6% | +3.4% | 46.7 |
| `jvm_jdk26_base` (Kotlin 2.3.21, JDK 26) | 32.748 | 33.028 | 34.948 | +9.6% | +10.3% | 43.6 |
| `jvm_balanced` (Kotlin 2.5.0, JDK 26) | **32.634** | 32.689 | 33.593 | **+9.9%** | **+10.6%** | 43.6 |
| `kn_base` (2.3.21) | 2.114 | 2.173 | 2.323 | −3.6% | control | 18.4 |
| `kn_250` (2.5.0) | **1.972** | 2.011 | 2.174 | **+3.3%** | **+6.7%** | 18.4 |
| `rust_base` (1.100.1) | 1.405 | 1.444 | 1.537 | −4.9% | — | 18.4 |

- JDK 26 alone gives about +10.3% faster startup versus JDK 24; Kotlin 2.5.0 adds no measurable
  startup change beyond JDK 26 (32.634 vs 32.748 ms). JDK 25 LTS gives a small +3.4% controlled gain.
- Kotlin/Native 2.5.0 startup is 6.7% faster than the same-session 2.3.21 control (and 3.3% faster than
  the original 2.040 ms baseline), now at 1.972 ms.
- Rust remains the startup leader at 1.405 ms in this session (though the Rust rerun itself was 4.9%
  slower than its original 1.339 ms baseline, another sign of session drift).

---

## 8. Build Time and Artifact Size

| Artifact | Clean build median | Artifact size | Change vs baseline |
|---|---:|---:|---|
| Kotlin/JVM 2.3.21 baseline (JDK 24) | 5.662 s (3-build median) | 1,807,499 B fat JAR | — |
| Kotlin/JVM 2.4.21 | 5.694 s (single build) | 1,855,917 B fat JAR | +2.7% size |
| Kotlin/JVM 2.5.0 | **5.422 s** (3-build median: 5.726 / 5.422 / 5.359) | 1,909,012 B fat JAR | −4.2% build time, +5.6% size |
| Kotlin/Native 2.3.21 baseline | 17.276 s (3-build median) | 574,696 B `.kexe` | — |
| Kotlin/Native 2.5.0 (LLVM 21) | **16.236 s** (3-build median: 16.236 / 16.361 / 15.645) | 612,160 B `.kexe` | −6.0% build time, +6.5% size |

Kotlin 2.5.0 JVM is a slightly faster compile and a ~5.6% larger fat JAR (stdlib growth included).
Kotlin/Native 2.5.0 compiles ~6% faster after its toolchain dependencies are cached and produces a
~6.5% larger executable. The 2.5.0 prebuilt archive is 221.9 MB compressed and its isolated dependency
cache under `work/konan-data-2.5.0` is ~1.0 GB (not part of the shipped artifact).
JVM runtime payload (installed JDK 403.9 MB / jlink 42.2 MB) is unchanged by the tuning round.

---

## 9. Comparison with Rust and Final Recommendations

**Rust reference:** the unchanged Rust 1.100.1 binary was rerun with 7 samples in the same session
(`rust_control.jsonl`), so comparisons against Rust are not affected by the historical control drift.
The Rust same-session medians were: `fib` 237.7, `primes` 230.9, `matmul` 246.6, `sort` 128.0,
`hash` 252.0, `alloc_objects` 40.5, `collections` 19.2, `array_primitive` 27.2, `object_graph` 95.4,
`retention` 65.4, `gc_stress` 72.9, parallel CPU 423.0/266.6/129.2/88.3/89.5, `producer_consumer` 194.9,
`shared_workload` 113.7 ms.

| Profile | Strict wins vs same-session Rust (of 18) | Cases where profile median < Rust median |
|---|---:|---|
| `jvm_base` (control) | 5 | `hash`, `array_primitive`, `object_graph`, `retention`, `producer_consumer` |
| `jvm_flags_g1` | 6 | previous 5 + `shared_workload` |
| `jvm_balanced` | 6 | `matmul`, `hash`, `array_primitive`, `object_graph`, `retention`, `producer_consumer` |
| `jvm_throughput` | 6 | `matmul`, `hash`, `array_primitive`, `object_graph`, `retention`, `producer_consumer` |
| `kn_base` (control) | 4 | `hash`, `object_graph`, `producer_consumer`, `shared_workload` |
| `kn_250` | 4 | `hash`, `object_graph`, `producer_consumer`, `shared_workload` |

- **`hash` is effectively parity** (all medians within 0.2% of each other); strict counting includes it,
  but it should not be read as a meaningful win. Excluding `hash`, Modern-G1 and Modern-Parallel beat
  Rust on 5 cases each: **`matmul` is the new substantive JVM win** (81.3 or 140.2 ms vs Rust 246.6 ms;
  the balanced profile is 3.0× faster than Rust on matmul), while `array_primitive`, `object_graph`,
  `retention`, and `producer_consumer` remain JVM wins.
- Modern-Parallel narrowly misses beating Rust on `primes` (231.4 vs 230.9 ms, 0.2% slower); Modern-G1
  is 239.4 ms. `fib`, `sort`, allocation-heavy tests, `gc_stress`, all parallel-CPU tests, and
  `shared_workload` remain Rust wins. Modern-Parallel shrinks the original ~13× `collections` gap
  substantially but still trails Rust by 2.4× (46.0 vs 19.2 ms; Modern-G1 is 7.8× slower at 150.5 ms),
  and it still trails Rust on `alloc_objects` (1.36×) and `gc_stress` (1.89×).
- Kotlin/Native 2.5.0's same-session wins versus Rust are unchanged in count, but `object_graph`
  becomes a clear win (61.8 vs 95.4 ms, 35% faster) after 2.5.0 (the 2.3.21 control was 91.6 vs 95.4 ms,
  only 4% faster). `matmul` remains 3.3× slower than Rust (810.9 vs 246.6 ms), and `alloc_objects`,
  `collections`, and `gc_stress` remain far behind.
- The historical Rust medians remain in `results/baseline/`; using them would have made
  Modern-Parallel appear to beat Rust on `primes` and would have missed the small `hash` parity shift.
  This is another reason same-session controls are used throughout this report.

### Recommended choices

1. **Default recommendation for most JVM services: upgrade the JDK to 26 and keep G1 + 512m–2g
   (Modern-G1) unless you have measured otherwise.**
   - +11.6% geomean vs same-session control; `matmul` +71.3%, `collections` +37.9%, `gc_stress`
     +38.5%, startup +10.6%; low baseline RSS remains ~54–90 MiB on CPU/concurrency cases.
   - Watch: `alloc_objects` −15.3%, `object_graph` −8.4%, `parallel_cpu_w8` −3.6%,
     `shared_workload` −2.0%, and GC-heavy RSS increasing up to 2,015 MiB (`gc_stress`). Validate on
     your own heap budget/workload mix.
   - Kotlin 2.5.0 is optional for speed; it is mostly neutral on steady state. Upgrade it for language
     and toolchain currency if desired.
2. **Throughput/batch profile when ≥3.1 GiB RSS per process is acceptable: Modern-Parallel**
   (Kotlin 2.5.0 + JDK 26 + ParallelGC + 3g fixed + AlwaysPreTouch).
   - +32.3% geomean vs control; the largest gains in the entire study on the allocation/GC cases
     (`collections` +81.0%, `gc_stress` +76.9%, `alloc_objects` +62.6%) and `matmul` +50.5%.
   - Cost: fixed ~3,128 MiB (~3.05 GiB) RSS on **every** workload; small regressions on `parallel_cpu_w8` (−4.5%)
     and `shared_workload` (−2.5%); not suitable for memory-sensitive or dense multi-process hosts.
3. **Do not adopt Flags-G1 1g–3g alone as a general fix.** It is +0.5% overall vs control and has
   large case-specific regressions (`alloc_objects` −65.4%, `producer_consumer` −20.0%) plus RSS
   increases up to +139% (`array_primitive`). It only makes sense if collections/GC stress dominate and
   you accept those trade-offs after re-measuring on your workload.
4. **Kotlin/Native: upgrade to 2.5.0 if allocation/object-graph/parallel-CPU/open-startup matter more
   than boxed-collection throughput and RSS headroom.** Expect +30% `alloc_objects`, +32.5%
   `object_graph`, +6–7.5% parallel CPU, +6.7% startup; watch the 20.8% `collections` regression and
   +20–42% RSS on allocation-heavy cases. `matmul` remains unchanged (811 ms) and is still 3.4× slower
   than Rust (3.3× slower on `matmul`).
5. **Next optimization track (not part of this round): source/data-structure changes** — primitive
   arrays for Kotlin collections, iterative Fibonacci/SIMD/blocking variants tested symmetrically
   across all languages, and queue batching/lock-free designs. These change the benchmark semantics
   and should be reported as separate "idiomatic optimized" variants, not mixed into the same-code
   tuning results above.

---

## 10. Reproducibility and Limitations

```bash
cd kotlin-runtime-benchmark
bash scripts/tune_all.sh          # setup K/N 2.5.0 in work/, build tuned artifacts, run final suite + startup, analyze
# or step-by-step:
bash scripts/tune_setup.sh
python3 scripts/tune_build.py
python3 scripts/tune_runner.py steady \
  --profiles jvm_base,jvm_flags_g1,jvm_balanced,jvm_throughput,kn_base,kn_250 \
  --samples 7 --output results/tuned/raw/final_steady.jsonl --suite final
python3 scripts/tune_runner.py startup \
  --profiles jvm_base,jvm_balanced,jvm_jdk25_base,jvm_jdk26_base,kn_base,kn_250,rust_base \
  --runs 25 --output results/tuned/raw/startup.jsonl --suite startup
python3 scripts/tune_runner.py steady --profiles rust_base --samples 7 \
  --output results/tuned/raw/rust_control.jsonl --suite final
python3 scripts/tune_analyze.py
```

`scripts/tune_all.sh` runs all of the above in order, including the same-session Rust control.

**Limitations**

- Results remain specific to one AMD Ryzen 5 4600G desktop with background processes; tuning-sample
  counts are 7 per cell (vs 13 in the original baseline), so noisy allocation cases have wider
  uncertainty. Control drift of 4–30% in individual cases proves why same-session controls are used.
- JDK 26.0.2.1 is a non-LTS feature release available in this environment; JDK 25.0.5 LTS was also
  tested and showed no comparable steady-state JIT gain. Production adoption should follow the
  project's JDK support policy. The JDK 26 vectorization attribution is based on flag ablation
  (`UseSuperWord`/`UseAVX`/`MaxVectorSize`), not source-level compiler inspection.
- Kotlin/Native 2.5.0's `-march=native` flag could not be applied via `-Xoverride-clang-options`
  without breaking linking, so no architecture-specific tuning was included; Rust was likewise left
  at default target CPU.
- Kotlin 2.5.0 vs 2.3.21 compiler effects were screened on a subset and not isolated in a full
  18-case matrix for every JDK combination; the final full matrix includes modern profiles on JDK 26.
- `ParallelGC` ignores the JVM ergonomics `UseCountedLoopSafepoints` default; explicit loop-safepoint
  flag variants were tried in screens on JDK 24 and did not restore matmul performance there. On JDK 26
  the throughput profile still improves matmul versus baseline by 50.5%, though it is slower than the
  JDK 26 G1 profile (140.2 vs 81.3 ms).
- GC analysis from the original baseline was not rerun with the new collectors/hardware settings;
  timing/RSS conclusions here come from the main fresh-process steady suite.
