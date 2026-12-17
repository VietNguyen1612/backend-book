[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.7 Time-Series Processing

Which quote could a service have used at 10:00? A trade stamped 09:59 but received at 10:01 belongs to the earlier market history. It could only influence the service after arrival.

## Keep two clocks

Store event time and availability time separately in UTC. Keep the exchange timezone and session calendar for daily grouping. Specify whether an observation exactly on a boundary belongs to the earlier or later bucket. Here a decision includes data available at the cutoff. A sequence number resolves equal event times for one instrument.

```python
def quote_at(rows, cutoff, max_age):
    # Each row holds event time, availability time, sequence and price.
    eligible = (r for r in rows if r[0] <= cutoff and r[1] <= cutoff)
    latest = max(eligible, key=lambda r: (r[0], r[2]), default=None)
    if latest is None or cutoff - latest[0] > max_age:
        return None
    return latest[3]


rows = [(55, 56, 1, 100), (59, 61, 2, 101), (59, 62, 3, 102)]
assert quote_at(rows, 60, 5) == 100
assert quote_at(rows, 61, 5) == 101
assert quote_at(rows, 70, 5) is None
```

## Scale the reference calculation

Scanning n quotes for each of d decisions costs O(nd). For feeds where availability never precedes event time, sort by availability and process cutoffs in order. Advance once through newly available quotes and keep the largest (event time, sequence) per instrument. This avoids overwriting a recent observation with an older late arrival. After sorting, the sweep takes O(n + d) expected time for single-instrument lookups.

A historical correction needs its own availability timestamp. Replacing old records in place leaks future knowledge into earlier decisions. Compare a replay from original messages with a replay from the latest snapshot to expose this error.

*Last reviewed: 2026-12-17*

[← 13.6 Apache Arrow & Parquet](apache-arrow-parquet.md)

**Next:** [13.8 Streaming Statistics](streaming-statistics.md)
