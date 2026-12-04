# Completed disk repair results, 1 December 2026

The dimension-repair queue finished at 15:20 Copenhagen time on 1 December. All 2,562 requested slots are recorded: 1,770 successful completions, 402 timeouts, 15 runtime errors, and 375 unsupported slots. The errors belong to Orthtree; PSI orthant-tree cases above 8D remain unsupported, unexecuted, and without constructor overrides.

This final capture adds the remaining 393 records to the [morning snapshot](../2026-12-01/README.md). It contains the six result/metadata files for the completed dimension-repair queue. All other captured disk queues, including Kiddo f64, corrected Nabo, original SPRK dispatch repair, and timeout repetition follow-up, were verified byte-identical to their morning source captures. Their published observations remain in that snapshot.

The capture ran from `2026-12-01T15:19:31.243401+00:00` to `2026-12-01T15:19:31.627328+00:00` on CPU 0 with nice 19 and idle IO priority. Inputs, builds, and executables were not copied. No experiments were restarted or modified.

Each instance's `runs/index.json` now includes the final queue records. Overlapping snapshots are not additional repetitions. Current-version profiles never borrow timings from superseded implementations; unsupported outcomes and timeouts are not zero timings. Success describes process completion, with correctness flags retained separately.

[index.json](index.json), [capture.json](capture.json), [verification.json](verification.json), and [anonymity-preservation.json](anonymity-preservation.json) record provenance and checksums. [Publication validation](../../docs/validation/results-publication-2026-12-01-final.json) records the numeric-preservation and anonymity checks.
