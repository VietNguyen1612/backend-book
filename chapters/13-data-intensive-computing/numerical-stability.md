[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.2 Numerical Stability

Suppose two instruments have prices of 1,000,000,001 and 999,999,999 ticks. Their mean is one billion. Each price differs from the mean by exactly one tick. A report claiming that the prices have zero spread is clearly wrong. Yet a familiar variance formula can produce exactly that answer, even when both inputs reached the report intact.

The previous section explained how numbers are represented. Here we ask a second question. Once the inputs are stored, how much information survives the calculation?

## Precision, accuracy and error

**Precision** describes how finely a representation distinguishes nearby values. **Accuracy** describes how close a result is to the quantity you meant to compute. A report can print twelve decimal places of a badly biased estimate. Those extra digits describe the estimate in more detail without making it more accurate.

Say the correct answer is 200 and the service reports 199.8. The absolute error is 0.2. The relative error is 0.2 divided by 200, or 0.001. Expressed as a percentage, that is 0.1%. The same absolute error on a true value of 0.4 would mean a 50% relative error. When the true value is zero, relative error is undefined.

Before changing the algorithm, identify which quantity matters. A timing service might promise a maximum error of one millisecond. A statistical report might require a relative error for large values and an absolute limit near zero. A count of accepted trades should be exact.

## A sensitive question and an unstable calculation

Two different mechanisms can make an answer unreliable.

**Conditioning** describes how the correct answer changes when the inputs change a little. Consider two measurements of 100.00 and 100.01. Each has an uncertainty of 0.005. Their difference is 0.01, yet the true difference could lie anywhere from zero to 0.02. You could calculate the subtraction with perfect arithmetic and still have little confidence in the relative size of that difference.

**Stability** describes how a chosen algorithm handles the rounding introduced while it works. Suppose the two prices at the start of this section are exact integer observations. There is no measurement uncertainty in the question as stated. If an intermediate operation discards the one-tick difference, a better calculation can help.

A useful diagnostic is to solve a small case twice. First treat the received inputs as exact and calculate a reference answer with integers or rational numbers. Then perturb the inputs by their known measurement uncertainty. The first experiment tests arithmetic. The second tests how informative the data can be.

## Trace the lost unit

Imagine a ledger export containing two offsetting adjustments and a one-unit fee. The exact total is one. In binary64 the gap between neighboring values near 10¹⁶ is two.

| Step | Exact running total | Stored running total |
|---|---:|---:|
| Start | 0 | 0 |
| Add 10¹⁶ | 10¹⁶ | 10¹⁶ |
| Add 1 | 10¹⁶ + 1 | 10¹⁶ |
| Subtract 10¹⁶ | 1 | 0 |

The final subtraction is exact for the numbers it receives. The loss occurred one step earlier. The subtraction removed the large part the two operands shared, leaving the earlier rounding error as significant as the entire answer. This is **catastrophic cancellation**.

Reorder the same three terms so the large adjustments cancel first. The intermediate result is zero, to which the fee can be added exactly. Ordinary addition over real numbers is associative. Floating-point addition rounds intermediate values, so changing the grouping can change the result.

```python
from math import fsum, log1p

large = 1e16
assert (large + 1.0) - large == 0.0
assert fsum([large, 1.0, -large]) == 1.0

change = 1e-18
assert 1.0 + change == 1.0
assert log1p(change) > 0
```

The more accurate sum keeps several partial sums, allowing small contributions to survive until they can affect the result. It cannot recover a contribution that was already missing from a supplied input. [Python's mathematical functions](https://docs.python.org/3/library/math.html) describe the behavior and limitations of these operations.

## What changes when there are millions of values?

A left-to-right sum repeatedly adds each new value to an accumulator that may have grown much larger. In a long sequence of positive values, the gap between neighboring accumulator values grows too. Eventually small increments can vanish.

There are several ways to organize a reduction, which is an operation that combines many values into a smaller result.

| Method | How it combines values | Trade-off |
|---|---|---|
| Sequential addition | Add each term to one running total | Very little state, potentially long chains of rounding |
| Pairwise summation | Combine neighboring pairs, then pairs of partial totals | Shorter chains and natural parallelism |
| Compensated summation | Estimate the rounding lost at a step and carry a correction forward | More arithmetic per update |
| Exact integer summation | Keep the total in a common integer unit | Requires a safe accumulator range and a compatible unit |

For eight inputs, a left-to-right grouping has seven successive additions on the path from the first input to the result. A balanced grouping has three levels. Both perform seven additions in total. Pairwise reduction limits the number of rounding steps on each path. It cannot guarantee a more accurate answer for every possible ordering, particularly when signs alternate.

For intuition about compensation, imagine recording only whole units on a running total while keeping the unused fractions on a separate slip. Four increments of 0.25 may each disappear from the main total, yet together they make one full unit. Compensated floating-point algorithms use arithmetic to estimate such residuals. Their effectiveness depends on the algorithm and the sequence.

## Work through the variance failure

Population variance measures the average squared distance from the mean. Squaring prevents positive and negative deviations from cancelling. For observations x₁ through xₙ with mean μ, the definition is the sum of (xᵢ − μ)² divided by n. The unit is the square of the input unit.

Expanding the square gives xᵢ² − 2μxᵢ + μ². The average of the middle term is −2μ² because the average of the observations is μ. This gives a second formula, the mean of the squares minus the square of the mean.

Let B stand for one billion. Work through the two methods for B + 1 and B − 1.

| Quantity | Exact result |
|---|---|
| Mean | B |
| First square | B² + 2B + 1 |
| Second square | B² − 2B + 1 |
| Average square | B² + 1 |
| Square of the mean | B² |
| Difference | 1 |

At B² = 10¹⁸, adjacent binary64 values are 128 apart. The average square and the square of the mean can round to the same number. With other data the rounded subtraction can even produce a small negative variance.

Now use the definition directly. Subtract the mean from each price first. The deviations are +1 and −1. Their squares are 1 and 1, so the mean square deviation is 1. The intermediate values now have the scale of the quantity we care about.

This **two-pass algorithm** is a useful baseline when data can be read twice. First compute a reliable mean. Then accumulate the squared deviations. For a stream that can only be read once, [streaming statistics](streaming-statistics.md) shows how to keep the center up to date.

Blindly replacing negative variances with zero can hide a severe loss of information. Compare against a centered calculation and investigate the scale of the difference before deciding whether a tiny residual is acceptable.

## Small changes, large intermediates

The second half of the example uses a fractional change of 10⁻¹⁸. Adding that change to one rounds back to one. Applying an ordinary logarithm afterwards returns zero. The dedicated function `log1p` receives the small change directly and can evaluate the logarithm of one plus that change without first discarding it. For a finite real answer the change must exceed −1.

The reverse problem occurs when converting a small logarithmic change back to a fractional change. Computing an exponential very close to one and then subtracting one can lose the interesting digits. The companion operation `expm1` targets that difference directly.

The same reasoning helps at the other end of the scale. The length of a vector with components 3 × 10²⁰⁰ and 4 × 10²⁰⁰ is 5 × 10²⁰⁰. That answer fits in binary64. Squaring either component directly overflows its range. Factor out 10²⁰⁰ first, calculate the length of the smaller vector (3, 4), then restore the scale. This is why a reliable norm implementation considers intermediate sizes.

## Investigate a suspicious result

A nightly report changes slightly when you increase the number of workers. Start by comparing the exact identifiers, counts and units. Next compare a small sample against a high-accuracy reference. Reverse the order, change the partition boundaries and shift every input by the same constant. A variance should remain unchanged under translation in exact arithmetic.

If the differences appear only after adding a large offset, suspect the choice of formula. If the selected records differ, inspect filtering and tie-breaking first. If a large offset already collapses distinct observations when they are loaded, changing the summation algorithm comes too late.

**Study question.** A report changes from 10,000.000001 to 10,000.000002. Is that acceptable? You need the output unit, downstream use, error budget and an independent reference. The number of displayed digits alone cannot answer the question.

*Last reviewed: 2026-12-17*

[← 13.1 Floating-Point Arithmetic](floating-point-arithmetic.md)

**Next:** [13.3 NumPy Memory Layout](numpy-memory-layout.md)
