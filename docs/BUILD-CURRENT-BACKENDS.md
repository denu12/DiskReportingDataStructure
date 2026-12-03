# Build the current campaign backends

The combined command is `python3 reproduce.py build --square ../square
--report-dir /ABS/NEW_BUILD_REPORT` from the disk root after provisioning the
environment. See [REPRODUCING.md](REPRODUCING.md) for all modes and limitations.
This page retains individual build-profile commands for diagnosis; successful
builds are not query correctness or complete startup receipts.

The central runner uses the same source profiles as the retained measurements
and the queued precision/match-policy repairs. Building a generic upstream
adapter is not a substitute for a selected frozen profile.

From a Linux checkout, build the 2D and dimensional entry points described in
[RUNNING.md](RUNNING.md). The original PAM build requires explicit pinned
dependency directories. The companion square repository contains the captured
PAM, Parlay and ParGeo headers:

```sh
square_root=/path/to/SquareReportingDataStructure
export PAM_SOURCE="$square_root/src/third_party/rectangle/PAM"
export PAM_PARLAY_INCLUDE="$square_root/src/third_party/rectangle/parlaylib/include"
bash tools/build_arch.sh
python tools/build_ddim.py
bash tools/build_selected_3d.sh

python tools/build_frozen_adapters.py --profile parity --square "$square_root" \
  --algorithms cgal_rt cgal_kd thst pam pargeo spatialindex pgm_multidimensional \
               indexicon_kdtree indexicon_quadtree indexicon_mxcif
python tools/build_frozen_adapters.py --profile ph-psi \
  --algorithms phtree psi pgm_3d lsi_3d cgal_kd_3d indexicon_kd_3d
```

Kiddo f64 and corrected Nabo use `build/runner-extensions/bin`. A targeted
startup build is `python tools/build_runner_extensions.py --algorithms
esa_kiddo esa_nabo pargeo --dimensions 2 3`. Full dimensional builds include
the other configured extension targets. Native Python backends use the pinned
requirements and the bundled `snnpy` module; PostgreSQL needs its pinned private
runtime and an ordinary, non-root user.

Check the actual entry points through the central runner:

```sh
python run_benchmark.py --startup-check --dimension 2 --report build/startup-2d.json
python run_benchmark.py --startup-check --dimension 3 --report build/startup-3d.json
python run_benchmark.py --startup-check --dimension 4 \
  --algorithms morton_d_dim MortonPlusDDim esa_sprk_RUST_EXACT_DDIM \
  --report build/startup-dimensional.json
```

These are validation fixtures, not paper measurements. The fixed MortonPlus
implementations require AVX-512 for nonempty queries. On a machine without
that ISA, `--startup-points 0` checks loading and empty-input startup only;
it does not validate the query path or change its compilation flags.

The [29 November local startup evidence](validation/startup-2026-11-29.json)
records that distinction. No remote benchmark machine is used by these checks.
