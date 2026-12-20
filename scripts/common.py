#!/usr/bin/env python3
"""Shared paths, constants and command builders for the benchmark suite."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
RAW_DIR = RESULTS / "raw"
GC_DIR = RESULTS / "gc"
WORK_DIR = ROOT / "work"

G = Path.home() / ".gradle" / "caches" / "modules-2" / "files-2.1"
KONAN_HOME = Path.home() / ".konan" / "kotlin-native-prebuilt-linux-x86_64-2.3.21"
KONAN_BIN = KONAN_HOME / "bin" / "kotlinc-native"

JVM_BUILD = ROOT / "kotlin-jvm" / "build"
JVM_CLASSES = JVM_BUILD / "classes"
JVM_JAR = JVM_BUILD / "bench-jvm.jar"
JVM_THIN_JAR = JVM_BUILD / "bench-jvm-thin.jar"

KN_BUILD = ROOT / "kotlin-native" / "build"
KN_EXE = KN_BUILD / "bench-kotlin-native.kexe"
KN_GCLOG_EXE = KN_BUILD / "bench-kotlin-native-gclog.kexe"

RUST_DIR = ROOT / "rust"
RUST_EXE = RUST_DIR / "target" / "release" / "bench-rust"
RUST_ALLOC_EXE = RUST_DIR / "target-alloc" / "release" / "bench-rust"

TECHS = ["kotlin-jvm", "kotlin-native", "rust"]
TECH_LABEL = {
    "kotlin-jvm": "Kotlin/JVM",
    "kotlin-native": "Kotlin/Native",
    "rust": "Rust",
}

CASES = [
    "fib",
    "primes",
    "matmul",
    "sort",
    "hash",
    "alloc_objects",
    "collections",
    "array_primitive",
    "object_graph",
    "retention",
    "gc_stress",
    "parallel_cpu_w1",
    "parallel_cpu_w2",
    "parallel_cpu_w4",
    "parallel_cpu_w6",
    "parallel_cpu_w8",
    "producer_consumer",
    "shared_workload",
]

CASE_GROUPS = {
    "CPU": ["fib", "primes", "matmul", "sort", "hash"],
    "Memory": [
        "alloc_objects",
        "collections",
        "array_primitive",
        "object_graph",
        "retention",
        "gc_stress",
    ],
    "Concurrency": [
        "parallel_cpu_w1",
        "parallel_cpu_w2",
        "parallel_cpu_w4",
        "parallel_cpu_w6",
        "parallel_cpu_w8",
        "producer_consumer",
        "shared_workload",
    ],
}

CASE_DESCRIPTIONS = {
    "fib": "Recursive Fibonacci(40), single-threaded",
    "primes": "Sieve of Eratosthenes up to 30,000,000, count + sum",
    "matmul": "Naive i-k-j matrix multiplication, 1024x1024 Int32, wrapping arithmetic",
    "sort": "Identical iterative median-of-three quicksort on 2,000,000 Int32 values (LCG input)",
    "hash": "FNV-1a 64-bit over 32 MiB x 8 passes (256 MiB total), pre-built input",
    "alloc_objects": "Allocate 10,000,000 Point(x,y: Long) objects into an array, checksum",
    "collections": "ArrayList<Long> / Vec<u64> with 10,000,000 appended values, sum",
    "array_primitive": "Primitive LongArray / Vec<i64> with 16,000,000 filled elements, sum",
    "object_graph": "Build and recursively traverse a complete binary tree of depth 20 (2,097,151 nodes)",
    "retention": "Retain 48 x 2 MiB chunks = 96 MiB while filling and checksumming",
    "gc_stress": "24 rounds x 1,000,000 short-lived Point objects (24M objects total)",
    "parallel_cpu_w1": "Parallel CPU: 24 independent Fibonacci tasks across 1 worker thread",
    "parallel_cpu_w2": "Parallel CPU: 24 independent Fibonacci tasks across 2 worker threads",
    "parallel_cpu_w4": "Parallel CPU: 24 independent Fibonacci tasks across 4 worker threads",
    "parallel_cpu_w6": "Parallel CPU: 24 independent Fibonacci tasks across 6 worker threads",
    "parallel_cpu_w8": "Parallel CPU: 24 independent Fibonacci tasks across 8 worker threads",
    "producer_consumer": "4 producers / 4 consumers, bounded ring queue (capacity 1024), 200,000 Long items",
    "shared_workload": "6 threads x 2,000,000 contended atomic increments (12,000,000 total)",
}

# Production-oriented JVM settings for warmed and cold steady-state measurements.
JVM_FLAGS = ["-Xms512m", "-Xmx2g", "-XX:+UseG1GC"]
# Fixed heap + selectable collector for the separate GC analysis.
JVM_GC_HEAP_FLAGS = ["-Xms256m", "-Xmx1g"]
JVM_GC_FLAGS = {
    "g1": ["-XX:+UseG1GC"],
    "zgc": ["-XX:+UseZGC"],
    "serial": ["-XX:+UseSerialGC"],
}
# Default JVM launch flags for startup measurement (no benchmark tuning flags).
JVM_STARTUP_FLAGS: list[str] = []

WARMUP = {
    "kotlin-jvm": 5,
    "kotlin-native": 3,
    "rust": 3,
}


def java_bin() -> str:
    found = shutil.which("java")
    if found:
        return found
    home = os.environ.get("JAVA_HOME")
    if home and (Path(home) / "bin" / "java").exists():
        return str(Path(home) / "bin" / "java")
    raise RuntimeError("java executable not found")


def find_jar(rel_dir: str, pattern: str) -> Path:
    base = G / rel_dir
    matches = sorted(base.rglob(pattern)) if base.exists() else []
    if not matches:
        raise FileNotFoundError(
            f"Local Gradle cache artifact not found: {rel_dir}/{pattern}. "
            "This project is intentionally offline; no download was attempted."
        )
    return matches[0]


def jvm_compiler_classpath() -> tuple[str, Path]:
    compiler = find_jar(
        "org.jetbrains.kotlin/kotlin-compiler-embeddable/2.3.21",
        "kotlin-compiler-embeddable-2.3.21.jar",
    )
    stdlib = find_jar(
        "org.jetbrains.kotlin/kotlin-stdlib/2.3.21",
        "kotlin-stdlib-2.3.21.jar",
    )
    parts = [
        compiler,
        stdlib,
        find_jar(
            "org.jetbrains.kotlin/kotlin-script-runtime/2.3.21",
            "kotlin-script-runtime-2.3.21.jar",
        ),
        find_jar(
            "org.jetbrains.kotlin/kotlin-reflect/2.3.21",
            "kotlin-reflect-2.3.21.jar",
        ),
        find_jar(
            "org.jetbrains.kotlin/kotlin-daemon-embeddable/2.3.21",
            "kotlin-daemon-embeddable-2.3.21.jar",
        ),
        find_jar(
            "org.jetbrains.kotlinx/kotlinx-coroutines-core-jvm/1.8.0",
            "kotlinx-coroutines-core-jvm-1.8.0.jar",
        ),
        find_jar("org.jetbrains/annotations", "annotations-26.0.1.jar"),
    ]
    return os.pathsep.join(str(p) for p in parts), stdlib


def ensure_dirs() -> None:
    for d in (RESULTS, RAW_DIR, GC_DIR, WORK_DIR):
        d.mkdir(parents=True, exist_ok=True)


def bench_command(
    tech: str,
    case: str,
    warmup: int,
    iters: int,
    *,
    jvm_flags: list[str] | None = None,
    jvm_jar: Path | None = None,
    kn_bin: Path | None = None,
    rust_bin: Path | None = None,
    startup: bool = False,
) -> list[str]:
    if tech == "kotlin-jvm":
        cmd = [java_bin()]
        if startup:
            cmd.extend(JVM_STARTUP_FLAGS)
        else:
            cmd.extend(JVM_FLAGS if jvm_flags is None else jvm_flags)
        cmd.extend(["-jar", str(jvm_jar or JVM_JAR), case])
    elif tech == "kotlin-native":
        cmd = [str(kn_bin or KN_EXE), case]
    elif tech == "rust":
        cmd = [str(rust_bin or RUST_EXE), case]
    else:
        raise ValueError(f"unknown tech: {tech}")

    if not startup:
        cmd.extend(["--warmup", str(warmup), "--iters", str(iters)])
    return cmd
