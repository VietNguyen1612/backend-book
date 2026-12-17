[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.5 Pandas & Polars Internals

A market-data service receives a price table and a quantity table. Both contain exactly two rows. Neither contains a missing value. Every number is valid. Multiplying the first column by the second produces a plausible total, and the total is wrong.

The missing information is identity. A numerical array only knows that one value occupies position zero. A table can record that the same value belongs to instrument A at a particular time. Much of the work performed by a dataframe engine goes into preserving, matching and reorganizing that identity.

## Start with the meaning of one row

A **dataframe** represents a table with named columns. Each column has a data type, and different columns can use different types. A **schema** describes the expected columns and their types. It helps the engine choose how to store and process each column.

A schema does not necessarily tell you what makes a row unique. That requires a second description, sometimes called the **grain** of the data.

| Table | What one row represents | Possible identifying key |
|---|---|---|
| Instrument directory | One instrument | Instrument ID |
| Quote feed | One observation for one instrument | Instrument ID and sequence, within a feed |
| Snapshot | One instrument at one decision time | Instrument ID and cutoff |
| Daily summary | One instrument during one session | Instrument ID and session date |

An instrument ID alone can identify a row in the first table. In the quote feed it may match a million rows. Before joining tables, write a sentence describing what one output row should represent. This is also how you decide whether repeated keys signal an error.

A symbol such as A is sufficient for the chapter's small feed. Real systems may reuse a symbol across exchanges or change it after a corporate event. In those cases a stable instrument identifier and time-bounded reference data matter more than the display label.

## Observe alignment in pandas

A pandas Series is a one-dimensional collection with an index. The index gives each value a label. A DataFrame has a row index and column labels. When operating on two Series, pandas can match values by their row labels even when the rows arrived in different orders.

```python
import pandas as pd

price = pd.Series([10, 20], index=["A", "B"])
size = pd.Series([3, 2], index=["B", "A"])
assert (price * size).to_dict() == {"A": 20, "B": 60}
assert (price.to_numpy() * size.to_numpy()).tolist() == [30, 40]
```

Walk through the two possible calculations.

| Position | Price entry | Quantity entry | Positional product |
|---:|---|---|---:|
| 0 | A at 10 | B with 3 units | 30 |
| 1 | B at 20 | A with 2 units | 40 |

A positional calculation gives 70 in total. To match by label, find the quantity with label A for the price with label A, then repeat for B. The products are 10 × 2 = 20 and 20 × 3 = 60, for a total of 80.

When indexes already agree, the engine may directly combine the underlying values. Different indexes can require building a common set of labels, finding positions for each label and gathering values into the matching order. If the quantity for B is absent, ordinary arithmetic alignment can leave a missing result for B. A later sum that skips missing entries could quietly report a partial total.

Converting both Series to arrays discards their labels. It also may allocate storage if the requested representation requires conversion. Only use positional arithmetic once you have established matching labels, ordering and missing-value semantics. The [pandas data structures guide](https://pandas.pydata.org/docs/user_guide/dsintro.html) covers alignment in more depth.

## Why typed columns matter

Suppose a table has ten million observations with a timestamp, symbol, price, quantity and a long source message. Finding the mean price requires the price values and a policy for missing entries. A column-oriented representation allows a numerical kernel to visit the relevant data without reconstructing ten million complete row objects.

The storage behind a column depends on its type. A dense numeric column can use a contiguous array. A nullable integer column needs additional information indicating which positions are valid. A column of Python objects can require following references to separate allocations. A text column backed by Arrow can use offsets and a byte buffer. These layouts have different memory costs even when the printed table looks identical.

Consider a venue column with ten million rows but only four distinct exchanges. A dictionary representation can store the four names once and keep a small integer code per row. This is useful when values repeat frequently. A nearly unique transaction ID column has far less repetition, and maintaining a dictionary for it may add overhead. Codes assigned independently to two files need a shared dictionary or a remapping before they can be compared by number.

Pandas supports several column representations, including NumPy-backed and extension arrays. Polars organizes data using Arrow-style columnar arrays and can keep a column in multiple chunks. Appending batches can therefore be cheaper than immediately copying everything into one allocation. Later operations may benefit from consolidating those chunks, which costs time and temporary memory.

## Joins can multiply your data

A relational join produces one output row for each matching pair. Imagine that a snapshot already contains two rows for A at different cutoffs. The reference table also contains two rows for A because the instrument changed venue.

| Snapshot row | Reference row | Match on symbol alone? |
|---|---|---|
| A at 60 | A, old venue | Yes |
| A at 60 | A, new venue | Yes |
| A at 61 | A, old venue | Yes |
| A at 61 | A, new venue | Yes |

Two rows became four. A sum of quantities may now be twice its intended value. Dropping duplicate symbols could erase a legitimate cutoff and still choose the wrong venue.

If a key appears L times on the left and R times on the right, it contributes L × R matching rows to an inner join. A single unusually frequent key can dominate the memory requirements of the entire operation.

Choose the expected relationship first.

- **One to one.** Two snapshots each contain one row per instrument at the same cutoff. Verify uniqueness on both sides.
- **Many to one.** Many quotes share one active instrument record. Verify uniqueness of the reference key after applying the relevant time filter.
- **Many to many.** Each side may legitimately repeat a key. Estimate the number of pairs and decide how later aggregation should weight them.

Pandas supports relationship validation and a merge indicator that identifies unmatched rows. Its [merge documentation](https://pandas.pydata.org/docs/reference/api/pandas.merge.html) also points out that missing keys can match one another, unlike ordinary SQL equality joins. Reject missing business keys or define the intended behavior explicitly.

### What the engine has to do

A hash join builds a lookup structure for one side and probes it using keys from the other. A matching bucket must preserve all relevant rows, including repeated keys. Under ordinary hash behavior, work grows roughly with both input sizes plus the number of emitted pairs. The build side also needs memory for its keys and row locations.

If both inputs are ordered by the join key, a merge join can advance through them in order. Equal-key runs still generate all combinations. Sorting first adds work, so a sorted approach becomes especially attractive when the source is already ordered or other operations can reuse the order.

These are ways to implement a join. The exact choice depends on the engine, query and available information. Choosing an efficient algorithm cannot repair an incorrect join key.

## Inspect a Polars query plan

An eager operation produces its result when requested. A lazy operation adds a description of work to a **query plan**. A lazy engine can see later operations before committing to earlier ones. This gives it an opportunity to avoid work whose result the caller will discard.

Suppose the desired answer is the mean of all valid quote observations per symbol at venue X. The file contains five columns. Here is a conceptual walk through an optimized plan.

| Stage | Information needed | Opportunity |
|---|---|---|
| Scan | Venue, symbol, price | Skip quantity and source message |
| Filter | Venue equals X and price is valid | Remove unrelated rows early |
| Group | Symbol | Keep each symbol's running sum and count |
| Finish | Sum and count | Divide once per group |
| Sort | Symbol | Give the consumer a predictable order |

**Projection pushdown** moves the choice of columns toward the source. **Predicate pushdown** moves a filter toward the source when moving it preserves the answer. The two interact. Even though venue never appears in the final output, it is needed to decide which rows qualify.

Some operations cannot change order safely. Taking the latest quote across all venues and then checking whether it came from X answers a different question from filtering to X and taking that venue's latest quote. Consider an X quote at second 57 followed by a Y quote at 58. The first interpretation removes the instrument. The second keeps the X quote.

In Polars, `explain()` shows a plan and `collect()` executes the lazy computation. Look for the columns requested at the scan and where the selection occurs. A filter shown at a scan does not establish that any physical storage was skipped. Section 13.6 explains why file organization matters. See [Polars lazy optimizations](https://docs.pola.rs/user-guide/lazy/optimizations/).

## Decide whether two results agree

Before comparing execution time, sort both outputs by the same unique key. Compare row counts, duplicate counts, unmatched keys, missing positions and units. Then compare numeric values. A missing value, a floating NaN and a genuine zero may take three different paths through an aggregation.

**Study question.** A pandas calculation returns a mean of 102. A Polars query over the same five quote records returns another number. Which engine is wrong? First establish whether each input row receives one vote or each instrument receives one vote. For the chapter's snapshot you must select one eligible quote per instrument before averaging. Neither engine can infer that business rule from the column names.

*Last reviewed: 2026-12-17*

[← 13.4 Vectorization](vectorization.md)

**Next:** [13.6 Apache Arrow & Parquet](apache-arrow-parquet.md)
