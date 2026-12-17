[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 1.5 Algorithmic Problem-Solving Patterns

Suppose an interviewer asks for the largest request latency in the last minute. A running maximum works until the slowest request expires. What information should survive that expiration? Section 1.5.5 answers this question for a fixed number of observations. Try adapting it to timestamps.

These problems build on [data structures](data-structures.md) and [complexity analysis](algorithms-and-complexity.md). For practice, read just the recognition paragraph, write a small exhaustive solver, then identify the work you can safely skip. Each Python block runs independently. Bounds count auxiliary space separately from returned output and assume constant-time machine arithmetic and expected constant-time hash operations.

## 1.5.1 Two Pointers

**Recognition.** Find two distinct positions in a sorted list of amounts whose sum equals a target. Sorted order lets a single comparison eliminate many pairs.

**Brute force.** Try every pair of indices in O(n²) time.

**Derivation.** Start with the smallest and largest remaining amounts. For target 9 in [1, 3, 6, 10], 11 is too large, then 7 is too small, leaving 3 + 6.

**Correctness.** If the sum is too large, even the smallest partner fails with the right endpoint. Discard it. The symmetric argument eliminates the left endpoint when the sum is too small. Any surviving solution stays inside the interval.

```python
def pair_sum(values, target):
    left, right = 0, len(values) - 1
    while left < right:
        total = values[left] + values[right]
        if total == target:
            return left, right
        if total < target:
            left += 1
        else:
            right -= 1
    return None


assert pair_sum([1, 3, 6, 10], 9) == (1, 2)
assert pair_sum([4], 8) is None
```

**Cost and edges.** O(n) time, O(1) space. Empty input yields no pair. Equal values at different indices are valid. Sorting unsorted input would change the original indices.

**Follow-ups.** How would you preserve indices for unsorted input? How would you count every matching pair with duplicates?

## 1.5.2 Sliding Window

**Recognition.** Find the longest contiguous run of requests whose total byte count fits a budget. Sizes and budget are nonnegative.

**Brute force.** Grow a new running sum from every start in O(n²) time.

**Derivation.** Extend the previous window by one request. While over budget, refund the oldest request. Record the width only after restoring feasibility.

**Correctness.** An over-budget start can never recover as more nonnegative sizes arrive. The first surviving start therefore gives the longest feasible window ending here. Taking the best across all ends covers the optimum.

```python
def longest_run(sizes, budget):
    left = used = best = 0
    for right, size in enumerate(sizes):
        used += size
        while used > budget:
            used -= sizes[left]
            left += 1
        best = max(best, right - left + 1)
    return best


assert longest_run([2, 1, 4, 1, 1], 6) == 3
assert longest_run([8, 0, 0], 0) == 2
```

**Cost and edges.** O(n) time because each pointer advances at most n times, O(1) space with indexed input. An oversized item can empty the window. With [5, -4] and budget 1, discarding 5 loses the optimum.

**Follow-ups.** What must you buffer on a stream? How does the invariant change for at most k distinct clients?

## 1.5.3 Prefix Sum & Difference Arrays

**Recognition.** Apply many range increments to n initially empty buckets, then answer many range totals. Use half-open ranges [start, stop).

**Brute force.** Visit every affected bucket for every update and query, costing O(n(u + q)) for u updates and q queries.

**Derivation.** Encode an increment as two changes, +amount at start and −amount at stop. Integrate once to recover bucket values, then again to cache totals before each boundary.

**Correctness.** Each increment contributes exactly between its two changes. Subtracting two cached totals cancels everything before the requested start.

```python
def build_totals(n, updates):
    changes = [0] * (n + 1)
    for start, stop, amount in updates:
        changes[start] += amount
        changes[stop] -= amount
    prefix = [0]
    active = 0
    for i in range(n):
        active += changes[i]
        prefix.append(prefix[-1] + active)
    return prefix


p = build_totals(4, [(0, 3, 2), (1, 4, -1)])
assert p == [0, 2, 3, 4, 3]  # buckets [2, 1, 1, -1]
assert p[3] - p[1] == 2
```

**Cost and edges.** O(n + u + q) time and O(n) space. Require 0 ≤ start ≤ stop ≤ n. The extra slot accepts stop = n. Empty updates cancel themselves.

**Follow-ups.** What if updates and reads alternate? How many corners change for a rectangle in two dimensions?

## 1.5.4 Binary Search on Answer

**Recognition.** Split positive job sizes in order across at most d days. Minimize daily capacity without splitting any job. A feasible capacity remains feasible when increased.

**Brute force.** Simulate every integer capacity from the largest job to the total S, taking O(nS) time.

**Derivation.** Fill each day as far as possible. Search for the first capacity whose simulation uses at most d days.

**Correctness.** After one day greedy covers the longest possible prefix. If it is at least as far ahead after day j, it can cover the remainder of any competing day j + 1 within the same budget. Thus the simulation uses the fewest days. A failed midpoint rules out every smaller capacity, while a successful midpoint remains a candidate.

```python
def capacity(jobs, days):
    if days < 1:
        raise ValueError("need a positive day count")
    low, high = max(jobs, default=0), sum(jobs)
    while low < high:
        mid = (low + high) // 2
        used, load = 1, 0
        for job in jobs:
            if load + job > mid:
                used += 1
                load = 0
            load += job
        if used <= days:
            high = mid
        else:
            low = mid + 1
    return low


assert capacity([3, 2, 2, 4, 1, 4], 3) == 6
assert capacity([], 2) == 0
```

**Cost and edges.** O(n log(S + 1)) time and O(1) space for nonempty lists. One day requires S. With at least n days the largest job determines capacity.

**Follow-ups.** How would you reconstruct the schedule? Which proof step fails if jobs may be reordered?

## 1.5.5 Monotonic Stack & Queue

**Recognition.** Find the next strictly larger latency for each request, or the maximum of each consecutive k requests. Both ask which earlier candidates still matter.

**Brute force.** Scan forward from each index in O(n²), or rescan every window in O(nk).

**Derivation.** Keep unresolved indices on a decreasing stack. A larger arrival answers every smaller index on top. For maxima use a deque so expired candidates can also leave from the front.

**Correctness.** A popped stack index survived every intervening value, so this is its first greater value. In the deque a newer equal or larger value outlives an older one and dominates it in every future window containing both. The front is the largest live candidate.

```python
from collections import deque


def next_greater(xs):
    result = [None] * len(xs)
    stack = []
    for i, x in enumerate(xs):
        while stack and xs[stack[-1]] < x:
            result[stack.pop()] = x
        stack.append(i)
    return result


def maxima(xs, k):
    if k < 1:
        raise ValueError("invalid width")
    candidates = deque()
    for i, x in enumerate(xs):
        while candidates and candidates[0] <= i - k:
            candidates.popleft()
        while candidates and xs[candidates[-1]] <= x:
            candidates.pop()
        candidates.append(i)
        if i + 1 >= k:
            yield xs[candidates[0]]


assert next_greater([3, 3, 4]) == [4, 4, None]
assert list(maxima([5, 2, 2, 1], 2)) == [5, 2, 2]
```

**Cost and edges.** Each index enters and leaves at most once, giving O(n) time. Stack space is O(n), deque space O(k). Equal values explain the different comparisons. Widths above n yield no windows.

**Follow-ups.** How do you return the earliest index on ties? How would expiration work for ordered timestamps?

## 1.5.6 Heap & Top-K

**Recognition.** Keep the k largest response times from an input too large to sort in memory.

**Brute force.** Materialize and sort all n values in O(n log n) time and O(n) storage.

**Derivation.** The weakest retained value is the admission threshold. Put it at the root of a min-heap. Sort only the winners for presentation.

**Correctness.** Before the heap fills it holds every observation. Afterwards a value no larger than the root cannot improve the top k. A larger value displaces exactly the smallest winner, preserving the invariant.

```python
from heapq import heappush, heapreplace


def top_k(stream, k):
    if k <= 0:
        return []
    heap = []
    for x in stream:
        if len(heap) < k:
            heappush(heap, x)
        elif x > heap[0]:
            heapreplace(heap, x)
    return sorted(heap, reverse=True)


assert top_k(iter([4, 1, 7, 7, 5]), 3) == [7, 7, 5]
```

**Cost and edges.** For positive k and m = min(n, k), O(n log(m + 1)) time including final sorting and O(m) space. Duplicates occupy separate slots. Short streams return every item.

**Follow-ups.** How would you retain request IDs on ties? Can workers merge their local top k lists exactly?

## 1.5.7 Interval Problems

**Recognition.** Combine overlapping outage reports into disjoint periods so downtime is counted once.

**Brute force.** Repeatedly search all pairs for a merge, potentially O(n³) time.

**Derivation.** Sort by start. Only the last merged period can still overlap a new report. Extend its end using the maximum to handle nesting.

**Correctness.** Once the next start exceeds the current end, every later start also exceeds it. That period is final. Otherwise the union is continuous, so replacing both by their outer boundaries preserves coverage.

```python
def merge_periods(periods):
    merged = []
    for start, end in sorted(periods):
        if start > end:
            raise ValueError("reversed interval")
        if start == end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    return merged


assert merge_periods([(2, 3), (1, 5), (5, 7)]) == [[1, 7]]
```

**Cost and edges.** O(n log n) time and O(n) sorting space. Adjacent half-open periods coalesce because there is no gap. Empty periods contribute nothing.

**Follow-ups.** How would you preserve adjacent bookings separately? How would you find peak concurrent usage?

## 1.5.8 Fast & Slow Pointers

**Recognition.** Each state has at most one successor. Find the entry of a linked-list cycle without storing visited nodes.

**Brute force.** Keep an identity set and return the first repeated node in O(n) time and space.

**Derivation.** Advance one pointer twice as fast as the other. After a meeting, restart one pointer at the head and advance both one step at a time.

**Correctness.** Inside a cycle of length L the relative gap closes by one modulo L each step. At a meeting after t slow steps, the extra t steps form whole laps. If the entry is a steps from the head, the meeting is (t − a) mod L past it. Another a steps puts both pointers at the entry.

```python
from types import SimpleNamespace


def cycle_entry(head):
    slow = fast = head
    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next
        if slow is fast:
            slow = head
            while slow is not fast:
                slow, fast = slow.next, fast.next
            return slow
    return None


node = SimpleNamespace(next=None)
assert cycle_entry(node) is None
node.next = node
assert cycle_entry(SimpleNamespace(next=node)) is node
```

**Cost and edges.** O(n) time for n distinct reachable nodes, O(1) space. Empty lists terminate immediately. Compare identity because different nodes can store equal data.

**Follow-ups.** How do you measure cycle length? Can you apply this to a deterministic function on integers?

## 1.5.9 BFS & DFS

**Recognition.** From a service, find minimum call counts to dependencies (breadth-first search) or all reachable services (depth-first search). Edges have equal cost.

**Brute force.** Enumerate simple paths and retain the shortest per destination. A complete graph can generate factorially many paths.

**Derivation.** Share a visited set across paths. A FIFO queue explores distance layers. A LIFO stack follows a branch before returning to pending work.

**Correctness.** BFS removes vertices in nondecreasing distance, so a shorter route would have discovered each neighbor earlier. DFS expands every discovered vertex. Any missed reachable path would have a first missed vertex whose predecessor was expanded, a contradiction.

```python
from collections import deque


def hops(graph, start):
    distance = {start: 0}
    queue = deque([start])
    while queue:
        u = queue.popleft()
        for v in graph.get(u, ()):
            if v not in distance:
                distance[v] = distance[u] + 1
                queue.append(v)
    return distance


def reachable(graph, start):
    seen, stack = {start}, [start]
    while stack:
        u = stack.pop()
        for v in graph.get(u, ()):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return seen


g = {"api": ["db", "auth"], "auth": ["api", "db"]}
assert hops(g, "api") == {"api": 0, "db": 1, "auth": 1}
assert reachable(g, "api") == {"api", "auth", "db"}
```

**Cost and edges.** O(V + E) time and O(V) space on the reachable adjacency lists. Mark on insertion to handle cycles and parallel edges. Missing keys are sinks. Disconnected vertices stay absent.

**Follow-ups.** How do you return the actual shortest path? What changes for weighted edges?

## 1.5.10 Topological Sorting

**Recognition.** Produce a build order where each prerequisite precedes its dependent. An edge (a, b) means a must finish before b.

**Brute force.** Test all V! permutations against every edge.

**Derivation.** Count unfinished prerequisites per task. Queue zero-count tasks and decrement their dependents when emitted. This is Kahn's algorithm.

**Correctness.** Counts equal incoming edges from unprocessed vertices. Only ready vertices are emitted. If work remains with no ready vertex, following remaining predecessors must revisit a vertex, proving a cycle.

```python
from collections import deque


def build_order(tasks, edges):
    degree = dict.fromkeys(tasks, 0)
    after = {task: [] for task in degree}
    for a, b in edges:
        after[a].append(b)
        degree[b] += 1
    ready = deque(t for t in degree if degree[t] == 0)
    order = []
    while ready:
        task = ready.popleft()
        order.append(task)
        for child in after[task]:
            degree[child] -= 1
            if degree[child] == 0:
                ready.append(child)
    if len(order) != len(degree):
        raise ValueError("dependency cycle")
    return order


assert build_order(["test", "build"], [("build", "test")]) == ["build", "test"]
```

**Cost and edges.** O(V + E) time and space including adjacency construction. Declare all endpoints or get a KeyError. Isolated tasks are ready immediately. Self-loops fail the final check.

**Follow-ups.** How would you choose the alphabetically first valid order? How could you report an actual cycle?

## 1.5.11 Union-Find

**Recognition.** Links arrive between numbered machines. After each undirected addition, report the number of connected groups.

**Brute force.** Recompute components by traversal after each of m additions in O(m(n + m)) total time.

**Derivation.** Start with n singleton trees. Attach the smaller root to the larger and shorten paths while looking up representatives. Maintain a separate count.

**Correctness.** Each tree represents one component. Redirecting a node to its grandparent preserves its root. An edge between different roots joins exactly two components. An edge inside one tree changes nothing.

```python
def group_counts(n, links):
    parent, size = list(range(n)), [1] * n
    count = n

    def find(x):
        while x != parent[x]:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in links:
        a, b = find(a), find(b)
        if a != b:
            if size[a] < size[b]:
                a, b = b, a
            parent[b] = a
            size[a] += size[b]
            count -= 1
        yield count


assert list(group_counts(4, [(0, 1), (1, 0), (2, 3), (1, 3)])) == [3, 3, 2, 1]
```

**Cost and edges.** O(n + m α(n)) amortized time with size weighting and path halving, where α is the inverse Ackermann function. Space is O(n). Require IDs from 0 through n − 1. Duplicate links and self-links leave counts unchanged.

**Follow-ups.** How would you expose component sizes? Why is deleting a link harder?

## 1.5.12 Backtracking

**Recognition.** Enumerate every subset of distinct positive job sizes that exactly fills a budget. Each job is usable once.

**Brute force.** Sum every subset independently in O(n 2ⁿ) time.

**Derivation.** Carry the remaining budget through the search. Sort sizes so the first oversized choice rules out all later choices. Undo each choice before exploring its sibling.

**Correctness.** Each subset has one increasing sequence of indices. Recursing from the next index visits it once. Positive sizes cannot repair an overshoot or extend a completed solution.

```python
def bundles(sizes, target):
    values = sorted(sizes)
    path = []

    def visit(start, remaining):
        if remaining == 0:
            yield tuple(path)
            return
        for i in range(start, len(values)):
            if values[i] > remaining:
                break
            path.append(values[i])
            yield from visit(i + 1, remaining - values[i])
            path.pop()

    yield from visit(0, target)


assert list(bundles([5, 3, 2, 1], 5)) == [(2, 3), (5,)]
assert list(bundles([], 0)) == [()]
```

**Cost and edges.** O(n log n + 2ⁿ + L) time including L emitted elements, O(n) working space. Zero budget yields the empty subset. Repeated sizes can produce duplicate tuples. Deep recursion can hit Python's recursion limit.

**Follow-ups.** How would you skip equivalent siblings? What can you cache if only the count matters?

## 1.5.13 Dynamic Programming Patterns

**Recognition.** Maximize the reward from a sequence of maintenance slots where adjacent slots conflict. Many choices lead to the same remaining suffix.

**Brute force.** Branch on skipping or taking each available slot. This repeats subproblems exponentially often.

**Derivation.** Let F(i) be the best reward from the first i slots. Skipping gives F(i − 1). Taking gives reward i plus F(i − 2). Memoization stores these answers on demand. Tabulation fills them in order. Only two previous answers are live.

**Correctness.** Every solution either omits the last slot or includes it and excludes its neighbor. Both branches combine a feasible prefix with a legal decision. By induction from the empty prefix, the larger value is optimal.

```python
def best_reward(rewards):
    older = previous = 0
    for reward in rewards:
        older, previous = previous, max(previous, older + reward)
    return previous


assert best_reward([4, 5, 4]) == 8
assert best_reward([-3, -1]) == 0
```

**Cost and edges.** O(n) time and O(1) space. Empty and all-negative inputs return zero because skipping every slot is allowed. Keeping only two scores loses the chosen indices.

**Follow-ups.** How would you recover the chosen slots? What if the first and last slots conflict too?

## 1.5.14 Greedy Algorithms

**Recognition.** Choose the maximum number of nonoverlapping meetings in one room. Each meeting has equal value and positive duration.

**Brute force.** Check every subset for conflicts, using O(n 2ⁿ) time after sorting.

**Derivation.** An early start can block a whole day. Instead choose the earliest finish among feasible meetings, leaving the most time for later ones.

**Correctness.** Exchange the first meeting in an optimal schedule for the greedy choice. It finishes no later, so the remaining schedule still fits. Apply the same exchange to the remaining suffix.

```python
def schedule(meetings):
    end = None
    for start, stop in sorted(meetings, key=lambda pair: pair[1]):
        if end is None or start >= end:
            yield start, stop
            end = stop


assert list(schedule([(1, 6), (2, 3), (3, 5)])) == [(2, 3), (3, 5)]
```

**Cost and edges.** O(n log n) time and O(n) sorting space. Touching endpoints are compatible. Finish-time ties permit several optimal schedules. If the long meeting above pays 10 and the others pay 1 each, the exchange loses value.

**Follow-ups.** What recurrence handles unequal rewards? How would you compute the minimum number of rooms to host everyone?

## 1.5.15 Trie

**Recognition.** Repeatedly find the longest registered string prefix of a key, such as the most specific matching configuration override.

**Brute force.** Compare against all P prefixes in O(Pm) worst-case time per key of length m.

**Derivation.** Share comparisons by storing one outgoing edge per next character. Mark complete prefixes and remember the last mark seen during lookup.

**Correctness.** After i transitions the node represents exactly the first i characters. A missing edge excludes every longer match. The deepest visited mark is therefore the longest registered prefix.

```python
def make_lookup(prefixes):
    root = {}
    for prefix in prefixes:
        node = root
        for char in prefix:
            node = node.setdefault(char, {})
        node[None] = prefix

    def lookup(key):
        node = root
        best = node.get(None)
        for char in key:
            if char not in node:
                break
            node = node[char]
            best = node.get(None, best)
        return best

    return lookup


lookup = make_lookup(["", "db", "db.read"])
assert lookup("db.replica") == "db"
assert lookup("cache") == ""
```

**Cost and edges.** O(P + total prefix characters) build time and at most that much space, O(m) lookup time and O(1) lookup space. The empty prefix is a fallback. Without a match return None. Character prefixes allow “db” to match “db2”.

**Follow-ups.** How would you enforce dotted segment boundaries? How would path compression affect memory?

## 1.5.16 Bit Manipulation

**Recognition.** Every integer event ID appears twice except one that appears once. Find the singleton in one pass.

**Brute force.** Count each ID by scanning the list again in O(n²) time. A frequency map trades O(n) space for linear time.

**Derivation.** Only parity matters. XOR toggles each set bit of the accumulator, so a second appearance undoes the first.

**Correctness.** XOR is associative and commutative. Regroup equal IDs, use x XOR x = 0, and the remaining ID XOR 0 equals itself.

```python
def singleton(ids):
    result = 0
    for event in ids:
        result ^= event
    return result


assert singleton([9, -3, 0, 9, -3]) == 0
```

**Cost and edges.** O(n) time and O(1) words for fixed-width IDs. For b-bit Python integers allow O(nb) bit work and O(b) bits. Zero and negative IDs work. Empty input also returns zero, so this cannot validate the promise.

**Follow-ups.** How can one differing bit separate two singletons? What replaces parity when others appear three times?

## 1.5.17 Streaming Algorithms

**Recognition.** A replayable event stream may contain a tenant responsible for strictly more than half the traffic. Memory cannot grow with tenant count.

**Brute force.** Count every tenant in a dictionary in O(n) time and O(distinct tenants) space.

**Derivation.** Cancel unlike pairs using a candidate and a balance (Boyer–Moore majority vote). Replay the stream to verify the survivor. Pass a factory that produces the same events each time.

**Correctness.** Removing two unlike events removes at most one majority vote, preserving a strict majority. The balance counts uncancelled copies of one tenant. That survivor is the only possible majority, but cancellation alone cannot prove it won.

```python
def majority(replay):
    candidate = None
    balance = count = 0
    for tenant in replay():
        count += 1
        if balance == 0:
            candidate = tenant
        balance += 1 if tenant == candidate else -1
    if balance and 2 * sum(x == candidate for x in replay()) > count:
        return candidate
    return None


assert majority(lambda: iter("abaca")) == "a"
assert majority(lambda: iter("abc")) is None
```

**Cost and edges.** O(n) time and O(1) words beyond the stream. Reserve None for absence. Ties and empty streams have no winner. Reusing an exhausted iterator breaks verification.

**Follow-ups.** What guarantee survives without replay? How many candidates can exceed one third of traffic?

## 1.5.18 Randomized Algorithms

**Recognition.** Select one uniformly random event from an unknown-length, single-pass stream. Every position deserves equal probability.

**Brute force.** Buffer all n events and draw a random index, using O(n) time and space.

**Derivation.** Keep a reservoir of one item. At position i, replace it with probability 1/i. Inject a random generator so tests can reproduce decisions.

**Correctness.** The first item wins initially. If each earlier position had probability 1/(i − 1), its new probability is that value times (i − 1)/i, exactly 1/i. The new item gets the same chance directly.

```python
from random import Random


def sample_one(stream, rng):
    i = 0
    for i, event in enumerate(stream, 1):
        if rng.randrange(i) == 0:
            chosen = event
    if i == 0:
        raise ValueError("empty stream")
    return chosen


assert sample_one(iter(["only"]), Random(7)) == "only"
```

**Cost and edges.** O(n) expected time and O(1) words for machine-sized counts. Duplicate values gain probability per occurrence. An empty stream raises ValueError.

**Follow-ups.** How would you sample k positions without replacement? How should you combine samples from shards of unequal sizes?

*Last reviewed: 2026-12-17*

[← 1.4 Networking](networking.md)

**Next:** [1.6 Practical Implementation Interviews](practical-implementation-interviews.md)
