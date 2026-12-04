# 3D Indexicon MBR R-tree, 2 December 2026

The original box-filter adapter took 53.94% more query time than the native cube query in the archived benchmark. On the comparison host, the original adapter took 73.40% more time and the accept-and-prune adapter took 79.46% more time. The new adapter was faster on 117 of 195 instances, but its geometric-mean query time was 3.50% higher. The gap widened by 6.06 percentage points.

| Campaign | Instances | Archived gap | Original adapter gap on comparison host | Accept-and-prune gap on comparison host | Instances faster than original |
| --- | ---: | ---: | ---: | ---: | ---: |
| Static3D | 100 | 54.52% | 74.79% | 90.51% | 56 |
| input_scaling_3d | 60 | 59.54% | 83.82% | 65.20% | 41 |
| radius_scaling_3d | 35 | 43.23% | 53.34% | 74.35% | 20 |
| All | 195 | 53.94% | 73.40% | 79.46% | 117 |

At the smallest radius in the radius-scaling campaign, the new adapter used 3.11 times the query time of the original adapter. At the largest radius it used 0.69 times the original query time. Each ratio is a geometric mean over the five seeds.

## Methods

The three campaigns comprise 195 inputs with 1,000 queries apiece. The comparison used three timed batches per input and method on logical CPU 2 of an Intel Core i7-1355U under Windows, with LLVM-MinGW Clang 23.1.7 and the flags `-O3 -march=native -std=c++20 -DNDEBUG`. Tree construction and file I/O were outside the timed interval. Each method materialized the original point IDs and reused its output vector across the queries in a batch.

Both ball adapters queried the same packed Indexicon MBR R-tree. The original adapter issued a bounding-box query with an exact integer ball filter. The new adapter pruned nodes outside the closed ball, emitted the IDs in fully contained subtrees, and tested the points in partially intersected leaves. The native cube query ran on a separate MBR R-tree with the companion benchmark's ID-only payload. The two repositories use identical upstream MBR R-tree headers.

The benchmark grouped instances only when their point arrays had identical SHA-256 hashes. It shuffled the 70 groups with seed 391 and reused their trees across repetitions. The cube batches ran before the ball batches in alternating groups. Within a group the benchmark shuffled case order in each repetition and alternated the order of the two ball traversals. Every reconstructed cube input matched its archived SHA-256. Every timed batch matched the archived answer count for its geometry.

For each input and method, the statistic is the median of the three query times. Each campaign gap is 100 times the geometric mean of the per-input adapter-to-cube ratios minus 100. The overall gap gives each of the 195 inputs equal weight. The historical column uses both archived times. The comparison-host columns use only the paired measurements from this experiment.

[Individual timings](timings.csv) list seconds and answer counts for all 1,755 batches. [Per-instance medians and input hashes](cases.csv) include both archived medians in seconds and the three comparison medians in seconds. In the CSVs, `old` denotes the box-filter adapter, `new` denotes accept and prune, and `cube` denotes the native range query.

The disk revisions are `a9fb2a2c` for the original adapter and `521da490` for accept and prune. The native cube reference is `src/square/indexicon_backends.hpp` in the companion repository at `4af5962b`.

## Replaying a group

The [timing driver](benchmark.cpp) uses the disk repository's integer ball filter, box construction, and accept-and-prune traversal. Build it from the disk repository root with the same compiler flags as the experiment.

```sh
clang++ -O3 -march=native -std=c++20 -DNDEBUG -DBACKEND_INDEXICON \
  -DINDEXICON_RTREE_MBR -DINDEXICON_DIMS=3 \
  -Isrc/runner/dimensional -Isrc/third_party/indexicon/indexes \
  measurements/2026-12-02-indexicon-mbr-3d/benchmark.cpp -o mbr-bench
```

Generate the ball inputs with `tools/prepare_synthetic_ddim.py`. Each line of a group file contains the whitespace-free path to a prepared ball input and its integer cube width from `cases.csv`, separated by a space. All files in the group must have identical indexed points in the same order. For an individual input, supply a single line. The driver also takes an empty dimensional input for initializing its query storage.

```sh
python -c "import struct; open('empty.bin','wb').write(struct.pack('<IQQ',3,0,0))"
./mbr-bench group.txt empty.bin ball 103
./mbr-bench group.txt empty.bin cube 103
```

The last argument seeds the query-batch ordering. The comparison used 103 plus the zero-based group index. Each output row gives the input path, method, zero-based repetition, query time in seconds, and total IDs returned across the input's queries.
