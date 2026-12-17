[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.5 Pandas & Polars Internals

Two feeds contain the same instruments in different orders. Before choosing a dataframe engine, decide whether identity comes from a label, a position or an explicit key.

## Observe alignment in pandas

A pandas Series associates an array of values with an index. Arithmetic aligns labels, which can require building an index mapping and gathering values into a common order. The [pandas data structures guide](https://pandas.pydata.org/docs/user_guide/dsintro.html) describes alignment.

```python
import pandas as pd

price = pd.Series([10, 20], index=["A", "B"])
size = pd.Series([3, 2], index=["B", "A"])
assert (price * size).to_dict() == {"A": 20, "B": 60}
assert (price.to_numpy() * size.to_numpy()).tolist() == [30, 40]
```

Converting to arrays drops the labels. It may also allocate when columns need a common dtype. Check index uniqueness before aligning. Two repeated keys on each side of a relational join can produce four rows for one instrument.

## Inspect a Polars query plan

In Polars, express identity with columns and joins. A lazy scan builds a plan of expressions before execution. For example, scan daily quotes, filter by venue, select symbol and price, then group by symbol for a mean. Work backwards from the result. The scan needs venue for the predicate and the two aggregation inputs, so it can skip an unused payload column.

Use `explain()` on the lazy frame to check where selection and filtering occur, then `collect()` to execute. [Polars lazy optimizations](https://docs.pola.rs/user-guide/lazy/optimizations/) include projection and predicate pushdown. Whether a filter saves physical reads also depends on the file metadata. Compare row counts, null counts and key order before timing equivalent queries.

*Last reviewed: 2026-12-17*

[← 13.4 Vectorization](vectorization.md)

**Next:** [13.6 Apache Arrow & Parquet](apache-arrow-parquet.md)
