#!/usr/bin/env python3
"""Separate GC / allocation-cost analysis for Kotlin/JVM, Kotlin/Native and Rust."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from common import (
    GC_DIR,
    JVM_FLAGS,
    JVM_GC_FLAGS,
    JVM_GC_HEAP_FLAGS,
    JVM_JAR,
    KN_GCLOG_EXE,
    RUST_ALLOC_EXE,
    ensure_dirs,
    java_bin,
)
from run_benchmarks import parse_json_lines, run_sample, system_snapshot

GC_CASES = ["gc_stress", "alloc_objects", "collections", "retention"]
GC_COLLECTORS = ["g1", "zgc", "serial"]
GC_WARMUP = 1
GC_ITERS = 3

DURATION_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)(ms|s)\s*$")
HEAP_MB_RE = re.compile(r"(\d+)M->(\d+)M\((\d+)M\)")


def parse_jvm_gc_log(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
    durations = []
    events = []
    heap_events = []
    for line in text.splitlines():
        if not line.strip():
            continue
        stripped = line.strip()
        m = DURATION_RE.search(stripped)
        if m and ("GC(" in line or "Pause" in line or "Collection" in line or "Cycle" in line):
            duration_ms = float(m.group(1)) * (1000.0 if m.group(2) == "s" else 1.0)
            durations.append(duration_ms)
            events.append(stripped[:240])
        hm = HEAP_MB_RE.search(line)
        if hm:
            heap_events.append((int(hm.group(1)), int(hm.group(2)), int(hm.group(3))))
        else:
            # ZGC format: 504M(49%)->60M(6%) 0.016s (no explicit capacity in parentheses)
            hz = re.search(r"(\d+)M\(\d+%\)->(\d+)M\(\d+%\)", line)
            if hz:
                heap_events.append((int(hz.group(1)), int(hz.group(2)), 0))
    return {
        "events_count": len(durations),
        "total_pause_ms": sum(durations),
        "max_pause_ms": max(durations) if durations else 0.0,
        "heap_before_max_mb": max((x[0] for x in heap_events), default=0),
        "heap_after_max_mb": max((x[1] for x in heap_events), default=0),
        "heap_capacity_max_mb": max((x[2] for x in heap_events), default=0),
        "sample_events": events[:6] + (["..."] + events[-3:] if len(events) > 9 else []),
    }


def parse_knative_gc_log(text: str) -> dict:
    total_epoch_us = [int(x) for x in re.findall(r"Total GC epoch time is (\d+) microseconds", text)]
    pauses_us = [int(x) for x in re.findall(r"Time to pause #\d+: (\d+) microseconds", text)]
    mutator_pauses_us = [int(x) for x in re.findall(r"Mutators pause time #\d+: (\d+) microseconds", text)]
    heaps = [(int(a), int(b)) for a, b in re.findall(r"Heap memory usage: before (\d+) bytes, after (\d+) bytes", text)]
    swept = [int(x) for x in re.findall(r"Sweep: swept (\d+) objects", text)]
    epochs_started = len(re.findall(r"Epoch #\d+: Started\.", text))
    return {
        "epochs_started": epochs_started,
        "epochs_finished": len(total_epoch_us),
        "total_epoch_gc_ms": sum(total_epoch_us) / 1000.0,
        "max_epoch_gc_ms": max(total_epoch_us, default=0) / 1000.0,
        "pause_events": len(pauses_us),
        "total_pause_ms": sum(pauses_us) / 1000.0,
        "max_pause_ms": max(pauses_us, default=0) / 1000.0,
        "mutator_pause_events": len(mutator_pauses_us),
        "total_mutator_pause_ms": sum(mutator_pauses_us) / 1000.0,
        "max_mutator_pause_ms": max(mutator_pauses_us, default=0) / 1000.0,
        "heap_before_max_bytes": max((a for a, _ in heaps), default=0),
        "heap_after_max_bytes": max((b for _, b in heaps), default=0),
        "heap_after_min_bytes": min((b for _, b in heaps), default=0),
        "objects_swept_total": sum(swept),
    }


def measured_jvm_summary(samples: list[dict]) -> dict:
    n = len(samples)
    elapsed_ms = sum(s["elapsed_ms"] for s in samples)
    alloc_bytes = sum(max(0, s.get("jvm_alloc_bytes", 0)) for s in samples)
    gc_ms = sum(s.get("jvm_gc_time_ms_delta", 0) for s in samples)
    gc_count = sum(s.get("jvm_gc_count_delta", 0) for s in samples)
    return {
        "measured_samples": n,
        "elapsed_ms_mean": elapsed_ms / n if n else None,
        "elapsed_ms_total": elapsed_ms,
        "alloc_bytes_total_measured": alloc_bytes,
        "alloc_bytes_per_iteration_mean": alloc_bytes / n if n else None,
        "alloc_rate_mb_s": (alloc_bytes / 1e6) / (elapsed_ms / 1000.0) if elapsed_ms > 0 else None,
        "gc_count_delta_sum": gc_count,
        "gc_time_ms_delta_sum": gc_ms,
        "gc_time_pct_of_measured_wall": (gc_ms / elapsed_ms * 100.0) if elapsed_ms > 0 else None,
        "samples": samples,
    }


def run() -> None:
    ensure_dirs()
    GC_DIR.mkdir(parents=True, exist_ok=True)
    for p in (JVM_JAR, KN_GCLOG_EXE, RUST_ALLOC_EXE):
        if not p.exists():
            raise SystemExit(f"missing artifact: {p}; run scripts/build_all.sh first")

    summary: dict = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "config": {
            "cases": GC_CASES,
            "warmup": GC_WARMUP,
            "iters": GC_ITERS,
            "jvm_heap_flags": JVM_GC_HEAP_FLAGS,
            "jvm_collectors": list(JVM_GC_FLAGS),
            "knative_binary": str(KN_GCLOG_EXE),
            "rust_alloc_binary": str(RUST_ALLOC_EXE),
            "note": "GC analysis is a separate mode; logging/counting allocators are not used for main performance numbers.",
        },
        "jvm": {},
        "kotlin-native": {},
        "rust": {},
        "system_start": system_snapshot(),
    }

    # ------------------------------------------------------------------
    # Kotlin/JVM: G1, ZGC, SerialGC with fixed 256m..1g heap and gc logging.
    # ------------------------------------------------------------------
    print("[gc] Kotlin/JVM collectors ...", flush=True)
    jvm_jsonl = (GC_DIR / "jvm_gc.jsonl").open("w", encoding="utf-8")
    for case in GC_CASES:
        summary["jvm"][case] = {}
        for gc in GC_COLLECTORS:
            log_path = GC_DIR / f"jvm_{case}_{gc}.log"
            if log_path.exists():
                log_path.unlink()
            cmd = [
                java_bin(),
                *JVM_GC_HEAP_FLAGS,
                *JVM_GC_FLAGS[gc],
                f"-Xlog:gc:file={log_path}:time,uptime,level,tags",
                "-jar",
                str(JVM_JAR),
                case,
                "--warmup",
                str(GC_WARMUP),
                "--iters",
                str(GC_ITERS),
            ]
            res = run_sample(cmd)
            parsed = parse_json_lines(res["stdout"])
            if res["exit_code"] != 0 or len(parsed) != GC_ITERS:
                sys.stderr.write(f"FAILED JVM GC {gc} {case}\nexit={res['exit_code']}\nSTDOUT:\n{res['stdout'][-2000:]}\nSTDERR:\n{res['stderr'][-2000:]}\n")
                raise SystemExit(1)
            samples = []
            for p in parsed:
                samples.append(
                    {
                        "elapsed_ms": int(p["elapsed_ns"]) / 1e6,
                        "jvm_alloc_bytes": p.get("jvm_alloc_bytes"),
                        "jvm_gc_count_delta": p.get("jvm_gc_count_delta"),
                        "jvm_gc_time_ms_delta": p.get("jvm_gc_time_ms_delta"),
                        "checksum": str(p["checksum"]),
                    }
                )
            log_info = parse_jvm_gc_log(log_path)
            entry = {
                "gc": gc,
                "flags": [*JVM_GC_HEAP_FLAGS, *JVM_GC_FLAGS[gc]],
                "log_file": str(log_path.relative_to(GC_DIR.parent.parent)),
                "log_summary": log_info,
                "measured": measured_jvm_summary(samples),
                "process_max_rss_kb": res["max_rss_kb"],
                "process_cpu_user_ms": res["cpu_user_ms"],
                "process_cpu_sys_ms": res["cpu_sys_ms"],
            }
            summary["jvm"][case][gc] = entry
            jvm_jsonl.write(json.dumps({"tech": "kotlin-jvm", "case": case, **entry}) + "\n")
            jvm_jsonl.flush()
            print(f"  {case:14s} {gc:6s}: measured mean={entry['measured']['elapsed_ms_mean']:.2f} ms, log pauses={log_info['events_count']}/{log_info['total_pause_ms']:.1f} ms, GC%={entry['measured']['gc_time_pct_of_measured_wall']:.1f}%", flush=True)
    jvm_jsonl.close()

    # ------------------------------------------------------------------
    # Kotlin/Native: runtime GC logging binary (info tag).
    # ------------------------------------------------------------------
    print("[gc] Kotlin/Native GC logging ...", flush=True)
    kn_jsonl = (GC_DIR / "knative_gc.jsonl").open("w", encoding="utf-8")
    for case in GC_CASES:
        cmd = [str(KN_GCLOG_EXE), case, "--warmup", str(GC_WARMUP), "--iters", str(GC_ITERS)]
        res = run_sample(cmd)
        log_path = GC_DIR / f"knative_{case}.log"
        full = res["stdout"] + ("\n[stderr]\n" + res["stderr"] if res["stderr"].strip() else "")
        log_path.write_text(full, encoding="utf-8")
        parsed = parse_json_lines(res["stdout"])
        if res["exit_code"] != 0 or len(parsed) != GC_ITERS:
            sys.stderr.write(f"FAILED Kotlin/Native GC {case}\nexit={res['exit_code']}\nSTDOUT:\n{res['stdout'][-2000:]}\nSTDERR:\n{res['stderr'][-2000:]}\n")
            raise SystemExit(1)
        gc_info = parse_knative_gc_log(full)
        samples = [
            {"elapsed_ms": int(p["elapsed_ns"]) / 1e6, "checksum": str(p["checksum"])}
            for p in parsed
        ]
        elapsed_ms = sum(s["elapsed_ms"] for s in samples)
        entry = {
            "log_file": str(log_path.relative_to(GC_DIR.parent.parent)),
            "gc_log_summary": gc_info,
            "measured": {
                "measured_samples": len(samples),
                "elapsed_ms_mean": elapsed_ms / len(samples),
                "elapsed_ms_total": elapsed_ms,
                "samples": samples,
                "note": "Runtime GC logging is enabled in this analysis binary, so these timings include logging overhead.",
            },
            "process_max_rss_kb": res["max_rss_kb"],
            "process_cpu_user_ms": res["cpu_user_ms"],
            "process_cpu_sys_ms": res["cpu_sys_ms"],
        }
        summary["kotlin-native"][case] = entry
        kn_jsonl.write(json.dumps({"tech": "kotlin-native", "case": case, **entry}) + "\n")
        kn_jsonl.flush()
        print(f"  {case:14s}: mean={entry['measured']['elapsed_ms_mean']:.2f} ms, epochs={gc_info['epochs_started']}, epoch_gc={gc_info['total_epoch_gc_ms']:.1f} ms, max_pause={gc_info['max_pause_ms']:.3f} ms, mutator_pause={gc_info['total_mutator_pause_ms']:.1f} ms", flush=True)
    kn_jsonl.close()

    # ------------------------------------------------------------------
    # Rust: separate binary with counting GlobalAlloc.
    # ------------------------------------------------------------------
    print("[gc] Rust counting allocator ...", flush=True)
    rust_jsonl = (GC_DIR / "rust_alloc.jsonl").open("w", encoding="utf-8")
    for case in GC_CASES:
        cmd = [str(RUST_ALLOC_EXE), case, "--warmup", str(GC_WARMUP), "--iters", str(GC_ITERS)]
        res = run_sample(cmd)
        parsed = parse_json_lines(res["stdout"])
        if res["exit_code"] != 0 or len(parsed) != GC_ITERS:
            sys.stderr.write(f"FAILED Rust alloc {case}\nexit={res['exit_code']}\nSTDOUT:\n{res['stdout'][-2000:]}\nSTDERR:\n{res['stderr'][-2000:]}\n")
            raise SystemExit(1)
        samples = []
        for p in parsed:
            samples.append(
                {
                    "elapsed_ms": int(p["elapsed_ns"]) / 1e6,
                    "alloc_bytes": p.get("rust_alloc_bytes"),
                    "dealloc_bytes": p.get("rust_dealloc_bytes"),
                    "alloc_count": p.get("rust_alloc_count"),
                    "dealloc_count": p.get("rust_dealloc_count"),
                    "realloc_count": p.get("rust_realloc_count"),
                    "peak_live_bytes": p.get("rust_peak_live_bytes"),
                    "live_bytes_end": p.get("rust_live_bytes_end"),
                    "checksum": str(p["checksum"]),
                }
            )
        elapsed_ms = sum(s["elapsed_ms"] for s in samples)
        alloc_bytes = sum(s["alloc_bytes"] or 0 for s in samples)
        dealloc_bytes = sum(s["dealloc_bytes"] or 0 for s in samples)
        alloc_count = sum(s["alloc_count"] or 0 for s in samples)
        dealloc_count = sum(s["dealloc_count"] or 0 for s in samples)
        entry = {
            "measured": {
                "measured_samples": len(samples),
                "elapsed_ms_mean": elapsed_ms / len(samples),
                "elapsed_ms_total": elapsed_ms,
                "alloc_bytes_total": alloc_bytes,
                "dealloc_bytes_total": dealloc_bytes,
                "alloc_count_total": alloc_count,
                "dealloc_count_total": dealloc_count,
                "alloc_rate_mb_s": (alloc_bytes / 1e6) / (elapsed_ms / 1000.0) if elapsed_ms > 0 else None,
                "dealloc_rate_mb_s": (dealloc_bytes / 1e6) / (elapsed_ms / 1000.0) if elapsed_ms > 0 else None,
                "peak_live_bytes_max": max((s["peak_live_bytes"] or 0 for s in samples), default=0),
                "samples": samples,
                "note": "Measured with a counting GlobalAlloc; timings include atomic counter overhead and are not used as main performance results.",
            },
            "process_max_rss_kb": res["max_rss_kb"],
            "process_cpu_user_ms": res["cpu_user_ms"],
            "process_cpu_sys_ms": res["cpu_sys_ms"],
        }
        summary["rust"][case] = entry
        rust_jsonl.write(json.dumps({"tech": "rust", "case": case, **entry}) + "\n")
        rust_jsonl.flush()
        print(f"  {case:14s}: mean={entry['measured']['elapsed_ms_mean']:.2f} ms, alloc={alloc_bytes/1e6:.1f} MB total, dealloc={dealloc_bytes/1e6:.1f} MB total, alloc_rate={entry['measured']['alloc_rate_mb_s']:.1f} MB/s", flush=True)
    rust_jsonl.close()

    summary["system_end"] = system_snapshot()
    out = GC_DIR / "gc_summary.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[gc] wrote {out}", flush=True)


if __name__ == "__main__":
    run()
