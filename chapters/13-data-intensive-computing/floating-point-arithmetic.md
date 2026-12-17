[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.1 Floating-Point Arithmetic

A feed sends a price of 0.10 and a tick size of 0.01. Adding the tick ten times and comparing with 0.20 looks like an easy test. Its outcome depends on how the numbers entered the program.

## Choose the unit before the type

A typical Python float uses binary64 with 53 bits of significand precision. A finite binary fraction has a power-of-two denominator. Reducing 0.1 leaves 1/10, so the stored value is rounded. Display formatting can hide the difference. Inspect it with [Python's floating-point tools](https://docs.python.org/3/tutorial/floatingpoint.html).

```python
from decimal import Decimal
from math import isclose, ulp

assert 0.1 + 0.2 != 0.3
assert isclose(0.1 + 0.2, 0.3, rel_tol=1e-12)
assert Decimal("0.10") + Decimal("0.20") == Decimal("0.30")
assert ulp(float(2**53)) == 2.0
```

At 2⁵³, the next larger binary64 value is two units away. Converting a nanosecond timestamp near 10¹⁸ to float can therefore collapse distinct events. Keep timestamps as integers and subtract before converting elapsed time to seconds.

## Define equality per field

Use integer tick counts when the grid is fixed. For decimal inputs, parse the text directly, define the rounding rule and reject off-grid values before converting to ticks. Constructing Decimal from a float preserves the approximation. For measured quantities compare with a relative tolerance and an absolute floor near zero, both derived from the allowed error.

Try comparing two near-zero residuals with only a relative tolerance. Then add an absolute tolerance in the unit of the residual. Decide separately how to handle NaN and infinity before sorting or aggregating a feed.

*Last reviewed: 2026-12-17*

[← 12.2 Career Progression](../12-soft-skills-career/career-progression.md)

**Next:** [13.2 Numerical Stability](numerical-stability.md)
