[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.9 Parallel Data Processing

A report takes ten minutes on one worker. You split the input into four files and give each file to a separate worker. The result arrives in six minutes, and the reported mean has changed. Those are two separate problems. First establish whether the workers computed the same quantity. Then investigate why four workers delivered less than a twofold speedup.

## Decide what can run independently

A **partition** is a subset of the work assigned to one task. A **worker** is the thread, process or machine that executes a task. One worker can handle many partitions over time. Keeping these ideas separate lets the system retry a failed partition on another worker without changing what the partition means.

Imagine drawing a line through the middle of a price file. Which calculations can each side complete without seeing the other side?

| Calculation | What a partition can produce | What must cross the boundary |
|---|---|---|
| Validate each price against a fixed grid | Valid rows and rejection counts | Shared grid definition |
| Count accepted observations | Local count | Counts to add |
| Calculate mean and variance | Count, mean and M2 | All three values |
| Find the latest quote per symbol | Best eligible record for each local symbol | Candidate records with ordering fields |
| Calculate adjacent price returns | Returns within the partition | Previous valid boundary context for each series |
| Calculate an exact median | Local ordered values or another lossless representation | Enough information to locate the global middle |

A calculation is easy to distribute when each partition can produce a compact summary and there is a correct rule for combining summaries. The rule depends on the question. The average of two local medians, for example, is generally unrelated to the global median.

## Why worker averages fail

Worker A sees one observation of 100. Worker B sees three observations of 200. Their means are 100 and 200. Averaging those means gives 150. That calculation gives equal weight to the two workers.

The four original observations have a total of 700 and a count of four. The global mean is 175. To recover it, multiply each local mean by its count, add those contributions and divide by the combined count. Equivalently, start at 100 and move three quarters of the distance toward 200.

This error often hides in testing because developers divide small arrays into equal halves. It appears once the last partition is shorter or one worker rejects more invalid rows than another. Use the accepted counts after filtering.

### Why worker variances fail too

Both workers report zero local variance. Every value in A equals A's mean, and every value in B equals B's mean. Yet the combined population certainly varies.

Measure distance from the global mean of 175. The first observation contributes (100 − 175)² = 5,625. The other three contribute 3 × (200 − 175)² = 1,875. The global M2 is 7,500. Dividing by four gives a population variance of 1,875.

All the spread in this example lies **between** partitions. A correct merge must account for variation inside each partition and for the distance between their centers.

## Merge sufficient statistics

Let the two counts be nₐ and nᵦ, and let δ be the second mean minus the first. The combined mean lies a fraction nᵦ / (nₐ + nᵦ) of the way from the first mean to the second.

Recall the center-shift argument from [streaming statistics](streaming-statistics.md). Moving a group of n observations from its own mean to another center h units away increases its squared deviation sum by nh². The terms linear in h vanish because the original deviations sum to zero.

The center for A moves by δ × nᵦ / (nₐ + nᵦ). The center for B moves in the opposite direction by δ × nₐ / (nₐ + nᵦ). Square both shifts, multiply by the respective counts and add. The correction simplifies to **δ² × nₐ × nᵦ / (nₐ + nᵦ)**. Add that correction to the two local M2 values.

```python
def combine(a, b):
    na, ma, sa = a
    nb, mb, sb = b
    if not na:
        return b
    if not nb:
        return a
    n = na + nb
    delta = mb - ma
    mean = ma + delta * (nb / n)
    return n, mean, sa + sb + delta**2 * na * nb / n


assert combine((1, 100, 0), (3, 200, 0)) == (4, 175, 7500)
```

An empty partition contributes no observations. Returning the other state avoids dividing by zero or treating a placeholder mean as a measurement. A partition containing a single observation has M2 equal to zero. Merging it with an existing summary gives the single-observation update from the previous section.

## The chapter report needs a different first merge

At cutoff 60, split the five [homework observations](homework/questions.md) so that both workers see B. Give worker A the visible A quote and the earlier sequence for B. Give worker B the later sequence for B, the delayed A update and the stale C record.

| Worker | Eligible local winners | Count | Mean |
|---|---|---:|---:|
| A | A at 100, B at 103 | 2 | 101.5 |
| B | B at 104 | 1 | 104 |

The weighted merge gives (203 + 104) / 3, approximately 102.33. The desired answer is 102. Even a mathematically perfect merge of the local moments answers the wrong question. The partitions contain three contributions for two instruments.

Keep each candidate's symbol, event time, sequence and price. Compare the two B records using event time and then sequence. Both events occurred at 58, so sequence 2 wins. Now the combined snapshot contains A at 100 and B at 104. Only at this point can you summarize the two instruments.

This distinction drives two common partition strategies.

- **Partition by symbol.** Route every observation of an instrument to the same logical partition. Once local winners are known, the sets of instruments are disjoint. You can combine their moments directly. A heavily traded symbol can make one partition disproportionately expensive.
- **Partition by time or file.** Workers can often read independent storage ranges efficiently. A symbol may span many ranges, so exchange local winners and group them by symbol before computing moments. Moving intermediate records between workers is often called a shuffle.

Choose a partition based on the information needed at the next step. A local summary that discards instrument identity has removed the evidence needed to resolve overlaps.

## Merge order, retries and determinism

An operation is **associative** when regrouping its operands preserves the result. It is **commutative** when swapping them preserves the result. It is **idempotent** when combining a value with itself has the same effect as including it once.

Selecting the greater of two observations under a complete, consistent ordering has all three properties. Adding counts is associative and commutative in exact arithmetic but fails the third test. Adding a partition twice doubles its contribution. If two records have the same source identity and conflicting prices, treat that as a data conflict under this chapter's contract. Choosing whichever worker finishes first makes a replay unpredictable.

Assign each logical partition a stable identifier tied to the input snapshot and range. A retry can produce a new attempt, but only one successful result for that partition should enter the reduction. Before publishing, compare the accepted partition IDs against the expected set. An accidental omission can look like an unusually quiet market.

A balanced reduction over eight states uses four merges in the first round, two in the second and one in the last. Seven merges are required, but only three rounds lie on the longest dependency path. Floating-point rounding means that two mathematically equivalent trees can differ in their final bits. Fix the tree when exact replay matters, or declare a tolerance and still compare keys and counts exactly.

## Plan around the slowest worker

Suppose a serial report spends two minutes reading shared metadata and writing output, plus eight minutes processing records. Even with perfect division of those eight minutes, four workers need at least 2 + 8/4 = 4 minutes. The maximum speedup here is 10/4 = 2.5. With arbitrarily many workers the two-minute serial portion still limits the speedup to five.

This reasoning is known as **Amdahl's law**. For a fixed workload, if a fraction s must remain serial, the ideal speedup on p workers is 1 divided by (s + (1 − s)/p). Real coordination, copying and contention add more time.

Now suppose the parallel tasks take one, one, two and four minutes. With a final merge that waits for all workers, the parallel phase lasts at least four minutes. Add the two-minute serial phase and the six-minute result at the start of this section is explained. More, smaller partitions may help distribute work, but each task adds scheduling and communication overhead.

### Choosing an execution model

Threads can overlap storage or network waits and can share buffers inside a process. On conventional GIL-enabled CPython, threads executing CPU-heavy Python bytecode generally compete for the interpreter lock. Native numerical operations may release it or start their own threads.

Separate processes can run Python calculations in parallel, but large arguments may need serialization and copying. On separate machines the same exchange also consumes network bandwidth. Where practical, send a snapshot reference and range to a worker and return the smallest summary that preserves the required information. The [Python executor documentation](https://docs.python.org/3/library/concurrent.futures.html) discusses the boundaries between execution models.

If eight processes each start eight numerical threads, a machine with eight cores can spend considerable time managing 64 runnable threads. Memory bandwidth may saturate even sooner. Measure elapsed time, peak memory, bytes transferred, records accepted per partition and the slowest task. Compare with the sequential baseline using the same input and the same definition of correctness.

**Study question.** A job becomes faster after you increase the worker count, but its valid instrument count drops by 2%. Should you accept the speedup? Compare partition coverage, boundary records and the winners for the missing symbols first. Numerical rounding in a mean cannot explain a changed integer count.

*Last reviewed: 2026-12-17*

[← 13.8 Streaming Statistics](streaming-statistics.md)

**Next:** [13.10 Data Reproducibility](data-reproducibility.md)
