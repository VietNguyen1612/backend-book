[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.7 Time-Series Processing

At second 60 a service publishes the latest price of A as 100 ticks. A historical query run the next day finds a quote of 110 stamped second 59. Did the service publish the wrong number?

To answer, you need to know when the second quote became available. An event can belong to an earlier part of market history while remaining unknown to the service that made the decision. This distinction is central to replaying alerts, reconstructing dashboards and evaluating decisions against historical data.

## Keep two clocks

A **time series** is a sequence of observations indexed by time. In a textbook example each timestamp might have one value and observations might arrive at regular intervals. A production feed can have gaps, duplicates, corrections and delays. A timestamp means little until its role is clear.

| Clock | Question it answers | Example |
|---|---|---|
| Event time | When did the source say the observation occurred? | Second 59 |
| Ingestion time | When did the receiving system first capture it? | Second 60 |
| Availability time | When could this particular consumer use the validated data? | Second 61 |
| Processing time | When did this worker execute the calculation? | Second 63 or a much later replay |

Sometimes ingestion and availability coincide. If validation, permissions or publication introduce delays, the consumer may have to wait. A reconstruction should use the availability boundary of the decision being studied. A file modification timestamp from an export produced the next day cannot tell you when an earlier reader could access a row.

Our chapter uses two recorded clocks, event and availability, in integer seconds. Availability is never earlier than event time. If a real feed appears to violate that assumption, investigate clock synchronization, timezone conversions and the producer's definition of the field before deciding how to handle the record.

## Reconstruct a snapshot by hand

A **point-in-time snapshot** answers what the service could have known at a specified cutoff. The following five observations are the records in the [chapter exercise](homework/questions.md). They deliberately arrive in an inconvenient order.

| Symbol | Event second | Available second | Sequence | Price in ticks |
|---|---:|---:|---:|---:|
| A | 55 | 56 | 1 | 100 |
| A | 59 | 61 | 2 | 110 |
| B | 58 | 60 | 2 | 104 |
| B | 58 | 59 | 1 | 103 |
| C | 54 | 55 | 1 | 200 |

The report at second 60 allows quotes up to five seconds old. The cutoff and age boundaries are both inclusive. When two observations share an event second for the same symbol, the larger sequence number wins.

### Step 1. Determine what was visible

Remove the second A row from consideration. Its event time is early enough, but its availability time is 61. The B row that became available at precisely 60 is included. Four records remain visible.

If you first choose the greatest event time for A and then discard the invisible winner, you accidentally lose the older visible A record too. Filtering and choosing a winner do not commute here.

### Step 2. Select a winner per instrument

For A, only the 100-tick observation remains. For B, both quotes have event second 58. Sequence 2 wins, giving 104. Simply taking the last B row in the displayed order would give 103. For C, there is only one candidate.

This ordering assumes that sequence numbers have the meaning assigned by the source. Some reset daily or are unique only within a feed channel. In those cases include the session or channel in the identifying key. A deterministic rule must also make sense for the data.

### Step 3. Apply the freshness rule

At cutoff 60, A is five seconds old and B is two seconds old. C is six seconds old, so exclude it. Measure age from the event. A message delayed in transit does not become a new market observation just because it arrived recently.

| Cutoff | A | B | C | Explanation |
|---:|---:|---:|---:|---|
| 59 | 100 | 103 | 200 | C is exactly five seconds old |
| 60 | 100 | 104 | Missing | The B update is visible and C has expired |
| 61 | 110 | 104 | Missing | The delayed A update becomes visible |
| 64 | 110 | Missing | Missing | B has expired and A is on the boundary |
| 65 | Missing | Missing | Missing | No observation is fresh enough |

The snapshot can change even in a second with no new messages. That is why a service maintaining a current view needs a way to expire stale observations when input is quiet.

## Why an as-of join can give the wrong answer

An ordinary equality join requires matching keys. A decision at second 60 may have no quote stamped exactly 60. A **backward as-of join** finds the greatest matching timestamp at or before a decision, often within an instrument and a tolerance. It is useful when a sparse series must be aligned to another clock. The [pandas as-of join guide](https://pandas.pydata.org/docs/reference/api/pandas.merge_asof.html) describes its ordering requirements.

A single timestamp can be insufficient. Joining against the complete history on event time would give A the price 110 at second 60. This uses future information and is called **look-ahead bias**. Joining on availability alone introduces another mistake.

Imagine a quote stamped 58 available at 59, followed by a delayed quote stamped 52 available at 60. The last arrival is older than the current observation. At cutoff 60 the winner by event time is still the quote stamped 58. An availability-based sweep should update its state only when the incoming event outranks the current winner.

The existing single-instrument example implements the reference rule with a scan. Its small dataset uses two revisions at event second 59. Follow the sequence numbers to see which price becomes visible at each cutoff.

```python
def quote_at(rows, cutoff, max_age):
    # Each row holds event time, availability time, sequence and price.
    eligible = (r for r in rows if r[0] <= cutoff and r[1] <= cutoff)
    latest = max(eligible, key=lambda r: (r[0], r[2]), default=None)
    if latest is None or cutoff - latest[0] > max_age:
        return None
    return latest[3]


rows = [(55, 56, 1, 100), (59, 61, 2, 101), (59, 62, 3, 102)]
assert quote_at(rows, 60, 5) == 100
assert quote_at(rows, 61, 5) == 101
assert quote_at(rows, 70, 5) is None
```

At 60 the first record is still fresh. At 61 the second has just arrived. At 62 the third would replace it because the event times tie and the sequence is larger. At 70 all three observations are stale.

## From irregular events to regular intervals

**Resampling** changes the time grid. Downsampling might turn a stream of trades into one record per minute. Upsampling might request one price every second from a feed that only changes occasionally. Both require rules about the meaning of the new values.

Consider two adjacent minute buckets, [10:00, 10:01) and [10:01, 10:02). The square bracket includes the left boundary. The parenthesis excludes the right boundary. A trade at exactly 10:01 belongs to the second minute. Adjacent half-open intervals give each event exactly one home.

Within a bucket, an open price is the first eligible price, a close is the last, and the high and low are the maximum and minimum. Volume is generally summed over distinct trades. A quote update and a completed trade represent different facts, so summing quote sizes does not automatically produce traded volume.

| Missing-data policy | Meaning | Main risk |
|---|---|---|
| Leave a gap | No valid value was observed | Later aggregation may silently change its denominator |
| Carry the last quote forward | A quote remains valid until replaced or expired | A stale value can outlive a session |
| Fill with zero | The measured quantity was known to be zero | A missing price becomes a fictitious price |
| Interpolate between neighbors | Estimate the missing value using surrounding observations | The later neighbor may have been unknown at decision time |

Store instants in UTC and retain the exchange's local timezone and session calendar for grouping. A trading day can end at a different UTC hour after a daylight-saving transition. A local clock reading may occur twice during a fall-back transition. A fixed UTC offset cannot represent all such rules.

## Scale the reference calculation

Scanning n quotes for each of d decisions costs O(nd). A million observations and a thousand cutoffs imply a billion candidate checks. For a historical replay, sort the observations by availability and process the cutoffs in increasing order.

Advance through all records newly visible at the current cutoff. Maintain one best record per instrument, comparing event time and sequence. Answer a lookup by checking the age of that record. Because each input becomes visible once, the sweep uses O(n + d) expected work after sorting for one instrument lookup per decision. A full snapshot of k instruments at every cutoff can require O(dk) additional work just to emit the results.

That compact state works for append-only observations with the winner rule above. A correction that **cancels** the winning observation may require falling back to an earlier candidate. A service supporting cancellations needs enough history or a way to reload it. Replacing historical records in place also destroys the evidence needed for an earlier replay.

## When can a window close?

A live processor cannot wait forever for delayed messages. A **watermark** represents an estimate or guarantee, according to the system's contract, of how far event-time processing has progressed. A service might publish a provisional minute result, accept late updates for a bounded interval and then finalize it. Messages beyond that interval need an explicit destination, such as a correction log.

Suppose the 10:00 minute closes at 10:01 and the service allows another 30 seconds for delayed data. A trade from 10:00:58 arriving at 10:01:10 may change the revised minute total. It cannot change what a customer actually saw at 10:01:00. Preserve both publication versions when both questions matter.

**Study question.** A report has an unchanged mean after a replay. Does that establish point-in-time correctness? Two instruments could exchange prices, or one could disappear while another enters at the same price. Compare the selected symbol, event time, availability, sequence and freshness decision for each record before comparing the mean.

*Last reviewed: 2026-12-17*

[← 13.6 Apache Arrow & Parquet](apache-arrow-parquet.md)

**Next:** [13.8 Streaming Statistics](streaming-statistics.md)
