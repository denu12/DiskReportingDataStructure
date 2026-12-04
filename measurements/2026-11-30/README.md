# Disk results captured on 30 November 2026

This snapshot contains 40 exported result/metadata files in 1 gzip JSONL bundle (1.09 MB compressed).
The source capture ran from `2026-11-30T11:50:41.763350+00:00` to `2026-11-30T11:50:42.163207+00:00` on CPU 0 with nice 19 and idle IO priority. Benchmark inputs and executables were not read.

| Source queue | Recorded final slots | Successful | Timeouts | Other outcomes |
|---|---:|---:|---:|---|
| Kiddo f64 | 2,457 | 2,391 | 66 | None |
| Nabo, corrected self-match setting | 2,457 | 2,403 | 54 | None |
| Original SPRK dimension dispatch | 105 | 75 | 30 | None |
| Dimension repairs, partial | 527 | 131 | 16 | 5 errors; 375 unsupported slots |
| Timeout repetition follow-up | 2,847 | 582 | 2,227 | 38 errors |

These source-queue counts overlap previous snapshots and are not independent workload instances. Unsupported slots were not executed and have no timings. Success describes process completion; correctness admissions and membership contracts remain attached to every record.

Kiddo f64 and corrected Nabo each cover all 819 primary disk instances with three recorded repetitions. Both have three successful timed repetitions on all 15 imported ESA 3D instances. Older adapter observations are superseded; they must not be used to fill a failed newer version.

The dimension-repair snapshot is incomplete. All queued PSI orthant-tree cases above 8D are `unsupported_dimension`; no constructor override or diagnostic timing is included. Newer requested runs without three recorded repetitions remain partial or pending.

The complete timeout-follow-up capture includes clean replacements for maintenance-overlapping observations. Superseded older adapter rows are pruned by exact campaign, algorithm and case identity. Raw queue counters describe the source before publication pruning.

[The current-profile index](../../config/current-result-profiles.json) names the preferred implementation for each replaced or pending case. Each instance's `runs/index.json` contains matching `current_profiles` metadata and unchanged native result records. The compatibility 2D selection is refreshed at its [existing path](../selections/2026-11-23/README.md).

[index.json](index.json), [capture.json](capture.json), [verification.json](verification.json) and [anonymity-preservation.json](anonymity-preservation.json) record provenance, checksums, redaction and numeric preservation. Identifying metadata is removed before publication; original hashes describe pre-redaction source bytes.

[Publication verification](../../docs/validation/results-publication-2026-11-30.json) records the final checks.
