# Completed Boost and Indexicon 3D reruns, 3 December 2026

This capture publishes **3,150 successful final runs** on all 210 primary 3D disk
instances, measured serially on one CPU with 64 GiB memory and a 180-second final
limit. There are also 1,050 successful screening runs and 20 successful full-point
sample checks. No final run timed out or disagreed with the retained batch counts.

| Queue | Variants | Instances | Screening runs | Final runs |
|---|---|---:|---:|---:|
| `_queue-boost-3d-20261202` | Boost linear, quadratic, R-star | 210 | 630 | 1,890 |
| `_queue-indexicon-3d-20261202` | Indexicon octree, point R-tree | 210 | 420 | 1,260 |

The 210 instances comprise 100 static synthetic, 60 input-scaling, 35 radius-scaling
and 15 imported graph-embedding instances. Original input files were reused and
verified against their prepared SHA256 checksums. Boost finished before Indexicon
compilation, validation and measurement began. All 24 Boost adversarial checks and
six Indexicon adversarial checks passed, in addition to the 20 sample checks.
Native JSON output is retained, including reporting contracts and input/binary
hashes. Only metadata and identifying local paths are redacted during publication.
The early Boost build's temporary-directory quota failure remains in setup logs;
the subsequent build and validation succeeded before measurements started.

These runs measure the subtree-pruning/acceptance changes from the 2 December
Boost and Indexicon octree/point R-tree updates. The measured source revision and
component hashes are in the captured provenance/build records. The later MBR
R-tree extension and its separate 195-case paired probe are already retained in
[their own artifact](../2026-12-02-indexicon-mbr-3d/README.md); they are not added
to the 3,150 final-run total here.

[Current profiles](../../config/current-result-profiles.json) explicitly select
these versions for all 1,050 affected instance/variant pairs. Each instance's
`runs/index.json` contains exactly three final records from its declared new
source. Older observations remain historical; they are not current measurements
and are never used to fill missing newer runs. No 2D, higher-dimensional or square
results are replaced by this capture.

`index.json` pins the nine bundles, `capture.json` records byte-verified source
capture, and `verification.json` checks bundle hashes, JSONL counts and redactions.
Native-output files and job logs overlap and must not be counted twice. The
[publication validation](../../docs/validation/results-publication-2026-12-03.json)
checks the 3,150 distinct final keys, native payloads and derived current views.
