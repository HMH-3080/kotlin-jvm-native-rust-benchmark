use std::env;
use std::hint::black_box;
use std::io::{self, Write};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Condvar, Mutex};
use std::thread;
use std::time::Instant;

// ---------------------------------------------------------------------------
// Shared benchmark parameters. These MUST stay identical in Kotlin/JVM,
// Kotlin/Native and Rust implementations.
// ---------------------------------------------------------------------------
const FIB_N: u32 = 40;
const PRIMES_LIMIT: usize = 30_000_000;
const MATMUL_N: usize = 1024;
const SORT_N: usize = 2_000_000;
const HASH_SIZE: usize = 32 * 1024 * 1024;
const HASH_PASSES: usize = 8;
const ALLOC_N: usize = 10_000_000;
const COLLECTION_N: usize = 10_000_000;
const ARRAY_N: usize = 16_000_000;
const GRAPH_DEPTH: u32 = 20;
const RETENTION_CHUNKS: usize = 48;
const RETENTION_CHUNK_SIZE: usize = 2 * 1024 * 1024;
const GC_ROUNDS: usize = 24;
const GC_PER_ROUND: usize = 1_000_000;
const PARALLEL_TASKS: usize = 24;
const PARALLEL_FIB_N: u32 = 34;
const PC_CAPACITY: usize = 1024;
const PC_PRODUCERS: usize = 4;
const PC_CONSUMERS: usize = 4;
const PC_ITEMS_PER_PRODUCER: usize = 50_000;
const SHARED_WORKERS: usize = 6;
const SHARED_INCREMENTS_PER_WORKER: usize = 2_000_000;
const STARTUP_FIB_N: u32 = 27;

const WORKER_COUNTS: [usize; 5] = [1, 2, 4, 6, 8];

// ---------------------------------------------------------------------------
// Optional counting allocator (only compiled with --features alloc-stats).
// The main benchmark binary uses the standard System allocator untouched.
// ---------------------------------------------------------------------------
#[cfg(feature = "alloc-stats")]
mod counting_alloc {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicUsize, Ordering};

    pub static ALLOC_BYTES_TOTAL: AtomicUsize = AtomicUsize::new(0);
    pub static DEALLOC_BYTES_TOTAL: AtomicUsize = AtomicUsize::new(0);
    pub static ALLOC_COUNT_TOTAL: AtomicUsize = AtomicUsize::new(0);
    pub static DEALLOC_COUNT_TOTAL: AtomicUsize = AtomicUsize::new(0);
    pub static REALLOC_COUNT_TOTAL: AtomicUsize = AtomicUsize::new(0);
    pub static LIVE_BYTES: AtomicUsize = AtomicUsize::new(0);
    pub static PEAK_LIVE_BYTES: AtomicUsize = AtomicUsize::new(0);

    pub struct CountingAlloc;

    #[inline]
    fn record_alloc(size: usize) {
        ALLOC_BYTES_TOTAL.fetch_add(size, Ordering::Relaxed);
        ALLOC_COUNT_TOTAL.fetch_add(1, Ordering::Relaxed);
        let live = LIVE_BYTES.fetch_add(size, Ordering::Relaxed) + size;
        PEAK_LIVE_BYTES.fetch_max(live, Ordering::Relaxed);
    }

    #[inline]
    fn record_dealloc(size: usize) {
        DEALLOC_BYTES_TOTAL.fetch_add(size, Ordering::Relaxed);
        DEALLOC_COUNT_TOTAL.fetch_add(1, Ordering::Relaxed);
        LIVE_BYTES.fetch_sub(size, Ordering::Relaxed);
    }

    unsafe impl GlobalAlloc for CountingAlloc {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            let p = unsafe { System.alloc(layout) };
            if !p.is_null() {
                record_alloc(layout.size());
            }
            p
        }

        unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
            let p = unsafe { System.alloc_zeroed(layout) };
            if !p.is_null() {
                record_alloc(layout.size());
            }
            p
        }

        unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
            unsafe { System.dealloc(ptr, layout) };
            record_dealloc(layout.size());
        }

        unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
            let p = unsafe { System.realloc(ptr, layout, new_size) };
            if !p.is_null() {
                REALLOC_COUNT_TOTAL.fetch_add(1, Ordering::Relaxed);
                let old = layout.size();
                // Count realloc traffic as one old block freed + one new block allocated.
                ALLOC_BYTES_TOTAL.fetch_add(new_size, Ordering::Relaxed);
                DEALLOC_BYTES_TOTAL.fetch_add(old, Ordering::Relaxed);
                if new_size >= old {
                    let live = LIVE_BYTES.fetch_add(new_size - old, Ordering::Relaxed) + (new_size - old);
                    PEAK_LIVE_BYTES.fetch_max(live, Ordering::Relaxed);
                } else {
                    LIVE_BYTES.fetch_sub(old - new_size, Ordering::Relaxed);
                }
            }
            p
        }
    }

    pub struct AllocSnapshot {
        pub alloc_bytes: usize,
        pub dealloc_bytes: usize,
        pub alloc_count: usize,
        pub dealloc_count: usize,
        pub realloc_count: usize,
        pub live_bytes: usize,
        pub peak_live_bytes: usize,
    }

    pub fn snapshot() -> AllocSnapshot {
        AllocSnapshot {
            alloc_bytes: ALLOC_BYTES_TOTAL.load(Ordering::Relaxed),
            dealloc_bytes: DEALLOC_BYTES_TOTAL.load(Ordering::Relaxed),
            alloc_count: ALLOC_COUNT_TOTAL.load(Ordering::Relaxed),
            dealloc_count: DEALLOC_COUNT_TOTAL.load(Ordering::Relaxed),
            realloc_count: REALLOC_COUNT_TOTAL.load(Ordering::Relaxed),
            live_bytes: LIVE_BYTES.load(Ordering::Relaxed),
            peak_live_bytes: PEAK_LIVE_BYTES.load(Ordering::Relaxed),
        }
    }

    pub fn extra_fields(before: &AllocSnapshot) -> String {
        let now = snapshot();
        format!(
            ",\"rust_alloc_bytes\":{},\"rust_dealloc_bytes\":{},\"rust_alloc_count\":{},\"rust_dealloc_count\":{},\"rust_realloc_count\":{},\"rust_peak_live_bytes\":{},\"rust_live_bytes_end\":{}",
            now.alloc_bytes.saturating_sub(before.alloc_bytes),
            now.dealloc_bytes.saturating_sub(before.dealloc_bytes),
            now.alloc_count.saturating_sub(before.alloc_count),
            now.dealloc_count.saturating_sub(before.dealloc_count),
            now.realloc_count.saturating_sub(before.realloc_count),
            now.peak_live_bytes,
            now.live_bytes
        )
    }
}

#[cfg(feature = "alloc-stats")]
#[global_allocator]
static GLOBAL_ALLOC: counting_alloc::CountingAlloc = counting_alloc::CountingAlloc;

// ---------------------------------------------------------------------------
// CPU benchmarks
// ---------------------------------------------------------------------------

#[inline(never)]
fn fib(n: u32) -> i64 {
    if n < 2 {
        n as i64
    } else {
        fib(n - 1) + fib(n - 2)
    }
}

fn bench_fib() -> String {
    fib(FIB_N).to_string()
}

fn bench_primes() -> String {
    let limit = PRIMES_LIMIT;
    let mut composite = vec![1u8; limit + 1];
    composite[0] = 0;
    composite[1] = 0;
    let mut p = 2usize;
    while p * p <= limit {
        if composite[p] != 0 {
            let mut m = p * p;
            while m <= limit {
                composite[m] = 0;
                m += p;
            }
        }
        p += 1;
    }
    let mut count = 0i64;
    let mut sum = 0i64;
    for (i, &flag) in composite.iter().enumerate().skip(2) {
        if flag != 0 {
            count += 1;
            sum += i as i64;
        }
    }
    format!("{}:{}:{}", count, sum, limit)
}

fn bench_matmul() -> String {
    let n = MATMUL_N;
    let mut a = vec![0i32; n * n];
    let mut b = vec![0i32; n * n];
    for i in 0..n {
        for k in 0..n {
            a[i * n + k] = ((i * 31 + k * 17 + 3) % 97) as i32 - 48;
            b[i * n + k] = ((i * 13 + k * 7 + 5) % 89) as i32 - 44;
        }
    }
    let mut c = vec![0i32; n * n];
    for i in 0..n {
        let row_a = i * n;
        let row_c = i * n;
        for k in 0..n {
            let aik = a[row_a + k];
            let row_b = k * n;
            for j in 0..n {
                let idx = row_c + j;
                c[idx] = c[idx].wrapping_add(aik.wrapping_mul(b[row_b + j]));
            }
        }
    }
    let mut sum = 0i64;
    for &v in &c {
        sum += v as i64;
    }
    sum.to_string()
}

fn quicksort(a: &mut [i32]) {
    let n = a.len();
    if n < 2 {
        return;
    }
    let mut stack = [0isize; 128];
    let mut top = 0usize;
    stack[top] = 0;
    top += 1;
    stack[top] = (n - 1) as isize;
    top += 1;

    while top > 0 {
        top -= 1;
        let hi = stack[top];
        top -= 1;
        let mut lo = stack[top];

        while hi - lo > 16 {
            let mid = ((lo + hi) / 2) as usize;
            let lo_u = lo as usize;
            let hi_u = hi as usize;
            if a[mid] < a[lo_u] {
                a.swap(mid, lo_u);
            }
            if a[hi_u] < a[lo_u] {
                a.swap(hi_u, lo_u);
            }
            if a[hi_u] < a[mid] {
                a.swap(hi_u, mid);
            }
            let pivot = a[mid];
            let mut i = lo;
            let mut j = hi;
            while i <= j {
                while a[i as usize] < pivot {
                    i += 1;
                }
                while a[j as usize] > pivot {
                    j -= 1;
                }
                if i <= j {
                    a.swap(i as usize, j as usize);
                    i += 1;
                    j -= 1;
                }
            }
            if j > lo {
                stack[top] = lo;
                top += 1;
                stack[top] = j;
                top += 1;
            }
            lo = i;
        }

        if lo < hi {
            let mut i = lo + 1;
            while i <= hi {
                let value = a[i as usize];
                let mut j = i - 1;
                while j >= lo && a[j as usize] > value {
                    a[(j + 1) as usize] = a[j as usize];
                    j -= 1;
                }
                a[(j + 1) as usize] = value;
                i += 1;
            }
        }
    }
}

fn bench_sort() -> String {
    let n = SORT_N;
    let mut state: u32 = 0x1234_5678;
    let mut a = vec![0i32; n];
    for slot in a.iter_mut() {
        state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        *slot = (state >> 1) as i32;
    }
    quicksort(&mut a);
    let mut h: i64 = 1_125_899_906_842_597;
    for &v in &a {
        h = h.wrapping_mul(31).wrapping_add(v as i64);
    }
    h.to_string()
}

fn make_hash_input() -> Vec<u8> {
    let mut state: u32 = 0x9e37_79b9;
    let mut buf = vec![0u8; HASH_SIZE];
    for b in buf.iter_mut() {
        state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        *b = (state >> 24) as u8;
    }
    buf
}

fn bench_hash(buf: &[u8]) -> String {
    let mut h: u64 = 14_695_981_039_346_656_037;
    for _ in 0..HASH_PASSES {
        for &b in buf {
            h ^= b as u64;
            h = h.wrapping_mul(1_099_511_628_211);
        }
    }
    format!("{:016x}", h)
}

// ---------------------------------------------------------------------------
// Memory benchmarks
// ---------------------------------------------------------------------------

#[derive(Clone, Copy)]
struct Point {
    x: i64,
    y: i64,
}

fn bench_alloc_objects() -> String {
    let n = ALLOC_N;
    let mut points = Vec::with_capacity(n);
    for i in 0..n {
        let x = i as i64;
        points.push(Point { x, y: x * 3 + 1 });
    }
    let mut h: i64 = 1_125_899_906_842_597;
    for p in &points {
        h = h.wrapping_mul(31).wrapping_add(p.x).wrapping_add(p.y);
    }
    h.to_string()
}

fn bench_collections() -> String {
    let n = COLLECTION_N;
    let mut v: Vec<u64> = Vec::with_capacity(n);
    for i in 0..n {
        v.push(i as u64);
    }
    let mut sum: u64 = 0;
    for &x in &v {
        sum = sum.wrapping_add(x);
    }
    sum.to_string()
}

fn bench_array_primitive() -> String {
    let n = ARRAY_N;
    let mut a = vec![0i64; n];
    for (i, slot) in a.iter_mut().enumerate() {
        *slot = ((i as i64).wrapping_mul(1_103_515_245).wrapping_add(12_345)) & 0x7fff_ffff;
    }
    let mut sum: i64 = 0;
    for &x in &a {
        sum = sum.wrapping_add(x);
    }
    sum.to_string()
}

struct Node {
    value: i64,
    left: Option<Box<Node>>,
    right: Option<Box<Node>>,
}

fn build_tree(depth: u32, next: &mut i64) -> Box<Node> {
    let value = *next;
    *next += 1;
    if depth == 0 {
        Box::new(Node { value, left: None, right: None })
    } else {
        let left = build_tree(depth - 1, next);
        let right = build_tree(depth - 1, next);
        Box::new(Node { value, left: Some(left), right: Some(right) })
    }
}

fn sum_tree(node: &Node) -> i64 {
    let mut sum = node.value;
    if let Some(left) = &node.left {
        sum = sum.wrapping_add(sum_tree(left));
    }
    if let Some(right) = &node.right {
        sum = sum.wrapping_add(sum_tree(right));
    }
    sum
}

fn bench_object_graph() -> String {
    let mut next = 0i64;
    let root = build_tree(GRAPH_DEPTH, &mut next);
    sum_tree(&root).to_string()
}

fn bench_retention() -> String {
    let mut chunks: Vec<Vec<u8>> = Vec::with_capacity(RETENTION_CHUNKS);
    for c in 0..RETENTION_CHUNKS {
        let base = (c * 37 + 11) as u32;
        let mut b = vec![0u8; RETENTION_CHUNK_SIZE];
        for (j, slot) in b.iter_mut().enumerate() {
            *slot = (base + (j as u32) * 13) as u8;
        }
        chunks.push(b);
    }
    let mut sum: u64 = 0;
    for b in &chunks {
        for &x in b {
            sum = sum.wrapping_add(x as u64);
        }
    }
    sum.to_string()
}

fn bench_gc_stress() -> String {
    let mut h: i64 = 1_125_899_906_842_597;
    for round in 0..GC_ROUNDS {
        let mut points = Vec::with_capacity(GC_PER_ROUND);
        let base = (round * GC_PER_ROUND) as i64;
        for i in 0..GC_PER_ROUND {
            let x = base + i as i64;
            points.push(Point { x, y: x * 3 + 1 });
        }
        for p in &points {
            h = h.wrapping_mul(31).wrapping_add(p.x ^ p.y);
        }
    }
    h.to_string()
}

// ---------------------------------------------------------------------------
// Concurrency benchmarks
// ---------------------------------------------------------------------------

fn bench_parallel_cpu(workers: usize) -> String {
    let total: i64 = thread::scope(|s| {
        let mut handles = Vec::with_capacity(workers);
        for w in 0..workers {
            handles.push(s.spawn(move || {
                let mut acc: i64 = 0;
                let mut task = w;
                while task < PARALLEL_TASKS {
                    let n = PARALLEL_FIB_N + (task & 1) as u32;
                    acc = acc.wrapping_add(fib(n));
                    task += workers;
                }
                acc
            }));
        }
        let mut total: i64 = 0;
        for h in handles {
            total = total.wrapping_add(h.join().unwrap());
        }
        total
    });
    total.to_string()
}

struct QueueState {
    buf: Vec<i64>,
    head: usize,
    tail: usize,
    count: usize,
    produced: usize,
    consumed: usize,
    sum: i64,
    producers_done: usize,
}

struct BoundedQueue {
    state: Mutex<QueueState>,
    not_empty: Condvar,
    not_full: Condvar,
}

fn bench_producer_consumer() -> String {
    let queue = BoundedQueue {
        state: Mutex::new(QueueState {
            buf: vec![0i64; PC_CAPACITY],
            head: 0,
            tail: 0,
            count: 0,
            produced: 0,
            consumed: 0,
            sum: 0,
            producers_done: 0,
        }),
        not_empty: Condvar::new(),
        not_full: Condvar::new(),
    };

    thread::scope(|s| {
        let q = &queue;
        let mut handles = Vec::with_capacity(PC_PRODUCERS + PC_CONSUMERS);

        for p in 0..PC_PRODUCERS {
            handles.push(s.spawn(move || {
                let base = (p * PC_ITEMS_PER_PRODUCER) as i64;
                for i in 0..PC_ITEMS_PER_PRODUCER {
                    let value = base + i as i64;
                    let mut st = q.state.lock().unwrap();
                    while st.count == PC_CAPACITY {
                        st = q.not_full.wait(st).unwrap();
                    }
                    let tail = st.tail;
                    st.buf[tail] = value;
                    st.tail = (tail + 1) % PC_CAPACITY;
                    st.count += 1;
                    st.produced += 1;
                    q.not_empty.notify_one();
                }
                let mut st = q.state.lock().unwrap();
                st.producers_done += 1;
                q.not_empty.notify_all();
            }));
        }

        for _ in 0..PC_CONSUMERS {
            handles.push(s.spawn(move || loop {
                let mut st = q.state.lock().unwrap();
                while st.count == 0 && st.producers_done < PC_PRODUCERS {
                    st = q.not_empty.wait(st).unwrap();
                }
                if st.count == 0 && st.producers_done == PC_PRODUCERS {
                    break;
                }
                let v = st.buf[st.head];
                st.head = (st.head + 1) % PC_CAPACITY;
                st.count -= 1;
                st.consumed += 1;
                st.sum = st.sum.wrapping_add(v);
                q.not_full.notify_one();
            }));
        }

        for h in handles {
            h.join().unwrap();
        }
    });

    let st = queue.state.lock().unwrap();
    format!("{}:{}", st.sum, st.consumed)
}

fn bench_shared_workload() -> String {
    let counter = AtomicU64::new(0);
    thread::scope(|s| {
        for _ in 0..SHARED_WORKERS {
            s.spawn(|| {
                for _ in 0..SHARED_INCREMENTS_PER_WORKER {
                    counter.fetch_add(1, Ordering::SeqCst);
                }
            });
        }
    });
    counter.load(Ordering::SeqCst).to_string()
}

// ---------------------------------------------------------------------------
// Harness
// ---------------------------------------------------------------------------

fn run_case(case: &str, hash_input: &[u8]) -> String {
    match case {
        "fib" => bench_fib(),
        "primes" => bench_primes(),
        "matmul" => bench_matmul(),
        "sort" => bench_sort(),
        "hash" => bench_hash(hash_input),
        "alloc_objects" => bench_alloc_objects(),
        "collections" => bench_collections(),
        "array_primitive" => bench_array_primitive(),
        "object_graph" => bench_object_graph(),
        "retention" => bench_retention(),
        "gc_stress" => bench_gc_stress(),
        "parallel_cpu_w1" => bench_parallel_cpu(WORKER_COUNTS[0]),
        "parallel_cpu_w2" => bench_parallel_cpu(WORKER_COUNTS[1]),
        "parallel_cpu_w4" => bench_parallel_cpu(WORKER_COUNTS[2]),
        "parallel_cpu_w6" => bench_parallel_cpu(WORKER_COUNTS[3]),
        "parallel_cpu_w8" => bench_parallel_cpu(WORKER_COUNTS[4]),
        "producer_consumer" => bench_producer_consumer(),
        "shared_workload" => bench_shared_workload(),
        other => {
            eprintln!("unknown benchmark case: {}", other);
            std::process::exit(2);
        }
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: bench-rust <case|startup> [--warmup N] [--iters M]");
        std::process::exit(2);
    }
    let case = &args[1];

    if case == "startup" {
        let result = fib(STARTUP_FIB_N);
        println!("READY {}", result);
        io::stdout().flush().unwrap();
        return;
    }

    let mut warmup: u32 = 3;
    let mut iters: u32 = 1;
    let mut i = 2;
    while i < args.len() {
        match args[i].as_str() {
            "--warmup" => {
                i += 1;
                warmup = args.get(i).and_then(|s| s.parse().ok()).unwrap_or_else(|| {
                    eprintln!("invalid --warmup value");
                    std::process::exit(2);
                });
            }
            "--iters" => {
                i += 1;
                iters = args.get(i).and_then(|s| s.parse().ok()).unwrap_or_else(|| {
                    eprintln!("invalid --iters value");
                    std::process::exit(2);
                });
            }
            other => {
                eprintln!("unknown argument: {}", other);
                std::process::exit(2);
            }
        }
        i += 1;
    }

    // Pre-generate the hash input outside the measured region, identically in all languages.
    let hash_input: Vec<u8> = if case == "hash" { make_hash_input() } else { Vec::new() };

    for _ in 0..warmup {
        let cs = run_case(case, &hash_input);
        black_box(cs);
    }

    for iteration in 0..iters {
        #[cfg(feature = "alloc-stats")]
        let before = counting_alloc::snapshot();
        let start = Instant::now();
        let checksum = run_case(case, &hash_input);
        let elapsed_ns = start.elapsed().as_nanos() as u64;

        #[cfg(feature = "alloc-stats")]
        let extra = counting_alloc::extra_fields(&before);
        #[cfg(not(feature = "alloc-stats"))]
        let extra = String::new();

        println!(
            "{{\"case\":\"{}\",\"iteration\":{},\"elapsed_ns\":{},\"checksum\":\"{}\"{}}}",
            case, iteration, elapsed_ns, checksum, extra
        );
        io::stdout().flush().unwrap();
    }
}
