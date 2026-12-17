[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.2 Numerical Stability

Even if every input fits in a float exactly, intermediate operations can erase a small signal. Suppose a day contains two large offsetting adjustments and a one-unit fee.

## Trace the lost unit

```python
from math import fsum, log1p

large = 1e16
assert (large + 1.0) - large == 0.0
assert fsum([large, 1.0, -large]) == 1.0

change = 1e-18
assert 1.0 + change == 1.0
assert log1p(change) > 0
```

The first addition rounds away the fee. The subtraction exposes the earlier error. A more accurate accumulator such as fsum retains small partial sums. For a fractional price change r, log1p computes log(1 + r) accurately even when explicitly forming 1 + r would lose r. Require r greater than −1 for a finite real result.

## Separate data error from algorithm error

For prices 1,000,000,001 and 999,999,999, the population variance is 1. The expression mean(x²) − mean(x)² subtracts quantities near 10¹⁸, where binary64 cannot resolve a unit. Center each observation first, then average the squared deviations. Section 13.8 derives a single-pass version.

Test the result against a small exact reference using integer ticks or fractions. Reverse the input and vary the batch boundaries. If the source already rounded both prices to the same value, even an exact accumulator cannot recover the spread.

*Last reviewed: 2026-12-17*

[← 13.1 Floating-Point Arithmetic](floating-point-arithmetic.md)

**Next:** [13.3 NumPy Memory Layout](numpy-memory-layout.md)
