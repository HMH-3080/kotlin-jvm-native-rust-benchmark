import java.lang.management.ManagementFactory
import java.util.ArrayList
import java.util.concurrent.atomic.AtomicLong
import java.util.concurrent.locks.ReentrantLock
import kotlin.system.exitProcess

// ---------------------------------------------------------------------------
// Shared benchmark parameters. These MUST stay identical in Kotlin/JVM,
// Kotlin/Native and Rust implementations.
// ---------------------------------------------------------------------------
const val FIB_N = 40
const val PRIMES_LIMIT = 30_000_000
const val MATMUL_N = 1024
const val SORT_N = 2_000_000
const val HASH_SIZE = 32 * 1024 * 1024
const val HASH_PASSES = 8
const val ALLOC_N = 10_000_000
const val COLLECTION_N = 10_000_000
const val ARRAY_N = 16_000_000
const val GRAPH_DEPTH = 20
const val RETENTION_CHUNKS = 48
const val RETENTION_CHUNK_SIZE = 2 * 1024 * 1024
const val GC_ROUNDS = 24
const val GC_PER_ROUND = 1_000_000
const val PARALLEL_TASKS = 24
const val PARALLEL_FIB_N = 34
const val PC_CAPACITY = 1024
const val PC_PRODUCERS = 4
const val PC_CONSUMERS = 4
const val PC_ITEMS_PER_PRODUCER = 50_000
const val SHARED_WORKERS = 6
const val SHARED_INCREMENTS_PER_WORKER = 2_000_000
const val STARTUP_FIB_N = 27

val WORKER_COUNTS = intArrayOf(1, 2, 4, 6, 8)

// ---------------------------------------------------------------------------
// CPU benchmarks
// ---------------------------------------------------------------------------
fun fib(n: Int): Long = if (n < 2) n.toLong() else fib(n - 1) + fib(n - 2)

fun benchFib(): String = fib(FIB_N).toString()

fun benchPrimes(): String {
    val limit = PRIMES_LIMIT
    val composite = ByteArray(limit + 1) { 1 }
    composite[0] = 0
    composite[1] = 0
    var p = 2
    while (p * p <= limit) {
        if (composite[p].toInt() != 0) {
            var m = p * p
            while (m <= limit) {
                composite[m] = 0
                m += p
            }
        }
        p++
    }
    var count = 0L
    var sum = 0L
    for (i in 2..limit) {
        if (composite[i].toInt() != 0) {
            count++
            sum += i.toLong()
        }
    }
    return "$count:$sum:$limit"
}

fun benchMatmul(): String {
    val n = MATMUL_N
    val a = IntArray(n * n)
    val b = IntArray(n * n)
    for (i in 0 until n) {
        for (k in 0 until n) {
            a[i * n + k] = ((i * 31 + k * 17 + 3) % 97) - 48
            b[i * n + k] = ((i * 13 + k * 7 + 5) % 89) - 44
        }
    }
    val c = IntArray(n * n)
    for (i in 0 until n) {
        val rowA = i * n
        val rowC = i * n
        for (k in 0 until n) {
            val aik = a[rowA + k]
            val rowB = k * n
            for (j in 0 until n) {
                val idx = rowC + j
                c[idx] = c[idx] + aik * b[rowB + j]
            }
        }
    }
    var sum = 0L
    for (v in c) sum += v.toLong()
    return sum.toString()
}

fun swapInts(a: IntArray, i: Int, j: Int) {
    val t = a[i]
    a[i] = a[j]
    a[j] = t
}

fun quicksort(a: IntArray) {
    val n = a.size
    if (n < 2) return
    val stack = IntArray(128)
    var top = 0
    stack[top++] = 0
    stack[top++] = n - 1
    while (top > 0) {
        var hi = stack[--top]
        var lo = stack[--top]
        while (hi - lo > 16) {
            val mid = (lo + hi) ushr 1
            if (a[mid] < a[lo]) swapInts(a, mid, lo)
            if (a[hi] < a[lo]) swapInts(a, hi, lo)
            if (a[hi] < a[mid]) swapInts(a, hi, mid)
            val pivot = a[mid]
            var i = lo
            var j = hi
            while (i <= j) {
                while (a[i] < pivot) i++
                while (a[j] > pivot) j--
                if (i <= j) {
                    swapInts(a, i, j)
                    i++
                    j--
                }
            }
            if (j > lo) {
                stack[top++] = lo
                stack[top++] = j
            }
            lo = i
        }
        if (lo < hi) {
            var i = lo + 1
            while (i <= hi) {
                val value = a[i]
                var j = i - 1
                while (j >= lo && a[j] > value) {
                    a[j + 1] = a[j]
                    j--
                }
                a[j + 1] = value
                i++
            }
        }
    }
}

fun benchSort(): String {
    val n = SORT_N
    var state = 0x12345678
    val a = IntArray(n)
    for (i in 0 until n) {
        state = state * 1664525 + 1013904223
        a[i] = state ushr 1
    }
    quicksort(a)
    var h = 1125899906842597L
    for (v in a) {
        h = h * 31 + v.toLong()
    }
    return h.toString()
}

fun makeHashInput(): ByteArray {
    var state = 0x9e3779b9.toInt()
    val buf = ByteArray(HASH_SIZE)
    for (i in buf.indices) {
        state = state * 1664525 + 1013904223
        buf[i] = (state ushr 24).toByte()
    }
    return buf
}

fun benchHash(buf: ByteArray): String {
    var h = -3750763034362895579L // 14695981039346656037 as a signed 64-bit value
    repeat(HASH_PASSES) {
        for (b in buf) {
            h = h xor (b.toLong() and 0xFFL)
            h *= 1099511628211L
        }
    }
    return h.toULong().toString(16).padStart(16, '0')
}

// ---------------------------------------------------------------------------
// Memory benchmarks
// ---------------------------------------------------------------------------
class Point(val x: Long, val y: Long)

fun benchAllocObjects(): String {
    val n = ALLOC_N
    val points = Array(n) { i ->
        val x = i.toLong()
        Point(x, x * 3 + 1)
    }
    var h = 1125899906842597L
    for (p in points) {
        h = h * 31 + p.x + p.y
    }
    return h.toString()
}

fun benchCollections(): String {
    val n = COLLECTION_N
    val list = ArrayList<Long>(n)
    for (i in 0 until n) {
        list.add(i.toLong())
    }
    var sum = 0L
    for (x in list) {
        sum += x
    }
    return sum.toString()
}

fun benchArrayPrimitive(): String {
    val n = ARRAY_N
    val a = LongArray(n)
    for (i in 0 until n) {
        a[i] = (i.toLong() * 1103515245L + 12345L) and 0x7fffffffL
    }
    var sum = 0L
    for (x in a) {
        sum += x
    }
    return sum.toString()
}

class Node(val value: Long, val left: Node?, val right: Node?)

fun buildTree(depth: Int, next: LongArray): Node {
    val value = next[0]
    next[0] = value + 1
    if (depth == 0) return Node(value, null, null)
    val left = buildTree(depth - 1, next)
    val right = buildTree(depth - 1, next)
    return Node(value, left, right)
}

fun sumTree(node: Node): Long {
    var sum = node.value
    val left = node.left
    if (left != null) sum += sumTree(left)
    val right = node.right
    if (right != null) sum += sumTree(right)
    return sum
}

fun benchObjectGraph(): String {
    val root = buildTree(GRAPH_DEPTH, longArrayOf(0L))
    return sumTree(root).toString()
}

fun benchRetention(): String {
    val chunks = Array(RETENTION_CHUNKS) { c ->
        val base = c * 37 + 11
        ByteArray(RETENTION_CHUNK_SIZE) { j ->
            ((base + j * 13) and 0xFF).toByte()
        }
    }
    var sum = 0L
    for (chunk in chunks) {
        for (b in chunk) {
            sum += b.toLong() and 0xFFL
        }
    }
    return sum.toString()
}

fun benchGcStress(): String {
    var h = 1125899906842597L
    for (round in 0 until GC_ROUNDS) {
        val base = round.toLong() * GC_PER_ROUND.toLong()
        val points = Array(GC_PER_ROUND) { i ->
            val x = base + i.toLong()
            Point(x, x * 3 + 1)
        }
        for (p in points) {
            h = h * 31 + (p.x xor p.y)
        }
    }
    return h.toString()
}

// ---------------------------------------------------------------------------
// Concurrency benchmarks
// ---------------------------------------------------------------------------
fun benchParallelCpu(workers: Int): String {
    val results = LongArray(workers)
    val threads = Array(workers) { w ->
        Thread {
            var acc = 0L
            var task = w
            while (task < PARALLEL_TASKS) {
                val n = PARALLEL_FIB_N + (task and 1)
                acc += fib(n)
                task += workers
            }
            results[w] = acc
        }
    }
    for (t in threads) t.start()
    for (t in threads) t.join()
    var total = 0L
    for (v in results) total += v
    return total.toString()
}

class BoundedQueue(val capacity: Int) {
    val buf = LongArray(capacity)
    var head = 0
    var tail = 0
    var count = 0
    var produced = 0
    var consumed = 0
    var sum = 0L
    var producersDone = 0
    val lock = ReentrantLock()
    val notEmpty = lock.newCondition()
    val notFull = lock.newCondition()
}

fun benchProducerConsumer(): String {
    val q = BoundedQueue(PC_CAPACITY)

    val producerThreads = Array(PC_PRODUCERS) { p ->
        Thread {
            val base = (p * PC_ITEMS_PER_PRODUCER).toLong()
            for (i in 0 until PC_ITEMS_PER_PRODUCER) {
                val value = base + i.toLong()
                q.lock.lock()
                try {
                    while (q.count == q.capacity) q.notFull.await()
                    q.buf[q.tail] = value
                    q.tail = (q.tail + 1) % q.capacity
                    q.count++
                    q.produced++
                    q.notEmpty.signal()
                } finally {
                    q.lock.unlock()
                }
            }
            q.lock.lock()
            try {
                q.producersDone++
                q.notEmpty.signalAll()
            } finally {
                q.lock.unlock()
            }
        }
    }

    val consumerThreads = Array(PC_CONSUMERS) {
        Thread {
            while (true) {
                var finished = false
                q.lock.lock()
                try {
                    while (q.count == 0 && q.producersDone < PC_PRODUCERS) q.notEmpty.await()
                    if (q.count == 0 && q.producersDone == PC_PRODUCERS) {
                        finished = true
                    } else {
                        val v = q.buf[q.head]
                        q.head = (q.head + 1) % q.capacity
                        q.count--
                        q.consumed++
                        q.sum += v
                        q.notFull.signal()
                    }
                } finally {
                    q.lock.unlock()
                }
                if (finished) break
            }
        }
    }

    for (t in producerThreads) t.start()
    for (t in consumerThreads) t.start()
    for (t in producerThreads) t.join()
    for (t in consumerThreads) t.join()

    return "${q.sum}:${q.consumed}"
}

fun benchSharedWorkload(): String {
    val counter = AtomicLong(0)
    val threads = Array(SHARED_WORKERS) {
        Thread {
            for (i in 0 until SHARED_INCREMENTS_PER_WORKER) {
                counter.addAndGet(1)
            }
        }
    }
    for (t in threads) t.start()
    for (t in threads) t.join()
    return counter.get().toString()
}

// ---------------------------------------------------------------------------
// Harness
// ---------------------------------------------------------------------------
fun runCase(case: String, hashInput: ByteArray): String = when (case) {
    "fib" -> benchFib()
    "primes" -> benchPrimes()
    "matmul" -> benchMatmul()
    "sort" -> benchSort()
    "hash" -> benchHash(hashInput)
    "alloc_objects" -> benchAllocObjects()
    "collections" -> benchCollections()
    "array_primitive" -> benchArrayPrimitive()
    "object_graph" -> benchObjectGraph()
    "retention" -> benchRetention()
    "gc_stress" -> benchGcStress()
    "parallel_cpu_w1" -> benchParallelCpu(WORKER_COUNTS[0])
    "parallel_cpu_w2" -> benchParallelCpu(WORKER_COUNTS[1])
    "parallel_cpu_w4" -> benchParallelCpu(WORKER_COUNTS[2])
    "parallel_cpu_w6" -> benchParallelCpu(WORKER_COUNTS[3])
    "parallel_cpu_w8" -> benchParallelCpu(WORKER_COUNTS[4])
    "producer_consumer" -> benchProducerConsumer()
    "shared_workload" -> benchSharedWorkload()
    else -> {
        System.err.println("unknown benchmark case: $case")
        exitProcess(2)
    }
}

fun main(args: Array<String>) {
    if (args.isEmpty()) {
        System.err.println("usage: bench-jvm <case|startup> [--warmup N] [--iters M]")
        exitProcess(2)
    }
    val case = args[0]

    // Keep startup path minimal: no MXBean initialization, no benchmark setup.
    if (case == "startup") {
        val result = fib(STARTUP_FIB_N)
        println("READY $result")
        System.out.flush()
        return
    }

    var warmup = 3
    var iters = 1
    var idx = 1
    while (idx < args.size) {
        when (args[idx]) {
            "--warmup" -> {
                idx++
                warmup = args.getOrNull(idx)?.toIntOrNull() ?: run {
                    System.err.println("invalid --warmup value")
                    exitProcess(2)
                }
            }
            "--iters" -> {
                idx++
                iters = args.getOrNull(idx)?.toIntOrNull() ?: run {
                    System.err.println("invalid --iters value")
                    exitProcess(2)
                }
            }
            else -> {
                System.err.println("unknown argument: ${args[idx]}")
                exitProcess(2)
            }
        }
        idx++
    }

    val hashInput = if (case == "hash") makeHashInput() else ByteArray(0)

    val threadMx = ManagementFactory.getThreadMXBean() as com.sun.management.ThreadMXBean
    val gcBeans = ManagementFactory.getGarbageCollectorMXBeans()

    repeat(warmup) {
        runCase(case, hashInput)
    }

    for (iteration in 0 until iters) {
        val allocBefore = threadMx.currentThreadAllocatedBytes
        var gcCountBefore = 0L
        var gcTimeBefore = 0L
        for (bean in gcBeans) {
            gcCountBefore += bean.collectionCount
            gcTimeBefore += bean.collectionTime
        }
        val t0 = System.nanoTime()
        val checksum = runCase(case, hashInput)
        val elapsedNs = System.nanoTime() - t0
        val allocAfter = threadMx.currentThreadAllocatedBytes
        val allocatedBytes = if (allocBefore >= 0 && allocAfter >= 0) allocAfter - allocBefore else -1L
        var gcCount = 0L
        var gcTimeMs = 0L
        for (bean in gcBeans) {
            gcCount += bean.collectionCount
            gcTimeMs += bean.collectionTime
        }
        println(
            "{\"case\":\"$case\",\"iteration\":$iteration,\"elapsed_ns\":$elapsedNs," +
                "\"checksum\":\"$checksum\",\"jvm_alloc_bytes\":$allocatedBytes," +
                "\"jvm_gc_count\":$gcCount,\"jvm_gc_time_ms\":$gcTimeMs," +
                "\"jvm_gc_count_delta\":${gcCount - gcCountBefore}," +
                "\"jvm_gc_time_ms_delta\":${gcTimeMs - gcTimeBefore}}"
        )
        System.out.flush()
    }
}
