[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 1.6 Practical Implementation Interviews

**Optional interview track.** After building the [bookstore](../../start.md), practice translating several concepts into one working component under time pressure. These exercises build on [problem-solving patterns](algorithmic-problem-solving-patterns.md). For the concurrent tasks, review [async programming](../02-python-deep-knowledge/async-programming.md) and [operating systems](operating-systems.md).

Try a 45-minute round. Spend five minutes agreeing on the API, error behavior and one invariant, 25 implementing the smallest complete version, ten testing it and five explaining the trade-offs. The difficulty ratings assume a single process. Use a fake clock, scripted fetcher or synchronization barrier wherever timing matters.

## Choose a round

**Select an exercise name to jump to its worked answer.** Try the test in the last column first. Each solution explains the design, gives a complete Python 3.11+ example and finishes with the cost and limitations. Copy a single Python block into `answer.py` and run `python answer.py` with assertions enabled. A successful run exits silently. All examples use the standard library and the crawler uses a simulated site.

| Exercise and answer | Difficulty | Core requirement | Test to demonstrate |
|---|---|---|---|
| [LRU cache from scratch](#lru-cache-from-scratch) | Medium | Implement O(1) average get and put with a map and doubly linked list. Reads and overwrites refresh recency. | At capacity two, insert A and B, read A, insert C. Only B disappears. |
| [TTL cache with automatic expiration](#ttl-cache-with-automatic-expiration) | Medium | Store deadlines in a heap. Wake a cleanup worker for the earliest deadline and reject expired reads even if cleanup lags. | Renew A before its original expiry. Advance past the old deadline, then the new one. Check removal without a read. |
| [Token bucket rate limiter](#token-bucket-rate-limiter) | Medium | Refill from elapsed monotonic time, cap at burst capacity and debit atomically. Preserve fractional credit. | Drain a bucket at two tokens per second. Reject at 250 ms and accept at 500 ms after draining. |
| [Thread-safe connection pool](#thread-safe-connection-pool) | Medium–Hard | Bound open and pending connections, wait with a timeout and return leases through a context manager. | With one slot occupied, time out a second borrower. Raise inside the first lease and borrow again. |
| [Async task scheduler](#async-task-scheduler) | Hard | Run coroutine factories by deadline with bounded concurrency, cancellation and graceful shutdown. | While sleeping for a late task, enqueue an earlier one. Cancel the late task and verify it never starts. |
| [Concurrent web crawler](#concurrent-web-crawler) | Medium–Hard | Traverse a simulated site with bounded workers. Normalize fragments and reserve each URL before scheduling. | Two pages link to the same third page, which links back. Fetch each once even if another link fails. |
| [In-memory key-value database](#in-memory-key-value-database) | Medium–Hard | Support get, set, delete and one transaction per client. Keep a private write set with deletion markers and commit atomically. | Delete A inside a transaction. Another client still sees A. Roll back and confirm both see A. |
| [Publish-subscribe message broker](#publish-subscribe-message-broker) | Medium–Hard | Fan out ordered messages to bounded queues per subscription. Drop the newest on overflow and count drops. | Stall one subscriber. A fast subscriber still gets all messages in order. |
| [Dependency execution engine](#dependency-execution-engine) | Medium–Hard | Validate the DAG before running work. Schedule a node only after every parent succeeds. Skip descendants of failures. | In a diamond graph, fail one branch. Its sibling completes and the join never starts. |
| [Streaming median calculator](#streaming-median-calculator) | Hard | Balance a lower max-heap and upper min-heap. Return the median after each insert in O(1) query time. | Insert 5, 1, 5, 9. Expect 5, 3, 5, 5. Explain how to avoid storing all values if approximation is allowed. |
| [Sliding-window statistics engine](#sliding-window-statistics-engine) | Medium–Hard | For ordered events in (now − width, now], track mean and maximum using a FIFO, running sum and monotonic deque. | Expire the first of two identical maxima exactly at the boundary. The second remains. Advance through an idle gap. |

## LRU cache from scratch

**What to explain first.** Least recently used (LRU) means the victim is the entry whose last successful read or write happened longest ago. Follow the [homework contract](homework/hw_data_structures.py) and return −1 on a miss. This reserves −1 as a special value for the exercise.

A dictionary can find A quickly, but how do you move A from the middle of a recency list without searching for it again? Store the **node itself** as the dictionary value. Each node has links to both neighbors, so removing it takes two pointer updates. Two permanent end nodes let the same operation work at either end.

| Operation | Most recent → least recent | Reason |
|---|---|---|
| Write A, then B | B, A | B was written last |
| Read A | A, B | A moves to the front |
| Write C | C, A | The tail entry B is evicted |
| Overwrite A | A, C | An update refreshes recency without consuming a slot |

```python
class Node:
    def __init__(self, key=None, value=None):
        self.key, self.value = key, value
        self.prev = self.next = None


class LRUCache:
    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self.nodes = {}
        self.head, self.tail = Node(), Node()
        self.head.next = self.tail
        self.tail.prev = self.head

    def _unlink(self, node):
        node.prev.next = node.next
        node.next.prev = node.prev

    def _promote(self, node):
        first = self.head.next
        node.prev, node.next = self.head, first
        self.head.next = first.prev = node

    def get(self, key):
        node = self.nodes.get(key)
        if node is None:
            return -1
        self._unlink(node)
        self._promote(node)
        return node.value

    def put(self, key, value):
        node = self.nodes.get(key)
        if node is None:
            node = self.nodes[key] = Node(key, value)
        else:
            self._unlink(node)
            node.value = value
        self._promote(node)
        if len(self.nodes) > self.capacity:
            victim = self.tail.prev
            self._unlink(victim)
            del self.nodes[victim.key]


cache = LRUCache(2)
cache.put("A", 1)
cache.put("B", 2)
assert cache.get("A") == 1
cache.put("C", 3)
assert cache.get("B") == -1
cache.put("A", 4)
cache.put("D", 5)
assert cache.get("C") == -1
assert cache.get("A") == 4 and cache.get("D") == 5
```

**Why it works.** Every real node appears once in the list and once in the dictionary. Promoting a node preserves the order of all other nodes. Therefore the last real node is always the correct victim. Forgetting to remove it from the dictionary would let a later read resurrect an evicted entry.

**Cost and follow-up.** Both operations take expected O(1) time with a hash table and use O(capacity) total space. Reads also mutate the list. A shared implementation needs synchronization across the lookup and both list operations.

[↑ Choose another round](#choose-a-round)

## TTL cache with automatic expiration

**What to explain first.** Time to live (TTL) answers “is this entry still valid?” LRU answers “which entry should I evict when full?” A TTL cache has two obligations. A read must reject an expired value immediately, and a background worker must reclaim expired values even when nobody reads them.

Keep the current entry for each key in a dictionary. A min-heap holds scheduled expirations, earliest first. Give every write a unique generation number. A heap entry can delete the current value only when its generation still matches.

| Time | Event | Current A | Earliest scheduled expiry |
|---:|---|---|---|
| 0 | Store for five seconds | Generation 1 | 5 |
| 3 | Renew for ten seconds | Generation 2 | 5 |
| 5 | Worker pops generation 1 | Generation 2 survives | 13 |
| 13 | Worker pops generation 2 | Absent | None |

A condition variable combines a lock with the ability to sleep and release that lock. A writer wakes the worker so an earlier deadline cannot be missed. The worker always checks the heap again after waking.

```python
import heapq
import itertools
import threading
import time


class TTLCache:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.items, self.deadlines = {}, []
        self.ids = itertools.count()
        self.changed = threading.Condition()
        self.closed = False
        self.worker = threading.Thread(target=self._run)
        self.worker.start()

    def put(self, key, value, ttl):
        if ttl <= 0:
            raise ValueError("use a positive TTL")
        with self.changed:
            if self.closed:
                raise RuntimeError("cache closed")
            end, version = self.clock() + ttl, next(self.ids)
            self.items[key] = (end, version, value)
            heapq.heappush(self.deadlines, (end, version, key))
            self.changed.notify_all()

    def get(self, key):
        with self.changed:
            end, _, value = self.items[key]
            if self.clock() >= end:
                del self.items[key]
                raise KeyError(key)
            return value

    def _expire(self, now):
        while self.deadlines and self.deadlines[0][0] <= now:
            _, version, key = heapq.heappop(self.deadlines)
            current = self.items.get(key)
            if current is not None and current[1] == version:
                del self.items[key]
        self.changed.notify_all()

    def _run(self):
        with self.changed:
            while not self.closed:
                self._expire(self.clock())
                wait = None
                if self.deadlines:
                    wait = max(0, self.deadlines[0][0] - self.clock())
                self.changed.wait(wait)

    def close(self):
        with self.changed:
            self.closed = True
            self.changed.notify_all()
        self.worker.join()


now = [0]
cache = TTLCache(lambda: now[0])
try:
    cache.put("A", "old", 5)
    now[0] = 3
    cache.put("A", "new", 10)
    with cache.changed:
        now[0] = 5
        cache.changed.notify_all()
        assert cache.changed.wait_for(
            lambda: len(cache.deadlines) == 1, timeout=2
        )
    assert cache.get("A") == "new"
    with cache.changed:
        now[0] = 13
        cache.changed.notify_all()
        assert cache.changed.wait_for(lambda: "A" not in cache.items, timeout=2)
finally:
    cache.close()
assert not cache.worker.is_alive()
```

**Why the test matters.** The clock advances without waiting thirteen real seconds. The two-second timeouts bound how long the test will wait for a broken worker. At second 13 the test inspects storage directly. Calling `get` there would hide a broken cleanup worker because the read could perform the deletion itself.

**Cost and follow-up.** Lookup takes expected O(1) time. Each heap push or pop costs O(log h) for h scheduled records. Repeated renewals can leave many obsolete deadlines behind. For a long-running cache, rebuild the heap from current entries when obsolete records dominate. Use a monotonic clock for elapsed time and finite durations within the platform's supported wait range.

[↑ Choose another round](#choose-a-round)

## Token bucket rate limiter

**What to explain first.** Capacity limits a burst. Refill rate limits sustained use. A bucket with capacity three and a rate of two tokens per second can admit three requests immediately after a long idle interval. Each subsequent request costs one token.

Compute credit only when a caller arrives. Multiply elapsed seconds by the refill rate, add the previous balance and cap it at capacity. Then decide whether to debit. Protect that entire sequence with one lock so two callers cannot both spend the last token.

| Time since draining | New credit | Balance before decision | Decision | Balance left |
|---:|---:|---:|---|---:|
| 0 ms | 0 | 0 | Reject | 0 |
| 250 ms | 0.5 | 0.5 | Reject | 0.5 |
| 500 ms | 0.5 | 1 | Accept | 0 |

Rounding the balance down on every rejected request can starve a client that keeps polling. This version uses integer nanoseconds and a positive integer refill rate. One whole token is represented by a billion units of credit.

```python
from threading import Lock
from time import monotonic_ns


class Bucket:
    UNIT = 1_000_000_000

    def __init__(self, capacity, rate, clock=monotonic_ns):
        if any(type(v) is not int or v <= 0 for v in (capacity, rate)):
            raise ValueError("positive integer capacity and rate required")
        self.limit = self.credit = capacity * self.UNIT
        self.rate, self.clock = rate, clock
        self.last = clock()
        self.lock = Lock()

    def allow(self):
        with self.lock:
            now = self.clock()
            elapsed = now - self.last
            self.last = now
            self.credit = min(self.limit, self.credit + elapsed * self.rate)
            if self.credit < self.UNIT:
                return False
            self.credit -= self.UNIT
            return True


now = [0]
bucket = Bucket(3, 2, lambda: now[0])
assert [bucket.allow() for _ in range(4)] == [True, True, True, False]
now[0] = 250_000_000
assert not bucket.allow()
now[0] = 500_000_000
assert bucket.allow()
now[0] = 100_000_000_000
assert [bucket.allow() for _ in range(4)] == [True, True, True, False]
```

**Cost and follow-up.** Each decision uses O(1) work and each bucket has O(1) state. Separate buckets for every client need an expiry policy. Four independent server processes could spend four independent bursts. For a shared quota, put refill and debit together in a single atomic operation at the shared store.

[↑ Choose another round](#choose-a-round)

## Thread-safe connection pool

**What to explain first.** Opening a connection can block. Holding the pool lock throughout that call prevents other clients from returning perfectly usable connections. Releasing the lock before reserving a slot creates a different problem. Two borrowers can both see one free slot and both start connecting.

Count a connection as soon as a borrower reserves permission to open it. The invariant is **idle + borrowed + opening = reserved ≤ capacity**. A condition variable lets waiting borrowers sleep until a connection returns or a failed attempt frees a slot. Bound the waiting line separately.

```python
from contextlib import contextmanager
from threading import Condition
from time import monotonic


class Pool:
    def __init__(self, factory, capacity, max_waiters):
        if capacity < 1 or max_waiters < 0:
            raise ValueError("invalid pool limits")
        self.factory, self.capacity = factory, capacity
        self.max_waiters = max_waiters
        self.idle = []
        self.reserved = self.waiters = 0
        self.changed = Condition()

    def _take(self, timeout):
        if timeout < 0:
            raise ValueError("negative timeout")
        end = monotonic() + timeout
        with self.changed:
            if not self.idle and self.reserved == self.capacity:
                if self.waiters >= self.max_waiters:
                    raise RuntimeError("waiting line full")
                self.waiters += 1
                try:
                    while not self.idle and self.reserved == self.capacity:
                        left = end - monotonic()
                        if left <= 0:
                            raise TimeoutError("pool busy")
                        self.changed.wait(left)
                finally:
                    self.waiters -= 1
            if self.idle:
                return self.idle.pop()
            self.reserved += 1

        try:
            return self.factory()
        except BaseException:
            with self.changed:
                self.reserved -= 1
                self.changed.notify()
            raise

    @contextmanager
    def borrow(self, timeout=1):
        connection = self._take(timeout)
        try:
            yield connection
        finally:
            with self.changed:
                self.idle.append(connection)
                self.changed.notify()


pool = Pool(object, capacity=1, max_waiters=1)
try:
    with pool.borrow() as first:
        try:
            with pool.borrow(timeout=0):
                raise AssertionError("borrowed twice")
        except TimeoutError:
            pass
        raise ValueError("borrower failed")
except ValueError:
    pass
with pool.borrow() as second:
    assert second is first
```

**Walk through a failure.** With one slot, a failed connection attempt must decrement `reserved` and notify a waiter. Otherwise every future borrower sees a full pool even when no connection exists. A failure inside the lease takes a different path. The context manager returns the existing object in its `finally` block.

**Cost and follow-up.** Pool bookkeeping takes O(1) work per successful checkout or return. Waiting and connection setup are separate costs. The timeout here bounds waiting for a slot. Configure a connection timeout in the driver too. This exercise assumes reusable objects. A database pool must roll back unfinished work, reset session state, discard broken connections and close resources on shutdown. Waking one waiter does not guarantee fairness.

[↑ Choose another round](#choose-a-round)

## Async task scheduler

**What to explain first.** Here a deadline is the earliest time a job may start. A busy worker can start it later. Use the event loop's monotonic clock, keep pending jobs in a min-heap and give equal deadlines increasing sequence numbers. Store a factory so cancelling a pending job never creates a coroutine that nobody awaits.

A worker sleeping until second 30 needs a way to wake when a job due at second 5 arrives. An event acts as a doorbell. After any wakeup, check the heap again. A fixed number of worker coroutines bounds how many factories can run at once.

**Cancellation contract.** A caller may cancel a queued job through its handle. Once a worker claims it, cancellation returns false. Closing the scheduler rejects new submissions, cancels queued work and waits for active jobs to finish. Use this scheduler from one event loop.

```python
import asyncio
import heapq
import itertools


class Job:
    def __init__(self, wake):
        self.done = asyncio.get_running_loop().create_future()
        self.started = False
        self.wake = wake

    def cancel(self):
        if self.started or self.done.done():
            return False
        self.done.cancel()
        self.wake.set()
        return True


class Scheduler:
    def __init__(self, workers):
        if workers < 1:
            raise ValueError("need a worker")
        self.loop = asyncio.get_running_loop()
        self.queue = []
        self.ids = itertools.count()
        self.wake = asyncio.Event()
        self.closed = False
        self.workers = [asyncio.create_task(self._run()) for _ in range(workers)]

    def submit(self, when, factory):
        if self.closed:
            raise RuntimeError("closed")
        job = Job(self.wake)
        heapq.heappush(self.queue, (when, next(self.ids), job, factory))
        self.wake.set()
        return job

    async def _run(self):
        while not self.closed:
            self.wake.clear()
            if not self.queue:
                await self.wake.wait()
                continue
            when, _, job, factory = self.queue[0]
            if job.done.cancelled():
                heapq.heappop(self.queue)
                continue
            delay = when - self.loop.time()
            if delay > 0:
                try:
                    await asyncio.wait_for(self.wake.wait(), delay)
                except TimeoutError:
                    pass
                continue

            heapq.heappop(self.queue)
            job.started = True
            try:
                result = await factory()
            except asyncio.CancelledError:
                job.done.cancel()
                if asyncio.current_task().cancelling():
                    raise
            except Exception as exc:
                if not job.done.done():
                    job.done.set_exception(exc)
            else:
                if not job.done.done():
                    job.done.set_result(result)

    async def close(self):
        self.closed = True
        for _, _, job, _ in self.queue:
            job.cancel()
        self.queue.clear()
        self.wake.set()
        await asyncio.gather(*self.workers)


async def demo():
    scheduler = Scheduler(1)
    clock = asyncio.get_running_loop().time
    started = []

    async def record(name):
        started.append(name)
        return name

    try:
        late = scheduler.submit(clock() + 60, lambda: record("late"))
        await asyncio.sleep(0)  # let the worker start waiting
        early = scheduler.submit(clock(), lambda: record("early"))
        assert await asyncio.wait_for(early.done, 2) == "early"
        assert late.cancel() and late.done.cancelled()
    finally:
        await scheduler.close()
    assert started == ["early"]


asyncio.run(demo())
```

**Why it works.** Inspecting the heap, popping a due job and marking it started contain no `await`. Another coroutine on this loop cannot claim the same job in between. The worker awaits the actual job only after claiming it. Failures travel to the submitter through the result future, leaving the worker available for the next job.

**Cost and follow-up.** Heap insertion and removal cost O(log n) for n queued jobs. Waking every idle worker adds scheduling overhead. A cancelled entry below the heap root can remain until earlier entries leave. Limit queue depth if producers can outrun workers. Graceful shutdown also needs a policy for jobs that never finish. The example lets active jobs run to completion.

[↑ Choose another round](#choose-a-round)

## Concurrent web crawler

**What to explain first.** Work with an in-memory site. Each page maps to a list of links or a simulated fetch error. The goal is to traverse a graph without scheduling the same page twice. A fragment such as `#intro` identifies a position on the same page, so remove it before checking the visited set.

Imagine A links to B and C. Both point to D, and D links back to A. If the crawler marks D visited only after fetching it, both B and C can schedule it. Reserve D when you discover it. The visited set then means “scheduled or completed.”

```python
import asyncio
from collections import Counter
from urllib.parse import urldefrag, urljoin, urlsplit


async def crawl(start, fetch, workers=3):
    if workers < 1:
        raise ValueError("need a worker")
    root = urlsplit(start)
    queue = asyncio.Queue()
    seen, errors = set(), {}

    def schedule(base, link):
        url = urldefrag(urljoin(base, link)).url
        target = urlsplit(url)
        if (target.scheme, target.netloc) != (root.scheme, root.netloc):
            return
        if url not in seen:
            seen.add(url)
            queue.put_nowait(url)

    async def worker():
        while True:
            url = await queue.get()
            try:
                links = await fetch(url)
                for link in links:
                    schedule(url, link)
            except OSError as exc:
                errors[url] = str(exc)
            finally:
                queue.task_done()

    schedule(start, start)
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(worker()) for _ in range(workers)]
        await queue.join()
        for task in tasks:
            task.cancel()
    return seen, errors


async def demo():
    base = "https://example.test/"
    pages = {"a": ["b", "c", "missing"], "b": ["d#top"],
             "c": ["d#bottom"], "d": ["a"]}
    calls = Counter()

    async def fetch(url):
        name = urlsplit(url).path.lstrip("/")
        calls[name] += 1
        await asyncio.sleep(0)
        if name not in pages:
            raise OSError("missing page")
        return pages[name]

    seen, errors = await crawl(base + "a", fetch)
    assert len(seen) == 5
    assert calls == Counter(["a", "b", "c", "d", "missing"])
    assert errors == {base + "missing": "missing page"}


asyncio.run(demo())
```

**How do we know we are finished?** An empty queue can mean every worker is busy fetching a page. `join` tracks unfinished items, including those in flight. A worker schedules newly discovered children before marking the parent done. Even a failed fetch must mark its item done, or the caller can wait forever.

The check and reservation in `schedule` cannot yield to another task on this event loop. With multiple threads, guard that pair with a lock. Never hold the lock while waiting for a fetch.

**Cost and follow-up.** For V distinct pages and E links the traversal takes expected O(V + E) bookkeeping work, assuming bounded link length. The queue and visited set can grow to O(V). Only the number of active fetches is bounded. The example operates solely on the simulated graph. A real network client needs independent destination controls, request budgets, response limits and timeouts.

[↑ Choose another round](#choose-a-round)

## In-memory key-value database

**What to explain first.** Give each client a private set of pending changes. A read checks that client's changes first and then consults the committed store. A pending deletion needs its own marker. Simply removing the key from the pending changes would reveal the old committed value again.

Suppose A has the committed value 10. Two clients see the following history.

| Action | Client 1 sees | Client 2 sees |
|---|---|---|
| Client 1 begins and deletes A | Missing | 10 |
| Client 1 rolls back | 10 | 10 |
| Client 1 begins and sets A to 20 | 20 | 10 |
| Client 1 commits | 20 | 20 |

Use string keys and immutable values. Each client belongs to one caller. A shared lock protects the committed dictionary. A missing read raises `KeyError`. Delivering a missing value through an exception lets us store `None` as a real value.

```python
from threading import Lock

DELETED = object()


class Database:
    def __init__(self):
        self.data = {}
        self.lock = Lock()


class Client:
    def __init__(self, db):
        self.db = db
        self.pending = None

    def begin(self):
        if self.pending is not None:
            raise RuntimeError("already in a transaction")
        self.pending = {}

    def get(self, key):
        if self.pending is not None and key in self.pending:
            value = self.pending[key]
            if value is DELETED:
                raise KeyError(key)
            return value
        with self.db.lock:
            return self.db.data[key]

    def _write(self, key, value):
        if self.pending is None:
            raise RuntimeError("begin first")
        self.pending[key] = value

    def set(self, key, value):
        self._write(key, value)

    def delete(self, key):
        self._write(key, DELETED)

    def commit(self):
        if self.pending is None:
            raise RuntimeError("no transaction")
        with self.db.lock:
            updated = self.db.data.copy()
            for key, value in self.pending.items():
                if value is DELETED:
                    updated.pop(key, None)
                else:
                    updated[key] = value
            self.db.data = updated
        self.pending = None

    def rollback(self):
        if self.pending is None:
            raise RuntimeError("no transaction")
        self.pending = None


db = Database()
a, b = Client(db), Client(db)
a.begin()
a.set("A", 10)
a.commit()
a.begin()
a.delete("A")
try:
    a.get("A")
except KeyError:
    pass
else:
    raise AssertionError("deleted value leaked through")
assert b.get("A") == 10
a.rollback()
assert a.get("A") == b.get("A") == 10
a.begin()
a.set("A", 20)
a.set("B", None)
a.commit()
assert b.get("A") == 20 and b.get("B") is None
```

**Why copy on commit?** A reader sees the old dictionary or the completed replacement. If building the new dictionary fails before publication, the old store stays intact. This simplicity costs O(n + w) time and temporary space for n committed keys and w pending writes. Individual lookups and staging one change take expected O(1).

**What isolation does this provide?** A client can see a newer commit on a repeated read. Two clients can read 10, both compute 11 and both commit 11. Atomic publication alone cannot prevent that lost update. A stronger design might check per-key versions and reject a stale commit. There is no persistence across process restarts.

[↑ Choose another round](#choose-a-round)

## Publish-subscribe message broker

**What to explain first.** If two consumers read from a single queue, the first consumer removes the message before the second can see it. That is useful for sharing work. In publish-subscribe, each subscriber should receive its own copy of the delivery. Give each subscription a separate queue.

For this round, messages are immutable. A full queue keeps the earlier messages and drops the new arrival for that subscriber only. A publisher never waits for a subscriber to free a slot. Serialize publishers so all subscribers observe the same relative order among messages they receive.

```python
from queue import Full, Queue
from threading import Lock


class Subscription:
    def __init__(self, capacity):
        self.inbox = Queue(maxsize=capacity)
        self.dropped = 0

    def receive(self):
        message = self.inbox.get_nowait()
        self.inbox.task_done()
        return message


class Broker:
    def __init__(self):
        self.subscribers = set()
        self.lock = Lock()

    def subscribe(self, capacity):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        sub = Subscription(capacity)
        with self.lock:
            self.subscribers.add(sub)
        return sub

    def unsubscribe(self, sub):
        with self.lock:
            self.subscribers.discard(sub)

    def publish(self, message):
        with self.lock:
            for sub in self.subscribers:
                try:
                    sub.inbox.put_nowait(message)
                except Full:
                    sub.dropped += 1


broker = Broker()
slow = broker.subscribe(2)
fast = broker.subscribe(2)
received = []
for number in range(5):
    broker.publish(number)
    received.append(fast.receive())

assert received == [0, 1, 2, 3, 4] and fast.dropped == 0
assert [slow.receive(), slow.receive()] == [0, 1]
assert slow.dropped == 3
broker.unsubscribe(slow)
broker.publish(5)
assert slow.inbox.empty() and fast.receive() == 5
```

**Walk through the third publication.** The slow inbox still holds 0 and 1, so it drops 2. The fast inbox has already delivered 0 and 1, so it accepts 2. A blocking put to the slow subscriber could prevent the fast one from seeing anything further.

**Cost and follow-up.** Each publish visits S subscriptions and takes O(S) queue operations. Total queued references are bounded by the sum of subscription capacities. A queue bounded by message count can still hold very large payloads. Here delivery means admission into an in-memory queue. If subscribers must recover missed messages after a restart, discuss a durable log and a saved position per subscriber.

[↑ Choose another round](#choose-a-round)

## Dependency execution engine

**What to explain first.** Suppose A downloads a dataset, B checks its schema, C computes a checksum and D publishes the dataset. Both B and C need A. D needs **both** B and C. The graph has a diamond shape.

```text
       A
      / \\
     B   C
      \\ /
       D
```

A directed acyclic graph (DAG) permits a dependency order. A cycle has no such order. Validate the entire graph before starting even the independent jobs, or a bad graph could already have produced side effects when the cycle is discovered.

There are two different meanings of “done.” A job can be finished from the graph's perspective and still have failed. Use Python's standard topological sorter to track which parents have finished. Keep success, failure and skip status separately. A node with any unsuccessful parent becomes skipped, and that skip must propagate further.

```python
import asyncio
from graphlib import CycleError, TopologicalSorter


async def execute(parents, jobs):
    deps = {name: set(required) for name, required in parents.items()}
    if set(jobs) != set(deps) or any(p - deps.keys() for p in deps.values()):
        raise ValueError("missing or unexpected job")
    graph = TopologicalSorter(deps)
    graph.prepare()  # raises CycleError before any factory runs
    status, errors, running = {}, {}, {}

    async def run(name):
        try:
            await jobs[name]()
        except Exception as exc:
            status[name] = "failed"
            errors[name] = exc
        else:
            status[name] = "succeeded"

    try:
        while graph.is_active():
            for name in graph.get_ready():
                if all(status[p] == "succeeded" for p in deps[name]):
                    running[asyncio.create_task(run(name))] = name
                else:
                    status[name] = "skipped"
                    graph.done(name)
            if running:
                finished, _ = await asyncio.wait(
                    running, return_when=asyncio.FIRST_COMPLETED
                )
                for task in finished:
                    await task
                    graph.done(running.pop(task))
    finally:
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
    return status, errors


async def demo():
    started = []

    async def work(name):
        started.append(name)
        await asyncio.sleep(0)
        if name == "B":
            raise ValueError("bad schema")

    deps = {"A": [], "B": ["A"], "C": ["A"], "D": ["B", "C"], "E": ["D"]}
    jobs = {name: (lambda n=name: work(n)) for name in deps}
    status, errors = await execute(deps, jobs)
    assert status == {"A": "succeeded", "B": "failed", "C": "succeeded",
                      "D": "skipped", "E": "skipped"}
    assert set(errors) == {"B"} and set(started) == {"A", "B", "C"}
    started.clear()
    try:
        await execute({**deps, "A": ["D"]}, jobs)
    except CycleError:
        assert not started
    else:
        raise AssertionError("accepted a cycle")


asyncio.run(demo())
```

**Why the sibling finishes.** B's failure is recorded as data. It never cancels C. Once both branches finish, the sorter releases D for inspection. The failed parent prevents its factory from running. Marking D finished allows the same check to skip E. Cancellation of the entire execution is handled separately by the cleanup block.

**Cost and follow-up.** Graph construction and dependency checks take O(V + E) work for V jobs and E edges. The simple wait loop can repeatedly scan the running tasks. For wide graphs, use a completion queue to avoid rescanning them and limit how many ready jobs start at once. Production retries also need an explicit policy for whether a failed parent is final.

[↑ Choose another round](#choose-a-round)

## Streaming median calculator

**What to explain first.** A median is the middle value after sorting. With an even number of values, use the average of the two middle values. Sorting after every insertion does far more work than the question requires. We only need the largest value in the lower half and the smallest in the upper half.

Maintain two heaps. The lower heap stores negated integers so its smallest stored number represents the largest actual value. The upper heap stores the numbers directly. Keep two invariants.

1. Every value in the lower half is at most every value in the upper half.
2. The lower half has either the same number of values as the upper half or one extra.

| Insert | Lower half, shown sorted | Upper half, shown sorted | Median |
|---:|---|---|---:|
| 5 | 5 | Empty | 5 |
| 1 | 1 | 5 | 3 |
| 5 | 1, 5 | 5 | 5 |
| 9 | 1, 5 | 5, 9 | 5 |

A heap only guarantees the root is the extreme element. The table shows the halves sorted so you can inspect the boundary.

```python
from fractions import Fraction
from heapq import heappop, heappush


class Median:
    def __init__(self):
        self.low, self.high = [], []

    def add(self, value):
        if not self.low or value <= -self.low[0]:
            heappush(self.low, -value)
        else:
            heappush(self.high, value)
        if len(self.low) > len(self.high) + 1:
            heappush(self.high, -heappop(self.low))
        elif len(self.high) > len(self.low):
            heappush(self.low, -heappop(self.high))
        return self.median()

    def median(self):
        if not self.low:
            raise ValueError("empty stream")
        if len(self.low) > len(self.high):
            return -self.low[0]
        return Fraction(-self.low[0] + self.high[0], 2)


stream = Median()
assert [stream.add(x) for x in [5, 1, 5, 9]] == [5, 3, 5, 5]
other = Median()
assert other.add(-3) == -3
assert other.add(2) == Fraction(-1, 2)
```

**Why one move is enough.** Before insertion the sizes differ by at most one. A single insertion can break the size rule by only one element. Moving the largest lower value up or the smallest upper value down repairs the sizes without breaking the ordering rule. Duplicate values can legitimately sit on both sides. Using a fraction preserves an exact half for integer inputs.

**Cost and follow-up.** Under fixed-size arithmetic assumptions, insertion takes O(log n), querying takes O(1), and storing all observations costs O(n). If values are small integers in a fixed range, a histogram can keep exact counts per value instead. For an unbounded stream with an approximate answer, a quantile sketch such as KLL stores a compressed sample with weights. Ask about acceptable **rank error**. Being within one percentile of the middle can still mean a large difference in value when the distribution has a gap.

[↑ Choose another round](#choose-a-round)

## Sliding-window statistics engine

**What to explain first.** The window is (now − width, now]. An event exactly at the left edge has expired. Time advances even when no new event arrives, so perform expiration on both insertion and query. This answer assumes integer values, one ordered stream and nondecreasing timestamps across both operations.

Use a first-in, first-out queue (FIFO) to remember every live event and a running sum for the mean. To find the maximum quickly, maintain a second queue of candidates in decreasing value order. A later, larger value makes a smaller earlier one irrelevant as a future maximum. The later value will still be present for as long as the earlier one is present.

For a width of five seconds, walk through two identical maxima. Keep distinct event IDs so expiring one cannot remove the wrong copy.

| Action | Live values | Maximum candidates as value@time | Mean | Maximum |
|---|---|---|---:|---:|
| Add 7 at 0 | 7 | 7@0 | 7 | 7 |
| Add 3 at 1 | 7, 3 | 7@0, 3@1 | 5 | 7 |
| Add 7 at 2 | 7, 3, 7 | 7@0, 7@2 | 17/3 | 7 |
| Query at 5 | 3, 7 | 7@2 | 5 | 7 |
| Query at 7 | Empty | Empty | Undefined | Undefined |

```python
from collections import deque
from itertools import count


class Window:
    def __init__(self, width):
        if width <= 0:
            raise ValueError("width must be positive")
        self.width, self.last = width, None
        self.events, self.peaks = deque(), deque()
        self.ids = count()
        self.total = 0

    def _advance(self, now):
        if self.last is not None and now < self.last:
            raise ValueError("time went backwards")
        self.last = now
        while self.events and self.events[0][0] <= now - self.width:
            _, ident, value = self.events.popleft()
            self.total -= value
            if self.peaks[0][1] == ident:
                self.peaks.popleft()

    def add(self, now, value):
        self._advance(now)
        event = (now, next(self.ids), value)
        self.events.append(event)
        self.total += value
        while self.peaks and self.peaks[-1][2] < value:
            self.peaks.pop()
        self.peaks.append(event)

    def stats(self, now):
        self._advance(now)
        if not self.events:
            return None, None
        return self.total / len(self.events), self.peaks[0][2]


window = Window(5)
window.add(0, 7)
window.add(1, 3)
window.add(2, 7)
assert window.stats(5) == (5, 7)
assert window.stats(7) == (None, None)
window.add(8, -4)
window.add(8, -2)
assert window.stats(8) == (-3, -2)
assert window.stats(100) == (None, None)
```

**Why two queues?** At second 2, the value 3 can never win the maximum again. It still contributes to the mean until second 6. Dropping it from both queues would make the reported mean wrong. Keeping all events in the FIFO and only possible winners in the candidate deque separates these responsibilities.

**Cost and follow-up.** Each event enters each deque once and leaves at most once. That gives amortized O(1) updates and queries, though a single query after a long pause can expire all k live events in O(k) time. Space is O(k). A duration alone cannot bound k if arrivals are unlimited. Out-of-order timestamps break the expiration argument. Ask whether the service should buffer late arrivals, reject them or revise earlier answers.

[↑ Choose another round](#choose-a-round)

## Review your solution

Run the demonstration in the table and add one failure test of your own. Explain which operation changes shared state, what bounds memory under sustained load and how a caller learns that work failed. For another round, combine the token bucket with the crawler and explain where a worker waits without holding the visited-set lock.

*Last reviewed: 2026-12-17*

[← 1.5 Algorithmic Problem-Solving Patterns](algorithmic-problem-solving-patterns.md)

**Next:** [2.1 Language Internals](../02-python-deep-knowledge/language-internals.md)
