# Chapter 13: Data-Intensive Computing

Follow a price feed from raw observations to a reproducible report. This optional extension is designed for numerical computing and financial data interviews, including preparation for a quantitative firm such as WorldQuant.

Start with Python sequences, iterators and basic SQL. Examples use the standard library unless they import NumPy or pandas. The central question is whether two runs on the same observations measure the same thing.

## Table of Contents

| Section | Deep Dive |
|---|---|
| 13.1 Floating-Point Arithmetic | [floating-point-arithmetic.md](floating-point-arithmetic.md) |
| 13.2 Numerical Stability | [numerical-stability.md](numerical-stability.md) |
| 13.3 NumPy Memory Layout | [numpy-memory-layout.md](numpy-memory-layout.md) |
| 13.4 Vectorization | [vectorization.md](vectorization.md) |
| 13.5 Pandas & Polars Internals | [pandas-polars-internals.md](pandas-polars-internals.md) |
| 13.6 Apache Arrow & Parquet | [apache-arrow-parquet.md](apache-arrow-parquet.md) |
| 13.7 Time-Series Processing | [time-series-processing.md](time-series-processing.md) |
| 13.8 Streaming Statistics | [streaming-statistics.md](streaming-statistics.md) |
| 13.9 Parallel Data Processing | [parallel-data-processing.md](parallel-data-processing.md) |
| 13.10 Data Reproducibility | [data-reproducibility.md](data-reproducibility.md) |

## Homework

Build a [point-in-time price report](homework/questions.md) and verify that changing the batch size preserves the result.

[Back to Book Index](../../README.md)
