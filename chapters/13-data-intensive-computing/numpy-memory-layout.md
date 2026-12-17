[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.3 NumPy Memory Layout

Suppose a matrix has a row per timestamp and a column per instrument. A per-instrument calculation walks down a column. Its memory access pattern depends on the array's strides.

## Follow the bytes

A NumPy array describes a buffer with a dtype, shape, starting address and byte strides. For a two-dimensional array, cell (i, j) starts at offset i × row stride + j × column stride relative to the first logical element. See the [NumPy stride definition](https://numpy.org/doc/stable/reference/generated/numpy.ndarray.strides.html).

```python
import numpy as np

prices = np.arange(12, dtype=np.float64).reshape(3, 4)
assert prices.strides == (32, 8)
assert prices.T.strides == (8, 32)
assert np.shares_memory(prices, prices.T)
assert prices[::-1].strides == (-32, 8)
columns = np.ascontiguousarray(prices.T)
assert columns.strides == (24, 8)
assert not np.shares_memory(prices, columns)
```

The original row occupies 32 bytes. A transpose changes the interpretation of axes, leaving consecutive observations of one instrument 32 bytes apart. The contiguous copy packs those observations eight bytes apart. Mutating the transpose would affect the source.

## Decide whether to copy

If you scan a large column repeatedly, packing it can improve cache locality. For a single reduction, copying may cost more than it saves. Benchmark the whole operation, including conversion. For 10 million float64 cells, a separate packed copy adds 80 million bytes of element storage. A small slice can also keep a large parent buffer alive until you copy it or release the view.

*Last reviewed: 2026-12-17*

[← 13.2 Numerical Stability](numerical-stability.md)

**Next:** [13.4 Vectorization](vectorization.md)
