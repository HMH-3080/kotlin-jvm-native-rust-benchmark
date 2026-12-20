#!/usr/bin/env python3
"""Validate checksums and aggregate raw benchmark data into JSON, CSV and Markdown tables."""
from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from common import CASE_DESCRIPTIONS, CASE_GROUPS, CASES, GC_DIR, RAW_DIR, RESULTS, ROOT, TECHS, TECH_LABEL

DOCS = ROOT / "docs"


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def percentile(sorted_values: list[float], q: float) -> float:
    """Linear-interpolation percentile (Hyndman-Fan type 7), same as numpy default."""
    n = len(sorted_values)
    if n == 0:
        return float("nan")
    if n == 1:
        return float(sorted_values[0])
    h = (n - 1) * q
    lo = math.floor(h)
    hi = math.ceil(h)
    if lo == hi:
        return float(sorted_values[lo])
    return float(sorted_values[lo] + (h - lo) * (sorted_values[hi] - sorted_values[lo]))


def stats(values: list[float]) -> dict:
    vals = sorted(float(v) for v in values)
    n = len(vals)
    return {
        "n": n,
        "mean": statistics.fmean(vals) if n else None,
        "median": statistics.median(vals) if n else None,
        "min": vals[0] if n else None,
        "max": vals[-1] if n else None,
        "p95": percentile(vals, 0.95),
        "stdev": statistics.stdev(vals) if n > 1 else 0.0,
    }


def fmt(x: float | None, digits: int = 3) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{x:,.{digits}f}"


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(out)


def group_summaries(rows: list[dict], mode: str) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        grouped[(r["case"], r["tech"])].append(r)
    result = []
    for (case, tech), rs in sorted(grouped.items(), key=lambda kv: (CASES.index(kv[0][0]) if kv[0][0] in CASES else 999, TECHS.index(kv[0][1]) if kv[0][1] in TECHS else 999)):
        elapsed = [r["elapsed_ms"] for r in rs if "elapsed_ms" in r]
        rss_mb = [r["max_rss_kb"] / 1024.0 for r in rs if r.get("max_rss_kb")]
        wall = [r.get("wall_ms", 0.0) for r in rs]
        cpu_user = [r.get("cpu_user_ms", 0.0) for r in rs]
        cpu_sys = [r.get("cpu_sys_ms", 0.0) for r in rs]
        entry = {
            "mode": mode,
            "tech": tech,
            "tech_label": TECH_LABEL.get(tech, tech),
            "case": case,
            "checksum": rs[0].get("checksum"),
            "elapsed_ms": stats(elapsed),
            "mean_max_rss_mb": statistics.fmean(rss_mb) if rss_mb else None,
            "median_max_rss_mb": statistics.median(rss_mb) if rss_mb else None,
            "max_max_rss_mb": max(rss_mb) if rss_mb else None,
            "mean_wall_ms": statistics.fmean(wall) if wall else None,
            "mean_cpu_user_ms": statistics.fmean(cpu_user) if cpu_user else None,
            "mean_cpu_sys_ms": statistics.fmean(cpu_sys) if cpu_sys else None,
            "samples": len(rs),
        }
        if tech == "kotlin-jvm":
            alloc = [r.get("jvm_alloc_bytes", 0) for r in rs if isinstance(r.get("jvm_alloc_bytes"), (int, float))]
            gcd = [r.get("jvm_gc_count_delta", 0) for r in rs if isinstance(r.get("jvm_gc_count_delta"), (int, float))]
            gct = [r.get("jvm_gc_time_ms_delta", 0) for r in rs if isinstance(r.get("jvm_gc_time_ms_delta"), (int, float))]
            if alloc:
                entry["mean_jvm_alloc_mb"] = statistics.fmean(alloc) / 1e6
            if gcd:
                entry["mean_jvm_gc_count_delta"] = statistics.fmean(gcd)
            if gct:
                entry["mean_jvm_gc_time_ms_delta"] = statistics.fmean(gct)
        result.append(entry)
    return result


def startup_summaries(rows: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        grouped[r["tech"]].append(r)
    result = []
    for tech in TECHS:
        rs = grouped.get(tech, [])
        if not rs:
            continue
        result.append(
            {
                "mode": "startup",
                "tech": tech,
                "tech_label": TECH_LABEL[tech],
                "case": "startup",
                "checksum": rs[0].get("checksum"),
                "startup_ms": stats([r["startup_ms"] for r in rs]),
                "total_process_ms": stats([r["total_process_ms"] for r in rs]),
                "mean_max_rss_mb": statistics.fmean([r["max_rss_kb"] / 1024.0 for r in rs]),
                "median_max_rss_mb": statistics.median([r["max_rss_kb"] / 1024.0 for r in rs]),
                "mean_cpu_user_ms": statistics.fmean([r.get("cpu_user_ms", 0.0) for r in rs]),
                "mean_cpu_sys_ms": statistics.fmean([r.get("cpu_sys_ms", 0.0) for r in rs]),
                "samples": len(rs),
            }
        )
    return result


def checksum_validation(steady: list[dict], cold: list[dict], startup: list[dict]) -> dict:
    by_case: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in steady:
        by_case[r["case"]][f"steady:{r['tech']}"].add(str(r.get("checksum")))
    for r in cold:
        by_case[r["case"]]["cold_jvm:kotlin-jvm"].add(str(r.get("checksum")))
    startup_by_tech: dict[str, set[str]] = defaultdict(set)
    for r in startup:
        startup_by_tech[r["tech"]].add(str(r.get("checksum")))

    report = {"cases": {}, "startup": {}, "all_match": True}
    for case in sorted(by_case, key=lambda c: CASES.index(c) if c in CASES else 999):
        sets = by_case[case]
        union = set().union(*sets.values()) if sets else set()
        ok = len(union) == 1 and all(len(v) == 1 for v in sets.values())
        report["cases"][case] = {
            "match": ok,
            "expected_single_checksum": next(iter(union)) if len(union) == 1 else sorted(union),
            "by_source": {k: sorted(v) for k, v in sorted(sets.items())},
        }
        if not ok:
            report["all_match"] = False
    startup_union = set().union(*startup_by_tech.values()) if startup_by_tech else set()
    startup_ok = len(startup_union) == 1 and all(len(v) == 1 for v in startup_by_tech.values())
    report["startup"] = {
        "match": startup_ok,
        "expected_single_checksum": next(iter(startup_union)) if len(startup_union) == 1 else sorted(startup_union),
        "by_tech": {k: sorted(v) for k, v in sorted(startup_by_tech.items())},
    }
    if not startup_ok:
        report["all_match"] = False
    return report


def compute_comparison(steady_sum: list[dict]) -> dict:
    """Winners by median and geometric-mean slowdown relative to the best technology."""
    smap = {(e["case"], e["tech"]): e for e in steady_sum}
    groups = ["CPU", "Memory", "Concurrency"]
    wins = {g: {t: 0 for t in TECHS} for g in groups}
    wins["All"] = {t: 0 for t in TECHS}
    case_info: dict = {}
    rel_by_group: dict[str, dict[str, list[float]]] = {"All": {t: [] for t in TECHS}}
    for g in groups:
        rel_by_group[g] = {t: [] for t in TECHS}
    for case in CASES:
        medians = {}
        for tech in TECHS:
            e = smap.get((case, tech))
            if e and e["elapsed_ms"]["median"] is not None:
                medians[tech] = e["elapsed_ms"]["median"]
        if not medians:
            continue
        best = min(medians.values())
        winners = [t for t in TECHS if t in medians and medians[t] == best]
        group = next((g for g, cs in CASE_GROUPS.items() if case in cs), None)
        case_info[case] = {
            "group": group,
            "medians_ms": medians,
            "fastest": winners,
            "relative_to_fastest": {t: (v / best if best else None) for t, v in medians.items()},
        }
        for t in winners:
            wins["All"][t] += 1
            if group:
                wins[group][t] += 1
        for t, v in medians.items():
            ratio = v / best if best else float("inf")
            rel_by_group["All"][t].append(ratio)
            if group:
                rel_by_group[group][t].append(ratio)
    geomean = {}
    for scope, by_tech in rel_by_group.items():
        geomean[scope] = {}
        for t, ratios in by_tech.items():
            if ratios:
                geomean[scope][t] = math.exp(sum(math.log(r) for r in ratios) / len(ratios))
            else:
                geomean[scope][t] = None
    return {"cases": case_info, "wins": wins, "geomean_relative_to_fastest": geomean}


def write_results_tables(steady_sum: list[dict], cold_sum: list[dict], startup_sum: list[dict], validation: dict, build: dict, gc: dict) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# Generated Benchmark Tables\n")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}\n")
    lines.append("All timings are milliseconds (ms). `steady` = warmed JVM (5 warm-up runs), Kotlin/Native (3), Rust (3); one measured invocation per fresh process sample. P95 uses linear interpolation (Hyndman-Fan type 7). `stdev` is sample standard deviation.\n")

    # Map lookup
    smap = {(e["case"], e["tech"]): e for e in steady_sum}
    cmap = {(e["case"], e["tech"]): e for e in cold_sum}
    lines.append("## 1. Steady-State — Median Time (ms)\n")
    rows = []
    for case in CASES:
        entries = [smap.get((case, t)) for t in TECHS]
        if not any(entries):
            continue
        vals = [e["elapsed_ms"]["median"] if e else None for e in entries]
        present = [(v, t) for v, t in zip(vals, TECHS) if v is not None]
        fastest = min(present)[1] if present else None
        best = min(v for v, _ in present) if present else None
        cells = []
        for v in vals:
            cells.append("—" if v is None else f"{fmt(v)}" + (" 🏆" if v == best else ""))
        rows.append([f"`{case}`", *cells, TECH_LABEL.get(fastest, "—")])
    lines.append(md_table(["Case", "Kotlin/JVM", "Kotlin/Native", "Rust", "Fastest"], rows))
    lines.append("")

    lines.append("## 2. Steady-State — P95 Time (ms)\n")
    rows = []
    for case in CASES:
        entries = [smap.get((case, t)) for t in TECHS]
        if not any(entries):
            continue
        rows.append([f"`{case}`", *[("—" if e is None else fmt(e["elapsed_ms"]["p95"])) for e in entries]])
    lines.append(md_table(["Case", "Kotlin/JVM", "Kotlin/Native", "Rust"], rows))
    lines.append("")

    lines.append("## 3. Steady-State — Full Statistics (median / mean / min / max / stdev / P95, ms)\n")
    rows = []
    for case in CASES:
        for tech in TECHS:
            e = smap.get((case, tech))
            if not e:
                continue
            s = e["elapsed_ms"]
            rows.append([f"`{case}`", TECH_LABEL[tech], fmt(s["median"]), fmt(s["mean"]), fmt(s["min"]), fmt(s["max"]), fmt(s["stdev"]), fmt(s["p95"])])
    lines.append(md_table(["Case", "Tech", "Median", "Mean", "Min", "Max", "Stdev", "P95"], rows))
    lines.append("")

    lines.append("## 4. Kotlin/JVM — Cold (no JIT warm-up) vs Warmed Steady State\n")
    lines.append("Cold samples are fresh processes with `--warmup 0 --iters 1`; timings are the internal first invocation, excluding process startup (startup is measured separately). Values are medians in ms.\n")
    rows = []
    for case in CASES:
        warm = smap.get((case, "kotlin-jvm"))
        cold = cmap.get((case, "kotlin-jvm"))
        if warm and cold:
            w = warm["elapsed_ms"]["median"]
            c = cold["elapsed_ms"]["median"]
            speedup = c / w if w else None
            rows.append([f"`{case}`", fmt(c), fmt(w), fmt(speedup, 2) + "x" if speedup else "—"])
    lines.append(md_table(["Case", "Cold JVM median", "Warmed JVM median", "Warmed speedup"], rows))
    lines.append("")

    lines.append("## 5. Peak RSS per Sample (MiB, median of per-process max RSS)\n")
    rows = []
    for case in CASES:
        entries = [smap.get((case, t)) for t in TECHS]
        if not any(entries):
            continue
        rows.append([f"`{case}`", *[("—" if e is None or e["median_max_rss_mb"] is None else fmt(e["median_max_rss_mb"], 1)) for e in entries]])
    lines.append(md_table(["Case", "Kotlin/JVM", "Kotlin/Native", "Rust"], rows))
    lines.append("")

    lines.append("## 6. Startup Performance (ms)\n")
    lines.append("Measured from immediately before spawning the process until the first `READY` line is read from stdout. Warmed steady state is not included. JVM startup uses default JVM flags.\n")
    rows = []
    for e in startup_sum:
        s = e["startup_ms"]
        tp = e["total_process_ms"]
        rows.append([TECH_LABEL[e["tech"]], fmt(s["median"]), fmt(s["mean"]), fmt(s["min"]), fmt(s["max"]), fmt(s["p95"]), fmt(tp["median"]), fmt(e["mean_max_rss_mb"], 1)])
    lines.append(md_table(["Tech", "Startup median", "Mean", "Min", "Max", "P95", "Total process median", "Mean max RSS (MiB)"], rows))
    lines.append("")

    lines.append("## 7. Build Time and Artifact Size\n")
    rows = []
    if build:
        for tech in TECHS:
            b = build["builds"][tech]
            a = build["artifacts"][tech]
            if tech == "kotlin-jvm":
                size = f"{a['fat_jar_bytes']:,} B fat JAR (+ JVM runtime)"
            elif tech == "kotlin-native":
                size = f"{a['executable_bytes']:,} B exe (stripped {a['executable_stripped_bytes']:,} B)"
            else:
                size = f"{a['executable_bytes']:,} B exe (stripped {a['executable_stripped_bytes']:,} B)"
            rows.append([TECH_LABEL[tech], f"{b['median_total_s']:.2f} s", size])
        jvm_rt = build.get("jvm_runtime", {})
        rows.append(["JVM runtime (installed JDK)", "—", f"{jvm_rt.get('jdk_home_size_bytes', 0):,} B"])
        if jvm_rt.get("jlink_minimal_runtime_size_bytes"):
            rows.append(["JVM minimal jlink image", "—", f"{jvm_rt['jlink_minimal_runtime_size_bytes']:,} B"])
    lines.append(md_table(["Tech", "Clean build median", "Artifact / runtime dependency"], rows))
    lines.append("")

    if gc:
        lines.append("## 8. GC / Allocation Analysis (dedicated mode)\n")
        lines.append("### Kotlin/JVM (`gc_stress`, 256m–1g heap, 3 measured iterations per collector)\n")
        rows = []
        for gc_name, e in gc.get("jvm", {}).get("gc_stress", {}).items():
            m = e["measured"]
            ls = e["log_summary"]
            rows.append(
                [
                    gc_name,
                    fmt(m["elapsed_ms_mean"]),
                    fmt(m["alloc_bytes_per_iteration_mean"] / 1e6, 1),
                    fmt(m["alloc_rate_mb_s"], 1),
                    fmt(m["gc_count_delta_sum"], 1),
                    fmt(m["gc_time_ms_delta_sum"], 1),
                    fmt(m["gc_time_pct_of_measured_wall"], 2),
                    str(ls["events_count"]),
                    fmt(ls["total_pause_ms"], 1),
                    fmt(ls["max_pause_ms"], 3),
                ]
            )
        lines.append(md_table(["Collector", "Measured mean ms", "Alloc/iter MB", "Alloc rate MB/s", "GC count Δ", "GC time Δ ms", "GC % of wall", "Log events", "Log total pause ms", "Log max pause ms"], rows))
        lines.append("")
        lines.append("### Kotlin/Native (`gc_stress`, runtime GC logging binary; timings include logging overhead)\n")
        rows = []
        e = gc.get("kotlin-native", {}).get("gc_stress")
        if e:
            ls = e["gc_log_summary"]
            rows.append(
                [
                    fmt(e["measured"]["elapsed_ms_mean"]),
                    str(ls["epochs_started"]),
                    fmt(ls["total_epoch_gc_ms"], 1),
                    fmt(ls["max_pause_ms"], 3),
                    fmt(ls["total_mutator_pause_ms"], 1),
                    fmt(ls["max_mutator_pause_ms"], 3),
                    fmt(ls["heap_before_max_bytes"] / 1e6, 1),
                    fmt(ls["heap_after_max_bytes"] / 1e6, 1),
                    f"{ls['objects_swept_total']:,}",
                ]
            )
        lines.append(md_table(["Measured mean ms", "GC epochs", "Total epoch GC ms", "Max pause ms", "Mutator pause total ms", "Max mutator pause ms", "Heap before max MB", "Heap after max MB", "Objects swept total"], rows))
        lines.append("")
        lines.append("### Rust (`gc_stress`, counting `GlobalAlloc`; timings include atomic counters)\n")
        rows = []
        e = gc.get("rust", {}).get("gc_stress")
        if e:
            m = e["measured"]
            rows.append(
                [
                    fmt(m["elapsed_ms_mean"]),
                    fmt(m["alloc_bytes_total"] / 1e6, 1),
                    fmt(m["dealloc_bytes_total"] / 1e6, 1),
                    fmt(m["alloc_rate_mb_s"], 1),
                    fmt(m["dealloc_rate_mb_s"], 1),
                    f"{m['alloc_count_total']:,}",
                    f"{m['dealloc_count_total']:,}",
                    fmt(m["peak_live_bytes_max"] / 1e6, 1),
                ]
            )
        lines.append(md_table(["Measured mean ms", "Alloc total MB", "Dealloc total MB", "Alloc rate MB/s", "Dealloc rate MB/s", "Alloc calls", "Dealloc calls", "Peak live MB"], rows))
        lines.append("")

    comp = compute_comparison(steady_sum)
    lines.append("## 9. Winners and Relative Cost\n")
    lines.append("Fastest technology per case by median steady-state time. Ties would be credited to each tied technology.\n")
    rows = []
    for case in CASES:
        c = comp["cases"].get(case)
        if not c:
            continue
        rel = c["relative_to_fastest"]
        rows.append(
            [
                f"`{case}`",
                c["group"] or "—",
                ", ".join(TECH_LABEL[t] for t in c["fastest"]),
                *[("—" if t not in rel else f"{rel[t]:.3f}x") for t in TECHS],
            ]
        )
    lines.append(md_table(["Case", "Group", "Fastest", "Kotlin/JVM rel.", "Kotlin/Native rel.", "Rust rel."], rows))
    lines.append("")
    rows = []
    for group in ["CPU", "Memory", "Concurrency", "All"]:
        total = sum(1 for c in comp["cases"].values() if group == "All" or c["group"] == group)
        rows.append(
            [
                group,
                str(total),
                *[str(comp["wins"][group][t]) for t in TECHS],
                *[("—" if comp["geomean_relative_to_fastest"][group][t] is None else f"{comp['geomean_relative_to_fastest'][group][t]:.3f}x") for t in TECHS],
            ]
        )
    lines.append(md_table(["Scope", "Cases", "JVM wins", "Native wins", "Rust wins", "JVM geo-mean rel.", "Native geo-mean rel.", "Rust geo-mean rel."], rows))
    lines.append("")
    lines.append("Geometric mean relative time is `median(case, tech) / min_tech(median(case, tech))` averaged in log space; 1.000x is the fastest time in every case. It is a compact summary only and does not replace per-case results.\n")

    lines.append("## 10. Checksum Validation\n")
    lines.append(f"All checksums match across languages/modes: **{validation.get('all_match')}**.\n")
    rows = []
    for case, e in validation.get("cases", {}).items():
        rows.append([f"`{case}`", "✅" if e["match"] else "❌", str(e["expected_single_checksum"])[:90]])
    rows.append(["`startup`", "✅" if validation.get("startup", {}).get("match") else "❌", str(validation.get("startup", {}).get("expected_single_checksum"))])
    lines.append(md_table(["Case", "Match", "Checksum"], rows))
    lines.append("")

    out = DOCS / "RESULTS_TABLES.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    steady = load_jsonl(RAW_DIR / "steady.jsonl")
    cold = load_jsonl(RAW_DIR / "cold_jvm.jsonl")
    startup = load_jsonl(RAW_DIR / "startup.jsonl")
    if not steady:
        raise SystemExit("No steady-state raw data found. Run scripts/run_benchmarks.py first.")

    steady_sum = group_summaries(steady, "steady")
    cold_sum = group_summaries(cold, "cold_jvm")
    startup_sum = startup_summaries(startup)
    validation = checksum_validation(steady, cold, startup)
    comparison = compute_comparison(steady_sum)

    build = json.loads((RESULTS / "build_metrics.json").read_text()) if (RESULTS / "build_metrics.json").exists() else None
    gc = json.loads((GC_DIR / "gc_summary.json").read_text()) if (GC_DIR / "gc_summary.json").exists() else None

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "definitions": {
            "steady_ms": "internal elapsed time of one measured invocation after language-specific warm-up; fresh process per sample",
            "cold_jvm_ms": "internal elapsed time of first invocation in a fresh JVM process with no JIT warm-up run; excludes process startup",
            "startup_ms": "wall time from before process spawn until first READY line is read by the parent runner",
            "p95": "linear interpolation percentile (Hyndman-Fan type 7)",
            "stdev": "sample standard deviation (n-1)",
            "rss": "kernel ru_maxrss from wait4 on Linux (KiB)",
        },
        "raw_counts": {"steady": len(steady), "cold_jvm": len(cold), "startup": len(startup)},
        "checksums": validation,
        "comparison": comparison,
        "steady": steady_sum,
        "cold_jvm": cold_sum,
        "startup": startup_sum,
        "build": build,
        "gc_summary_file": str(GC_DIR / "gc_summary.json") if gc else None,
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (RESULTS / "checksum_validation.json").write_text(json.dumps(validation, indent=2), encoding="utf-8")
    (RESULTS / "checksums.json").write_text(json.dumps(validation, indent=2), encoding="utf-8")

    # Unified CSV
    csv_path = RESULTS / "summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "mode", "case", "tech", "n", "metric", "mean_ms", "median_ms", "min_ms", "max_ms", "p95_ms", "stdev_ms",
                "mean_max_rss_mb", "median_max_rss_mb", "max_max_rss_mb", "mean_wall_ms", "mean_cpu_user_ms", "mean_cpu_sys_ms", "checksum",
            ]
        )
        for e in steady_sum + cold_sum:
            s = e["elapsed_ms"]
            w.writerow(
                [
                    e["mode"], e["case"], e["tech"], s["n"], "elapsed_ms", s["mean"], s["median"], s["min"], s["max"], s["p95"], s["stdev"],
                    e["mean_max_rss_mb"], e["median_max_rss_mb"], e["max_max_rss_mb"], e["mean_wall_ms"], e["mean_cpu_user_ms"], e["mean_cpu_sys_ms"], e["checksum"],
                ]
            )
        for e in startup_sum:
            s = e["startup_ms"]
            w.writerow(
                [
                    e["mode"], e["case"], e["tech"], s["n"], "startup_ms", s["mean"], s["median"], s["min"], s["max"], s["p95"], s["stdev"],
                    e["mean_max_rss_mb"], e["median_max_rss_mb"], None, e["total_process_ms"]["median"], e["mean_cpu_user_ms"], e["mean_cpu_sys_ms"], e["checksum"],
                ]
            )
    write_results_tables(steady_sum, cold_sum, startup_sum, validation, build, gc)
    print(f"Wrote {RESULTS/'summary.json'}, {csv_path}, {DOCS/'RESULTS_TABLES.md'}")
    print(f"Raw rows: steady={len(steady)} cold_jvm={len(cold)} startup={len(startup)}")
    print(f"Checksum validation all_match={validation['all_match']}")
    if not validation["all_match"]:
        print("CHECKSUM MISMATCHES:", file=sys.stderr)
        for case, e in validation["cases"].items():
            if not e["match"]:
                print(f"  {case}: {e['by_source']}", file=sys.stderr)
        if not validation["startup"]["match"]:
            print(f"  startup: {validation['startup']['by_tech']}", file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
