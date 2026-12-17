[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.8 Streaming Statistics

A service receives one observation at a time. At any moment it must answer three questions. How many observations have been accepted? Where is their center? How far do they spread around that center?

One option is to store every observation and recompute the answer each time. After a million updates the next answer requires reading a million values. A streaming algorithm keeps a summary that can be updated as each observation arrives. The difficult part is deciding which information can safely be discarded.

## What counts as an observation?

At second 60 the [point-in-time example](time-series-processing.md) has two valid instruments, A at 100 and B at 104. Suppose the report gives every instrument equal weight. Its mean is (100 + 104) / 2 = 102 ticks.

The raw feed also contains B at 103. That record is visible but superseded. Including it in the average would give B two votes. Even a perfectly accurate streaming calculation would then measure a different quantity.

| Question | One contribution per | Relevant state |
|---|---|---|
| Average observed trade price | Trade | Count and sum of trade prices |
| Average price per traded unit | Unit of volume | Total volume and total price times volume |
| Average current price across instruments | Eligible instrument | Latest eligible quote for each instrument |
| Average quoted price over time | Unit of elapsed time | Price and duration for each valid interval |

In a real report, averaging prices across different instruments may have little meaning if currencies, units or scales differ. Here the instruments share a tick unit, and the small population makes the arithmetic easy to inspect.

## Measure center and spread

The **arithmetic mean** is the sum divided by the count. It describes a center, but many different datasets have the same center. Both [100, 104] and [1, 203] have mean 102. The second pair is clearly more dispersed.

A **deviation** is an observation minus the mean. For the first pair the deviations are −2 and +2. Their sum is zero. This happens for every dataset because subtracting the mean from n observations subtracts exactly the original total.

To keep positive and negative deviations from cancelling, square each one. The squared deviations are 4 and 4, and their sum is 8. We call that sum **M2**, the unnormalized second central moment.

- Population variance is M2 divided by the number of observations. For the first pair it is 4 ticks squared.
- Standard deviation is the square root of variance. Here it is 2 ticks, in the original unit.
- For the second pair the deviations are −101 and +101. The population standard deviation is 101 ticks despite the same mean.

Squaring makes large deviations especially influential. One erroneous price can dominate a variance. Decide how invalid observations are identified and count rejected records. Automatically discarding a large value merely because it changes the answer can hide a genuine event.

## Derive the update

Suppose we have seen n observations with mean μ. Their total must be nμ. A new observation x arrives. The new mean is (nμ + x) / (n + 1). Subtract the old mean from this expression and what remains is (x − μ) / (n + 1).

Call the difference between the new value and the old center δ. The mean moves by δ divided by the new count. When only one point has been seen, the next one moves the center halfway toward itself. When a thousand points have been seen, the next one moves it only a small fraction of the distance.

The variance is trickier. Every old deviation was measured from the old mean. Moving that mean changes all the old deviations. How can we adjust their squared sum after throwing away the individual observations?

### Moving the center without revisiting the data

Let h be the shift in the mean, so h = δ / (n + 1). Pick an old observation whose deviation used to be d. After moving the center by h, the new deviation is d − h. Its square becomes d² − 2dh + h².

Sum these pieces over the old observations.

1. The d² terms give the old M2.
2. The −2dh terms sum to zero because the old deviations sum to zero.
3. Every old observation contributes h², giving a total increase of nh².

The new observation adds its own squared deviation, (δ − h)². The total increase is therefore nh² + (δ − h)². Substitute h = δ / (n + 1) and simplify. The increase becomes δ × (δ − h). The second factor is just x minus the **new** mean.

This is Welford's update. The order matters. Keep the difference from the old mean, update the mean, then multiply the saved difference by the distance from the new mean.

### Trace three observations

Take the sequence 100, 104, 108. Start with an empty state. Zero in the initial mean field is a convenient placeholder.

| New value | New count | Difference from old mean | New mean | Difference from new mean | Added to M2 | Running M2 |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 1 | 100 | 100 | 0 | 0 | 0 |
| 104 | 2 | 4 | 102 | 2 | 8 | 8 |
| 108 | 3 | 6 | 104 | 4 | 24 | 32 |

Check the last row directly. Around the final mean 104 the deviations are −4, 0 and +4. The squared sum is 16 + 0 + 16 = 32. When the third observation arrived it contributed 16 from its own squared deviation. The other 8 came from moving the previous two observations' center by two ticks.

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

The example uses a large common offset to expose the cancellation problem from [numerical stability](numerical-stability.md). Tracking deviations avoids subtracting two estimates near 10¹⁸. Each update uses constant work and the running state has three numbers. This describes one aggregate. A service holding an aggregate for each of a million active keys still needs a million states.

## Choose the denominator

At cutoff 60 the question is about the two eligible prices that make up the entire snapshot. Divide M2 by n. For [100, 104] this gives 8 / 2 = 4.

Suppose instead that these observations are an independent sample from a larger distribution and the goal is to estimate that distribution's variance. Fitting the mean to the same sample makes its squared deviations systematically smaller on average. Under the usual independent, identically distributed sampling assumptions with finite variance, dividing by n − 1 corrects this bias. The sample variance here is 8 / 1 = 8.

Why does one degree of freedom disappear? Once the mean and n − 1 deviations are known, the final deviation is fixed by the requirement that they sum to zero. For a pair, knowing that the first deviation is −2 forces the other to be +2.

| Accepted count | Mean | Population variance | Sample variance |
|---:|---|---|---|
| 0 | Undefined | Undefined | Undefined |
| 1 | The observation | 0 | Undefined |
| 2 or more | Defined | M2 / n | M2 / (n − 1) |

Different libraries choose different defaults. When two services disagree by a factor of n / (n − 1), inspect the denominator before investigating floating-point error. Serially correlated time-series observations also deserve care. Changing the denominator alone does not make dependent samples independent.

## Weighting and windows

One unit trades at 100 and nine units trade at 110. The mean over two trades is 105. The volume-weighted average is (100 × 1 + 110 × 9) / 10 = 109. Maintain the numerator and denominator separately, and report an absent value when total eligible volume is zero.

Time weighting asks another question. If a quote stays at 100 for nine seconds and at 110 for one second, its time-weighted mean over ten seconds is 101. A message count cannot tell us those durations. The service must define how long a quote stays valid and whether uncovered time belongs in the denominator.

A **cumulative** summary keeps everything since a starting point. A **tumbling window** summarizes non-overlapping intervals. A **sliding window** keeps observations inside an interval that moves with each decision. These require different state.

Consider a window covering the preceding ten seconds, open on the left and closed on the right. At second 20 it includes observations at seconds 11 and 20 but excludes one at second 10. At second 21 the observation from second 11 expires. Count, mean and M2 alone cannot tell which value came first. An ordered queue can identify expiring observations. Out-of-order data may require buffering or revising an already published window.

## What cannot be reconstructed?

The sequences [100, 104, 108] and [108, 104, 100] have identical count, mean and M2. Their latest values differ. Expiring the first value also leaves different means. A summary can be sufficient for one question and insufficient for another.

**Study question.** At second 61, A changes from 100 to 110 while B remains 104. Should a snapshot aggregator simply append 110? That would count A twice. Replace the selected A record first. The two current values are now 110 and 104, giving mean 107, M2 of 18 and population variance 9. This distinction determines what parallel workers must exchange in the next section.

*Last reviewed: 2026-12-17*

[← 13.7 Time-Series Processing](time-series-processing.md)

**Next:** [13.9 Parallel Data Processing](parallel-data-processing.md)
