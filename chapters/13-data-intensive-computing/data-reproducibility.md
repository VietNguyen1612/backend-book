[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 13.10 Data Reproducibility

A report changes after a rerun. Did a vendor revise history, did the code change, or did a parallel reduction run in another order? Preserve enough evidence to answer these separately.

## Record a run manifest

Store an immutable input snapshot or versioned object references, file digests, schema and units, cutoff and timezone, missing-data policy, code revision, dependency lockfile, random seeds and partition order. A digest detects changed bytes. Reproducing the run also requires access to the original bytes.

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

Sorting dictionary keys removes incidental insertion order. List order still matters here because it defines reduction order. Use a fixed schema with string keys and normalized timestamps. Keep volatile run IDs and elapsed times outside this fingerprint.

## Define a replay test

1. Freeze the source files and run the same manifest twice. Compare instrument IDs, counts, timestamps, missing-value masks and integer ticks exactly.
2. Compare floating statistics using declared absolute and relative tolerances. If bitwise equality matters, pin the execution environment, thread count and reduction tree too.
3. Change one variable at a time. Split a file, inject a duplicate delivery, then add a correction received after the cutoff. Check which outputs are allowed to change.
4. If results diverge, compare row counts and digests after parsing, filtering and grouping. Investigate the first stage that differs.

A fixed seed alone cannot preserve a simulation if scheduling changes which worker draws each sample. Assign independent random streams to stable logical partitions and record the generator and its version.

*Last reviewed: 2026-12-17*

[← 13.9 Parallel Data Processing](parallel-data-processing.md)

**Next:** [Chapter 13 Homework](homework/questions.md)
