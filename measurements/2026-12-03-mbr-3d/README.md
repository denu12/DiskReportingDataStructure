# Completed full 3D Indexicon MBR R-tree rerun — 3 December 2026

This snapshot records all 630 final runs (three repetitions on each of 210 primary 3D input instances) of `indexicon_rtree_mbr` with exact ball subtree pruning and acceptance. All final runs and all 210 screening runs succeeded, with batch query and output counts matching the references. Four full-point sample checks and three adversarial checks also passed.

The instances comprise 100 Static3D, 60 input-scaling, 35 radius-scaling, and 15 ESA graph-embedding instances. The queue completed in 20.1 minutes on one CPU core, with one worker. This full campaign supersedes the selected MBR timings; the earlier 195-case paired probe is a separate artifact and is not an additional final repetition.

The compressed bundles preserve native timing JSON and controller logs with input, binary, and source fingerprints. Native JSON and its corresponding log entry describe the same run and must not be counted twice. Capture provenance is in `capture.json`; bundle checksums are in `index.json`.

[Current profiles](../../config/current-result-profiles.json) explicitly select this source queue for all 210 MBR profiles, without fallback to historical results. Other algorithms and all 2D, higher-dimensional, and square measurements retain their selections.
