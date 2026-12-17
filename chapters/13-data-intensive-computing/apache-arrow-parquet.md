[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.6 Apache Arrow & Parquet

A reporting worker opens a 300 MB file, selects two columns and runs out of memory in a container with a 1 GB limit. Another worker reads a small slice of the same file in milliseconds. Both outcomes are possible. The file size tells you how many bytes were stored. To predict what happens during a query, you need to follow those bytes through the reader.

## The journey from a file to a calculation

A storage system has good reasons to pack repeated values, compress blocks and record the ranges inside each block. A processor doing arithmetic has good reasons to prefer predictable locations for values of the same type. Parquet and Arrow address these different parts of the journey.

| Question | Apache Parquet | Apache Arrow |
|---|---|---|
| Main purpose here | Persist analytical tables efficiently | Represent typed arrays for computation and exchange |
| Useful unit to picture | A row group containing column chunks | An array with buffers and descriptive metadata |
| Finding a value | Locate an encoded page and decode the required data | Interpret a position using the layout for its type |
| Main performance opportunity | Avoid storage reads and reduce bytes transferred | Avoid object creation and unnecessary copies |

A common pipeline stores Parquet files, reads selected columns into Arrow arrays, performs transformations and writes another Parquet file. Arrow also defines formats for transmitting and storing arrays. A Parquet reader can produce other in-memory representations too. The distinction helps you ask where each cost occurs.

## Inspect one column in memory

Start with three integer prices, [100, missing, 105]. Each valid value uses a signed 64-bit integer. The array must distinguish a missing observation from the genuine integer zero.

An Arrow primitive array uses a **values buffer** and can use a **validity bitmap**. A buffer is a region of bytes. A bitmap packs independent yes-or-no decisions into individual bits. A set bit indicates that the corresponding value is valid.

| Logical position | Validity bit | Value location | Meaning |
|---:|---:|---|---|
| 0 | 1 | Bytes 0–7 | 100 |
| 1 | 0 | Bytes 8–15 | Missing, ignore the contents |
| 2 | 1 | Bytes 16–23 | 105 |

The values buffer occupies 24 bytes even though only two values are usable. The validity information needs three bits, which fit in one byte before padding and allocation overhead. Preserving the slot for the missing value lets a reader find the third value directly by multiplying its position by eight.

For a million slots, one bit per slot takes 125,000 bytes. A full byte per slot takes a million bytes. When no entries are missing, a validity buffer can often be omitted. A valid floating-point NaN can still have its validity bit set. A reader asking whether an observation is null is asking a different question from whether it is finite.

### Variable-length text

Text presents another challenge. A fixed number of bytes per symbol wastes space for short names and imposes a length limit on long names. A conventional Arrow UTF-8 string array can keep the encoded text together and store the boundaries separately.

Take the sequence “AB”, empty string, missing, “XYZ”. One possible representation has data bytes for **ABXYZ**, offsets [0, 2, 2, 2, 5] and validity bits [1, 1, 0, 1].

| Position | Start | End, exclusive | Valid? | Result |
|---:|---:|---:|---|---|
| 0 | 0 | 2 | Yes | AB |
| 1 | 2 | 2 | Yes | Empty string |
| 2 | 2 | 2 | No | Missing |
| 3 | 2 | 5 | Yes | XYZ |

Four values need five offsets because the final value needs an ending boundary. Offsets count bytes. A Unicode character can occupy multiple UTF-8 bytes. Two equal boundaries indicate a zero-length span here, and the validity bit distinguishes the empty string from the absent value.

The [Arrow columnar format](https://arrow.apache.org/docs/format/Columnar.html) describes other layouts, including nested lists, structures, dictionaries and newer view representations. For each, ask how to find the value, how its size is determined and how absence is represented.

## What zero-copy sharing promises

If two libraries agree on the type, layout and buffer lifetime, the receiving library can sometimes create a small descriptor pointing at existing bytes. This is called **zero-copy sharing**. Slicing an array can likewise adjust the logical offset and length while retaining the original allocation.

Several operations can still require new storage. Converting integers to floating point changes the representation. Producing thousands of individual Python strings creates objects. Combining separate chunks into one continuous block may require a copy. Even a very small slice can keep a much larger parent allocation alive.

There is also a boundary between compressed storage and the array. A compressed Parquet page generally needs decoding before an arithmetic kernel can use it. Sharing the decoded Arrow buffer with a second library can save a later copy. It cannot erase the earlier decoding work.

## Open a Parquet file from the back

Picture a table with 120,000 rows and four columns. Suppose the writer splits it into three groups of 40,000 rows each.

1. A **row group** covers a horizontal range of rows. Every column in that group describes the same row range.
2. A **column chunk** contains the values of one column within one group. Our simple flat table has twelve chunks across the file.
3. A **page** holds a smaller encoded portion of a chunk. Data pages contain encoded values and any information needed to reconstruct missing or nested data. A dictionary page may hold the values referenced by dictionary codes.
4. The **footer** holds metadata that describes the schema, groups and chunk locations. It can include statistics such as minimum and maximum values and null counts.

The file ends with information that lets a reader locate the footer. A reader with range access can fetch that metadata, decide which chunks matter and request the corresponding byte ranges. On remote storage, each request can carry latency even if it returns few bytes. The [Parquet file format overview](https://parquet.apache.org/docs/file-format/) illustrates the hierarchy.

### Encoding and compression

Imagine a venue column containing X, X, X, X, Y, Y. Dictionary encoding can represent each distinct venue once and replace repeated strings with integer codes. Run-length encoding can then express a run as a value and a length. A separate compression codec can reduce remaining repetition within a page.

How much this saves depends on the data. Sorting by venue can produce long runs. A column of unique random identifiers offers few opportunities for repeated-value encoding. Readers pay CPU time to reverse these transformations. A smaller file can be faster to read if storage is the bottleneck and slower if decoding saturates the processor.

## Trace a Parquet read

A query asks for symbol and price for events from 10:15 inclusive until 11:00 exclusive. The events are ordered by time. Assume the following trustworthy statistics are available.

| Group | Minimum time | Maximum time | Decision |
|---|---|---|---|
| 1 | 09:00 | 09:59 | Skip because every event is too early |
| 2 | 10:00 | 10:59 | Read candidates and apply the row filter |
| 3 | 11:00 | 11:59 | Skip because the end boundary is exclusive |

The reader needs the time column for filtering even though only symbol and price appear in the response. A large source-message column can be left out entirely. These are separate savings. Projection removes columns. Statistics eliminate ranges of rows.

Group 2 illustrates the limit of a minimum and maximum. The range overlaps the requested interval, but the statistics do not tell us which individual rows qualify. More detailed page indexes may permit further skipping when present and supported. Otherwise the reader decodes candidate data and checks individual timestamps.

Shuffle the events so each group contains a mixture of times from 09:00 to 11:59. All three ranges now overlap the query. The returned rows stay the same while the amount of work can triple. A missing or unsuitable statistic also forces a conservative reader to keep the group.

## Choose the layout using the workload

A **partition** in a dataset often means a collection of files grouped by a field such as trading date. A reader can rule out whole dates before opening files. Within each file, ordering by event time can help a time-range query. Ordering by symbol and then time can help queries for one instrument but spread a short time interval across many groups.

Putting every symbol and second in its own directory can create millions of tiny files. Listing them and opening their footers can cost more than reading the useful values. Conversely, one very large row group gives the reader few opportunities to discard ranges. Choose a design by measuring common requests and the worst case.

Return to the 300 MB file. Suppose its two selected columns each contain 100 million eight-byte values after decoding. Together they require 1.6 GB before masks, temporary arrays or the result. A worker materializing both cannot fit the stated limit. Reading batches of one million rows reduces the two raw input buffers to 16 MB per batch, provided the downstream calculation can release earlier batches. A global sort or a growing group dictionary may still require additional memory.

**Study question.** A filter returns only 0.1% of a dataset. Does that mean the worker read 0.1% of the bytes? No. Inspect the files opened, row groups eliminated, columns requested, bytes fetched, rows decoded and peak memory. The number of returned rows describes the answer. Those measurements explain the cost.

*Last reviewed: 2026-12-17*

[← 13.5 Pandas & Polars Internals](pandas-polars-internals.md)

**Next:** [13.7 Time-Series Processing](time-series-processing.md)
