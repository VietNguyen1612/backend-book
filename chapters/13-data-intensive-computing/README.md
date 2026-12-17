# Chapter 13: Data-Intensive Computing

A backend publishes an average price of 102. Later, a second run over the same day's data produces 107. The team has just changed the file format, increased the worker count and received a delayed quote. Which change explains the difference?

This chapter teaches you to investigate that question from the numbers stored in memory all the way to the report a customer receives. The same reasoning applies to sensor readings, order events, usage billing and monitoring data. A temperature reading can arrive late. A retried order can appear twice. Two servers can report averages that need different weights.

You can start with basic arithmetic, lists and an understanding of rows and columns. The worked examples can be followed on paper. A few existing Python illustrations use NumPy or pandas. The chapter also provides background for numerical computing and financial data interviews.

## What exactly are we measuring?

A **quote** is an observation of a price. A **symbol** identifies the instrument being quoted in our simplified feed. A **tick** is one permitted increment of price. With a tick size of 0.01, a price of 1.00 means 100 ticks. Assume all instruments in the example use the same unit.

Imagine a service that takes a snapshot once a second. At second 60 it asks for the latest known price of each instrument, allowing observations up to five seconds old. It gives each eligible instrument one vote in the average.

| Symbol | Event second | Available second | Sequence | Price in ticks |
|---|---:|---:|---:|---:|
| A | 55 | 56 | 1 | 100 |
| A | 59 | 61 | 2 | 110 |
| B | 58 | 60 | 2 | 104 |
| B | 58 | 59 | 1 | 103 |
| C | 54 | 55 | 1 | 200 |

Read the second row carefully. The source observed A at second 59. Our service could first use that observation at second 61. The two B observations share an event time. The source assigns a larger sequence number to the later update. The last row for C is already six seconds old at the cutoff.

Cover the next paragraph and choose the rows yourself. Would you get the same result if someone reversed the table?

At second 60, the service knows A at 100 and B at 104. C is too old. Their average is 102. At second 61, A becomes 110, so the average is 107. Both numbers are defensible for different cutoffs. If two reports claim to describe the **same** cutoff, we need to find which rule or input changed.

## How the sections fit together

### Part A. Can we trust the arithmetic?

First study the representation of one number. Then study the effect of combining numbers. The difference matters when investigating a discrepancy. A more accurate algorithm can help with a bad intermediate calculation, but it cannot recover two timestamps that became identical during ingestion.

| Section | Question to answer before moving on |
|---|---|
| [13.1 Floating-Point Arithmetic](floating-point-arithmetic.md) | Why can a fraction be exact in decimal and repeating in binary? |
| [13.2 Numerical Stability](numerical-stability.md) | How can two exact input prices produce a computed variance of zero? |

### Part B. How does the service handle more data?

A table small enough to inspect by eye hides the cost of accessing each value. Follow a value through a memory buffer, an array operation, a table join and a storage scan. At each step ask what must be read, what must be copied and how the engine knows which observations belong together.

| Section | Question to answer before moving on |
|---|---|
| [13.3 NumPy Memory Layout](numpy-memory-layout.md) | Why can a transpose change the appearance of a table while leaving the bytes in place? |
| [13.4 Vectorization](vectorization.md) | How can an array operation finish quickly yet compute along the wrong axis? |
| [13.5 Pandas & Polars Internals](pandas-polars-internals.md) | When do two rows on either side of a join produce four rows? |
| [13.6 Apache Arrow & Parquet](apache-arrow-parquet.md) | How can a 300 MB file exceed a 1 GB memory budget? |

### Part C. Does the answer survive a change in execution?

Return to the five observations. Decide which rows count, work through the average and spread by hand, and split the rows between workers. Finally, reconstruct what a different run knew and where its answer diverged.

| Section | Question to answer before moving on |
|---|---|
| [13.7 Time-Series Processing](time-series-processing.md) | When does an older observation outrank a later arrival? |
| [13.8 Streaming Statistics](streaming-statistics.md) | When a new value moves the mean, what happens to the old deviations? |
| [13.9 Parallel Data Processing](parallel-data-processing.md) | Why can a correctly weighted mean still count an instrument twice? |
| [13.10 Data Reproducibility](data-reproducibility.md) | What evidence distinguishes a revised history from a faulty replay? |

## Reading the notation

- **n** is a count. The symbol **μ** (mu) represents the mean. **δ** (delta) usually represents a difference. Each section defines which quantities are being compared.
- **x²** means x multiplied by itself. Squaring a price difference measured in ticks gives a quantity measured in ticks squared.
- **O(n)** describes work that grows at most linearly with the number of inputs. **O(1)** working space means that the amount of extra storage stays bounded as that input grows. See [algorithms and complexity](../01-cs-fundamentals/algorithms-and-complexity.md) for the underlying reasoning.
- **MB** and **GB** count bytes in powers of 1,000. **MiB** counts blocks of 1,048,576 bytes. A byte holds eight bits.

## Homework

Build a [point-in-time price report](homework/questions.md) and verify that changing the batch size preserves the result.

[Back to Book Index](../../README.md)

**Next:** [13.1 Floating-Point Arithmetic](floating-point-arithmetic.md)
