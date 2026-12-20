# Rust Implementation

- Source: `src/main.rs`, edition 2024, rustc 1.100.1
- Dependencies: **none** (standard library only; `Cargo.toml` has no `[dependencies]`).
- Release profile: `opt-level = 3`, `lto = "fat"`, `codegen-units = 1`, `panic = "abort"`.
- Offline enforced by `.cargo/config.toml` (`[net] offline = true`), plus `cargo build --offline`.
- Primary binary: `target/release/bench-rust` (standard System allocator, no counting overhead).
- Analysis binary: `target-alloc/release/bench-rust` built with `--features alloc-stats`; installs a
  counting `GlobalAlloc` (atomic counters for allocation/deallocation bytes, call counts, realloc count,
  live and peak live bytes). Used only for the separate GC/allocation analysis.
- Concurrency: `std::thread::scope`, `Mutex`/`Condvar` bounded queue, `AtomicU64` with `SeqCst` ordering.

Manual invocation:

```bash
target/release/bench-rust fib --warmup 3 --iters 1
target/release/bench-rust startup
```
