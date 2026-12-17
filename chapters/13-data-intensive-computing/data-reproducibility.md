[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.10 Data Reproducibility

On Monday a service publishes a report for second 60. It contains two instruments, a mean of 102 ticks and a population variance of 4 ticks squared. On Friday an analyst reruns the same report for second 60 and gets a mean of 107 and a variance of 9. Both runs completed without errors. Both produced two rows. Which number should the team trust?

Reproducibility is the ability to reconstruct a result under stated conditions and demonstrate whether a new run agrees with it. A useful report leaves enough evidence to explain both agreement and disagreement. This final section brings together the numerical, storage and time-ordering issues from the rest of the chapter.

## Decide which question the rerun answers

There are at least three reasonable requests behind the phrase “rerun Monday's report.”

| Request | Inputs and rules | What the reader expects |
|---|---|---|
| Reproduce the published report | Original snapshot, original rules and original execution assumptions | The originally published answer within the declared comparison policy |
| Reconstruct what was knowable at the cutoff | Historical versions with trustworthy availability timestamps | Only information available to the consumer at the time |
| Produce a revised historical report | Latest accepted corrections and a declared revision policy | The best current account of the historical period |

The first two can differ if the original program contained a bug. The second and third can differ when a vendor sends a correction later. A report needs a label that tells its readers which question it answers. Overwriting a published artifact with a revision destroys evidence that may be needed to explain an earlier decision.

Reproducibility and correctness are separate properties. A calculation that always uses a future observation can be perfectly repeatable. A corrected implementation may intentionally disagree with the old result. Preserve both versions and explain the reason for the change.

## Work backward from the changed number

Return to the five rows from [time-series processing](time-series-processing.md). At second 60, A's visible price is 100. Its later update has event time 59 and availability time 61. B's winning price is 104. C is stale.

| Field | Monday | Friday |
|---|---:|---:|
| A | 100 | 110 |
| B | 104 | 104 |
| Valid count | 2 | 2 |
| Mean | 102 | 107 |
| Population variance | 4 | 9 |

A single changed price explains both statistics. On Monday the deviations from 102 are −2 and +2. On Friday the deviations from 107 are +3 and −3. The aggregation is internally consistent in both runs. Investigate the selection of A before inspecting the variance formula.

Several causes fit the evidence. Friday's process might have read the decision cutoff as 61. It might have used event time without checking availability. A vendor might have rewritten a historical file, or the input might have lost an earlier version of A. The final numbers alone cannot distinguish these explanations.

## Preserve the exact input snapshot

A path such as “daily quotes for Monday” is a name. Its contents can change. A **snapshot** identifies the exact versions of all input data used together. A **digest** is a compact value calculated from a sequence of bytes. A cryptographic digest such as SHA-256 is useful for detecting an accidental replacement of those bytes.

A digest cannot reconstruct a deleted file. Keep the snapshot itself, an immutable object version or a database snapshot with a retention period that covers the promised replay window. Verify access as well. A version identifier is of little use if the reader no longer has permission to retrieve it.

A dataset often spans many files. If a writer replaces files during a scan, a reader can observe part of one version and part of another. One approach is to write the new files under fresh names, validate them, then publish a single versioned list of objects. Readers resolve that list once at the start of the run and use it throughout. They should not rediscover the current set separately for every worker.

Include reference data. A price file may be unchanged while a revised trading calendar, instrument mapping, unit conversion or tick-size table changes the output. An input is any fact the computation consults that can influence the result.

### Byte identity and data identity

Two Parquet files can contain the same logical rows while differing in compression, row-group boundaries, metadata or row order. A byte digest should change when any of those bytes change. That answers whether the physical artifact is identical.

A separate logical comparison can ask whether both files describe the same observations. Define the field order, units, timezone, null representation, duplicate handling and row order before comparing. If row order has no meaning, order records by a complete key for the comparison. If order affects an operation, preserve it as part of the input contract.

A logical comparison that silently drops duplicates could hide a delivery fault. Keep the raw row count and a duplicate count alongside any digest computed after deduplication.

## Record a run manifest

A **manifest** is a structured record of the inputs, decisions and environment behind one result. It gives a second reader enough information to reconstruct the process without relying on the memory of the person who ran it.

| Category | What to capture | Why it can change the answer |
|---|---|---|
| Source | Snapshot ID, object versions, byte digests, row counts | Files can be replaced or omitted |
| Schema | Column names, types, units, timezone, schema version | The same integer can represent different scales |
| Selection | Cutoff, age limit, inclusivity, tie-breaker | Different observations may win |
| Statistics | Population, weights, missing policy, denominator | The same rows can yield different estimates |
| Implementation | Source revision, built artifact and dependency versions | A parser, default or formula can change |
| Execution | Partition boundaries, reduction order, thread settings, random streams if used | Rounding and scheduling can change |
| Output | Result version, row counts, digests and comparison policy | Reviewers need a baseline to check |

For this report, “cutoff 60” is incomplete. Specify integer seconds from the same origin, availability at or before 60, maximum age five inclusive, greatest event time followed by greatest sequence per symbol, one contribution per winner and population variance. An absent observation contributes no value. An empty population has count zero and undefined mean and variance.

Separate the identity of the requested calculation from the record of its execution. Two attempts can have different start times, worker names and elapsed durations while requesting identical work. Keep that operational information available, but decide which fields belong in a stable fingerprint.

```python
import hashlib
import json


def fingerprint(manifest):
    encoded = json.dumps(
        manifest, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


a = {"cutoff": 60, "parts": ["a", "b"]}
assert fingerprint(a) == fingerprint(dict(reversed(list(a.items()))))
assert fingerprint(a) != fingerprint({**a, "cutoff": 61})
```

The example sorts dictionary keys so a harmless change in insertion order produces the same bytes. It preserves the order of the parts because the example treats that order as significant. Changing the cutoff changes the fingerprint. A real manifest needs a canonical representation agreed upon by all producers. A string containing “60” and an integer 60 are different values unless the schema explicitly normalizes them.

A matching fingerprint only establishes agreement on the information included. If the age limit is missing from the manifest, changing it will leave the fingerprint unchanged. The completeness of the record matters as much as the choice of digest.

## Choose the level of agreement

**Byte-for-byte replay** requires the final files to be identical. It can be useful when distributing a fixed artifact. It is sensitive to harmless changes such as metadata timestamps, serialization choices or ordering of equivalent rows.

**Logical replay** compares records using a declared key. Require exact equality for instrument IDs, selected sequence numbers, timestamps, units, missing positions and integer ticks. A different order may be acceptable if consumers have no ordering guarantee.

**Numerical replay** adds a tolerance for fields produced by approximate arithmetic. For example, different reduction trees can change the low bits of a mean. Record the acceptable absolute and relative error per field and justify it using the scale of the result. Never use tolerance to excuse a different population. In the opening incident the ten-tick change in A is an exact mismatch.

Bitwise numerical reproducibility may also require the same numerical libraries, hardware assumptions, thread counts and reduction tree. When a calculation uses random sampling, a fixed seed is only one part of the specification. If two workers draw from the same stream, a scheduling change can assign different samples to each task. Assign independent streams to stable logical partitions and record the generator, its version and how stream IDs were derived.

## Define a replay test

A useful test changes one condition at a time and predicts which fields may change. Begin with the tiny reference feed so you can verify each prediction independently.

| Experiment | Expected observation |
|---|---|
| Repeat the original run | Same selected records, count 2, mean 102, variance 4 |
| Reverse the five input rows | Same winners because the ordering rule resolves ties |
| Split at each possible boundary | Same winners after merging per symbol |
| Deliver an identical B observation twice | Raw count increases, selected snapshot is unchanged |
| Add a quote available only after 60 | The cutoff-60 snapshot is unchanged |
| Change cutoff to 61 | A becomes 110, mean becomes 107 and variance becomes 9 |
| Reduce the age limit at cutoff 60 from five to four | Only B remains, mean 104 and population variance zero |
| Move the cutoff to 65 with the original age limit | No valid instruments and both statistics absent |

An identical retry and a conflicting duplicate need different treatment. If two rows share an observation identity but disagree on the price, the result should follow an explicit revision rule or stop for investigation. A tie broken by file discovery order makes the answer depend on the storage system.

## Find the first disagreement

Keep a small audit record at each stage. When two runs disagree, compare the stages in order.

1. **Acquisition.** Were the same sources, versions and reference tables available? Check the expected file list before comparing file contents.
2. **Decoding.** Did both readers produce the same types, units, row counts and missing positions? A timestamp parsed in milliseconds instead of seconds will change nearly every age calculation.
3. **Eligibility.** Which observations were excluded as late, stale or invalid? Compare the first differing reason using an observation ID.
4. **Selection.** Which record won for each instrument? Check the ordering fields at ties and the partition boundaries.
5. **Aggregation.** If every winner agrees, compare accepted counts, sums, means and M2. Check the variance denominator and reduction order.
6. **Publication.** If logical results agree, compare display rounding, sort order, serialization and metadata.

In the opening incident, suppose both input digests and parsed records match, but Friday marks the second A row eligible at cutoff 60. Its availability is still 61. The first divergence is the eligibility rule. You can now investigate the cutoff configuration and the filter without changing the variance calculation.

## What a reader should be able to explain

Imagine a colleague asks why yesterday's report differs from the version published today. A useful answer names the report versions, the first stage that changed, the affected observations and the effect on the result. It also says whether consumers should keep the original answer or use the revision.

For the example, a precise explanation would be “The original report used only observations available by second 60. The revised history includes A's delayed quote received at 61. A changed from 100 to 110 ticks. B was unchanged. The original report remains the record of what was available at the decision time.”

That explanation connects every section of this chapter. Exact units preserve the observations. Stable arithmetic preserves the signal. Memory and storage layouts determine the cost of reading them. Ordering determines which records belong. Parallel processing must preserve that choice. A manifest lets someone else check the whole chain.

*Last reviewed: 2026-12-17*

[← 13.9 Parallel Data Processing](parallel-data-processing.md)

**Next:** [Chapter 13 Homework](homework/questions.md)
