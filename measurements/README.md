# Recorded measurements

The run records preserve the metadata emitted by the benchmark executable. See the [implementation table](../README.md#competitor-implementations) and [third-party credits](../docs/THIRD_PARTY.md) for source attribution.

- [Final disk reporting repair](2026-12-04-native-reporting-final/README.md) — 4,605 successful runs and 24 brute-force timeouts.

- [1 December 2026, completed queues](2026-12-01-final/README.md): all 2,562 dimension-repair slots, adding the final 393 records; other queue captures unchanged.
- [1 December 2026](2026-12-01/README.md): partial dimension repair with 2,169 recorded slots; completed Kiddo f64, Nabo, SPRK and timeout-follow-up logs recaptured.
- [30 November 2026](2026-11-30/README.md): completed Kiddo f64 and Nabo, original SPRK dispatch repair, completed timeout follow-up and a partial dimension-repair capture.

- [29 November 2026](2026-11-29/README.md): partial timeout-repeat follow-up, with 2,662 attempts captured. This overlaps the same run's earlier capture and does not add independent repetitions.

- [27 November 2026](2026-11-27/README.md): completed repair/follow-up results and a partial capture of the running timeout-repeat campaign. This incremental capture complements the older snapshots.

Dated snapshots preserve observations available at publication time. They include successful jobs, failures, partial runs, logs and provenance. Input datasets, binaries, private drafts and correspondence are excluded.

The [23 November reviewed selection](selections/2026-11-23/README.md) supplies
completed newer 2D measurements and the finished higher-dimensional follow-up.
At the user's request, superseded measurements have been deleted from the
current snapshot when a newer completed or timed-out replacement exists.
Earlier source/bundle hashes remain historical identities; pruned contents
have new content/bundle hashes and explicit pruning metadata.

- [3 November 2026](2026-11-03/README.md): historical capture with superseded observations removed where replacements exist.
- [22 November 2026](2026-11-22/README.md): refreshed current and historical results from benchmark-host, with superseded observations removed where replacements exist.

Each snapshot contains an `index.json` and gzip-compressed JSONL bundles. Each line is an object with `path`, `original_sha256`, `original_bytes` and `content`. The path is relative to its named source. Content is the recorded UTF-8 text, with local home paths, host/user names and private IP addresses redacted. Original hashes describe the bytes before redaction; bundle hashes describe the published compressed files.

Read a bundle without unpacking a directory:

```python
import gzip, json
with gzip.open('measurements/2026-11-03/current/static/original-all-2d-20261015.jsonl.gz', 'rt') as f:
    for line in f:
        record = json.loads(line)
        if record['path'].endswith('/state.json'):
            state = json.loads(record['content'])
            print(record['path'], len(state.get('results', [])))
```

The index lists bundle hashes, record counts and phase summaries. State rows overlap with per-job records and sometimes with earlier snapshots: do not add them together as independent measurements. Retain correctness admission, reporting contracts, timeouts and unsupported cases in analyses. A successful timed process is not a correctness certificate. Historical algorithm labels and source identities are preserved rather than replaced by today's labels.

To export a fresh snapshot:

```sh
python tools/export_measurements.py --source current=results --source historical=historical_data/results --output measurements/YYYY-MM-DD
```

The exporter reads sources without modifying them and excludes inputs, build workspaces and binaries. Files are captured over an interval; this is not an atomic snapshot of a live campaign. Check the capture timestamps and each phase status before treating a run as complete. Do not mix runs with different source revisions, contracts or workload definitions into an unlabeled aggregate.

MortonSIMD and its 2D/3D and blocks+SIMD variants were removed from all published
observations on 29 November 2026. Morton and MortonPlus remain. The exporter
filters this retired family from future captures. Earlier aggregate capture
counts are historical; use the updated index and verification for retained data.

## Multipart review bundles

An index entry may list `parts` when a historical bundle exceeds the review service file-size limit. Concatenate the listed gzip members in order and decompress the result; the reconstructed JSONL stream is byte-for-byte identical to the unsplit stream. Individual members can end inside a JSON record. Each part and the combined compressed stream have SHA-256 checksums. Use `tools.measurement_bundles.read_bundle(snapshot_directory, bundle_entry)` or the measurement verifier to read either form. This repackaging changes no run records or measurements.
