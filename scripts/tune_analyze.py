#!/usr/bin/env python3
"""Compare the tuning round against the preserved baseline and emit JSON/CSV/Markdown."""
from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from analyze import fmt, md_table, stats
from common import CASES, ROOT
from tune_config import BASELINE_DIR, PROFILES, TUNE_DIR, TUNE_RAW

DOCS = ROOT / "docs"
JVM_PROFILES = ["jvm_base", "jvm_flags_g1", "jvm_balanced", "jvm_throughput"]
KN_PROFILES = ["kn_base", "kn_250"]
FINAL_PROFILES = JVM_PROFILES + KN_PROFILES
PROFILE_SHORT = {
    "jvm_base": "Baseline rerun",
    "jvm_flags_g1": "Flags-G1 (1g–3g)",
    "jvm_balanced": "Modern-G1 (JDK26/KT2.5)",
    "jvm_throughput": "Modern-Parallel (JDK26/KT2.5)",
    "kn_base": "K/N baseline rerun",
    "kn_250": "K/N 2.5.0",
}


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def group_stats(rows: list[dict], key: str) -> dict:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        grouped[(r["case"], r[key])].append(r)
    result: dict = {}
    for (case, prof), rs in grouped.items():
        elapsed = [r["elapsed_ms"] for r in rs]
        st = stats(elapsed)
        rss = [r["max_rss_kb"] / 1024.0 for r in rs]
        result.setdefault(prof, {})[case] = {
            "case": case,
            "profile": prof,
            "n": len(rs),
            "elapsed_ms": st,
            "median_rss_mb": statistics.median(rss),
            "max_rss_mb": max(rss),
            "mean_rss_mb": statistics.fmean(rss),
            "checksum": rs[0]["checksum"],
            "checksum_all_same": len({r["checksum"] for r in rs}) == 1,
            "jvm_alloc_mb_mean": statistics.fmean([r.get("jvm_alloc_bytes", 0) / 1e6 for r in rs]) if rs[0]["tech"] == "kotlin-jvm" else None,
            "jvm_gc_time_ms_delta_mean": statistics.fmean([r.get("jvm_gc_time_ms_delta", 0) for r in rs]) if rs[0]["tech"] == "kotlin-jvm" else None,
        }
    return result


def startup_group(rows: list[dict]) -> dict:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        grouped[r["profile"]].append(r)
    out = {}
    for prof, rs in grouped.items():
        out[prof] = {
            "n": len(rs),
            "startup_ms": stats([r["startup_ms"] for r in rs]),
            "total_process_ms": stats([r["total_process_ms"] for r in rs]),
            "mean_rss_mb": statistics.fmean([r["max_rss_kb"] / 1024.0 for r in rs]),
            "median_rss_mb": statistics.median([r["max_rss_kb"] / 1024.0 for r in rs]),
            "mean_cpu_user_ms": statistics.fmean([r["cpu_user_ms"] for r in rs]),
            "mean_cpu_sys_ms": statistics.fmean([r["cpu_sys_ms"] for r in rs]),
            "checksum": rs[0]["checksum"],
        }
    return out


def pct_change(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old == 0:
        return None
    # Positive = faster / lower resource use than old.
    return (old - new) / old * 100.0


def geomean(values: list[float]) -> float:
    return math.exp(sum(math.log(v) for v in values) / len(values)) if values else float("nan")


def main() -> None:
    baseline_summary = json.loads((BASELINE_DIR / "summary.json").read_text(encoding="utf-8"))
    baseline_build = json.loads((BASELINE_DIR / "build_metrics.json").read_text(encoding="utf-8"))
    tuned_build = json.loads((TUNE_DIR / "build_metrics.json").read_text(encoding="utf-8")) if (TUNE_DIR / "build_metrics.json").exists() else {}
    base_steady: dict[str, dict[str, dict]] = {}
    for e in baseline_summary["steady"]:
        base_steady.setdefault(e["case"], {})[e["tech"]] = e
    base_startup = {e["tech"]: e for e in baseline_summary["startup"]}

    rows = load_jsonl(TUNE_RAW / "final_steady.jsonl")
    if not rows:
        raise SystemExit("No final tuning data; run tune_runner first.")
    startup_rows = load_jsonl(TUNE_RAW / "startup.jsonl")
    rust_rows = load_jsonl(TUNE_RAW / "rust_control.jsonl")
    gs = group_stats(rows, "profile")
    ss = startup_group(startup_rows)
    rust_ctrl_gs = group_stats(rust_rows, "profile") if rust_rows else {}
    rust_ctrl_cases = rust_ctrl_gs.get("rust_base", {})
    rust_source = "same-session rust_control.jsonl (7 samples)" if rust_ctrl_cases else "historical baseline Rust"

    # ---- checksum validation against the preserved baseline ----
    checksum_errors = []
    checksums = {}
    for prof in FINAL_PROFILES:
        if prof not in gs:
            continue
        tech = PROFILES[prof]["tech"]
        for case, s in gs[prof].items():
            expected = {str(base_steady[case][tech]["checksum"])}
            got = {str(s["checksum"])}
            ok = s["checksum_all_same"] and got == expected
            checksums[f"{prof}:{case}"] = {"match": ok, "expected": sorted(expected), "got": sorted(got)}
            if not ok:
                checksum_errors.append((prof, case, expected, got, s["checksum_all_same"]))

    def block(profile: str) -> dict:
        tech = PROFILES[profile]["tech"]
        cases = {}
        for case in CASES:
            s = gs[profile][case]["elapsed_ms"]
            base = base_steady[case]
            base_med = base[tech]["elapsed_ms"]["median"]
            base_rss = base[tech]["median_max_rss_mb"]
            base_p95 = base[tech]["elapsed_ms"]["p95"]
            cases[case] = {
                "profile": profile,
                "tech": tech,
                "n": gs[profile][case]["n"],
                "median_ms": s["median"],
                "mean_ms": s["mean"],
                "p95_ms": s["p95"],
                "min_ms": s["min"],
                "max_ms": s["max"],
                "stdev_ms": s["stdev"],
                "median_rss_mb": gs[profile][case]["median_rss_mb"],
                "max_rss_mb": gs[profile][case]["max_rss_mb"],
                "baseline_median_ms": base_med,
                "baseline_p95_ms": base_p95,
                "baseline_rss_mb": base_rss,
                "delta_pct_vs_baseline": pct_change(s["median"], base_med),
                "p95_delta_pct_vs_baseline": pct_change(s["p95"], base_p95),
                "rss_delta_pct_vs_baseline": pct_change(gs[profile][case]["median_rss_mb"], base_rss),
                "rust_median_ms": (rust_ctrl_cases[case]["elapsed_ms"]["median"] if case in rust_ctrl_cases else base_steady[case]["rust"]["elapsed_ms"]["median"]),
                "rust_reference_source": rust_source,
                "beats_rust": s["median"] < (rust_ctrl_cases[case]["elapsed_ms"]["median"] if case in rust_ctrl_cases else base_steady[case]["rust"]["elapsed_ms"]["median"]),
                "checksum": gs[profile][case]["checksum"],
            }
        # controlled comparison against the same-session baseline rerun of the same technology
        control = "jvm_base" if tech == "kotlin-jvm" else "kn_base"
        for case in CASES:
            ctrl = gs[control][case]["elapsed_ms"]["median"] if control in gs else None
            cases[case]["control_median_ms"] = ctrl
            cases[case]["delta_pct_vs_control"] = pct_change(cases[case]["median_ms"], ctrl)
            ctrl_rss = gs[control][case]["median_rss_mb"] if control in gs else None
            cases[case]["control_rss_mb"] = ctrl_rss
            cases[case]["rss_delta_pct_vs_control"] = pct_change(cases[case]["median_rss_mb"], ctrl_rss)
        ratios = [cases[c]["median_ms"] / cases[c]["baseline_median_ms"] for c in CASES]
        delta = [cases[c]["delta_pct_vs_baseline"] for c in CASES]
        summary = {
            "geomean_time_vs_baseline": geomean(ratios),
            "geomean_speedup_vs_baseline_pct": (1.0 / geomean(ratios) - 1.0) * 100.0 if geomean(ratios) else None,
            "improved_cases_gt_1pct": sorted([c for c in CASES if delta[CASES.index(c)] > 1.0], key=CASES.index),
            "regressed_cases_gt_1pct": sorted([c for c in CASES if delta[CASES.index(c)] < -1.0], key=CASES.index),
            "neutral_cases_within_1pct": sorted([c for c in CASES if abs(delta[CASES.index(c)]) <= 1.0], key=CASES.index),
            "beats_rust_count": sum(1 for c in CASES if cases[c]["beats_rust"]),
            "beats_rust_cases": sorted([c for c in CASES if cases[c]["beats_rust"]], key=CASES.index),
        }
        if control in gs:
            cr = [cases[c]["median_ms"] / cases[c]["control_median_ms"] for c in CASES]
            summary["geomean_time_vs_control"] = geomean(cr)
            summary["geomean_speedup_vs_control_pct"] = (1.0 / geomean(cr) - 1.0) * 100.0 if geomean(cr) else None
        return {"label": PROFILES[profile].get("label", profile), "tech": tech, "cases": cases, "summary": summary}

    results = {p: block(p) for p in FINAL_PROFILES if p in gs}

    # ---- startup deltas ----
    startup_cmp = {}
    for prof, s in ss.items():
        tech = PROFILES[prof]["tech"]
        base = base_startup[tech]
        base_med = base["startup_ms"]["median"]
        ctrl_prof = "jvm_base" if tech == "kotlin-jvm" else ("kn_base" if tech == "kotlin-native" else "rust_base")
        ctrl_med = ss[ctrl_prof]["startup_ms"]["median"] if ctrl_prof in ss else None
        startup_cmp[prof] = {
            "label": PROFILES[prof].get("label", prof),
            "tech": tech,
            "n": s["n"],
            **s,
            "baseline_startup_median_ms": base_med,
            "delta_pct_vs_baseline": pct_change(s["startup_ms"]["median"], base_med),
            "control_startup_median_ms": ctrl_med,
            "delta_pct_vs_control": pct_change(s["startup_ms"]["median"], ctrl_med),
            "baseline_rss_mb": base.get("mean_max_rss_mb"),
            "rss_delta_pct_vs_baseline": pct_change(s["mean_rss_mb"], base.get("mean_max_rss_mb")),
        }

    # ---- write JSON ----
    out_json = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_note": "Original baseline: Kotlin/JVM 2.3.21 JDK24 G1 512m-2g; Kotlin/Native 2.3.21 -opt; Rust 1.100.1 release+LTO. Baseline has 13 steady samples per case/tech.",
        "final_suite": {"samples_per_profile_case": 7, "cases": 18, "profiles": FINAL_PROFILES, "startup_runs": 25},
        "profiles": {p: {k: v for k, v in PROFILES[p].items() if k not in ("java", "jar", "bin")} | ({"flags": PROFILES[p].get("flags")} if "flags" in PROFILES[p] else {}) for p in FINAL_PROFILES},
        "checksum_validation": {"all_match": len(checksum_errors) == 0, "errors": [list(map(str, e)) for e in checksum_errors], "details": checksums},
        "steady_comparison": results,
        "startup_comparison": startup_cmp,
        "build_metrics": {"baseline": baseline_build, "tuned": tuned_build},
        "rust_control_cases": {c: {"median_ms": x["elapsed_ms"]["median"], "p95_ms": x["elapsed_ms"]["p95"], "n": x["n"]} for c, x in rust_ctrl_cases.items()},
        "rust_reference_source": rust_source,
    }
    (TUNE_DIR / "comparison.json").write_text(json.dumps(out_json, indent=2), encoding="utf-8")

    # ---- write CSV ----
    with (TUNE_DIR / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "profile", "tech", "case", "n", "median_ms", "mean_ms", "p95_ms", "min_ms", "max_ms", "stdev_ms", "median_rss_mb", "max_rss_mb",
            "baseline_median_ms", "delta_pct_vs_baseline", "p95_delta_pct_vs_baseline", "rss_delta_pct_vs_baseline",
            "control_median_ms", "delta_pct_vs_control", "control_rss_mb", "rss_delta_pct_vs_control", "rust_median_ms", "beats_rust", "checksum",
        ])
        for p in FINAL_PROFILES:
            for c in CASES:
                x = results[p]["cases"][c]
                w.writerow([
                    p, x["tech"], c, x["n"], x["median_ms"], x["mean_ms"], x["p95_ms"], x["min_ms"], x["max_ms"], x["stdev_ms"],
                    x["median_rss_mb"], x["max_rss_mb"], x["baseline_median_ms"], x["delta_pct_vs_baseline"], x["p95_delta_pct_vs_baseline"],
                    x["rss_delta_pct_vs_baseline"], x["control_median_ms"], x["delta_pct_vs_control"], x["control_rss_mb"],
                    x["rss_delta_pct_vs_control"], x["rust_median_ms"], x["beats_rust"], x["checksum"],
                ])

    # ---- Markdown tables ----
    lines: list[str] = []
    lines.append("# Tuning Round — Generated Tables\n")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}\n")
    lines.append("Values are milliseconds unless noted. Baseline = original 13-sample run; tuning final suite = 7 fresh-process samples per case/profile, same warm-up counts (5 JVM, 3 Native). Positive Δ% means faster than baseline. `Flags-G1` and `Modern-*` are compared against the historical baseline and (in the JSON/CSV) against the same-session baseline rerun.\n")
    lines.append("**Checksum validation:** " + ("PASS" if not checksum_errors else f"FAIL ({len(checksum_errors)} mismatches)") + "\n")

    # Aggregate summary
    lines.append("## 1. Aggregate Summary\n")
    rows_md = []
    for p in FINAL_PROFILES:
        if p not in results:
            continue
        s = results[p]["summary"]
        rows_md.append([
            PROFILE_SHORT[p],
            PROFILES[p]["label"],
            f"{s['geomean_time_vs_baseline']:.4f}× ({s['geomean_speedup_vs_baseline_pct']:+.1f}%)",
            f"{s.get('geomean_speedup_vs_control_pct', 0):+.1f}%" if p not in ("jvm_base", "kn_base") else "control",
            f"{len(s['improved_cases_gt_1pct'])} / {len(s['regressed_cases_gt_1pct'])} / {len(s['neutral_cases_within_1pct'])}",
            f"{s['beats_rust_count']} / 18",
        ])
    lines.append(md_table(["Profile", "Description", "Geomean time vs baseline (speed)", "Geomean vs same-session control", "Improved / Regressed / Neutral (>±1%)", "Beats Rust"], rows_md))
    lines.append("")

    lines.append("## 2. JVM Steady-State — Median and Δ% vs Baseline\n")
    rows_md = []
    for case in CASES:
        vals = [results[p]["cases"][case] for p in JVM_PROFILES]
        b = vals[0]["baseline_median_ms"]
        rows_md.append([
            f"`{case}`",
            fmt(b),
            f"{fmt(vals[0]['median_ms'])} ({vals[0]['delta_pct_vs_baseline']:+.1f}%)",
            f"{fmt(vals[1]['median_ms'])} ({vals[1]['delta_pct_vs_baseline']:+.1f}%)",
            f"{fmt(vals[2]['median_ms'])} ({vals[2]['delta_pct_vs_baseline']:+.1f}%)",
            f"{fmt(vals[3]['median_ms'])} ({vals[3]['delta_pct_vs_baseline']:+.1f}%)",
            fmt(vals[0]["median_rss_mb"], 1),
            fmt(vals[2]["median_rss_mb"], 1),
            fmt(vals[3]["median_rss_mb"], 1),
        ])
    lines.append(md_table(["Case", "Baseline", "Baseline rerun", "Flags-G1", "Modern-G1", "Modern-Parallel", "RSS Base", "RSS Modern-G1", "RSS Mod-Par"], rows_md))
    lines.append("")

    lines.append("## 3. Kotlin/Native Steady-State — Median and Δ% vs Baseline\n")
    rows_md = []
    for case in CASES:
        base = results["kn_base"]["cases"][case]
        kn = results["kn_250"]["cases"][case]
        rows_md.append([
            f"`{case}`",
            fmt(base["baseline_median_ms"]),
            f"{fmt(base['median_ms'])} ({base['delta_pct_vs_baseline']:+.1f}%)",
            f"{fmt(kn['median_ms'])} ({kn['delta_pct_vs_baseline']:+.1f}%)",
            f"{kn['delta_pct_vs_control']:+.1f}%" if kn["delta_pct_vs_control"] is not None else "—",
            fmt(kn["median_rss_mb"], 1),
        ])
    lines.append(md_table(["Case", "Baseline", "K/N baseline rerun", "K/N 2.5.0", "K/N 2.5.0 vs rerun", "RSS K/N 2.5.0"], rows_md))
    lines.append("")

    lines.append("## 4. Startup (spawn → first READY), ms\n")
    rows_md = []
    for prof, s in startup_cmp.items():
        rows_md.append([
            PROFILE_SHORT.get(prof, prof),
            PROFILES[prof].get("label", prof),
            fmt(s["startup_ms"]["median"]),
            fmt(s["startup_ms"]["mean"]),
            fmt(s["startup_ms"]["p95"]),
            f"{s['delta_pct_vs_baseline']:+.1f}%" if s["delta_pct_vs_baseline"] is not None else "—",
            f"{s['delta_pct_vs_control']:+.1f}%" if s["delta_pct_vs_control"] is not None else "—",
            fmt(s["mean_rss_mb"], 1),
        ])
    lines.append(md_table(["Profile", "Description", "Median", "Mean", "P95", "Δ vs baseline", "Δ vs control", "RSS MiB"], rows_md))
    lines.append("")

    lines.append("## 5. Build and Artifacts (tuning additions)\n")
    b = tuned_build.get("builds", {})
    rows_md = []
    if b:
        if "kotlin-jvm-2.4.21" in b:
            rows_md.append(["Kotlin/JVM 2.4.21", f"{b['kotlin-jvm-2.4.21']['single_build_s']:.3f} s (single)", f"{tuned_build['artifacts']['kotlin-jvm-2.4.21']['bytes']:,} B"])
        if "kotlin-jvm-2.5.0" in b:
            rows_md.append(["Kotlin/JVM 2.5.0", f"{b['kotlin-jvm-2.5.0']['median_total_s']:.3f} s (3-build median)", f"{tuned_build['artifacts']['kotlin-jvm-2.5.0']['bytes']:,} B"])
        if "kotlin-native-2.5.0" in b:
            rows_md.append(["Kotlin/Native 2.5.0", f"{b['kotlin-native-2.5.0']['median_total_s']:.3f} s (3-build median)", f"{tuned_build['artifacts']['kotlin-native-2.5.0']['bytes']:,} B"])
        rows_md.append(["Baseline Kotlin/JVM 2.3.21", f"{baseline_build['builds']['kotlin-jvm']['median_total_s']:.3f} s", f"{baseline_build['artifacts']['kotlin-jvm']['fat_jar_bytes']:,} B"])
        rows_md.append(["Baseline Kotlin/Native 2.3.21", f"{baseline_build['builds']['kotlin-native']['median_total_s']:.3f} s", f"{baseline_build['artifacts']['kotlin-native']['executable_bytes']:,} B"])
    lines.append(md_table(["Build", "Clean build", "Primary artifact"], rows_md))
    lines.append("")
    (DOCS / "TUNING_TABLES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Wrote {TUNE_DIR/'comparison.json'}, {TUNE_DIR/'comparison.csv'}, {DOCS/'TUNING_TABLES.md'}")
    print(f"Checksum validation: {'PASS' if not checksum_errors else 'FAIL'}")
    if checksum_errors:
        for e in checksum_errors:
            print("MISMATCH:", e, file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
