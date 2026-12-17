[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.8 Streaming Statistics

A feed supplies one observation at a time. You need a running mean and variance, and keeping every trade exceeds the memory budget. Assume finite inputs and equal weight per trade.

## Derive the update

Keep count n, mean μ and M2, the sum of squared deviations from μ. For a new value x, set δ = x − μ and shift the mean by δ/(n + 1). The old deviations sum to zero, so shifting their center adds only n times the squared shift to M2. Adding the new point's squared deviation and simplifying gives δ × (x − new mean). This is Welford's update.

```python
def moments(values):
    n, mean, m2 = 0, 0.0, 0.0
    for x in values:
        n += 1
        delta = x - mean
        mean += delta / n
        m2 += delta * (x - mean)
    return n, mean, m2


n, mean, m2 = moments([1_000_000_001, 999_999_999])
assert (n, mean, m2) == (2, 1_000_000_000, 2)
assert m2 / n == 1
```

## Choose the denominator

Population variance divides M2 by n for n positive. Sample variance uses n − 1 and requires at least two values. The empty state's zero mean is a placeholder. Report an absent statistic when the denominator is undefined. The algorithm uses O(n) total time and O(1) working space.

Compare trades of one unit at 100 and nine units at 110. The trade mean is 105, while the volume-weighted price is 109. For the latter keep cumulative price times volume and cumulative volume, and check for zero volume. For a rolling window, retain enough history to identify expired observations. A cumulative summary alone cannot tell which value leaves.

*Last reviewed: 2026-12-17*

[← 13.7 Time-Series Processing](time-series-processing.md)

**Next:** [13.9 Parallel Data Processing](parallel-data-processing.md)
