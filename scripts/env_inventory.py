#!/usr/bin/env python3
"""Read-only environment inventory saved as machine-readable JSON."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from common import RESULTS, ensure_dirs


def run(cmd: list[str], timeout: int = 30) -> dict:
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
        return {"cmd": " ".join(cmd), "rc": p.returncode, "output": p.stdout.strip()}
    except FileNotFoundError:
        return {"cmd": " ".join(cmd), "rc": None, "output": "MISSING"}
    except subprocess.TimeoutExpired:
        return {"cmd": " ".join(cmd), "rc": None, "output": "TIMEOUT"}


def which_all(names: list[str]) -> dict:
    return {n: shutil.which(n) for n in names}


def du_bytes(path: Path) -> int | None:
    if not path.exists():
        return None
    try:
        out = subprocess.check_output(["du", "-sb", str(path)], text=True, timeout=120)
        return int(out.split()[0])
    except Exception:
        return None


def cache_dirs() -> dict:
    home = Path.home()
    paths = {
        "gradle": home / ".gradle",
        "konan": home / ".konan",
        "kotlin": home / ".kotlin",
        "cargo": home / ".cargo",
        "rustup": home / ".rustup",
        "m2": home / ".m2",
    }
    return {k: {"path": str(v), "exists": v.exists(), "size_bytes": du_bytes(v)} for k, v in paths.items()}


def main() -> None:
    ensure_dirs()
    home = Path.home()
    info: dict = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "uname": run(["uname", "-a"])["output"],
        "os_release": Path("/etc/os-release").read_text() if Path("/etc/os-release").exists() else None,
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "cpu": {
            "logical_cpus": os.cpu_count(),
            "model": next((l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")), None),
            "lscpu": run(["lscpu"])["output"],
            "lscpu_e": run(["lscpu", "-e=CPU,CORE,SOCKET,NODE,ONLINE,MAXMHZ,MINMHZ"])["output"],
        },
        "memory": {
            "free": run(["free", "-b"])["output"],
            "meminfo": Path("/proc/meminfo").read_text() if Path("/proc/meminfo").exists() else None,
        },
        "disk": run(["df", "-B1", "--output=source,size,used,avail,pcent,target", "/home"])["output"],
        "loadavg": list(os.getloadavg()),
        "transparent_hugepage": Path("/sys/kernel/mm/transparent_hugepage/enabled").read_text().strip() if Path("/sys/kernel/mm/transparent_hugepage/enabled").exists() else None,
        "cpu_governor": Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").read_text().strip() if Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").exists() else None,
        "tools_in_path": which_all(
            ["java", "javac", "jlink", "kotlinc", "kotlinc-native", "konanc", "gradle", "rustc", "cargo", "rustup", "clang", "clang++", "gcc", "g++", "cmake", "make", "llvm-config", "lld", "perf"]
        ),
        "versions": {
            "java": run(["java", "-version"]),
            "javac": run(["javac", "-version"]),
            "kotlin_native": run([str(home / ".konan/kotlin-native-prebuilt-linux-x86_64-2.3.21/bin/kotlinc-native"), "-version"]),
            "rustc": run(["rustc", "--version", "--verbose"]),
            "cargo": run(["cargo", "-Vv"]),
            "clang": run(["clang", "--version"]),
            "gcc": run(["gcc", "--version"]),
            "cmake": run(["cmake", "--version"]),
            "llvm_config": run(["llvm-config", "--version"]),
        },
        "jvm_installs": [str(p) for p in sorted((home / ".local/share/mise/installs/java").glob("*")) if p.is_dir()],
        "mise": run(["mise", "ls"]),
        "gradle_wrapper_distributions": run(["bash", "-lc", "find ~/.gradle/wrapper/dists -maxdepth 5 -path '*/bin/gradle' -type f -printf '%p\\n' | sort"]),
        "konan_prebuilt_bin": run(["bash", "-lc", "ls ~/.konan/kotlin-native-prebuilt-linux-x86_64-2.3.21/bin 2>/dev/null"]),
        "cargo_toolchains": run(["rustup", "toolchain", "list"]),
        "gradle_cached_kotlin": run(["bash", "-lc", "find ~/.gradle/caches/modules-2/files-2.1/org.jetbrains.kotlin/kotlin-compiler-embeddable -mindepth 1 -maxdepth 1 -type d -printf '%f\\n' 2>/dev/null | sort -V"]),
        "caches": cache_dirs(),
        "background_processes": run(["bash", "-lc", "ps -eo pid,comm,pcpu,pmem,rss --sort=-rss | head -16"]),
        "sdkman_exists": (home / ".sdkman").exists(),
        "asdf_exists": (home / ".asdf").exists(),
        "docker_not_used": True,
        "disk_space_bytes": shutil.disk_usage("/home")._asdict() if hasattr(shutil.disk_usage("/home"), "_asdict") else {"total": shutil.disk_usage("/home").total, "used": shutil.disk_usage("/home").used, "free": shutil.disk_usage("/home").free},
    }
    out = RESULTS / "environment.json"
    out.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
