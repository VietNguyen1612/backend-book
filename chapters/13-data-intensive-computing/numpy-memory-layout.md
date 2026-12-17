[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.3 NumPy Memory Layout

A worker loads a table of prices. Each row is a second, each column an instrument. Summing the first row and summing the first column may involve the same number of prices in a square table. Yet the processor can do very different amounts of memory work for those two requests.

To see why, start with a smaller question. Given a row and column number, how does a computer find the correct eight bytes?

## A table has two different shapes

A table has a **logical layout**, the rows and columns you see, and a **physical layout**, the order in which values occupy memory. A processor addresses memory using byte locations. It has no built-in understanding of instruments or rows.

Consider a three-by-four table of example values. The numbers are deliberately consecutive so that we can see what moves.

| Time | A | B | C | D |
|---|---:|---:|---:|---:|
| 0 | 0 | 1 | 2 | 3 |
| 1 | 4 | 5 | 6 | 7 |
| 2 | 8 | 9 | 10 | 11 |

A Python list of lists is an outer sequence of references to row objects. Each row contains references to its elements. The rows can occupy unrelated parts of memory. A dense numeric NumPy array can instead keep the twelve values in a single block, each represented in the same number of bytes. A small descriptor tells the library how to interpret the block.

| Property | Meaning in this table |
|---|---|
| Data type, or dtype | Each value is a 64-bit floating-point number |
| Item size | One element occupies eight bytes |
| Shape | The two axes have lengths three and four |
| Data pointer | Address of the first logical element |
| Strides | Byte displacement for one step along each axis |

The dtype determines which operations make sense as well as how many bytes to read. The same bit pattern can mean different things when interpreted as an integer or a floating-point value. Reinterpreting a buffer with another dtype differs from numerically converting its values. An array of Python objects stores references, so many of the locality and execution advantages of packed numeric data disappear.

## Follow the bytes

In row-major order, often called C order, the final axis varies fastest. The twelve values occupy the following byte offsets relative to the beginning of the table.

| Row | Column A | Column B | Column C | Column D |
|---|---:|---:|---:|---:|
| 0 | 0 | 8 | 16 | 24 |
| 1 | 32 | 40 | 48 | 56 |
| 2 | 64 | 72 | 80 | 88 |

A step to the right costs eight bytes. A step down costs four times eight, or 32 bytes. Those displacements are the strides. A lookup at row i and column j uses the offset **i × 32 + j × 8**.

Try locating the value 6. It sits at row 1, column 2, counting from zero. Its first byte is at offset 32 + 16 = 48. Its last byte is at 55. Twelve elements require 96 bytes, so the final element starts at 88 and ends at 95. The array descriptor itself takes additional memory.

This rule extends to any number of dimensions. A cube indexed by day, second and instrument has one stride per axis. Multiply each coordinate by its stride and add the results to the starting address. The [NumPy stride definition](https://numpy.org/doc/stable/reference/generated/numpy.ndarray.strides.html) describes the same calculation.

## Row-major and column-major order

The same logical table could be stored by placing all observations for A first, followed by all observations for B, and so on. This is column-major or Fortran order.

| Layout | Physical sequence of values | Strides for the original shape |
|---|---|---|
| C order | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11 | (32, 8) |
| Fortran order | 0, 4, 8, 1, 5, 9, 2, 6, 10, 3, 7, 11 | (8, 24) |

Find the same value 6 in the second layout. It is still at row 1, column 2. Now the offset is 1 × 8 + 2 × 24 = 56. Both layouts are contiguous in their respective orders. The choice affects which direction is cheap to traverse.

A service that fetches every instrument at one instant may favor row-major order. A historical calculation that processes one full instrument at a time may favor column-major order. Some numerical kernels choose their own traversal order or pack temporary buffers internally, which is why the workload matters.

## How a view changes the table

A **view** gives a new interpretation to an existing allocation. A **copy** allocates storage for independent values. Transposition is a good example because exchanging rows and columns can be done by exchanging metadata.

```python
import numpy as np

prices = np.arange(12, dtype=np.float64).reshape(3, 4)
assert prices.strides == (32, 8)
assert prices.T.strides == (8, 32)
assert np.shares_memory(prices, prices.T)
assert prices[::-1].strides == (-32, 8)
columns = np.ascontiguousarray(prices.T)
assert columns.strides == (24, 8)
assert not np.shares_memory(prices, columns)
```

Read each transformation against the original table.

| Operation | Shape | Strides in bytes | First logical row |
|---|---|---|---|
| Original | (3, 4) | (32, 8) | 0, 1, 2, 3 |
| Transpose | (4, 3) | (8, 32) | 0, 4, 8 |
| Reverse rows | (3, 4) | (−32, 8) | 8, 9, 10, 11 |
| Pack the transpose in C order | (4, 3) | (24, 8) | 0, 4, 8 |

After transposition, the first row reads the original column A. The distance from 0 to 4 remains 32 bytes. The packed transpose has the same logical contents but places 0, 4 and 8 next to each other. Packing has done real work.

Reversing the rows moves the starting pointer to the original offset 64. A negative row stride then takes you back to offsets 32 and zero. The reversed view does not read before the allocation because its starting point also moved.

### When can two arrays interfere?

If a request handler replaces a bad value through a writable view, another part of the application reading the original array sees the change. This matters when a long-lived process caches a shared array between requests. Keep shared data read-only where possible and give a transformation its own storage when it needs to write.

Basic slices normally create views. Selecting an arbitrary list of indices or using a Boolean mask to gather values creates a copy. A reshape can use a view if the desired indexing can be expressed with new strides. Otherwise it may need a copy. [NumPy's copies and views guide](https://numpy.org/doc/stable/user/basics.copies.html) explains these distinctions.

A view can also extend the lifetime of its parent allocation. A worker might retain just the final row of each historical batch for a later calculation. If each retained row is a view of a large batch, the allocator cannot release those batches. Copying a few hundred bytes at the boundary can therefore reduce total memory use.

## Why the processor cares about direction

Processors keep small, fast caches near the execution units. Data usually travels into these caches in fixed-size blocks called **cache lines**. Consider a machine with 64-byte lines and an aligned array of eight-byte values. One line holds eight values.

Reading eight consecutive values can use the whole line. Reading one instrument from a table with 1,000 instruments per row jumps 8,000 bytes between observations. Each step may bring in a fresh line while using only eight of its 64 bytes. If later work revisits neighboring instruments after those lines have been evicted, it must fetch them again.

This is **spatial locality**. You benefit when nearby values are needed close together in time. **Temporal locality** is the benefit of reusing a value while it remains in cache. A blocked algorithm exploits both by finishing several operations on a small rectangle of the table before moving on.

The eight-to-one ratio describes useful bytes per line in this simplified example. It does not predict an eightfold speedup. Hardware prefetching, cache size, competing threads, memory bandwidth and the arithmetic itself affect elapsed time.

## Decide whether to copy

Ten million float64 values require 80 million bytes, about 76.3 MiB. A packed copy can temporarily double the element storage. If four workers each hold both versions, that is 640 million bytes before outputs, masks and interpreter overhead. Check the peak during conversion, which may be much larger than the final array.

Suppose a measured strided scan takes 12 milliseconds, a packed scan takes 4, and packing costs 30. These are illustrative timings. Each future scan saves 8 milliseconds. Three scans save 24, so packing loses. Four save 32, so packing begins to pay off. That decision changes if the input changes after every scan or the allocation pushes the process over its memory limit.

**Study question.** A table has 100 rows and six float32 columns in C order. Where is row 7, column 3? A float32 uses four bytes, so a row uses 24. The offset is 7 × 24 + 3 × 4 = 180 bytes. Selecting every other row doubles the row stride to 48 while leaving the column stride at four. The values have stayed where they were.

*Last reviewed: 2026-12-17*

[← 13.2 Numerical Stability](numerical-stability.md)

**Next:** [13.4 Vectorization](vectorization.md)
