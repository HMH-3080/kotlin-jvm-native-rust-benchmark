# Environment Inventory

This document records the environment in which the benchmark was executed. The full machine-readable
inventory is stored in [`results/environment.json`](../results/environment.json) and can be regenerated
without modifying the system by running `scripts/env_inventory.sh`.

## 1. System and Hardware

| Item | Value |
|---|---|
| Distribution | Omarchy 4.0.4 (Arch-based) |
| Kernel | Linux `7.2.3-arch1-3`, `x86_64` |
| CPU | AMD Ryzen 5 4600G with Radeon Graphics |
| Cores / threads | 6 physical cores, 12 threads (SMT), CPUs 0–11 online |
| Frequency | Up to 4309.38 MHz; CPU governor: `performance` |
| Memory | 14,529,937,408 bytes ≈ 13.53 GiB |
| Swap | 27 GiB |
| Disk | `/home` on `/dev/mapper/root`: 253.9 GB total, ≈ 30.1 GiB available at inventory time (87% used) |
| Transparent Huge Pages | `[always] madvise never` |
| Load average at inventory | 0.53 / 1.09 / 1.50 |
| Background workload | Hyprland desktop session, Brave, OpenCode, two Java processes (~1.5 GB and ~0.75 GB RSS), Hermes, Quickshell, and other desktop services |

> All measurements were taken on a single desktop machine running a real desktop session and background
> processes. The results do not represent all hardware. System `loadavg` and `MemAvailable` were
> recorded with every raw sample in `results/raw/*.jsonl`, and start/end snapshots are stored in
> `results/system_state.json`.

## 2. Tools and Versions Actually Used

| Tool | Version used | Path / local source |
|---|---|---|
| Java / javac | Corretto `24.0.2` (build 24.0.2+12-FR) | `/home/hmh/.local/share/mise/installs/java/corretto-24.0.2.12.1/bin/` |
| Kotlin/JVM compiler | Kotlin `2.3.21` | `kotlin-compiler-embeddable-2.3.21.jar` from the local Gradle cache (`~/.gradle/caches/modules-2/files-2.1/org.jetbrains.kotlin/...`) |
| Kotlin/JVM stdlib | Kotlin `2.3.21` | `kotlin-stdlib-2.3.21.jar` from the local Gradle cache |
| Kotlin/Native compiler | `kotlinc-native 2.3.21 (JRE 24.0.2+12-FR)` | `~/.konan/kotlin-native-prebuilt-linux-x86_64-2.3.21/bin/kotlinc-native` |
| Kotlin/Native target | `linux_x64` | Locally installed platform klibs |
| Gradle | Not used for building | Local distributions available: `8.14.3`, `8.14.4`, `9.8.1`, `9.9.1` under `~/.gradle/wrapper/dists` |
| Rust compiler | `rustc 1.100.1 (20ddd0171 2026-11-25)` | `~/.cargo/bin/rustc` → rustup |
| Cargo | `cargo 1.100.1 (3acc79c0c 2026-11-05)` | `~/.cargo/bin/cargo` |
| Rust LLVM | LLVM `23.1.5` | Bundled with rustc |
| GCC / G++ | `16.2.1 20260810` | `/usr/bin/gcc` |
| Clang | `22.1.8` | `/usr/bin/clang` |
| System LLVM | `22.1.8` | `/usr/bin/llvm-config` |
| CMake | `4.4.4` | mise (`~/.local/share/mise/installs/cmake/...`) |
| GNU Make / binutils | Available | `/usr/bin/make`, GNU ld `2.47` |
| lld | Not installed | Not used |
| perf | Not installed | `perf_event_paranoid=2`; not used |
| `/usr/bin/time` | Not installed | Per-process accounting was collected with Python `os.wait4` / `rusage` |
| Python | `3.14.7` | `/usr/bin/python3` |
| Utilities | `taskset`, `jq`, `ldd`, `strip` | Available; nothing was installed |

## 3. Other JVM Installations Present (Not Used)

- Temurin `25.0.5+8-LTS` (`~/.local/share/mise/installs/java/25.0.5+8.0.LTS`)
- OpenJDK `26.0.2.1` (`/usr/lib/jvm/java-26-openjdk`)
- JetBrains Runtime `25.0.4.1` and Corretto `24.0.2` under `~/.jdks`
- IntelliJ IDEA 2026.2 bundles `kotlinc-jvm 2.3.20`; the `kotlinc` launcher is not on `PATH`

Corretto 24.0.2 was selected because it is the active `JAVA_HOME` and because the Kotlin/Native 2.3.21
compiler itself runs on JRE 24.0.2. The same semantic Kotlin version (`2.3.21`) is used for both the
JVM and Native implementations.

## 4. Caches and Prior Projects

| Location | Size / observation |
|---|---|
| `~/.gradle` | ≈ 12.24 GB (Kotlin compiler and plugin artifacts across several versions) |
| `~/.konan` | ≈ 4.62 GB (2.3.21 prebuilt ≈ 709 MB, dependencies ≈ 3.8 GB) |
| `~/.kotlin` | ≈ 94 MB |
| `~/.cargo` | ≈ 635 MB (1,239 crate archives, 262 extracted source crates) |
| `~/.rustup` | ≈ 4.39 GB; toolchains: `1.98.1`, `1.99.1`, `1.100.1` (default), `stable` |
| SDKMAN | Not present |
| asdf | Not present |
| Mise | Present; manages Java, CMake, and other tools |
| Prior projects | Unrelated Gradle and Rust projects exist under `~/IdeaProjects` and `~/Documents/Default Project` |

The pre-existing project in `Default Project` (the Qiwam application) has unrelated user modifications
(`electron/main.cjs` modified, one untracked HTML file). None of those files were touched. The benchmark
is an independent project in `kotlin-runtime-benchmark/`. No code was reused from prior projects; only
the existing local caches were used.

## 5. Rules Observed

- No system, package, SDK, or tool installation or upgrade was performed.
- No existing tool version was changed and no cache was deleted.
- Environment variables were not modified persistently; any overrides were scoped to a single build process.
- Docker was not used.
- All build paths are offline: the Kotlin/JVM compiler is invoked directly from a cached JAR, Kotlin/Native
  uses the local prebuilt distribution, and Cargo runs with `--offline` and has no external dependencies.
- Optional tools that were unavailable (`perf`, `/usr/bin/time`, `lld`) were documented and bypassed.
