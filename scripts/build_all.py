#!/usr/bin/env python3
"""Clean, measured builds for all three implementations plus artifact metrics."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from common import (
    JVM_BUILD,
    JVM_CLASSES,
    JVM_JAR,
    JVM_THIN_JAR,
    KN_BUILD,
    KN_EXE,
    KN_GCLOG_EXE,
    KONAN_BIN,
    RUST_ALLOC_EXE,
    RUST_DIR,
    RUST_EXE,
    RESULTS,
    ROOT,
    WORK_DIR,
    java_bin,
    jvm_compiler_classpath,
)

BUILD_REPEATS = 3
BUILD_LOGS = WORK_DIR / "build_logs"


def run_checked(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None) -> tuple[float, str, str]:
    e = os.environ.copy()
    if env:
        e.update(env)
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=e,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
    )
    elapsed = time.perf_counter() - t0
    if proc.returncode != 0:
        sys.stderr.write(f"\nBUILD FAILED ({proc.returncode}): {' '.join(cmd)}\n")
        sys.stderr.write(proc.stdout[-4000:])
        sys.stderr.write(proc.stderr[-4000:])
        raise SystemExit(proc.returncode)
    return elapsed, proc.stdout, proc.stderr


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def du_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    out = subprocess.check_output(["du", "-sb", str(path)], text=True)
    return int(out.split()[0])


def package_jvm(stdlib: Path) -> None:
    manifest = "Manifest-Version: 1.0\nMain-Class: MainKt\nCreated-By: kotlin-runtime-benchmark\n"
    # Fat JAR: benchmark classes + kotlin-stdlib classes (no external dependencies).
    with zipfile.ZipFile(JVM_JAR, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
        names=set()
        for p in sorted(JVM_CLASSES.rglob("*")):
            if p.is_file() and p.name != "MANIFEST.MF":
                arc = p.relative_to(JVM_CLASSES).as_posix()
                z.write(p, arc)
                names.add(arc)
        with zipfile.ZipFile(stdlib) as zs:
            for info in zs.infolist():
                n = info.filename
                if (
                    info.is_dir()
                    or n.startswith("META-INF/")
                    or n.endswith("module-info.class")
                    or n in names
                ):
                    continue
                z.writestr(n, zs.read(n))
                names.add(n)
    # Thin JAR: benchmark classes only; requires kotlin-stdlib on the classpath.
    with zipfile.ZipFile(JVM_THIN_JAR, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
        for p in sorted(JVM_CLASSES.rglob("*")):
            if p.is_file() and p.name != "MANIFEST.MF":
                z.write(p, p.relative_to(JVM_CLASSES).as_posix())


def build_jvm_once() -> tuple[float, float, float]:
    if JVM_CLASSES.exists():
        shutil.rmtree(JVM_CLASSES)
    JVM_CLASSES.mkdir(parents=True, exist_ok=True)
    cp, stdlib = jvm_compiler_classpath()
    cmd = [
        java_bin(),
        "-Xmx2g",
        "-cp",
        cp,
        "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler",
        "-no-reflect",
        "-no-stdlib",
        "-classpath",
        str(stdlib),
        "-jvm-target",
        "24",
        "-d",
        str(JVM_CLASSES),
        str(ROOT / "kotlin-jvm" / "src" / "Main.kt"),
    ]
    t_compile, _, _ = run_checked(cmd)
    t0 = time.perf_counter()
    package_jvm(stdlib)
    t_package = time.perf_counter() - t0
    return t_compile, t_package, t_compile + t_package


def build_kn_once(output_base: str, extra_args: list[str] | None = None) -> float:
    out = KN_BUILD / output_base
    kexe = KN_BUILD / f"{output_base}.kexe"
    if kexe.exists():
        kexe.unlink()
    cmd = [
        str(KONAN_BIN),
        "-opt",
        "-produce",
        "program",
        *(extra_args or []),
        "-o",
        str(out),
        str(ROOT / "kotlin-native" / "src" / "Main.kt"),
    ]
    elapsed, _, _ = run_checked(cmd, env={"JAVA_OPTS": "-Xmx3G"})
    if not kexe.exists():
        raise RuntimeError(f"Kotlin/Native did not produce {kexe}")
    return elapsed


def build_rust_once(target_dir: Path, features: list[str] | None = None, clean: bool = True) -> float:
    if clean and target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "cargo",
        "build",
        "--release",
        "--offline",
        "--manifest-path",
        str(RUST_DIR / "Cargo.toml"),
        "--target-dir",
        str(target_dir),
    ]
    if features:
        cmd.extend(["--features", ",".join(features)])
    elapsed, _, _ = run_checked(cmd, cwd=RUST_DIR, env={"CARGO_NET_OFFLINE": "true"})
    return elapsed


def resolve_ldd(path: Path) -> list[dict]:
    proc = subprocess.run(["ldd", str(path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    libs = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if "=>" in line:
            name, rest = line.split("=>", 1)
            rest = rest.strip()
            if rest.startswith("("):
                libs.append({"name": name.strip(), "path": None, "size_bytes": 0, "note": rest})
                continue
            lib_path = rest.split(" (", 1)[0].strip()
            p = Path(lib_path)
            libs.append(
                {
                    "name": name.strip(),
                    "path": lib_path,
                    "size_bytes": p.stat().st_size if p.exists() else 0,
                    "note": rest,
                }
            )
        elif line.startswith("/") and "ld-linux" in line:
            p = Path(line.split(" (", 1)[0])
            libs.append(
                {
                    "name": p.name,
                    "path": str(p),
                    "size_bytes": p.stat().st_size if p.exists() else 0,
                    "note": line,
                }
            )
    return libs


def stripped_size(path: Path, label: str) -> int | None:
    strip = shutil.which("strip")
    if not strip:
        return None
    copy = WORK_DIR / f"{label}.stripped"
    shutil.copy2(path, copy)
    proc = subprocess.run([strip, "--strip-all", str(copy)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    size = copy.stat().st_size if proc.returncode == 0 else None
    copy.unlink(missing_ok=True)
    return size


def main() -> None:
    BUILD_LOGS.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)

    metrics: dict = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "build_repeats": BUILD_REPEATS,
        "builds": {},
    }

    print("[build] Kotlin/JVM (Kotlin 2.3.21, JDK 24 target) ...", flush=True)
    jvm_runs = []
    for i in range(BUILD_REPEATS):
        tc, tp, tt = build_jvm_once()
        jvm_runs.append({"compile_s": round(tc, 4), "package_s": round(tp, 4), "total_s": round(tt, 4)})
        print(f"  run {i+1}/{BUILD_REPEATS}: compile={tc:.3f}s package={tp:.3f}s total={tt:.3f}s", flush=True)
    metrics["builds"]["kotlin-jvm"] = {
        "runs": jvm_runs,
        "total_s": [r["total_s"] for r in jvm_runs],
        "median_total_s": statistics.median(r["total_s"] for r in jvm_runs),
        "min_total_s": min(r["total_s"] for r in jvm_runs),
        "max_total_s": max(r["total_s"] for r in jvm_runs),
    }

    print("[build] Kotlin/Native (2.3.21, -opt) ...", flush=True)
    kn_runs = []
    for i in range(BUILD_REPEATS):
        t = build_kn_once("bench-kotlin-native")
        kn_runs.append({"compile_s": round(t, 4), "total_s": round(t, 4)})
        print(f"  run {i+1}/{BUILD_REPEATS}: total={t:.3f}s", flush=True)
    print("[build] Kotlin/Native GC-log analysis binary ...", flush=True)
    t_kn_log = build_kn_once("bench-kotlin-native-gclog", ["-Xruntime-logs=gc=info"])
    print(f"  done in {t_kn_log:.3f}s", flush=True)
    metrics["builds"]["kotlin-native"] = {
        "runs": kn_runs,
        "total_s": [r["total_s"] for r in kn_runs],
        "median_total_s": statistics.median(r["total_s"] for r in kn_runs),
        "min_total_s": min(r["total_s"] for r in kn_runs),
        "max_total_s": max(r["total_s"] for r in kn_runs),
        "gclog_analysis_build_s": round(t_kn_log, 4),
    }

    print("[build] Rust (1.100.1, release + fat LTO) ...", flush=True)
    rust_runs = []
    for i in range(BUILD_REPEATS):
        t = build_rust_once(RUST_DIR / "target", clean=True)
        rust_runs.append({"compile_s": round(t, 4), "total_s": round(t, 4)})
        print(f"  run {i+1}/{BUILD_REPEATS}: total={t:.3f}s", flush=True)
    print("[build] Rust allocation-stats analysis binary ...", flush=True)
    t_rust_alloc = build_rust_once(RUST_DIR / "target-alloc", features=["alloc-stats"], clean=True)
    print(f"  done in {t_rust_alloc:.3f}s", flush=True)
    metrics["builds"]["rust"] = {
        "runs": rust_runs,
        "total_s": [r["total_s"] for r in rust_runs],
        "median_total_s": statistics.median(r["total_s"] for r in rust_runs),
        "min_total_s": min(r["total_s"] for r in rust_runs),
        "max_total_s": max(r["total_s"] for r in rust_runs),
        "alloc_stats_analysis_build_s": round(t_rust_alloc, 4),
    }

    if not JVM_JAR.exists() or not KN_EXE.exists() or not RUST_EXE.exists():
        raise RuntimeError("One or more primary benchmark artifacts are missing after build")

    # ------------------------------------------------------------------
    # Optional minimal JVM runtime via jlink (recorded separately from the
    # installed JDK runtime that is actually used for all measurements).
    # ------------------------------------------------------------------
    jdk_home = Path(java_bin()).resolve().parent.parent
    jlink = Path(java_bin()).parent / "jlink"
    jlink_dir = WORK_DIR / "jlink-runtime"
    jlink_info: dict = {"jdk_home": str(jdk_home), "jdk_home_size_bytes": du_bytes(jdk_home), "jlink_available": jlink.exists()}
    if jlink.exists():
        if jlink_dir.exists():
            shutil.rmtree(jlink_dir)
        cmd = [
            str(jlink),
            "--add-modules",
            "java.base,java.management,jdk.management",
            "--strip-debug",
            "--no-header-files",
            "--no-man-pages",
            "--compress=zip-6",
            "--output",
            str(jlink_dir),
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if proc.returncode != 0:
            # Retry with legacy compression syntax on older JDKs.
            cmd = [
                str(jlink),
                "--add-modules",
                "java.base,java.management,jdk.management",
                "--strip-debug",
                "--no-header-files",
                "--no-man-pages",
                "--compress=2",
                "--output",
                str(jlink_dir),
            ]
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if proc.returncode == 0:
            jlink_info["jlink_minimal_runtime_size_bytes"] = du_bytes(jlink_dir)
            jlink_info["modules"] = "java.base,java.management,jdk.management"
        else:
            jlink_info["jlink_error"] = proc.stderr[-1000:]
    metrics["jvm_runtime"] = jlink_info

    # ------------------------------------------------------------------
    # Artifact sizes and runtime dependencies
    # ------------------------------------------------------------------
    stdlib_jar = jvm_compiler_classpath()[1]
    kn_ldd = resolve_ldd(KN_EXE)
    rust_ldd = resolve_ldd(RUST_EXE)
    artifacts = {
        "kotlin-jvm": {
            "fat_jar": str(JVM_JAR),
            "fat_jar_bytes": JVM_JAR.stat().st_size,
            "fat_jar_sha256": sha256(JVM_JAR),
            "thin_jar_bytes": JVM_THIN_JAR.stat().st_size,
            "stdlib_jar_bytes": stdlib_jar.stat().st_size,
            "runtime_dependency": "JVM (Java 24 Corretto JDK used); fat JAR embeds kotlin-stdlib",
            "installed_jdk_size_bytes": jlink_info["jdk_home_size_bytes"],
            "minimal_jlink_runtime_size_bytes": jlink_info.get("jlink_minimal_runtime_size_bytes"),
        },
        "kotlin-native": {
            "executable": str(KN_EXE),
            "executable_bytes": KN_EXE.stat().st_size,
            "executable_stripped_bytes": stripped_size(KN_EXE, "kn"),
            "executable_sha256": sha256(KN_EXE),
            "runtime_dependency": "Linux dynamic loader + system libraries listed in ldd",
            "ldd": kn_ldd,
            "ldd_resolved_libs_total_bytes": sum(x["size_bytes"] for x in kn_ldd),
            "gclog_analysis_executable_bytes": KN_GCLOG_EXE.stat().st_size,
        },
        "rust": {
            "executable": str(RUST_EXE),
            "executable_bytes": RUST_EXE.stat().st_size,
            "executable_stripped_bytes": stripped_size(RUST_EXE, "rust"),
            "executable_sha256": sha256(RUST_EXE),
            "runtime_dependency": "Linux dynamic loader + system libraries listed in ldd",
            "ldd": rust_ldd,
            "ldd_resolved_libs_total_bytes": sum(x["size_bytes"] for x in rust_ldd),
            "alloc_stats_analysis_executable_bytes": RUST_ALLOC_EXE.stat().st_size,
        },
    }
    metrics["artifacts"] = artifacts

    out = RESULTS / "build_metrics.json"
    out.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print("\nBuild summary (clean, end-to-end, median of 3):")
    for tech in ("kotlin-jvm", "kotlin-native", "rust"):
        b = metrics["builds"][tech]
        print(f"  {tech:14s}: {b['median_total_s']:.3f} s (min {b['min_total_s']:.3f}, max {b['max_total_s']:.3f})")
    print("Artifact sizes:")
    print(f"  Kotlin/JVM fat JAR          : {artifacts['kotlin-jvm']['fat_jar_bytes']:,} bytes")
    print(f"  Kotlin/JVM thin JAR         : {artifacts['kotlin-jvm']['thin_jar_bytes']:,} bytes")
    print(f"  Kotlin/Native executable    : {artifacts['kotlin-native']['executable_bytes']:,} bytes (stripped {artifacts['kotlin-native']['executable_stripped_bytes']})")
    print(f"  Rust executable             : {artifacts['rust']['executable_bytes']:,} bytes (stripped {artifacts['rust']['executable_stripped_bytes']})")
    print(f"  Installed JDK runtime       : {jlink_info['jdk_home_size_bytes']:,} bytes")
    print(f"  jlink minimal runtime       : {jlink_info.get('jlink_minimal_runtime_size_bytes')}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
