#!/usr/bin/env python3
"""Quick functional verification: run every case once per language and compare checksums."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from common import CASES, RESULTS, TECHS, bench_command, ensure_dirs
from run_benchmarks import parse_json_lines, run_sample, run_startup_sample


def main() -> None:
    ensure_dirs()
    results = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "cases": {}, "startup": {}, "all_match": True}
    for case in CASES:
        per_tech = {}
        for tech in TECHS:
            cmd = bench_command(tech, case, 0, 1)
            res = run_sample(cmd)
            parsed = parse_json_lines(res["stdout"])
            if res["exit_code"] != 0 or len(parsed) != 1:
                print(f"FAILED {tech} {case}: exit={res['exit_code']}\n{res['stdout'][-1000:]}\n{res['stderr'][-1000:]}", file=sys.stderr)
                raise SystemExit(1)
            per_tech[tech] = {
                "checksum": str(parsed[0]["checksum"]),
                "elapsed_ms": int(parsed[0]["elapsed_ns"]) / 1e6,
                "exit_code": res["exit_code"],
            }
        checksums = {v["checksum"] for v in per_tech.values()}
        ok = len(checksums) == 1
        results["cases"][case] = {"match": ok, "checksums": per_tech}
        if not ok:
            results["all_match"] = False
        print(f"{case:20s} {'OK' if ok else 'MISMATCH':8s} checksum={next(iter(checksums)) if ok else sorted(checksums)}")
    startup_checks = {}
    for tech in TECHS:
        res = run_startup_sample(bench_command(tech, "startup", 0, 1, startup=True))
        line = res["ready_line"]
        startup_checks[tech] = {"ready_line": line, "startup_ms": res["startup_ms"], "exit_code": res["exit_code"]}
    vals = {v["ready_line"] for v in startup_checks.values()}
    ok = len(vals) == 1 and all(v["exit_code"] == 0 for v in startup_checks.values())
    results["startup"] = {"match": ok, "checks": startup_checks}
    if not ok:
        results["all_match"] = False
    print(f"startup              {'OK' if ok else 'MISMATCH'} {startup_checks}")
    out = RESULTS / "checksum_verify.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"all_match={results['all_match']}; wrote {out}")
    if not results["all_match"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
