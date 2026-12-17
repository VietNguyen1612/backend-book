[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.4 Vectorization

Given an array shaped (times, instruments), compute the simple return for each instrument between adjacent rows. Each output uses one current price and its own previous price. That dependency determines which slices to pair.

## Move the loop into array operations

```python
import numpy as np


def returns(prices):
    x = np.asarray(prices, dtype=np.float64)
    if x.ndim != 2:
        raise ValueError("expected time by instrument")
    before, after = x[:-1], x[1:]
    valid = np.isfinite(before) & np.isfinite(after) & (before > 0) & (after > 0)
    out = np.full(before.shape, np.nan)
    np.subtract(after, before, out=out, where=valid)
    np.divide(out, before, out=out, where=valid)
    return out


result = returns([[100, 0], [101, 10], [101, 12]])
np.testing.assert_allclose(result, [[0.01, np.nan], [0, 0.2]])
```

This feed requires positive, finite prices. Invalid pairs leave the initialized NaN untouched. The mask prevents division by zero. Selecting between two already computed arrays with np.where would still evaluate the division. The difference-first formula also avoids subtracting one from a rounded ratio near one.

## Budget temporary storage

For T rows and M instruments, work is O(TM). The output and masks also scale with TM. Reusing the output buffer avoids a separate full-size difference array. For larger inputs, carry the final price row of each batch into the next so a cross-batch return appears exactly once.

NumPy compares broadcasting dimensions from the right. A vector of length M scales instruments. To scale each of T rows, reshape weights to (T, 1). Test with T different from M so a reversed axis fails visibly.

*Last reviewed: 2026-12-17*

[← 13.3 NumPy Memory Layout](numpy-memory-layout.md)

**Next:** [13.5 Pandas & Polars Internals](pandas-polars-internals.md)
