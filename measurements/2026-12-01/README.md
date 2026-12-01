# Disk results captured on 1 December 2026

The source capture ran from `2026-12-01T08:37:59.564862+00:00` to `2026-12-01T08:37:59.956183+00:00` on CPU 0 with nice 19 and idle IO priority. Inputs, builds, and executables were not read. Active benchmarks continued on CPU 1.

This snapshot contains 40 result/metadata files in 1 gzip JSONL bundles.

| Source queue | Recorded slots | Successful | Timeouts | Errors | Unsupported |
|---|---:|---:|---:|---:|---:|
| Kiddo f64 | 2,457 | 2,391 | 66 | 0 | 0 |
| Nabo corrected self-match setting | 2,457 | 2,403 | 54 | 0 | 0 |
| Original SPRK dimension dispatch | 105 | 75 | 30 | 0 | 0 |
| Dimension repairs (partial) | 2,169 | 1,457 | 322 | 15 | 375 |
| Timeout repetition follow-up | 2,847 | 582 | 2,227 | 38 | 0 |

The dimension-repair queue is still running: 2,169 of 2,562 requested slots were recorded at capture time. This adds 1,642 recorded slots since the 30 November capture. Pending repetitions are not filled with older implementations or zero timings. The 375 PSI orthant-tree slots above 8D remain unsupported, unexecuted, and without constructor overrides.

Kiddo f64, corrected Nabo, original SPRK dispatch repair, and timeout repetition follow-up have unchanged completed source logs. Kiddo and Nabo each retain three recorded repetitions on all 819 primary instances. This snapshot does not constitute another set of repetitions.

Source queue counters overlap earlier snapshots and precede publication pruning. Captures are not independent measurements. Superseded observations remain excluded by exact campaign, algorithm, and case identity. Success means process completion; correctness flags and output conventions remain attached to each record.

Each instance's `runs/index.json` contains unchanged native result records, separated by source version. Identifying metadata is redacted before publication, preserving all numeric measurement values.

[index.json](index.json), [capture.json](capture.json), [verification.json](verification.json), and [anonymity-preservation.json](anonymity-preservation.json) record provenance and checksums. [Publication validation](../../docs/validation/results-publication-2026-12-01.json) records the final checks.
