@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class, kotlin.experimental.ExperimentalNativeApi::class)

import kotlinx.cinterop.*
import platform.posix.*
import kotlin.concurrent.AtomicLong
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
// Native helpers
// ---------------------------------------------------------------------------
fun nowNs(): Long = memScoped {
    val ts = alloc<timespec>()
    clock_gettime(CLOCK_MONOTONIC, ts.ptr)
    ts.tv_sec * 1_000_000_000L + ts.tv_nsec
}

fun longAt(p: CPointer<LongVar>, index: Int): Long = (p + index)!!.pointed.value

fun setLongAt(p: CPointer<LongVar>, index: Int, value: Long) {
    (p + index)!!.pointed.value = value
}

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
// Concurrency benchmarks (POSIX pthreads under the new Kotlin/Native MM)
// ---------------------------------------------------------------------------
fun parallelCpuWorker(arg: CPointer<*>?): CPointer<*>? {
    val p = arg!!.reinterpret<LongVar>()
    val id = longAt(p, 0).toInt()
    val workers = longAt(p, 1).toInt()
    val tasks = longAt(p, 2).toInt()
    var acc = 0L
    var task = id
    while (task < tasks) {
        val n = PARALLEL_FIB_N + (task and 1)
        acc += fib(n)
        task += workers
    }
    setLongAt(p, 3, acc)
    return null
}

fun benchParallelCpu(workers: Int): String = memScoped {
    val args = allocArray<LongVar>(workers * 4)
    val tids = allocArray<pthread_tVar>(workers)
    for (w in 0 until workers) {
        val p = (args + w * 4)!!
        setLongAt(p, 0, w.toLong())
        setLongAt(p, 1, workers.toLong())
        setLongAt(p, 2, PARALLEL_TASKS.toLong())
        setLongAt(p, 3, 0L)
        val rc = pthread_create((tids + w)!!, null, staticCFunction(::parallelCpuWorker), p)
        if (rc != 0) throw RuntimeException("pthread_create failed: $rc")
    }
    for (w in 0 until workers) {
        val rc = pthread_join((tids + w)!!.pointed.value, null)
        if (rc != 0) throw RuntimeException("pthread_join failed: $rc")
    }
    var total = 0L
    for (w in 0 until workers) {
        total += longAt(args, w * 4 + 3)
    }
    total.toString()
}

class BoundedQueue(
    val capacity: Int,
    val mutex: CPointer<pthread_mutex_t>,
    val notEmpty: CPointer<pthread_cond_t>,
    val notFull: CPointer<pthread_cond_t>
) {
    val buf = LongArray(capacity)
    var head = 0
    var tail = 0
    var count = 0
    var produced = 0
    var consumed = 0
    var sum = 0L
    var producersDone = 0
}

var gQueue: BoundedQueue? = null

fun producerConsumerWorker(arg: CPointer<*>?): CPointer<*>? {
    val p = arg!!.reinterpret<LongVar>()
    val kind = longAt(p, 0).toInt()
    val id = longAt(p, 1).toInt()
    val q = gQueue!!
    if (kind == 0) {
        val base = id.toLong() * PC_ITEMS_PER_PRODUCER.toLong()
        for (i in 0 until PC_ITEMS_PER_PRODUCER) {
            val value = base + i.toLong()
            pthread_mutex_lock(q.mutex)
            while (q.count == q.capacity) {
                pthread_cond_wait(q.notFull, q.mutex)
            }
            q.buf[q.tail] = value
            q.tail = (q.tail + 1) % q.capacity
            q.count++
            q.produced++
            pthread_cond_signal(q.notEmpty)
            pthread_mutex_unlock(q.mutex)
        }
        pthread_mutex_lock(q.mutex)
        q.producersDone++
        pthread_cond_broadcast(q.notEmpty)
        pthread_mutex_unlock(q.mutex)
    } else {
        while (true) {
            pthread_mutex_lock(q.mutex)
            while (q.count == 0 && q.producersDone < PC_PRODUCERS) {
                pthread_cond_wait(q.notEmpty, q.mutex)
            }
            if (q.count == 0 && q.producersDone == PC_PRODUCERS) {
                pthread_mutex_unlock(q.mutex)
                break
            }
            val v = q.buf[q.head]
            q.head = (q.head + 1) % q.capacity
            q.count--
            q.consumed++
            q.sum += v
            pthread_cond_signal(q.notFull)
            pthread_mutex_unlock(q.mutex)
        }
    }
    return null
}

fun benchProducerConsumer(): String = memScoped {
    val mutex = alloc<pthread_mutex_t>()
    val notEmpty = alloc<pthread_cond_t>()
    val notFull = alloc<pthread_cond_t>()
    pthread_mutex_init(mutex.ptr, null)
    pthread_cond_init(notEmpty.ptr, null)
    pthread_cond_init(notFull.ptr, null)

    val q = BoundedQueue(PC_CAPACITY, mutex.ptr, notEmpty.ptr, notFull.ptr)
    gQueue = q

    val totalThreads = PC_PRODUCERS + PC_CONSUMERS
    val args = allocArray<LongVar>(totalThreads * 4)
    val tids = allocArray<pthread_tVar>(totalThreads)
    for (t in 0 until totalThreads) {
        val p = (args + t * 4)!!
        setLongAt(p, 0, if (t < PC_PRODUCERS) 0L else 1L)
        setLongAt(p, 1, (if (t < PC_PRODUCERS) t else t - PC_PRODUCERS).toLong())
        val rc = pthread_create((tids + t)!!, null, staticCFunction(::producerConsumerWorker), p)
        if (rc != 0) throw RuntimeException("pthread_create failed: $rc")
    }
    for (t in 0 until totalThreads) {
        val rc = pthread_join((tids + t)!!.pointed.value, null)
        if (rc != 0) throw RuntimeException("pthread_join failed: $rc")
    }

    gQueue = null
    pthread_cond_destroy(notEmpty.ptr)
    pthread_cond_destroy(notFull.ptr)
    pthread_mutex_destroy(mutex.ptr)
    "${q.sum}:${q.consumed}"
}

var gSharedCounter: AtomicLong? = null

fun sharedWorkloadWorker(arg: CPointer<*>?): CPointer<*>? {
    val counter = gSharedCounter!!
    for (i in 0 until SHARED_INCREMENTS_PER_WORKER) {
        counter.addAndGet(1)
    }
    return null
}

fun benchSharedWorkload(): String = memScoped {
    val counter = AtomicLong(0)
    gSharedCounter = counter
    val args = allocArray<LongVar>(SHARED_WORKERS)
    val tids = allocArray<pthread_tVar>(SHARED_WORKERS)
    for (w in 0 until SHARED_WORKERS) {
        val rc = pthread_create((tids + w)!!, null, staticCFunction(::sharedWorkloadWorker), (args + w)!!)
        if (rc != 0) throw RuntimeException("pthread_create failed: $rc")
    }
    for (w in 0 until SHARED_WORKERS) {
        val rc = pthread_join((tids + w)!!.pointed.value, null)
        if (rc != 0) throw RuntimeException("pthread_join failed: $rc")
    }
    gSharedCounter = null
    counter.value.toString()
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
        println("unknown benchmark case: $case")
        fflush(null)
        exitProcess(2)
    }
}

fun main(args: Array<String>) {
    if (args.isEmpty()) {
        println("usage: bench-kotlin-native <case|startup> [--warmup N] [--iters M]")
        fflush(null)
        exitProcess(2)
    }
    val case = args[0]

    // Keep startup path minimal.
    if (case == "startup") {
        val result = fib(STARTUP_FIB_N)
        println("READY $result")
        fflush(null)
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
                    println("invalid --warmup value")
                    fflush(null)
                    exitProcess(2)
                }
            }
            "--iters" -> {
                idx++
                iters = args.getOrNull(idx)?.toIntOrNull() ?: run {
                    println("invalid --iters value")
                    fflush(null)
                    exitProcess(2)
                }
            }
            else -> {
                println("unknown argument: ${args[idx]}")
                fflush(null)
                exitProcess(2)
            }
        }
        idx++
    }

    val hashInput = if (case == "hash") makeHashInput() else ByteArray(0)

    repeat(warmup) {
        runCase(case, hashInput)
    }

    for (iteration in 0 until iters) {
        val t0 = nowNs()
        val checksum = runCase(case, hashInput)
        val elapsedNs = nowNs() - t0
        println("{\"case\":\"$case\",\"iteration\":$iteration,\"elapsed_ns\":$elapsedNs,\"checksum\":\"$checksum\"}")
        fflush(null)
    }
}
