# Routine

With the introduction of free threading into Python, I want to create a library that implements go routines from Go.

## User Experience

In Go, we can start a go routine, which acts like a thread by prefixing a function call with `go`.

```
go foo()
```

To support canceling, Go allows channels to be passed in that can effectively send messages to the function internals to check whether it shold stop.

```
done := make(chan bool)

go foo(done <-chan bool) {
	for {
		select {
		case <-done:
			return
		default:
			fmt.Println("working...")
			time.Sleep(500 * time.Millisecond)
		}
	}
}

```

To do something similar in Python we can consider a callable being sent to a `routine` function.

```
routine(foo, done)
```

This works to trigger the function as a go routine and passes in the requisite done channel.

There are other niceties that we like want to consider, in the return object to help debug. We can assume the `routine` function returns a Routine object that has some information to help debug. Something like a thread id, main loop id, and possibly other details that can be easily gleaned like memory used.


## Implementation

### How Go Implements Goroutines

Go's goroutine implementation uses a sophisticated **M:N scheduling model** called the **GMP architecture**:

#### GMP Architecture Components

1. **G (Goroutine)**: Lightweight execution unit
   - Starts with only 2KB stack (vs 1MB for OS threads)
   - Contains execution state and function code
   - Can be scheduled on any M

2. **M (Machine)**: OS Thread
   - Actual OS-level thread that executes code
   - Can be created/destroyed as needed
   - Reused from a pool when possible

3. **P (Processor)**: Logical scheduling context
   - One per CPU core (GOMAXPROCS)
   - Owns a local run queue of goroutines
   - Must be acquired by an M to execute goroutines
   - Contains scheduling state and memory cache

#### Scheduling Mechanism

- **Cooperative scheduling**: Context switches at safe points (function calls, channel ops, go keyword, syscalls)
- **Work stealing**: When a P's local queue is empty, it steals half the goroutines from another P's queue
- **Global run queue**: Fallback queue when local queues are empty

#### Network I/O and the Netpoller

Go doesn't use a traditional event loop. Instead:

1. **Netpoller**: A dedicated OS thread using epoll (Linux), kqueue (macOS), or IOCP (Windows)
   - Monitors file descriptors for I/O readiness
   - Converts async I/O into blocking interface for goroutines

2. **Integration with scheduler**:
   - When a goroutine does network I/O that would block:
     - File descriptor set to non-blocking mode
     - Goroutine "parks" with the netpoller
     - M becomes available for other goroutines
   - When I/O is ready:
     - Netpoller notifies scheduler
     - Goroutine moved back to run queue
     - Can be scheduled on any available M

3. **Blocking operations**:
   - **Async operations (network I/O)**: Use netpoller, no thread blocking
   - **Sync operations (file I/O, CGO)**: M detaches from P, new/cached M brought in to service P

#### Key Insight

Go has "turned I/O/Blocking work into CPU-bound work at the OS level" - goroutines present a blocking interface to programmers while the runtime handles async I/O efficiently under the hood.

### Python Implementation Strategy

#### Architecture Translation: GMP → Python

| Go Component | Python Equivalent | Implementation |
|--------------|-------------------|----------------|
| **G (Goroutine)** | `Routine` object | Wraps a `concurrent.futures.Future` + callable + state |
| **M (Machine/OS Thread)** | `ThreadPoolExecutor` workers | OS threads from thread pool (size = `os.cpu_count()`) |
| **P (Processor)** | Implicit in ThreadPoolExecutor | Each worker thread has its own work queue managed by executor |
| **Netpoller** | `asyncio` event loop(s) | One event loop per worker thread for I/O operations |
| **Work Queue** | `queue.Queue` | Thread-safe queue for channels/communication |

#### Detailed Architecture

##### 1. Thread Pool (M equivalent)
```python
ThreadPoolExecutor(max_workers=os.cpu_count())
```
- Fixed pool of OS threads (with free-threading, these run truly in parallel)
- Each thread can execute routines
- Threads are reused, similar to Go's M recycling

##### 2. Asyncio Event Loop Integration (Netpoller equivalent)

Each worker thread in the pool can run its own event loop:

```python
# Conceptual approach
def worker_thread_with_event_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    # Execute routines, parking for I/O when needed
```

**Key patterns:**

- **Async routines**: If a routine's callable is a coroutine (`async def`), run it on the thread's event loop
- **Sync routines**: If callable is regular function, run directly on the thread
- **Hybrid routines**: Sync functions can call `asyncio.run_coroutine_threadsafe()` for I/O operations

##### 3. Routine Execution Flow

```
User calls: routine(func, *args)
    ↓
Submit to ThreadPoolExecutor
    ↓
Worker thread picks up task
    ↓
├─→ Is func a coroutine? (Check with inspect.iscoroutinefunction(func))
│   ├─→ YES: Run on thread's event loop (async I/O efficient)
│   └─→ NO: Run directly (CPU-bound work)
    ↓
Return Routine object (non-blocking)
```

**Coroutine Detection:**

Python provides `inspect.iscoroutinefunction(func)` to detect if a callable is a coroutine function (defined with `async def`):

```python
import inspect

def sync_func():
    return "sync"

async def async_func():
    return "async"

inspect.iscoroutinefunction(sync_func)   # False
inspect.iscoroutinefunction(async_func)  # True
```

**Important distinctions:**
- `inspect.iscoroutinefunction(func)` checks if `func` is an `async def` function (before calling)
- `inspect.iscoroutine(obj)` checks if `obj` is a coroutine instance (after calling an async function)
- Works with methods, functions, and most callables
- In Python 3.14+, prefer `inspect.iscoroutinefunction()` over `asyncio.iscoroutinefunction()` (deprecated)

**Implementation in routine():**

```python
import inspect

def routine(func, *args, **kwargs):
    if inspect.iscoroutinefunction(func):
        # Submit wrapper that runs func on event loop
        future = pool.submit(_run_async, func, *args, **kwargs)
    else:
        # Submit directly
        future = pool.submit(func, *args, **kwargs)
    return Routine(future)
```

##### 4. Channel Implementation

Using `queue.Queue` for thread-safe communication:

```python
# Send-only channel wrapper
class SendChannel:
    def __init__(self, q: queue.Queue):
        self._q = q

    def send(self, value):
        self._q.put(value)

# Receive-only channel wrapper
class RecvChannel:
    def __init__(self, q: queue.Queue):
        self._q = q

    def recv(self, timeout=None):
        return self._q.get(timeout=timeout)
```

##### 5. Handling I/O vs CPU-bound Work

**CPU-bound work:**
- Runs directly on worker threads
- Benefits from free-threading parallelism
- No special handling needed

**I/O-bound work (network, async operations):**
- Option A: User writes async functions, we detect and run on event loop
- Option B: Provide async-aware channel operations
- Option C: Hybrid - sync interface that internally uses async (like Go's netpoller)

**Recommended approach (Option C):**
```python
# User writes blocking-style code
def my_routine(done):
    while True:
        if done.recv_nowait():  # Non-blocking check
            return
        # Do network I/O - internally uses asyncio if available
        data = fetch_data(url)  # Looks blocking, but yields thread if async
```

##### 6. Routine Object Structure

```python
class Routine:
    def __init__(self, future, thread_id, loop_id):
        self._future = future
        self.thread_id = thread_id      # Which worker thread
        self.loop_id = loop_id          # Event loop ID (if any)
        self.created_at = time.time()

    def result(self, timeout=None):
        return self._future.result(timeout=timeout)

    def is_running(self):
        return not self._future.done()

    def exception(self):
        return self._future.exception()
```

#### Implementation Phases

**Phase 1 (Current):** Basic thread pool + sync routines ✅
- `ThreadPoolExecutor` with `os.cpu_count()` workers
- Simple `routine()` function returning `Routine` object
- Basic channels using `queue.Queue`

**Phase 2:** Async/await support
- Detect coroutine functions
- Run async functions on per-thread event loops
- Provide async-aware channel operations

**Phase 3:** Advanced features
- Work stealing (if needed - ThreadPoolExecutor may handle this)
- Better debugging info (memory usage, stack traces)
- Context propagation (like Go's context.Context)

#### Key Differences from Go

1. **Thread weight**: Python threads are heavier than goroutines (MB vs KB), but free-threading removes GIL bottleneck
2. **Scheduling**: ThreadPoolExecutor handles scheduling; no custom work-stealing needed initially
3. **Async integration**: Go's netpoller is transparent; we'll make asyncio opt-in or auto-detected
4. **Memory model**: Python's memory model with free-threading is different from Go's, but `queue.Queue` provides necessary synchronization
