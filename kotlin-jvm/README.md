# Kotlin/JVM Implementation

- Source: `src/Main.kt` (Kotlin 2.3.21, JVM target 24)
- Built artifact: `build/bench-jvm.jar` (Fat JAR with `kotlin-stdlib-2.3.21`) + `build/bench-jvm-thin.jar`
- Compiler: direct `K2JVMCompiler` from the locally cached `kotlin-compiler-embeddable-2.3.21.jar`
  (see `scripts/common.py` / `scripts/build_all.py`), no Gradle and no downloads.
- Runtime flags for steady and cold JVM measurements: `-Xms512m -Xmx2g -XX:+UseG1GC`.
- Startup measurement uses plain `java -jar build/bench-jvm.jar startup` without tuning flags.
- Threads: `Thread`, `ReentrantLock`/`Condition`, `AtomicLong`.
- GC/allocation instrumentation fields emitted for JVM only:
  `jvm_alloc_bytes` (current thread allocated bytes during measured invocation),
  `jvm_gc_count_delta`, `jvm_gc_time_ms_delta` (GC MXBean delta during measured invocation),
  plus cumulative counters.

Manual invocation:

```bash
java -Xms512m -Xmx2g -XX:+UseG1GC -jar build/bench-jvm.jar fib --warmup 5 --iters 1
java -jar build/bench-jvm.jar startup
```
