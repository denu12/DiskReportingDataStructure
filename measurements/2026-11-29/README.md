# Disk results captured on 29 November 2026

Retained after the 29 November family removal: **10 files in 1 bundles**. The updated index and verification describe these filtered contents; capture-time totals below are historical.

This incremental snapshot records **2,662 of 2,847 timeout-follow-up attempts**:

- **536 successful**
- **2,091 timed out**
- **35 errors**

The queue was still running during capture, from **09:41:38.989217 to
09:41:39.042722 UTC**. Later attempts are absent. The separate clean rerun of
the one observation overlapping cleanup verification remains queued; the
measurement exclusion and its provenance are included.

The log repeats observations already captured on 27 November. These are newer
captures of the same attempts, not independent repetitions. Preserve source-run
labels, repetition IDs, correctness admissions, contracts and backend hashes;
do not pool different adapter versions or count overlapping snapshots twice.
A successful timed process is not a correctness certificate.

[index.json](index.json) lists bundle hashes. [verification.json](verification.json)
records hash, JSONL, record-count and redaction checks.
[capture.json](capture.json) gives the source interval and confirms that the two
square queues remain complete with no newer job-log modifications.
Only result and metadata files were read, at low priority on CPU 0; inputs,
builds and the running CPU-1 benchmark were untouched.

For completed repair queues and square follow-ups, use the
[27 November capture](../2026-11-27/README.md) and the companion square repository.
