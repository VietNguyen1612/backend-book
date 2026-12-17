[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.6 Apache Arrow & Parquet

A worker reads two columns from a wide historical quote dataset. The amount read from storage and the memory required after decoding are different quantities.

## Inspect one column in memory

For an Arrow int64 array [100, null, 105], the values buffer has three eight-byte slots. A validity bitmap marks the first and third slots as present. The middle slot's bytes carry no usable value. A conventional UTF-8 string array uses offsets into a separate byte buffer, so equal adjacent offsets can represent an empty string. The validity bit distinguishes it from null.

The [Arrow columnar format](https://arrow.apache.org/docs/format/Columnar.html) lets compatible consumers share buffers when layout, lifetime and type requirements agree. Slicing can retain an offset into the same allocation. Converting to Python objects or changing the dtype can allocate fresh storage.

## Trace a Parquet read

A [Parquet file](https://parquet.apache.org/docs/file-format/) divides rows into row groups. Each group contains column chunks split into pages. A reader consults footer metadata to locate chunks, skips irrelevant groups when statistics permit, and decodes selected pages into arrays.

Suppose two groups have timestamp ranges [09:00, 09:59] and [10:00, 10:59]. For a query starting at 10:15, the first group can be skipped. The second still needs a row filter. If timestamps are shuffled across both groups, both ranges may overlap the query. Missing statistics also limit pruning.

Partition by a commonly filtered field such as trading date, then experiment with ordering within files. Compare bytes read, files opened and peak decoded memory. Tiny partitions raise metadata costs. Large groups can increase unnecessary reads for narrow time ranges.

*Last reviewed: 2026-12-17*

[← 13.5 Pandas & Polars Internals](pandas-polars-internals.md)

**Next:** [13.7 Time-Series Processing](time-series-processing.md)
