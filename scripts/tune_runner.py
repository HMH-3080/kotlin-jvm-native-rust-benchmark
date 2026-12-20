#!/usr/bin/env python3
"""Run one or more tuning profiles with the same fresh-process methodology as the baseline suite."""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from common import CASES, TECHS
from run_benchmarks import (
    TECH_NAMES,
    base_record,
    mem_available_kb,
    parse_json_lines,
    rotated,
    run_sample,
    run_startup_sample,
)
from tune_config import PROFILES, command_for, ensure_dirs

JVM_EXTRA_KEYS = (
    "jvm_alloc_bytes",
    "jvm_gc_count",
    "jvm_gc_time_ms",
    "jvm_gc_count_delta",
    "jvm_gc_time_ms_delta",
)


def steady(args: argparse.Namespace) -> None:
    profiles = [p.strip() for p in args.profiles.split(",") if p.strip()]
    for p in profiles:
        if p not in PROFILES:
            raise SystemExit(f"unknown profile: {p}")
    cases = [c.strip() for c in args.cases.split(",") if c.strip()] if args.cases else list(CASES)
    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = Path.cwd() / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    print(f"[tune] steady profiles={profiles} cases={len(cases)} samples={args.samples} -> {out_path}", flush=True)
    suite_t0 = time.monotonic()
    with tmp.open("w", encoding="utf-8") as out:
        for ci, case in enumerate(cases, 1):
            case_t0 = time.monotonic()
            per_profile: dict[str, list[float]] = {p: [] for p in profiles}
            for sample in range(args.samples):
                for prof in rotated(profiles, sample):
                    pdef = PROFILES[prof]
                    tech = pdef["tech"]
                    cmd = command_for(prof, case, iters=1)
                    res = run_sample(cmd)
                    parsed = parse_json_lines(res["stdout"])
                    if res["exit_code"] != 0 or len(parsed) != 1:
                        sys.stderr.write(f"\nFAILED {prof} {case} sample {sample}\nCMD: {cmd}\nexit={res['exit_code']}\nSTDOUT:\n{res['stdout'][-2500:]}\nSTDERR:\n{res['stderr'][-2500:]}\n")
                        raise SystemExit(1)
                    p = parsed[0]
                    if p.get("case") != case:
                        raise RuntimeError(f"case mismatch from {prof}: {p}")
                    elapsed_ms = int(p["elapsed_ns"]) / 1e6
                    per_profile[prof].append(elapsed_ms)
                    rec = {
                        "profile": prof,
                        "profile_label": pdef.get("label", prof),
                        "tech": tech,
                        "tech_label": TECH_NAMES.get(tech, tech),
                        "suite": args.suite,
                        "case": case,
                        "sample": sample,
                        "warmup_iters": pdef.get("warmup", 5 if tech == "kotlin-jvm" else 3),
                        "measured_iters": 1,
                        "iteration": p.get("iteration", 0),
                        "elapsed_ns": int(p["elapsed_ns"]),
                        "elapsed_ms": elapsed_ms,
                        "checksum": str(p["checksum"]),
                        "wall_ms": res["wall_ms"],
                        "max_rss_kb": res["max_rss_kb"],
                        "cpu_user_ms": res["cpu_user_ms"],
                        "cpu_sys_ms": res["cpu_sys_ms"],
                        "exit_code": res["exit_code"],
                        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                        "load1": round(os.getloadavg()[0], 3),
                        "mem_available_kb": mem_available_kb(),
                    }
                    if tech == "kotlin-jvm":
                        rec["java"] = str(pdef["java"])
                        rec["jar"] = str(pdef["jar"])
                        rec["jvm_flags"] = " ".join(pdef["flags"])
                    for key in JVM_EXTRA_KEYS:
                        if key in p:
                            rec[key] = p[key]
                    if res["stderr"].strip():
                        rec["stderr_tail"] = res["stderr"].strip()[-800:]
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
            s = " | ".join(f"{prof}={statistics.median(vals):.2f}" for prof, vals in per_profile.items())
            print(f"[tune] ({ci}/{len(cases)}) {case:20s} median[{s}] ({time.monotonic()-case_t0:.1f}s)", flush=True)
    os.replace(tmp, out_path)
    print(f"[tune] done in {time.monotonic()-suite_t0:.1f}s -> {out_path}", flush=True)


def startup(args: argparse.Namespace) -> None:
    profiles = [p.strip() for p in args.profiles.split(",") if p.strip()]
    for p in profiles:
        if p not in PROFILES:
            raise SystemExit(f"unknown profile: {p}")
    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = Path.cwd() / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    print(f"[tune] startup profiles={profiles} runs={args.runs} -> {out_path}", flush=True)
    stats: dict[str, list[float]] = {p: [] for p in profiles}
    with tmp.open("w", encoding="utf-8") as out:
        for run in range(args.runs):
            for prof in rotated(profiles, run):
                pdef = PROFILES[prof]
                tech = pdef["tech"]
                cmd = command_for(prof, "startup", startup=True)
                res = run_startup_sample(cmd)
                m = re.match(r"READY\s+(-?\d+)", res["ready_line"])
                if res["exit_code"] != 0 or not m:
                    sys.stderr.write(f"\nFAILED startup {prof} run {run}\nCMD: {cmd}\nready={res['ready_line']!r}\nSTDERR:\n{res['stderr'][-2000:]}\n")
                    raise SystemExit(1)
                stats[prof].append(res["startup_ms"])
                rec = {
                    "profile": prof,
                    "profile_label": pdef.get("label", prof),
                    "tech": tech,
                    "tech_label": TECH_NAMES.get(tech, tech),
                    "suite": args.suite,
                    "case": "startup",
                    "sample": run,
                    "checksum": m.group(1),
                    "startup_ms": res["startup_ms"],
                    "total_process_ms": res["total_process_ms"],
                    "max_rss_kb": res["max_rss_kb"],
                    "cpu_user_ms": res["cpu_user_ms"],
                    "cpu_sys_ms": res["cpu_sys_ms"],
                    "exit_code": res["exit_code"],
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "load1": round(os.getloadavg()[0], 3),
                    "mem_available_kb": mem_available_kb(),
                }
                if tech == "kotlin-jvm":
                    rec["java"] = str(pdef["java"])
                    rec["jar"] = str(pdef["jar"])
                    rec["jvm_flags"] = ""
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
        os.replace(tmp, out_path)
    print("[tune] startup medians: " + ", ".join(f"{p}={statistics.median(v):.3f}ms" for p, v in stats.items()), flush=True)


def main() -> None:
    ensure_dirs()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("steady")
    sp.add_argument("--profiles", required=True)
    sp.add_argument("--cases", default="")
    sp.add_argument("--samples", type=int, default=5)
    sp.add_argument("--output", required=True)
    sp.add_argument("--suite", default="screen")
    sp.set_defaults(func=steady)
    st = sub.add_parser("startup")
    st.add_argument("--profiles", required=True)
    st.add_argument("--runs", type=int, default=25)
    st.add_argument("--output", required=True)
    st.add_argument("--suite", default="startup")
    st.set_defaults(func=startup)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
