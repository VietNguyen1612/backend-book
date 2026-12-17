# Chapter 13 Homework

[Back to Chapter](../README.md) | [Back to Book](../../../README.md)

## Build a point-in-time price report

Complete [hw_price_report.py](hw_price_report.py) using the standard library. Each row contains a symbol, event second, availability second, unique sequence number for that symbol and price in integer ticks. Assume availability is never earlier than event time. Input order is arbitrary.

1. At cutoff 60, include only rows available by that second. For each symbol choose the greatest (event second, sequence). Exclude quotes older than five seconds. Return a dictionary of symbol to price.
2. Compute count, mean and population variance across the selected prices using one pass. Return None for undefined statistics. For the supplied rows expect A at 100 and B at 104, mean 102 and variance 4.
3. Split the raw feed into two batches. Merge the latest eligible records by symbol before computing statistics. Explain why combining per-batch means would count a symbol twice. Test every split point, including empty batches.
4. Replay at second 61. A now trades at 110. Verify that the late update changes only the later report. Save a manifest with the cutoff, age limit and a digest of the input.

Run the starter with Python from this directory. Add checks for equal timestamps, missing quotes and shuffled input.

[Back to Book Index](../../../README.md)
