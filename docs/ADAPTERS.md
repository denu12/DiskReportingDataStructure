> Current policy: [original implementations and native outputs](ORIGINAL-CAMPAIGN.md). Correctness failures are recorded but do not suppress measurements in this campaign. Older adaptation descriptions below describe historical runs.

The November 22 integration adds pinned Indexicon backends and the separate native
f64 exact dimensional SPRK bridge. Their current metadata is defined in
`tools/indexicon_competitors.py` and `tools/algorithm_labels.py`. Older profile
sources are retained in the [frozen source collection](../reproducibility/2026-11-22/README.md).

## 14 October Morton/SPRK baseline

The 14 October 2026 roster supersedes older SPRK adapter descriptions below.
`esa_sprk_RUST_EXACT` is **SPRK (adapted)**, their Rust IntegerPointSprk (2D).
`esa_sprk_CHEATING_IDS_ONLY` is **SPRK (original)**, with the same disclosed
floating-point IDs-only contract. Our previous exact SPRK wrappers are removed.
`MortonPlusCPP` is **Morton (plus)**, a credited C++ port of the ESA authors' work.
All unrelated competitor adaptations remain unchanged.

# Competitor labels and adaptations

Use the display names below in every table and plot. Machine IDs are stable selectors,
not publication labels. The canonical mapping is `tools/algorithm_labels.py`.
Prepared manifests and outcome rows record `display_name`, `provenance`,
`source_repairs` and `output_contract`; `tools/collect.py` exports these columns.

`(adapted)` means our integration changes the interface to the integer point-reporting
contract. It does not necessarily mean the upstream index or search was modified.
The provenance column distinguishes a local implementation of a published technique,
modified upstream source, and an upstream index used through our adapter. Historical
`UPSTREAM` IDs denote the index's origin, not the absence of a local adapter.
SPRK (original) retains its separate, explicitly relaxed IDs-only label.

Kiddo, Grid and Neighbourhood have previously applied source repairs. Their names
still end in `(adapted)`; `source_repairs=true` and the notices disclose the repairs.
Local adapter corrections from the audit are recorded below; upstream limitations remain explicit.

## Historical mapping and adaptations

| Machine ID | Display name | Provenance |
|---|---|---|
| `Morton` | Morton | local implementation |
| `Morton3D` | Morton3D | local implementation |
| `morton_d_dim` | MortonDDim | local implementation |
| `naive` | Brute force | local implementation |
| `brute_force` | Brute force | local implementation |
| `boost_lin` | Boost linear (adapted) | upstream index with local adapter |
| `boost_quad` | Boost quadratic (adapted) | upstream index with local adapter |
| `boost_star` | Boost R-star (adapted) | upstream index with local adapter |
| `cgal_rt` | CGAL range tree (adapted) | upstream index with local adapter |
| `cgal_kd` | CGAL k-d tree (adapted) | upstream index with local adapter |
| `thst_quad` | THST quadtree (adapted) | upstream index with local adapter |
| `thst_rtree` | THST R-tree (adapted) | upstream index with local adapter |
| `pargeo` | ParGeo (adapted) | modified upstream source and local adapter |
| `pam` | PAM (adapted) | upstream index with local adapter |
| `pkd` | Pkd-tree (adapted) | upstream index with local adapter |
| `chan_sss` | Chan (adapted) | direct fixed-radius adaptation of original SSS (static routes) |
| `chan_sss_ddim_MANUALLY_ADAPTED` | Chan (adapted) | direct fixed-radius adaptation of original SSS (static routes) |
| `chan_sss_dyn_ADAPTED_DYNAMIC` | Chan (adapted) | direct fixed-radius adaptation of original SSS (static routes) |
| `ann_fr` | ANN (adapted) | upstream index with local adapter |
| `stann_fr` | STANN (adapted) | modified upstream source and local adapter |
| `stann_fr_ddim_MANUALLY_ADAPTED` | STANN (adapted) | modified upstream source and local adapter |
| `esa_sprk_RUST_EXACT` | SPRK (adapted) | ESA authors' Rust integer reporting adaptation |
| `esa_sprk_CHEATING_IDS_ONLY` | SPRK (original) | upstream index with local adapter |
| `esa_kiddo` | Kiddo (adapted) | modified upstream source and local adapter; prior source repairs |
| `esa_nabo` | Nabo (adapted) | upstream index with local adapter |
| `esa_neighbourhood` | Neighbourhood (adapted) | modified upstream source and local adapter; prior source repairs |
| `esa_vptree` | Acap VP-tree (adapted) | upstream index with local adapter |
| `esa_orthtree` | Orthtree (adapted) | upstream index with local adapter |
| `esa_grid` | Grid (adapted) | modified upstream source and local adapter; prior source repairs |
| `esa_sklearn_kd` | scikit-learn k-d tree (adapted) | upstream index with local adapter |
| `esa_sklearn_ball` | scikit-learn ball tree (adapted) | upstream index with local adapter |
| `esa_snn` | SNN (Python) (adapted) | upstream index with local adapter |
| `esa_snn_rust` | SNN (Rust) (adapted) | upstream index with local adapter |
| `esa_nanoflann` | nanoflann (adapted) | upstream index with local adapter |
| `boost_lin_dyn` | Boost linear (adapted) | upstream index with local adapter |
| `boost_quad_dyn` | Boost quadratic (adapted) | upstream index with local adapter |
| `boost_star_dyn` | Boost R-star (adapted) | upstream index with local adapter |
| `kiddo_mutable_dyn_UPSTREAM` | Kiddo mutable (adapted) | upstream index with local adapter |
| `nanoflann_dyn_UPSTREAM` | nanoflann (adapted) | upstream index with local adapter |
| `pkd_dyn_UPSTREAM` | Pkd-tree (adapted) | upstream index with local adapter |
| `thst_rtree_dyn_UPSTREAM` | THST R-tree (adapted) | upstream index with local adapter |
| `thst_quad_dyn_UPSTREAM` | THST quadtree (adapted) | upstream index with local adapter |

## Adapter costs removed

- Dimensional nanoflann (adapted) builds once, retains query buffers, requests
  unsorted radius hits and gathers coordinates directly into the final output.
  A conservative radius and exact integer post-filter enforce the common closed-sphere contract. Coordinate access uses flat pre-normalized storage.
- All three static 3D Boost variants (linear, quadratic, and R-star) prune a
  subtree when its nearest box point lies outside the closed query ball and
  report its points directly when its farthest corner lies inside. At partially
  intersected leaves they test each point exactly. Other dimensional Boost
  queries use box pruning and an exact sphere predicate. Both paths write
  native Boost points into the reusable output vector.
- SPRK (adapted) uses their f32 tree to select leaf ranges, then exact integer tests and bulk coordinate output directly from stored leaf blocks. SPRK (original) uses the historical f64 floating-point search, writes IDs only, and omits the exact integer filter.
- 2D SPRK (adapted) uses its Rust coordinate vector as the final result. Every
  coordinate is explicitly written during the timed query in the standalone
  Rust campaign driver, without a second coordinate copy. Its storage remains
  valid until the next query or index destruction. It is not a subtree handle,
  input slice or promise to enumerate points later.

These changes require fresh measurements. Do not relabel historical timings as
measurements of these optimized adapters. Upstream sources and modification
records are linked from [third-party credits](THIRD_PARTY.md).

Pkd now always passes box hits through the disk predicate and reuses an n-point workspace instead of counting first. PAM uses one native range-sum traversal with a local coordinate-reporting callback, bypassing the example callback that transposed coordinates; duplicate multiplicities are integer weights. CGAL uses double kernels, explicit timed k-d tree construction and a half-open range-tree upper bound one grid unit beyond the closed endpoint. ParGeo midpoint arithmetic casts before adding uint32 endpoints. These are changes to our integration, not evidence against the upstream algorithms.

## New exact 3D extensions

`MortonPlus3D` and `esa_sprk_RUST_EXACT_3D` report original uint32 triples,
including duplicates, under an exact unsigned-128 squared-radius predicate.
They are local extensions of the retained C++ MortonPlus port and the authors'
Rust SPRK adaptation. They use the same display names as their 2D counterparts;
results must retain dimension and machine ID. See [implementation notes](MORTONPLUS-VERSIONS.md).

For the current static Chan/STANN and PGM routes, see [reporting adaptations](REPORTING-ADAPTATIONS.md).
