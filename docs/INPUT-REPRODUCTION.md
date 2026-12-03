# Prepare the original inputs

Run these commands from the disk repository root, in its scientific Python
environment. Preparation writes inputs and manifests; it never runs a benchmark.
The campaign definitions are under `campaigns/<campaign>/generation.json`.

```sh
python3 -m pip install -r tools/esa/requirements.txt
python3 tools/prepare.py --campaign input_scaling
python3 tools/prepare.py --campaign radius_scaling
python3 tools/prepare.py --campaign static
python3 tools/prepare_synthetic_ddim.py --campaign input_scaling_3d radius_scaling_3d Static3D
python3 tools/esa/fetch.py --families graph_embeddings uniform_points geographical clustering high_dimensional
python3 tools/esa/prepare.py --campaign all
python3 tools/prepare_geography_large.py
```

`--smoke` changes instance sizes and must not be used to certify a scheduled
paper input. The first six campaigns contain 390 full-size synthetic instances.
Imported ESA families contain 329 instances. GeographyLarge adds 100 instances.
Preparation can require large downloads and more than 100 GB of temporary space.
High-dimensional CSV conversion is substantially larger than its compressed inputs.

Every paper instance pins its original prepared-binary SHA256 in the catalog and
its `instance.json`. The [identity registry](../config/input-identities.json)
links all 819 fingerprints to published complete-file receipts. Execution rejects
a different seed or radius file even when its dimensions and array sizes match.

ESA fetch and preparation accept `--data-root /absolute/path/to/data` to keep
downloads, source CSVs and prepared manifests outside the checkout. The default
is the repository's ignored `data/` directory. Synthetic generators instead
accept their documented `--dest` options. Keep each complete campaign directory:
the manifest resolves binary paths relative to that directory. Never replace
prepared inputs associated with an existing measurement.

## Source identity and availability

The ESA ZIP downloader checks the sizes and MD5 checksums published by
[Zenodo record 21243483](https://zenodo.org/records/21243483), then records SHA256.
That dataset record declares CC BY 4.0. OpenML version-1 source identifiers and
the license metadata returned for the five clustering datasets are retained in
[`openml-source-metadata-20261203.json`](validation/openml-source-metadata-20261203.json).
Clustering and nearest-neighbor conversion use the three unchanged upstream
scripts at rembed revision `a81b216a2a63bde3d4447e4053b4ca31081fe286`.
Their expected SHA256 values are already recorded in the imported campaign
definitions. The scripts and upstream MIT license are retained under
`src/third_party/esa2026-workloads/`. The preparation requirements pin pandas 2
because the upstream OpenML parser fails with pandas 3 categorical handling.
ANN-benchmarks downloads use HTTPS; the upstream SIFT FTP source is retained.

GeographyLarge requires the exact frozen Europe extract specified in
`campaigns/GeographyLarge/generation.json`, including its byte count and MD5.
During the 3 December audit its PBF URL and checksum URL both returned HTTP404.
A current Europe extract produces different input instances and is not a valid
replacement. Recover that exact file from a verified cache or restore a public
mirror before claiming a complete cold-input reproduction. The generation
definition retains OpenStreetMap attribution and the ODbL 1.0 source license.
This availability problem does not prevent offline analysis of archived timings.

`--existing-only` on ESA preparation writes an explicit `awaiting_data` inventory
for missing sources. It does not declare those instances runnable. Ordinary
preparation exits unsuccessfully if any requested source is missing.
