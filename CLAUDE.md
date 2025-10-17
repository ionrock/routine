# Development Approach

## Philosophy

This project uses **Test-Driven Development (TDD)** with very small iterations:

1. Write a minimal failing test
2. Implement just enough code to pass the test
3. Refactor if needed
4. Repeat

## Current Goal

Build a Python library that implements Go-style routines leveraging Python 3.14's free threading feature.

## Design Decisions

### Core Design
- **Channels**: Use `queue.Queue` from stdlib (confirmed thread-safe with free-threading)
- **Directionality**: Implement send-only and receive-only channel wrappers
- **API**: `routine(callable, *args)` is non-blocking, returns `Routine` object
- **Thread Pool**: Automatic sizing based on `os.cpu_count()`

### Error Handling
- Exceptions caught in `Routine` object
- Exposed via method (like channel pattern)
- Not implementing initially - focus on happy path first

### Return Values
- `Routine` object captures return value of callable
- No automatic output handling beyond return value

### Lifecycle & Features
- Add lifecycle methods (`.is_running()`, etc.) as needed
- Multiple channels = multiple arguments to callable
- No context manager support needed

## Research Notes

Python 3.14 free-threading confirmed working with:
- `queue.Queue` uses explicit locks (mutex + condition vars), not GIL-dependent
- Built-in types (dict, list, set) have internal locks but use explicit sync when sharing
- True parallelism now possible across CPU cores

## Current Progress

### Phase 1: Basic Thread Pool + Sync Routines ✅

**Completed:**
1. ✅ Basic routine spawning - `routine(func, *args, **kwargs)`
   - Returns `Routine` object wrapping `concurrent.futures.Future`
   - Non-blocking execution
   - Thread pool sized to `os.cpu_count()`
   
2. ✅ Channel implementation - `Channel(buffer=0)`
   - Thread-safe using `queue.Queue`
   - Blocking operations: `send()`, `recv()`
   - Non-blocking operations: `send_nowait()`, `recv_nowait()`
   - Configurable buffer size (0 = unbuffered)
   - Works seamlessly with routines for inter-routine communication
   
3. ✅ Go-style "done" pattern working
   - Can pass channels to routines for cancellation signals
   - Non-blocking checks with `recv_nowait()` in loops

**Tests (6 passing):**
- `test_routine_spawns_and_executes` - Basic routine execution
- `test_channel_creation` - Channel instantiation
- `test_channel_send_receive_same_thread` - Same-thread communication
- `test_channel_send_receive_across_threads` - Cross-thread communication
- `test_channel_with_routine` - Routine + channel integration
- `test_channel_done_pattern` - Go-style cancellation pattern

### Next Steps

**Phase 2: Async/await support**
- Detect coroutine functions with `inspect.iscoroutinefunction()`
- Run async functions on per-thread event loops
- Transparent async I/O handling (like Go's netpoller)

**Phase 3: Advanced features**
- Better debugging info (thread_id, memory usage)
- Routine lifecycle methods (`.is_running()`, `.exception()`)
- Select-like functionality (future - even Trio doesn't have this yet)
- I/O operation wrappers for transparent async handling

**Deferred:**
- Channel directionality (send-only/recv-only wrappers)
- Channel closing semantics
- Work stealing (ThreadPoolExecutor may handle this)
- Select statement (complex, defer until needed)
