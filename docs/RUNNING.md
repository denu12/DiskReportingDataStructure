# Paper hierarchy and central runner

For a complete disk+companion operation, begin with [REPRODUCING.md](REPRODUCING.md).
It gives the combined build, original-input startup audit, offline paper-output
regeneration and deliberately long production launch commands. Commands below
are lower-level building blocks. The tiny `--startup-check` fixture is not the
real-input, all-combination startup proof.

Build the [current selected backend profiles](BUILD-CURRENT-BACKENDS.md), including frozen adapters and the precision/match-policy repairs, before running the campaign entry points.

Use [campaigns/](../campaigns/README.md) to navigate campaigns, suites, parameter configurations, input instances and their recorded runs. A run builds one implementation and answers the original query list; final timing uses three repetitions. The new hierarchy retains original instance IDs, data checksums, native output formats and archived timings.

```sh
python run_benchmark.py --campaign static --suite normal-normal --configuration k100 --instance seed-1
python run_benchmark.py --campaign static --suite normal-normal --configuration k100 --instance seed-1 --run fresh-label --execute
python run_benchmark.py --startup-check --dimension 2 --report build/startup-2d.json
python run_benchmark.py --startup-check --dimension 3 --report build/startup-3d.json
```

The first command previews. Execution reads existing `data/<campaign>/campaign.json` inputs and verifies their hashes; it never regenerates instances implicitly. Production uses one worker, one pinned CPU, three-minute limits and native systemd memory limits. `--backend process` is for local validation. Startup checks use tiny inputs and are not paper measurements. New native result JSON is saved byte-for-byte under `results/by-instance/<campaign>/suites/.../input-instances/.../runs/<label>/<algorithm>/`. Failures and timeouts remain explicit; subsequent algorithms continue. Older entry points remain available.

## Retained 2D backends

`tools/build_arch.sh` also invokes `tools/build_selected_2d.sh` for the standalone
Morton family and their Rust SPRK adaptation. The binary routing is centralized
in `tools/algorithm_backends_2d.py`. Prepare fresh manifests after this roster
change; old result directories remain historical records.
Run `python tools/check_selected_2d.py` after building to check both input formats,
empty inputs, duplicate coordinates and 65-bit squared radii against an exact oracle.

# Build, prepare and run on Arch Linux

Run commands from the repository root. Building and preparation do not launch measurements. Start with `python run_theater.py` to list theaters and read the chosen theater's README before downloading data.

## Build

```sh
sudo pacman -Syu --needed base-devel git python python-pip rustup clang cmake ninja pkgconf openssl curl wget unzip zip bazelisk
bash tools/setup_arch.sh
source .venv/bin/activate
BAZEL=bazelisk bash tools/build_arch.sh
```

The setup script creates `.venv` and installs the pinned Python requirements and Rust toolchain. The 2D build produces `bin/esa2d/esa_runner`, `esa_runner_pargeo` and `libsfc_esa2026.so`, and records toolchain information under `results/build/`. Compilation targets the build machine's CPU; do not assume binaries are portable to older processors. Scalar Morton requires BMI2; dimensional SIMD Morton requires AVX2.

For `d-dim` or `static-3d`, also run:

```sh
python tools/build_ddim.py
```

This builds all dimensional C++, Rust and Python-facing adapters, including MortonPlus and the 3D SPRK adaptation. The 2D build must have fetched the external headers first. Python-backed competitors need the active scientific environment. Retain the generated build logs if a backend is unavailable; preflight refuses missing programs.

The build also invokes `tools/build_indexicon.py` and `tools/build_sprk_ddim.py`.
These can be run separately to build the pinned Indexicon variants or the native
f64 exact SPRK bridge. See [Indexicon integration](INDEXICON.md) and the
[frozen source collection](../reproducibility/2026-11-22/README.md) for versioned
adapters and explicit build-only reproduction commands.

## Prepare inputs

| Theater | Preparation instructions |
|---|---|
| static | [Synthetic scaling, fixed-size and GeographyLarge](../theaters/static/README.md) |
| small | [The three native 2D imported families](../theaters/small/README.md) |
| static-3d | [Synthetic 3D generation](../theaters/static-3d/README.md) |
| d-dim | [Imported families above two dimensions](../theaters/d-dim/README.md) |
| dynamic | [Dynamic 2D generation](../theaters/dynamic/README.md) |

Existing datasets and measurements are stored privately in `historical_data/` and are not read by the runners. Prepare fresh inputs for a new experiment cycle. Preparation creates `data/<campaign>/campaign.json`, checksums and binary inputs. Downloads and generated data can be large. GeographyLarge uses the upstream POI extractor and a frozen Europe extract, pools categories and samples real points; it does not replicate a small dataset to inflate n. It contains exactly 1,000 queries per instance. Its broad geographic projection is an extension of the upstream method, not an original paper workload.

Do not overwrite inputs used by existing results. Keep the whole referenced data layout: manifests can refer to sibling directories. A `--smoke` preparation is a small format check and cannot be used as a full theater measurement. Rebuilding a manifest from changed definitions creates a new experiment identity.

## One command per theater

```sh
python run_theater.py small                       # read-only schedule preview
python run_theater.py small --check               # hash inputs and check backend files
python run_theater.py small --run paper-small --cpu 1 --execute
```

Replace `small` with `static`, `static-3d`, `d-dim` or `dynamic`. The default roster comes from prepared campaign manifests, filtered by the disabled-algorithm policy. An explicit `--algorithms ID ...` applies to every campaign in the theater and is recorded in the run identity. For example, use `--algorithms morton_d_dim` for the supported dimensional Morton-only study.

Execution is serial, with one single-threaded benchmark job at a time. Use `lscpu -e=CPU,CORE,SOCKET` to choose a suitable CPU. Keep this machine free of other benchmark jobs. Correctness, screening and final measurements run in that order across the theater; final repetition count is three. The policy and budget details are in the [protocol](EXPERIMENTS.md).

Three is the scheduled final-slot count. The [pair policy](../tools/job_policy.py)
can skip remaining slots after a timeout/backend error, preserving explicit
`skipped_after_*` outcomes rather than claiming more launches. Historical
follow-up attempts are not replayed automatically by this default command.

The command stays in the foreground. For a long remote run, use a persistent terminal such as tmux, or launch the command in a deliberately named user service. Do not create an additional scheduler or restart a stopped experiment implicitly.

```sh
python run_theater.py small --run paper-small --status
python run_theater.py small --run paper-small --stop
```

Status prints the controller record, not a fabricated count of successful jobs. Inspect the campaign phase states and raw logs for outcomes. A timeout suppresses remaining repetitions of that algorithm/case pair; an incorrect answer can still be timed with its admission flag. Other cases continue after a case failure. A failed phase controller pauses its campaign while other campaigns continue, ending with `complete_with_errors`. Preserve failed results and choose a fresh run label after repairs; the public runner does not resume or overwrite partial runs.

## Additional dimensional dispatches

Nabo's current reporting wrapper enables `allow_self_match`: in Nabo 0.5.0,
disabling it also suppresses nonzero squared distances up to `f32::EPSILON`.
The native library, f32 arithmetic and strict radius boundary remain unchanged.
The priority plan `config/nabo-reporting-repair-20261129.json` schedules all 819
disk instances anew (2,457 final attempts), after the active timeout-repeat
queue and the priority Kiddo f64 rerun. Duplicate/near-match fixtures must pass
for each compiled dimension.
The older Nabo measurements use the former exclusion setting and are superseded
as these replacements finish. The separate dimension-extension plan omits its
35 Nabo cases to avoid measuring that former configuration again.

`config/kiddo-f64-repair-20261129.json` schedules Kiddo on all 819 disk instances
(2,457 final attempts), ahead of Nabo. This promotes coordinates, query centres,
tree storage and squared-radius calculation to f64 while retaining Kiddo 5.0.3,
its native strict radius predicate and ID reporting. Each build must pass a
fixture with distinct nearby integer coordinates that f32 merges. Historical
f32 observations retain their original version and membership metadata. The
later dimension-repair queue omits its 35 former f32 Kiddo cases as well.

`python tools/build_runner_extensions.py` builds isolated executables under
`build/runner-extensions/bin`; `tools/build_ddim.py` also invokes this builder.
Use `--algorithms esa_kiddo boost_lin --dimensions 34 96` for a selected build.
These executables extend constructor/dimension dispatch without editing native
library searches or the timed query loop. Separate builds prevent Orthtree's
word-size shifts from preventing unrelated Rust implementations from compiling.
Build failures are reported individually in `build/runner-extensions/build-status.json`.

The former 32D dispatch cutoff was a runner restriction for Boost's three variants,
Kiddo, Nabo, Neighbourhood, VP-tree, Rust SNN and Grid. Their dispatch extensions
cover the remaining prepared dimensions through 960. ParGeo is now included in
the 3D and dimensional rosters. Original SPRK has its separate dispatch repair.
These are supported build targets, not claims that measurements have completed.

Implementation restrictions remain: Rust Orthtree shifts a 64-bit `usize` by
the dimension; PGM uses a 64-bit Morton encoding. Their extensions attempt
prepared dimensions below 64. PSI P-Orth's native default skeleton-height
lookup ends at 8D. Grid and both orthant trees can still exhaust
memory because of their native layouts. No storage redesign is applied.

PSI's default orthant-tree skeleton-height lookup covers only dimensions 2–8.
All higher-dimensional PSI orthant-tree cases are recorded as
`unsupported_dimension`, without compiling, timing or overriding constructor
parameters. Attempts made with a non-default constructor during build diagnosis
are excluded from final measurements and retained only in maintenance records.

The benchmark-host repair plan in `config/runner-dimensions-repair-20261129.json`
schedules three independent 180-second final attempts per new pair. It waits
behind existing queues and holds the controller lock for compilation and
measurement. Incorrect fixture outputs are retained as diagnostics and do not
suppress timings; timeouts do not suppress repetitions; an individual build or
run failure does not stop other cases. Missing or failed runs are not wins or
losses in a head-to-head comparison: compare measurements on shared instances.

Compilers use a `compiler-tmp/` directory on the queue's filesystem instead of
the shared `/tmp` filesystem. Restored pinned dependencies can live under
`dependencies/pgm/build/pgm-reporting/include` and
`dependencies/space-tree-lib/include` inside the queue. The PSI tree must include
its Parlay and libmorton headers. Restoring these headers changes no library
searches, query loops, workload inputs or compiler optimisation flags.

After repairing a build environment, retain failed-build records in a separate
maintenance archive and return those zero-timing attempts to the queue. Preserve
completed timings, timeouts and runtime failures. An interrupted attempt without
a recorded result is retried. An optional `resume-builds.json` maps build-unit
names to previously successful `build-status.json` entries; a cached executable
is reused only when its SHA-256 matches, after the frozen driver source checks.
This avoids repeating successful builds while repairing failed ones.

## Docker

The Dockerfile builds the 2D benchmark programs in an Arch Linux base image:

```sh
docker build -t disk-range-report:arch .
docker run --rm disk-range-report:arch --help
```

The default entry point is `python run_theater.py`; listing and previews do not start experiments. The imported and dimensional harnesses need native user systemd, so full static, small and dimensional theaters are not supported by the container's process backend. The synthetic-only dynamic theater can use that backend after preparation, with CPU affinity and an outer container memory/swap cap. Those limits have different semantics from native cgroups and must be labelled separately.

Use `--entrypoint python` for preparation helpers, and mount writable `data/` and `results/` directories owned by the container user. The low-level `tools/run.py` interface remains available for individual synthetic campaigns. Docker is a build/environment option, not a claim of identical results across machines.

The paper-facing timing entry point preserves native final-run output. It does not turn successful process exit into a correctness certificate: its run metadata says `not_checked_by_this_timing_entrypoint`. Keep the original correctness/screening controllers and recorded admission flags when reproducing the full validation protocol.
