[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.4 Vectorization

A price service collects a new row of prices every second. At the end of a minute it needs the change between every pair of adjacent observations for every instrument. A programmer might describe the work as two nested loops. A numerical analyst might describe the same work as an operation on two overlapping tables. Both descriptions perform essentially the same arithmetic. Why might one be much faster?

## Where the time goes

Suppose a Python loop handles one pair of values at a time. For each pair the interpreter needs to advance the loop, find the objects, determine how their types implement subtraction and division, handle the results and store them. Each individual operation is small. Repeating the surrounding work ten million times can dominate the arithmetic.

**Vectorization** expresses an operation over a collection of values at once. A numerical library can inspect the data type, shape and strides, choose an implementation for the operation, then repeat it over a typed buffer in compiled code. NumPy calls many of its elementwise operations *universal functions*, or ufuncs.

Three ideas are easy to confuse.

| Idea | What happens | Example |
|---|---|---|
| Array-level vectorization | The application describes many element operations together | Divide two arrays |
| SIMD, single instruction multiple data | A processor instruction operates on several values in parallel | Add multiple floating-point lanes with one instruction |
| Multithreading | Several execution threads share a job | Different cores process separate blocks |

A vectorized operation can run on one thread. A compiled loop can use SIMD without using every core. A library can also expose an array-shaped interface while still calling a Python function once per element. For example, NumPy's `vectorize` helper is mainly a convenience for applying a scalar function to arrays. An array-shaped result alone tells you little about how the work ran.

## Start with one observation

A **simple return** measures change relative to the previous price. If an instrument moves from 100 to 105, the change is 5 ticks and the simple return is 5/100 = 0.05, or 5%. Another instrument moving from 200 to 205 gains the same number of ticks but its return is 2.5%.

The denominator fixes the direction. Moving from 100 to 125 is a gain of 25%. Returning from 125 to 100 is a loss of 20%. Reversing the price pair and changing the sign would give the wrong answer.

A return requires two observations from the **same instrument**. Before touching array operations, write down what each coordinate means.

| Observation | A | B |
|---|---:|---:|
| First | 100 | 200 |
| Second | 105 | 180 |
| Third | 105 | 198 |
| Fourth | 84 | 198 |

The previous-price table is the first three rows. The current-price table is the last three rows. Aligning them by position pairs the first observation with the second, then the second with the third, and so on.

| Interval | A calculation | B calculation |
|---|---|---|
| First to second | (105 − 100) / 100 = 5% | (180 − 200) / 200 = −10% |
| Second to third | (105 − 105) / 105 = 0% | (198 − 180) / 180 = 10% |
| Third to fourth | (84 − 105) / 105 = −20% | (198 − 198) / 198 = 0% |

The input has shape (4, 2). The output has shape (3, 2). If the service requires four output rows, it must define the first one. It could mark the return missing or fetch the preceding observation from an earlier batch. Putting zero there would claim that an unchanged price had been observed.

## Broadcasting and the meaning of an axis

**Broadcasting** lets arrays of compatible shapes participate in a common operation. Imagine applying a different conversion factor to each instrument. There are four timestamps and two instruments, so two factors suffice. The same pair applies to each row.

NumPy compares the dimensions from the right. Treat a missing leading dimension as one. At each position the sizes must match or one size must be one. A dimension of size one can supply its single value repeatedly along that axis.

| Table | Other input | Output | Interpretation |
|---|---|---|---|
| (4, 2) | scalar | (4, 2) | One factor everywhere |
| (4, 2) | (2,) | (4, 2) | One factor per instrument |
| (4, 2) | (4, 1) | (4, 2) | One factor per timestamp |
| (4, 2) | (4,) | Error | The trailing sizes 2 and 4 conflict |
| (4, 1) | (1, 2) | (4, 2) | Every row factor paired with every column factor |

A repeated input need not be physically copied. A loop can read the same address again along an expanded dimension. The result, however, may contain many more values than either input. Pairing shapes (100,000, 1) and (1, 100,000) creates ten billion output positions. At eight bytes each that single result consumes 80 GB.

The most dangerous axis mistake occurs when the shapes happen to match. A table of ten instruments and ten timestamps will accept a length-ten factor vector even when the developer intended a factor per timestamp. The result has the expected shape and the wrong values. Test with unequal axis lengths and distinct factors. [NumPy's broadcasting guide](https://numpy.org/doc/stable/user/basics.broadcasting.html) illustrates these rules.

## Invalid data changes the calculation

In this feed a valid price must be positive and finite. Treat an interval as missing if either endpoint fails. That rule is specific to this dataset. A zero value can be meaningful in other domains. Decide the rule before optimizing.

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

The first instrument moves from 100 to 101, then stays at 101. Its returns are 1% and zero. The second instrument starts with an invalid zero. Its first return is missing and its second is 20%.

A **mask** is a table of true or false decisions with a position for each candidate result. The mask here describes which calculations may proceed. Initializing the output to NaN gives a defined value to every skipped position. An uninitialized output could leave unrelated bytes in those positions.

There is a subtle difference between choosing a result and preventing an operation. If you calculate an entire quotient array and then select only valid entries, division by zero has already occurred. Supplying the mask to the division operation itself lets it skip invalid pairs.

The example computes the difference before division. When current and previous prices are close, dividing first can round their ratio to one and erase a small change. The difference-first version still depends on both inputs being distinguishable after conversion. The limits from [floating-point arithmetic](floating-point-arithmetic.md) apply here too.

## Reductions change the shape

An elementwise operation preserves the shared shape. A **reduction** combines several values into one. A common source of bugs is asking for the mean along the wrong dimension.

For the three-by-two return table above, reducing the time axis leaves two values, one per instrument. Reducing the instrument axis leaves three values, one per interval. A mean over all six values removes both distinctions. These are three different questions, even if a particular dataset happens to give the same answer.

A missing-value policy matters here. If one of two instruments has no valid return, taking the mean over the available instrument gives it the entire weight for that interval. Replacing the missing value with zero halves that contribution. Publishing the valid count beside the mean allows a reader to see the changing population.

## Budget temporary storage

A vectorized calculation can be limited by how fast memory moves rather than how fast the processor divides. Subtraction, division and each validation pass may visit millions of cells. A chain of operations can allocate an entire temporary table at each step.

For one million timestamps and 100 instruments, the input alone holds 100 million cells. A float64 input occupies 800 MB in decimal units. The return output takes almost another 800 MB. A standard one-byte Boolean mask takes approximately 100 MB. Intermediate masks and type conversions can push peak usage above this estimate. In the example the same result buffer stores the difference and then the quotient.

A batch boundary needs special treatment. Split the four observations above into two batches of two. Each batch has one internal interval, yet the full sequence has three. Carry the final price row of the first batch into the second. Its pair with the next row supplies the missing interval. Carry the timestamp and validity information too, so a long gap is handled under the same policy as an internal gap.

## When should you stop vectorizing?

A fixed transformation applied independently to every element is a strong candidate. A process in which today's decision changes tomorrow's state may need an ordered scan. Forcing such a process into a huge table of every possible pair may turn a linear calculation into a quadratic one.

**Study question.** Three prices are 100, missing and 121. Should the final return be 21%? Under the adjacent-observation rule both intervals are missing. A comparison with the last valid observation does give 21%, but it spans two intervals. A service offering that quantity should also report the elapsed time. The correct operation follows from the question the service promises to answer.

*Last reviewed: 2026-12-17*

[← 13.3 NumPy Memory Layout](numpy-memory-layout.md)

**Next:** [13.5 Pandas & Polars Internals](pandas-polars-internals.md)
