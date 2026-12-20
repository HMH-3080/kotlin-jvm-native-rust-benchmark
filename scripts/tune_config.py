#!/usr/bin/env python3
"""Profiles and paths for the optimization round (kept separate from the baseline suite)."""
from __future__ import annotations

from pathlib import Path
import os
import shutil

from common import ROOT, RESULTS, WORK_DIR

TUNE_DIR = RESULTS / "tuned"
TUNE_RAW = TUNE_DIR / "raw"
TUNE_WORK = WORK_DIR / "tuned"
TUNE_BUILDS = TUNE_WORK / "builds"
BASELINE_DIR = RESULTS / "baseline"

HOME = Path.home()
JDK24_HOME = Path(os.environ.get("JAVA_HOME", str(HOME / ".local/share/mise/installs/java/corretto-24.0.2.12.1")))
if not (JDK24_HOME / "bin/java").exists():
    JDK24_HOME = Path(shutil.which("java")).resolve().parent.parent
JDK25_HOME = HOME / ".local/share/mise/installs/java/25.0.5+8.0.LTS"
JDK26_HOME = Path("/usr/lib/jvm/java-26-openjdk")

JAVA24 = JDK24_HOME / "bin" / "java"
JAVA25 = JDK25_HOME / "bin" / "java"
JAVA26 = JDK26_HOME / "bin" / "java"

BASELINE_ARTIFACTS = WORK_DIR / "baseline" / "artifacts"
BASELINE_JAR = BASELINE_ARTIFACTS / "bench-kotlin-2.3.21-jdk24.jar"
if not BASELINE_JAR.exists():
    BASELINE_JAR = ROOT / "kotlin-jvm" / "build" / "bench-jvm.jar"
KT2421_JAR = TUNE_BUILDS / "jvm-2.4.21" / "bench-kotlin-2.4.21.jar"
KT250_JAR = TUNE_BUILDS / "jvm-2.5.0" / "bench-kotlin-2.5.0.jar"

KONAN_2321_BIN = HOME / ".konan" / "kotlin-native-prebuilt-linux-x86_64-2.3.21" / "bin" / "kotlinc-native"
KONAN_250_HOME = WORK_DIR / "toolchains" / "kotlin-native-prebuilt-linux-x86_64-2.5.0"
KONAN_250_DATA = WORK_DIR / "konan-data-2.5.0"
KONAN_250_BIN = KONAN_250_HOME / "bin" / "kotlinc-native"
KN_2321_EXE = BASELINE_ARTIFACTS / "bench-kotlin-native-2.3.21.kexe"
if not KN_2321_EXE.exists():
    KN_2321_EXE = ROOT / "kotlin-native" / "build" / "bench-kotlin-native.kexe"
KN_250_EXE = TUNE_BUILDS / "kn-2.5.0" / "bench-kotlin-2.5.0.kexe"
RUST_EXE = BASELINE_ARTIFACTS / "bench-rust-1.100.1"
if not RUST_EXE.exists():
    RUST_EXE = ROOT / "rust" / "target" / "release" / "bench-rust"

JVM_BASE_FLAGS = ["-Xms512m", "-Xmx2g", "-XX:+UseG1GC"]
JVM_G1_3G_FLAGS = ["-Xms3g", "-Xmx3g", "-XX:+UseG1GC", "-XX:+AlwaysPreTouch"]
JVM_PARALLEL_3G_FLAGS = ["-Xms3g", "-Xmx3g", "-XX:+UseParallelGC", "-XX:+AlwaysPreTouch"]
JVM_ZGC_2G_FLAGS = ["-Xms2g", "-Xmx2g", "-XX:+UseZGC"]

# A profile is (technology, java binary or executable, jar/flags, warmup count, description).
# All profiles reuse the exact same source code; only runtime/build versions or flags differ.
PROFILES: dict[str, dict] = {
    # ---- JVM flag screen (JDK 24, Kotlin 2.3.21) ----
    "jvm_base": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": JVM_BASE_FLAGS,
        "warmup": 5,
        "label": "JVM baseline: Kotlin 2.3.21, JDK 24, G1, 512m-2g",
    },
    "jvm_g1_3g": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": JVM_G1_3G_FLAGS,
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, G1, 3g fixed + AlwaysPreTouch",
    },
    "jvm_parallel_3g": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": JVM_PARALLEL_3G_FLAGS,
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 3g fixed + AlwaysPreTouch",
    },
    "jvm_zgc_2g": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": JVM_ZGC_2G_FLAGS,
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ZGC, 2g fixed",
    },
    "jvm_parallel_2g": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms2g", "-Xmx2g", "-XX:+UseParallelGC"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 2g fixed (no pretouch)",
    },
    "jvm_parallel_3g_nopre": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms3g", "-Xmx3g", "-XX:+UseParallelGC"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 3g fixed (no pretouch)",
    },
    "jvm_parallel_3g_6t": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms3g", "-Xmx3g", "-XX:+UseParallelGC", "-XX:ParallelGCThreads=6", "-XX:+AlwaysPreTouch"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 3g fixed + pretouch, 6 GC threads",
    },
    "jvm_parallel_2g_cls": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms2g", "-Xmx2g", "-XX:+UseParallelGC", "-XX:+UseCountedLoopSafepoints"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 2g, +UseCountedLoopSafepoints",
    },
    "jvm_parallel_3g_cls": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms3g", "-Xmx3g", "-XX:+UseParallelGC", "-XX:+UseCountedLoopSafepoints", "-XX:+AlwaysPreTouch"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 3g + pretouch, +UseCountedLoopSafepoints",
    },
    "jvm_parallel_3g_loop": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms3g", "-Xmx3g", "-XX:+UseParallelGC", "-XX:+UseCountedLoopSafepoints", "-XX:LoopStripMiningIter=1000", "-XX:LoopStripMiningIterShortLoop=100", "-XX:+AlwaysPreTouch"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 3g + pretouch, G1 loop-safepoint settings",
    },
    "jvm_parallel_2g_loop": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms2g", "-Xmx2g", "-XX:+UseParallelGC", "-XX:+UseCountedLoopSafepoints", "-XX:LoopStripMiningIter=1000", "-XX:LoopStripMiningIterShortLoop=100"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, ParallelGC, 2g, G1 loop-safepoint settings",
    },
    "jvm_g1_2g": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms2g", "-Xmx2g", "-XX:+UseG1GC"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, G1, 2g fixed (no pretouch)",
    },
    "jvm_g1_3g_nopre": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms3g", "-Xmx3g", "-XX:+UseG1GC"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, G1, 3g fixed (no pretouch)",
    },
    "jvm_g1_3g_2g_new": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms1g", "-Xmx3g", "-XX:+UseG1GC"],
        "warmup": 5,
        "label": "JVM flags: Kotlin 2.3.21, JDK 24, G1, 1g-3g adaptive",
    },
    # ---- version screen (baseline code/flags; flags can be updated after flag screen) ----
    "jvm_jdk25_base": {
        "tech": "kotlin-jvm",
        "java": JAVA25,
        "jar": BASELINE_JAR,
        "flags": JVM_BASE_FLAGS,
        "warmup": 5,
        "label": "JVM baseline jar on Temurin JDK 25.0.5 LTS, baseline flags",
    },
    "jvm_jdk26_base": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": BASELINE_JAR,
        "flags": JVM_BASE_FLAGS,
        "warmup": 5,
        "label": "JVM baseline jar on OpenJDK 26.0.2.1, baseline flags",
    },
    "jvm_jdk24_kt250_baseflags": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": KT250_JAR,
        "flags": JVM_BASE_FLAGS,
        "warmup": 5,
        "label": "Kotlin 2.5.0 JVM jar on JDK 24, baseline flags",
    },
    "jvm_jdk26_kt250_baseflags": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": KT250_JAR,
        "flags": JVM_BASE_FLAGS,
        "warmup": 5,
        "label": "Kotlin 2.5.0 JVM jar on OpenJDK 26.0.2.1, baseline flags",
    },
    "jvm_jdk26_g1_adapt": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": BASELINE_JAR,
        "flags": ["-Xms1g", "-Xmx3g", "-XX:+UseG1GC"],
        "warmup": 5,
        "label": "JVM flags: JDK 26, Kotlin 2.3.21, G1, 1g-3g adaptive",
    },
    "jvm_jdk26_g1_3g": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": BASELINE_JAR,
        "flags": JVM_G1_3G_FLAGS,
        "warmup": 5,
        "label": "JVM flags: JDK 26, Kotlin 2.3.21, G1, 3g + AlwaysPreTouch",
    },
    "jvm_jdk26_parallel_3g": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": BASELINE_JAR,
        "flags": JVM_PARALLEL_3G_FLAGS,
        "warmup": 5,
        "label": "JVM flags: JDK 26, Kotlin 2.3.21, ParallelGC, 3g + AlwaysPreTouch",
    },
    "jvm_jdk26_zgc_2g": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": BASELINE_JAR,
        "flags": JVM_ZGC_2G_FLAGS,
        "warmup": 5,
        "label": "JVM flags: JDK 26, Kotlin 2.3.21, ZGC, 2g fixed",
    },
    "jvm_jdk26_kt250_parallel_3g": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": KT250_JAR,
        "flags": JVM_PARALLEL_3G_FLAGS,
        "warmup": 5,
        "label": "Kotlin 2.5.0 JVM on JDK 26, ParallelGC, 3g + AlwaysPreTouch",
    },
    "jvm_jdk26_kt250_g1_3g": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": KT250_JAR,
        "flags": JVM_G1_3G_FLAGS,
        "warmup": 5,
        "label": "Kotlin 2.5.0 JVM on JDK 26, G1, 3g + AlwaysPreTouch",
    },
    # ---- final tuning profiles ----
    "jvm_flags_g1": {
        "tech": "kotlin-jvm",
        "java": JAVA24,
        "jar": BASELINE_JAR,
        "flags": ["-Xms1g", "-Xmx3g", "-XX:+UseG1GC"],
        "warmup": 5,
        "label": "JVM flags only: Kotlin 2.3.21, JDK 24, G1, 1g-3g adaptive",
    },
    "jvm_balanced": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": KT250_JAR,
        "flags": JVM_BASE_FLAGS,
        "warmup": 5,
        "label": "Modern balanced: Kotlin 2.5.0, JDK 26, G1, 512m-2g",
    },
    "jvm_throughput": {
        "tech": "kotlin-jvm",
        "java": JAVA26,
        "jar": KT250_JAR,
        "flags": JVM_PARALLEL_3G_FLAGS,
        "warmup": 5,
        "label": "Modern throughput: Kotlin 2.5.0, JDK 26, ParallelGC, 3g fixed + AlwaysPreTouch",
    },
    # ---- Kotlin/Native and Rust references ----
    "kn_base": {
        "tech": "kotlin-native",
        "bin": KN_2321_EXE,
        "warmup": 3,
        "label": "Kotlin/Native baseline 2.3.21, -opt",
    },
    "kn_250": {
        "tech": "kotlin-native",
        "bin": KN_250_EXE,
        "warmup": 3,
        "label": "Kotlin/Native 2.5.0, -opt",
    },
    "rust_base": {
        "tech": "rust",
        "bin": RUST_EXE,
        "warmup": 3,
        "label": "Rust 1.100.1 baseline release + fat LTO",
    },
}


def add_profile(name: str, **kwargs) -> None:
    PROFILES[name] = kwargs


def command_for(profile_name: str, case: str, iters: int = 1, startup: bool = False) -> list[str]:
    p = PROFILES[profile_name]
    tech = p["tech"]
    if tech == "kotlin-jvm":
        cmd = [str(p["java"])]
        if startup:
            cmd += ["-jar", str(p["jar"]), case]
        else:
            cmd += [*p["flags"], "-jar", str(p["jar"]), case, "--warmup", str(p.get("warmup", 5)), "--iters", str(iters)]
        return cmd
    if tech in ("kotlin-native", "rust"):
        cmd = [str(p["bin"]), case]
        if not startup:
            cmd += ["--warmup", str(p.get("warmup", 3)), "--iters", str(iters)]
        return cmd
    raise ValueError(tech)


def env_for_build() -> dict:
    env = os.environ.copy()
    env["KONAN_DATA_DIR"] = str(KONAN_250_DATA)
    env["JAVA_HOME"] = str(JDK24_HOME)
    return env


def ensure_dirs() -> None:
    for d in (TUNE_DIR, TUNE_RAW, TUNE_WORK, TUNE_BUILDS, BASELINE_DIR):
        d.mkdir(parents=True, exist_ok=True)
