[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.1 Floating-Point Arithmetic

A data provider sends the price 0.10. Another message says the price has risen by 0.01. After ten such increases, the service displays 0.20. Yet a comparison against 0.20 can fail. How can the service show the right price and make the wrong decision?

Three things happened between the message and the display. The service converted text to a number, performed arithmetic with a limited number of digits, then rounded the answer for display. Each step has its own rules. Understanding those rules will also explain why two events with different timestamps can accidentally become one event.

## Fractions in a different base

In decimal, each position to the right of the point is worth one tenth of the position before it. The digits in 0.625 mean six tenths, two hundredths and five thousandths. In binary, each position is worth half as much as the one before it.

| Binary place | First | Second | Third | Fourth | Fifth |
|---|---:|---:|---:|---:|---:|
| Weight | 1/2 | 1/4 | 1/8 | 1/16 | 1/32 |
| Decimal value | 0.5 | 0.25 | 0.125 | 0.0625 | 0.03125 |
| Digits in binary 0.101 | 1 | 0 | 1 | 0 | 0 |

Adding the selected weights gives 0.5 + 0.125 = 0.625. Any binary fraction ending after three places is a whole number of eighths. With four places it is a whole number of sixteenths. In general, a fraction has a finite binary expansion exactly when its reduced denominator is a power of two.

Now take 0.1, which reduces to 1/10. Its denominator has a factor of five. Adding more binary places can get us closer, but no number of places will make it exact. You can see the repeating digits by repeatedly doubling the remaining fraction. Keep the whole-number part as the next digit and carry the fractional remainder forward.

| Remainder | After doubling | Next digit | New remainder |
|---:|---:|---:|---:|
| 0.1 | 0.2 | 0 | 0.2 |
| 0.2 | 0.4 | 0 | 0.4 |
| 0.4 | 0.8 | 0 | 0.8 |
| 0.8 | 1.6 | 1 | 0.6 |
| 0.6 | 1.2 | 1 | 0.2 |

The remainder 0.2 has returned. The following digits repeat forever. This is the binary equivalent of trying to write one third as a finite decimal.

## How a float fits into 64 bits

Scientific notation separates the significant digits of a number from its scale. You can write 6,500 as 6.5 × 10³. Binary floating point uses the same idea with powers of two. For example, 6.5 is 110.1 in binary. Move the point two places left to get 1.101 × 2².

A Python float on typical modern systems uses IEEE 754 binary64. Here is what each part stores for 6.5.

| Field | Size | Purpose | For 6.5 |
|---|---:|---|---|
| Sign | 1 bit | Positive or negative | 0 |
| Exponent | 11 bits | Scale the significant digits | 2 + 1023 = 1025 |
| Fraction | 52 bits | Digits following the leading 1 | 101 followed by zeros |

The exponent uses a **bias** of 1023 so an unsigned field can represent positive and negative exponents. For ordinary normalized numbers, the leading digit is always 1. The format can leave it implicit, giving 53 significant binary digits in total. Those digits provide roughly 15 to 17 significant decimal digits, shared across the whole number.

Two exponent patterns have special meanings. An all-zero exponent encodes signed zeros and very small numbers called **subnormals**. Subnormals let values approach zero gradually while losing relative precision. An all-one exponent encodes infinities and NaNs. NaN stands for “not a number” and often signals an undefined result. A numerical library might return NaN where another implementation raises an exception. Check the behavior of the operation you use.

## Why the gaps grow

Imagine a tiny format with only three significant binary digits. Between one and two, it can store four values. Doubling their scale gives the next interval.

| Interval | Values in the interval, excluding its upper end | Gap |
|---|---|---:|
| 1 to 2 | 1, 1.25, 1.5, 1.75 | 0.25 |
| 2 to 4 | 2, 2.5, 3, 3.5 | 0.5 |
| 4 to 8 | 4, 5, 6, 7 | 1 |

The number of available patterns stays the same while the interval doubles in width. The gaps must double too. This explains the word *floating*. The position of the point moves relative to the digits we can afford to keep.

One **unit in the last place**, abbreviated ULP, is the weight of the last stored digit at a given scale. Between 1 and 2 in binary64, the gap is 2⁻⁵². The gap between 1 and the next larger float is often called machine epsilon. Using that one gap as an absolute tolerance for all possible numbers ignores how the spacing changes.

Under the usual round-to-nearest rule, a result between adjacent representable values goes to the closer one. An exact midpoint goes to the candidate whose last retained binary digit is even. With our tiny format, 1.125 is halfway between 1 and 1.25. The retained digits are 1.00 and 1.01, so 1 wins. At 1.375 the candidates are 1.01 and 1.10, so 1.5 wins. Ties can go in either direction.

## Read the arithmetic one step at a time

```python
from decimal import Decimal
from math import isclose, ulp

assert 0.1 + 0.2 != 0.3
assert isclose(0.1 + 0.2, 0.3, rel_tol=1e-12)
assert Decimal("0.10") + Decimal("0.20") == Decimal("0.30")
assert ulp(float(2**53)) == 2.0
```

Return to the ten price increases. With ordinary binary64 addition, starting at 0.10 and adding 0.01 ten times gives approximately 0.20000000000000007. Displaying two decimal places gives 0.20. Counting in hundredths instead gives 10 + 10 × 1 = 20 exactly.

The first comparison involves three conversions and an addition. The nearest floats to 0.1 and 0.2 are both slightly above their intended values. Their rounded sum is typically displayed as 0.30000000000000004. The nearest float to 0.3 lies slightly below the intended value. The comparison sees two neighboring numbers.

Python normally prints a short decimal string that can be read back into the same float. Formatting both sides to two places hides the gap. It leaves the values used by the comparison unchanged. [Python's floating-point guide](https://docs.python.org/3/tutorial/floatingpoint.html) shows how to inspect the stored fraction directly.

The last assertion matters for identifiers and timestamps. At 2⁵³, the next larger binary64 number is two units away. At 10¹⁸ the gap is 128. Two integer nanosecond readings of 10¹⁸ and 10¹⁸ + 35 both round to the first value. Subtracting after conversion gives a duration of zero. Subtract the integers first and the elapsed time is exactly 35 nanoseconds.

A database can preserve both integers while a downstream JSON client silently rounds them. Verify the round trip through the actual consumer. If a consumer only supports binary64 numbers, a decimal string with a documented unit can preserve large identifiers and timestamps.

## Choose a representation for each field

A **tick** is one allowed increment on a price grid. With a tick of 0.05, the price 1.10 represents 22 ticks. The price 1.03 has two decimal places but falls between allowed ticks. Counting decimal places and checking the grid answer different questions.

| Representation | Good fit | What still needs a rule |
|---|---|---|
| Integer ticks | Exact quantities on a fixed grid | Unit, valid range and grid changes |
| Decimal arithmetic | Base-ten input and specified rounding | Precision, rounding mode and when to round |
| Binary floating point | Ratios, statistical estimates and measurements | Error budget and treatment of exceptional values |

Parse decimal inputs directly from their text. Constructing a decimal from an existing float preserves the binary approximation. Decimal arithmetic also has limits. Dividing one by three still requires rounding at finite precision. If a report rounds each line before summing, it can disagree with a report that rounds the total once. For three line items of 0.004 each, rounding each to cents gives zero. Rounding their total of 0.012 to cents gives 0.01.

## Define equality per field

Compare symbols, sequence numbers and integer ticks exactly. A tolerance that accepts a one-tick mismatch could hide the selection of a different quote. For approximate results, choose a maximum acceptable error based on how the result will be used.

A common closeness test accepts a difference up to the larger of two allowances.

- The relative allowance is a chosen fraction of the larger absolute magnitude. A tolerance of 0.001 allows a difference of 1 around 1,000.
- The absolute allowance is a floor in the unit of the result. Near zero a relative allowance alone can be far too small. Comparing zero with a nonzero residual using only a relative tolerance below one always fails.

A NaN fails an ordinary equality comparison even with itself. For reports with missing observations, compare the missing positions first and then compare the finite values. Decide whether infinity means a legitimate bound or a failed calculation before using it in a ranking.

## Check your understanding

**A provider changes its tick size from 0.05 to 0.01. Can you compare the previous count of 22 with today's count of 110?** Both can mean 1.10. Recover each price using the grid effective at its event time. Store the grid version or normalize both to a common exact unit.

**Would storing every price as an integer solve the whole chapter?** It would preserve the input grid. Calculating a mean, return or variance can still require division and rounding. The next section examines how two mathematically equivalent ways of doing that calculation can give very different answers.

*Last reviewed: 2026-12-17*

[← 12.2 Career Progression](../12-soft-skills-career/career-progression.md)

**Next:** [13.2 Numerical Stability](numerical-stability.md)
