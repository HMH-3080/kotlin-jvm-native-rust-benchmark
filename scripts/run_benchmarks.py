#!/usr/bin/env python3
"""Sequential benchmark runner with external wait4/rusage accounting.

Every measured sample is a fresh process that performs the language-specific
warm-up count followed by exactly one measured invocation. This gives per-sample
peak RSS and CPU time from the kernel while keeping JIT warm-up inside the same
process as the measured invocation.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from common import (
    CASES,
    JVM_STARTUP_FLAGS,
    RAW_DIR,
    RESULTS,
    TECHS,
    WARMUP,
    bench_command,
    ensure_dirs,
)

TECH_NAMES = {
    "kotlin-jvm": "Kotlin/JVM",
    "kotlin-native": "Kotlin/Native",
    "rust": "Rust",
}


def mem_available_kb() -> int:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])
    except OSError:
        pass
    return -1


def system_snapshot() -> dict:
    snap = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "loadavg": list(os.getloadavg()),
        "mem_available_kb": mem_available_kb(),
    }
    try:
        snap["top_processes"] = subprocess.check_output(
            ["ps", "-eo", "pid,comm,pcpu,pmem,rss", "--sort=-rss"],
            text=True,
        ).splitlines()[:16]
    except Exception:
        pass
    return snap


def run_sample(cmd: list[str], cwd: str | None = None) -> dict:
    """Run a normal benchmark sample and return stdout/stderr/rusage/wall."""
    start_ns = time.monotonic_ns()
    with tempfile.TemporaryFile() as out_f, tempfile.TemporaryFile() as err_f:
        p = subprocess.Popen(
            cmd,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=out_f,
            stderr=err_f,
        )
        pid, status, ru = os.wait4(p.pid, 0)
        end_ns = time.monotonic_ns()
        p.returncode = os.waitstatus_to_exitcode(status)
        out_f.seek(0)
        err_f.seek(0)
        stdout = out_f.read().decode("utf-8", errors="replace")
        stderr = err_f.read().decode("utf-8", errors="replace")
    return {
        "exit_code": p.returncode,
        "wait_status": status,
        "wall_ms": (end_ns - start_ns) / 1e6,
        "max_rss_kb": ru.ru_maxrss,
        "cpu_user_ms": ru.ru_utime * 1000.0,
        "cpu_sys_ms": ru.ru_stime * 1000.0,
        "stdout": stdout,
        "stderr": stderr,
    }


def run_startup_sample(cmd: list[str], cwd: str | None = None) -> dict:
    """Measure from immediately before spawn until the process prints READY."""
    start_ns = time.monotonic_ns()
    p = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert p.stdout is not None and p.stderr is not None
    line = p.stdout.readline()
    ready_ns = time.monotonic_ns()
    rest_out = p.stdout.read()
    err = p.stderr.read()
    pid, status, ru = os.wait4(p.pid, 0)
    end_ns = time.monotonic_ns()
    p.returncode = os.waitstatus_to_exitcode(status)
    p.stdout.close()
    p.stderr.close()
    return {
        "exit_code": p.returncode,
        "wait_status": status,
        "startup_ms": (ready_ns - start_ns) / 1e6,
        "total_process_ms": (end_ns - start_ns) / 1e6,
        "max_rss_kb": ru.ru_maxrss,
        "cpu_user_ms": ru.ru_utime * 1000.0,
        "cpu_sys_ms": ru.ru_stime * 1000.0,
        "ready_line": line.strip(),
        "stdout": (line + rest_out),
        "stderr": err,
    }


def parse_json_lines(stdout: str) -> list[dict]:
    records = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def base_record(tech: str, mode: str, case: str, sample: int) -> dict:
    load = os.getloadavg()
    return {
        "tech": tech,
        "tech_label": TECH_NAMES[tech],
        "mode": mode,
        "case": case,
        "sample": sample,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "load1_at_record": round(load[0], 3),
        "mem_available_kb_at_record": mem_available_kb(),
    }


def rotated(order: list[str], sample: int) -> list[str]:
    if not order:
        return order
    k = sample % len(order)
    return order[k:] + order[:k]


def run_steady(args: argparse.Namespace, cases: list[str], techs: list[str]) -> None:
    out_path = RAW_DIR / "steady.jsonl"
    tmp_path = out_path.with_suffix(".jsonl.tmp")
    total_cases = len(cases)
    print(f"[steady] techs={techs} samples={args.samples} cases={total_cases}", flush=True)
    with tmp_path.open("w", encoding="utf-8") as out:
        for ci, case in enumerate(cases, 1):
            t_case = time.monotonic()
            for sample in range(args.samples):
                for tech in rotated(techs, sample):
                    warm = WARMUP[tech]
                    cmd = bench_command(tech, case, warm, 1)
                    res = run_sample(cmd)
                    parsed = parse_json_lines(res["stdout"])
                    if res["exit_code"] != 0 or len(parsed) != 1:
                        sys.stderr.write(f"\nFAILED steady {tech} {case} sample {sample}\nCMD: {cmd}\n")
                        sys.stderr.write(f"exit={res['exit_code']}\nSTDOUT:\n{res['stdout'][-3000:]}\nSTDERR:\n{res['stderr'][-3000:]}\n")
                        raise SystemExit(1)
                    p = parsed[0]
                    if p.get("case") != case:
                        raise RuntimeError(f"case mismatch from {tech}: {p}")
                    rec = base_record(tech, "steady", case, sample)
                    rec.update(
                        {
                            "warmup_iters": warm,
                            "measured_iters": 1,
                            "iteration": p.get("iteration", 0),
                            "elapsed_ns": int(p["elapsed_ns"]),
                            "elapsed_ms": int(p["elapsed_ns"]) / 1e6,
                            "checksum": str(p["checksum"]),
                            "wall_ms": res["wall_ms"],
                            "max_rss_kb": res["max_rss_kb"],
                            "cpu_user_ms": res["cpu_user_ms"],
                            "cpu_sys_ms": res["cpu_sys_ms"],
                            "exit_code": res["exit_code"],
                        }
                    )
                    for key in (
                        "jvm_alloc_bytes",
                        "jvm_gc_count",
                        "jvm_gc_time_ms",
                        "jvm_gc_count_delta",
                        "jvm_gc_time_ms_delta",
                    ):
                        if key in p:
                            rec[key] = p[key]
                    if res["stderr"].strip():
                        rec["stderr_tail"] = res["stderr"].strip()[-1000:]
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
            elapsed = time.monotonic() - t_case
            print(f"[steady] ({ci}/{total_cases}) {case}: {elapsed:.1f}s", flush=True)
    os.replace(tmp_path, out_path)
    print(f"[steady] wrote {out_path}", flush=True)


def run_cold(args: argparse.Namespace, cases: list[str]) -> None:
    out_path = RAW_DIR / "cold_jvm.jsonl"
    tmp_path = out_path.with_suffix(".jsonl.tmp")
    print(f"[cold-jvm] samples={args.cold_samples} cases={len(cases)} (warmup=0, fresh process each)", flush=True)
    with tmp_path.open("w", encoding="utf-8") as out:
        for ci, case in enumerate(cases, 1):
            t_case = time.monotonic()
            for sample in range(args.cold_samples):
                # Same production JVM flags as steady state; only JIT warm-up differs.
                cmd = bench_command("kotlin-jvm", case, 0, 1)
                res = run_sample(cmd)
                parsed = parse_json_lines(res["stdout"])
                if res["exit_code"] != 0 or len(parsed) != 1:
                    sys.stderr.write(f"\nFAILED cold {case} sample {sample}\nCMD: {cmd}\nSTDOUT:\n{res['stdout'][-3000:]}\nSTDERR:\n{res['stderr'][-3000:]}\n")
                    raise SystemExit(1)
                p = parsed[0]
                rec = base_record("kotlin-jvm", "cold_jvm", case, sample)
                rec.update(
                    {
                        "warmup_iters": 0,
                        "measured_iters": 1,
                        "iteration": p.get("iteration", 0),
                        "elapsed_ns": int(p["elapsed_ns"]),
                        "elapsed_ms": int(p["elapsed_ns"]) / 1e6,
                        "checksum": str(p["checksum"]),
                        "wall_ms": res["wall_ms"],
                        "max_rss_kb": res["max_rss_kb"],
                        "cpu_user_ms": res["cpu_user_ms"],
                        "cpu_sys_ms": res["cpu_sys_ms"],
                        "exit_code": res["exit_code"],
                    }
                )
                for key in (
                    "jvm_alloc_bytes",
                    "jvm_gc_count",
                    "jvm_gc_time_ms",
                    "jvm_gc_count_delta",
                    "jvm_gc_time_ms_delta",
                ):
                    if key in p:
                        rec[key] = p[key]
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            elapsed = time.monotonic() - t_case
            print(f"[cold-jvm] ({ci}/{len(cases)}) {case}: {elapsed:.1f}s", flush=True)
    os.replace(tmp_path, out_path)
    print(f"[cold-jvm] wrote {out_path}", flush=True)


def run_startup(args: argparse.Namespace, techs: list[str]) -> None:
    out_path = RAW_DIR / "startup.jsonl"
    tmp_path = out_path.with_suffix(".jsonl.tmp")
    print(f"[startup] techs={techs} runs={args.startup_runs}", flush=True)
    with tmp_path.open("w", encoding="utf-8") as out:
        for run in range(args.startup_runs):
            for tech in rotated(techs, run):
                cmd = bench_command(tech, "startup", 0, 1, startup=True)
                res = run_startup_sample(cmd)
                m = re.match(r"READY\s+(-?\d+)", res["ready_line"])
                if res["exit_code"] != 0 or not m:
                    sys.stderr.write(f"\nFAILED startup {tech} run {run}\nCMD: {cmd}\n")
                    sys.stderr.write(f"ready={res['ready_line']!r} exit={res['exit_code']}\nSTDERR:\n{res['stderr'][-3000:]}\n")
                    raise SystemExit(1)
                rec = base_record(tech, "startup", "startup", run)
                rec.update(
                    {
                        "checksum": m.group(1),
                        "startup_ms": res["startup_ms"],
                        "total_process_ms": res["total_process_ms"],
                        "max_rss_kb": res["max_rss_kb"],
                        "cpu_user_ms": res["cpu_user_ms"],
                        "cpu_sys_ms": res["cpu_sys_ms"],
                        "exit_code": res["exit_code"],
                        "jvm_startup_flags": "" if tech != "kotlin-jvm" else " ".join(JVM_STARTUP_FLAGS),
                    }
                )
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            if (run + 1) % 5 == 0 or run == args.startup_runs - 1:
                print(f"[startup] {run + 1}/{args.startup_runs}", flush=True)
    os.replace(tmp_path, out_path)
    print(f"[startup] wrote {out_path}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=13, help="measured steady-state samples per tech/case")
    parser.add_argument("--cold-samples", type=int, default=9, help="fresh-process JVM no-warmup samples per case")
    parser.add_argument("--startup-runs", type=int, default=25, help="startup samples per tech")
    parser.add_argument("--cases", default="", help="comma-separated subset of benchmark cases (default: all)")
    parser.add_argument("--techs", default="", help="comma-separated subset: kotlin-jvm,kotlin-native,rust")
    parser.add_argument("--skip-steady", action="store_true")
    parser.add_argument("--skip-cold", action="store_true")
    parser.add_argument("--skip-startup", action="store_true")
    args = parser.parse_args()

    ensure_dirs()
    cases = [c.strip() for c in args.cases.split(",") if c.strip()] if args.cases else list(CASES)
    for c in cases:
        if c not in CASES:
            raise SystemExit(f"unknown case: {c}")
    techs = [t.strip() for t in args.techs.split(",") if t.strip()] if args.techs else list(TECHS)
    for t in techs:
        if t not in TECHS:
            raise SystemExit(f"unknown tech: {t}")

    state_path = RESULTS / "system_state.json"
    state = {"start_utc": datetime.now(timezone.utc).isoformat(), "start": system_snapshot(), "modes": []}
    print(f"Start: {state['start_utc']}  load={state['start']['loadavg']}  mem_available={state['start']['mem_available_kb']} kB", flush=True)

    suite_start = time.monotonic()
    if not args.skip_steady:
        run_steady(args, cases, techs)
        state["modes"].append("steady")
    if not args.skip_cold:
        run_cold(args, cases)
        state["modes"].append("cold_jvm")
    if not args.skip_startup:
        run_startup(args, techs)
        state["modes"].append("startup")

    state["end_utc"] = datetime.now(timezone.utc).isoformat()
    state["end"] = system_snapshot()
    state["suite_wall_seconds"] = time.monotonic() - suite_start
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(f"Done in {state['suite_wall_seconds']:.1f}s; wrote {state_path}", flush=True)


if __name__ == "__main__":
    main()
