# Kotlin/Native Implementation

- Source: `src/Main.kt` (Kotlin/Native 2.3.21, target `linux_x64`)
- Built artifact: `build/bench-kotlin-native.kexe` from
  `kotlinc-native -opt -produce program -o build/bench-kotlin-native src/Main.kt`
- GC/allocator: defaults of the 2.3.21 distribution: Parallel Mark & Concurrent Sweep GC and default
  allocator (no flags overriding them in the primary benchmark binary).
- Concurrency: POSIX `pthread_create`/`pthread_join`, `pthread_mutex_t`/`pthread_cond_t` on native
  memory, and `kotlin.concurrent.AtomicLong` under the new Kotlin/Native memory manager (no freezing).
  Shared Kotlin objects are protected by the pthread mutex.
- GC analysis binary: `build/bench-kotlin-native-gclog.kexe`, built with
  `-Xruntime-logs=gc=info`; runtime GC logs are written to stdout and parsed by `scripts/gc_analysis.py`.
  This binary is used only for the separate GC analysis, never for main performance numbers.

Manual invocation:

```bash
build/bench-kotlin-native.kexe fib --warmup 3 --iters 1
build/bench-kotlin-native.kexe startup
```
