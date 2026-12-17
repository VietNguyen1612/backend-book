[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 1.6 Practical Implementation Interviews

At around five years of experience, practice translating several concepts into one working component under time pressure. These exercises build on [problem-solving patterns](algorithmic-problem-solving-patterns.md). For the concurrent tasks, review [async programming](../02-python-deep-knowledge/async-programming.md) and [operating systems](operating-systems.md).

Try a 45-minute round. Spend five minutes agreeing on the API, error behavior and one invariant, 25 implementing the smallest complete version, ten testing it and five explaining the trade-offs. The difficulty ratings assume a single process. Use a fake clock, scripted fetcher or synchronization barrier wherever timing matters.

## Choose a round

| Implementation exercise | Difficulty | Core requirement | Test to demonstrate |
|---|---|---|---|
| LRU cache from scratch | Medium | Implement O(1) average get and put with a map and doubly linked list. Reads and overwrites refresh recency. | At capacity two, insert A and B, read A, insert C. Only B disappears. |
| TTL cache with automatic expiration | Medium | Store deadlines in a heap. Wake a cleanup worker for the earliest deadline and reject expired reads even if cleanup lags. | Renew A before its original expiry. Advance past the old deadline, then the new one. Check removal without a read. |
| Token bucket rate limiter | Medium | Refill from elapsed monotonic time, cap at burst capacity and debit atomically. Preserve fractional credit. | Drain a bucket at two tokens per second. Reject at 250 ms and accept at 500 ms after draining. |
| Thread-safe connection pool | Medium–Hard | Bound open and pending connections, wait with a timeout and return leases through a context manager. | With one slot occupied, time out a second borrower. Raise inside the first lease and borrow again. |
| Async task scheduler | Hard | Run coroutine factories by deadline with bounded concurrency, cancellation and graceful shutdown. | While sleeping for a late task, enqueue an earlier one. Cancel the late task and verify it never starts. |
| Concurrent web crawler | Medium–Hard | Traverse a simulated site with bounded workers. Normalize fragments and reserve each URL before scheduling. | Two pages link to the same third page, which links back. Fetch each once even if another link fails. |
| In-memory key-value database | Medium–Hard | Support get, set, delete and one transaction per client. Keep a private write set with deletion markers and commit atomically. | Delete A inside a transaction. Another client still sees A. Roll back and confirm both see A. |
| Publish-subscribe message broker | Medium–Hard | Fan out ordered messages to bounded queues per subscription. Drop the newest on overflow and count drops. | Stall one subscriber. A fast subscriber still gets all messages in order. |
| Dependency execution engine | Medium–Hard | Validate the DAG before running work. Schedule a node only after every parent succeeds. Skip descendants of failures. | In a diamond graph, fail one branch. Its sibling completes and the join never starts. |
| Streaming median calculator | Hard | Balance a lower max-heap and upper min-heap. Return the median after each insert in O(1) query time. | Insert 5, 1, 5, 9. Expect 5, 3, 5, 5. Explain how to avoid storing all values if approximation is allowed. |
| Sliding-window statistics engine | Medium–Hard | For ordered events in (now − width, now], track mean and maximum using a FIFO, running sum and monotonic deque. | Expire the first of two identical maxima exactly at the boundary. The second remains. Advance through an idle gap. |
| React virtualized data table | Medium–Hard | Render visible fixed-height rows plus overscan. Maintain full scroll height and use stable record IDs. | Scroll near the end of 100,000 rows, resize and filter to ten. Clamp the scroll position and check selection by ID. |

## Worked interview discussion

Consider renewing a TTL cache entry. A write at second 0 stores A until second 5. At second 3 another write extends A until second 13. A worker that blindly deletes by key at second 5 loses a live value.

Use a unique increasing generation per write. Under the same lock, update the map and push (deadline, generation, key) onto the heap. On wake, pop due records and remove a key only if its stored generation matches. A globally increasing counter also handles deleting and recreating a key. Signal the worker when the earliest deadline changes and on shutdown.

The map has expected constant-time lookup, while each heap push or pop costs O(log h) for h pending deadlines. Renewing one hot key can grow h far beyond the live key count. Discuss rebuilding the heap from the map when stale records dominate. Test the expiry logic with a callable clock and an explicit cleanup step, then separately test worker wakeup and termination.

## Review your solution

Run the demonstration in the table and add one failure test of your own. Explain which operation changes shared state, what bounds memory under sustained load and how a caller learns that work failed. For another round, combine the token bucket with the crawler and explain where a worker waits without holding the visited-set lock.

*Last reviewed: 2026-12-17*

**Next:** [2.1 Language Internals](../02-python-deep-knowledge/language-internals.md)
