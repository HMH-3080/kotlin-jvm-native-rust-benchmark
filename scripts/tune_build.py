#!/usr/bin/env python3
"""Build tuned artifacts: Kotlin/JVM 2.4.21 & 2.5.0 fat JARs and Kotlin/Native 2.5.0 executable."""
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

from common import G, ROOT, RESULTS, find_jar, java_bin
from tune_config import (
    JAVA24,
    KT2421_JAR,
    KT250_JAR,
    KONAN_250_BIN,
    KONAN_250_DATA,
    KONAN_250_HOME,
    KN_250_EXE,
    TUNE_BUILDS,
    TUNE_DIR,
    ensure_dirs,
)


def find_jar_version(rel_dir: str, pattern: str) -> Path:
    matches = sorted((G / rel_dir).rglob(pattern))
    if not matches:
        raise FileNotFoundError(f"missing cached artifact {rel_dir}/{pattern}")
    return matches[0]


def compiler_classpath(version: str) -> tuple[str, Path]:
    compiler = find_jar_version(f"org.jetbrains.kotlin/kotlin-compiler-embeddable/{version}", f"kotlin-compiler-embeddable-{version}.jar")
    stdlib = find_jar_version(f"org.jetbrains.kotlin/kotlin-stdlib/{version}", f"kotlin-stdlib-{version}.jar")
    parts = [
        compiler,
        stdlib,
        find_jar_version(f"org.jetbrains.kotlin/kotlin-script-runtime/{version}", f"kotlin-script-runtime-{version}.jar"),
        find_jar_version("org.jetbrains.kotlin/kotlin-reflect/1.6.10", "kotlin-reflect-1.6.10.jar"),
        find_jar_version(f"org.jetbrains.kotlin/kotlin-daemon-embeddable/{version}", f"kotlin-daemon-embeddable-{version}.jar"),
        find_jar_version("org.jetbrains.kotlinx/kotlinx-coroutines-core-jvm/1.8.0", "kotlinx-coroutines-core-jvm-1.8.0.jar"),
        find_jar_version("org.jetbrains/annotations/26.0.1", "annotations-26.0.1.jar"),
    ]
    return os.pathsep.join(str(p) for p in parts), stdlib


def package_fat_jar(classes: Path, stdlib: Path, out_jar: Path) -> None:
    out_jar.parent.mkdir(parents=True, exist_ok=True)
    manifest = "Manifest-Version: 1.0\nMain-Class: MainKt\nCreated-By: kotlin-runtime-benchmark tuning\n"
    with zipfile.ZipFile(out_jar, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
        names = set()
        for p in sorted(classes.rglob("*")):
            if p.is_file() and p.name != "MANIFEST.MF":
                arc = p.relative_to(classes).as_posix()
                z.write(p, arc)
                names.add(arc)
        with zipfile.ZipFile(stdlib) as zs:
            for info in zs.infolist():
                n = info.filename
                if info.is_dir() or n.startswith("META-INF/") or n.endswith("module-info.class") or n in names:
                    continue
                z.writestr(n, zs.read(n))
                names.add(n)


def build_jvm_version(version: str, out_jar: Path) -> tuple[float, Path]:
    build_dir = out_jar.parent
    classes = build_dir / "classes"
    if classes.exists():
        shutil.rmtree(classes)
    classes.mkdir(parents=True, exist_ok=True)
    cp, stdlib = compiler_classpath(version)
    cmd = [
        str(JAVA24),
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
        str(classes),
        str(ROOT / "kotlin-jvm" / "src" / "Main.kt"),
    ]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout[-3000:] + proc.stderr[-3000:])
        raise SystemExit(f"Kotlin {version} compilation failed")
    package_fat_jar(classes, stdlib, out_jar)
    elapsed = time.perf_counter() - t0
    return elapsed, out_jar


def build_kn_250() -> float:
    kexe = KN_250_EXE
    if kexe.exists():
        kexe.unlink()
    env = os.environ.copy()
    env["KONAN_DATA_DIR"] = str(KONAN_250_DATA)
    env["JAVA_HOME"] = str(JAVA24.parent.parent)
    cmd = [
        str(KONAN_250_BIN),
        "-opt",
        "-produce",
        "program",
        "-o",
        str(kexe.with_suffix("")),
        str(ROOT / "kotlin-native" / "src" / "Main.kt"),
    ]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    elapsed = time.perf_counter() - t0
    if proc.returncode != 0 or not kexe.exists():
        sys.stderr.write(proc.stdout[-3000:] + proc.stderr[-3000:])
        raise SystemExit("Kotlin/Native 2.5.0 build failed")
    return elapsed


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    ensure_dirs()
    metrics: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "build_repeats": 3, "builds": {}}
    print("[tune-build] Kotlin 2.4.21 JVM JAR ...", flush=True)
    t, p = build_jvm_version("2.4.21", KT2421_JAR)
    print(f"  {t:.3f}s -> {p}", flush=True)
    metrics["builds"]["kotlin-jvm-2.4.21"] = {"single_build_s": round(t, 4), "jar": str(p)}

    print("[tune-build] Kotlin 2.5.0 JVM JAR (3 clean builds) ...", flush=True)
    runs = []
    for i in range(3):
        t, p = build_jvm_version("2.5.0", KT250_JAR)
        runs.append(round(t, 4))
        print(f"  run {i+1}/3: {t:.3f}s", flush=True)
    metrics["builds"]["kotlin-jvm-2.5.0"] = {
        "runs": runs,
        "median_total_s": statistics.median(runs),
        "min_total_s": min(runs),
        "max_total_s": max(runs),
        "jar": str(KT250_JAR),
    }

    print("[tune-build] Kotlin/Native 2.5.0 executable (3 clean builds; dependencies cached) ...", flush=True)
    kn_runs = []
    for i in range(3):
        t = build_kn_250()
        kn_runs.append(round(t, 4))
        print(f"  run {i+1}/3: {t:.3f}s", flush=True)
    metrics["builds"]["kotlin-native-2.5.0"] = {
        "runs": kn_runs,
        "median_total_s": statistics.median(kn_runs),
        "min_total_s": min(kn_runs),
        "max_total_s": max(kn_runs),
        "exe": str(KN_250_EXE),
    }

    metrics["artifacts"] = {
        "kotlin-jvm-2.4.21": {"path": str(KT2421_JAR), "bytes": KT2421_JAR.stat().st_size, "sha256": sha256(KT2421_JAR)},
        "kotlin-jvm-2.5.0": {"path": str(KT250_JAR), "bytes": KT250_JAR.stat().st_size, "sha256": sha256(KT250_JAR)},
        "kotlin-native-2.5.0": {"path": str(KN_250_EXE), "bytes": KN_250_EXE.stat().st_size, "sha256": sha256(KN_250_EXE)},
    }
    (TUNE_DIR / "build_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("Wrote", TUNE_DIR / "build_metrics.json", flush=True)


if __name__ == "__main__":
    main()
