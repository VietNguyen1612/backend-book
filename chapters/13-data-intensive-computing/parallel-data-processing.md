[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.9 Parallel Data Processing

Partition a day into files and ask each worker for its mean price. A file with one price of 100 and another with three prices of 200 have a combined mean of 175. Averaging the worker means gives 150. Each worker needs to return its count too.

## Merge sufficient statistics

Use the (count, mean, M2) state from [Streaming Statistics](streaming-statistics.md). Recenter each partition on the combined mean. As in the single-point update, the linear terms vanish. The two squared shifts give the correction below.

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

Each merge takes constant work. For p partitions a balanced reduction has p − 1 merges and logarithmic depth. The identity is an empty partition. Real-number associativity permits any reduction tree, but floating-point rounding can change the low bits. Fix partition boundaries and merge order for repeatable runs.

## Plan around the slowest worker

Start with a sequential baseline. Measure file decoding, computation, serialization and reduction separately. For CPU-heavy Python loops, processes can help if tasks outweigh transfer costs. Pass file ranges to workers and return compact summaries. Native array operations may already use threads, so measure before adding more workers.

Partitioning by symbol keeps each time series together but can overload a worker with a busy symbol. Splitting by time balances work more easily. For returns, pass the predecessor price across the split. For retries, key outputs by partition ID and merge each ID once. The merge above counts a duplicate partition twice.

*Last reviewed: 2026-12-17*

[← 13.8 Streaming Statistics](streaming-statistics.md)

**Next:** [13.10 Data Reproducibility](data-reproducibility.md)
