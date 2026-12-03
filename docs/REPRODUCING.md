# Reproduce the paper: choose the operation you need

Use sibling checkouts named `disk/` and `square/`. The commands on this page run
from the **disk repository root**, on Linux (or a provisioned WSL Linux instance),
with the scientific Python environment active. Anonymous ZIPs expand top-level
dependencies but omit SpaceTreeLib's nested Parlay and libmorton sources. The
build command restores those two dependencies from checksum-verified public
archives at their recorded commits. Git checkouts instead initialize recursive
submodules. Keep the disk and square source identities and download receipts
with results.

These operations are separate:

| Operation | Command/interface | What it establishes |
|---|---|---|
| Recreate paper outputs from archived observations | `tools/paper_results.py` | Offline selected-data analysis, tables, figure data and newly drawn figures; no algorithm timing |
| Build native backends | `reproduce.py build` | Logged compilation of the selected build graph; inspect every failed step |
| Prepare original inputs | [INPUT-REPRODUCTION.md](INPUT-REPRODUCTION.md) | Source retrieval/conversion and identity; no benchmark |
| Audit real-input startup | `reproduce.py startup` and independent verifier | Partial first-record entry into reviewed selected implementations; not full construction, query correctness or timings |
| Run the complete experiment | `reproduce.py run --execute` | Foreground serial production phases, potentially many days; only after build/input checks |

Do not treat an archived result, existing executable, build success, startup receipt,
correctness pass or completed benchmark as interchangeable evidence.

## Environment and dependencies

Use a new checkout and fresh output directories for a clean reproduction. Record
any declared source/download caches; do not reuse old binaries as proof of a new
build. The native code needs an x86-64 C++20 GCC/Clang compiler with unsigned
`__int128`, CMake, Git, Rust/rustup, Bazel or Bazelisk, and system development
headers for Boost, CGAL, GMP/MPFR and libspatialindex. PostgreSQL is built by the
project helper into a private runtime; use an ordinary, non-root account.

On Arch, install the system packages from [RUNNING.md](RUNNING.md). For WSL,
use Linux paths and provision the corresponding Linux compiler/header packages;
Windows MSVC and the Windows Store Python alias are not the native build route.
User systemd is required by full imported/dimensional production theaters.
Docker's process backend is not a replacement for that full production policy.

Create and activate the environment using Python 3 explicitly:

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r tools/esa/requirements.txt
rustup toolchain install 1.99.0 --profile minimal
export RUSTUP_TOOLCHAIN=1.99.0
audit_dir="$PWD/reproduction-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$audit_dir"
```

Keep this shell session for the command blocks below; they reuse `audit_dir`.
The examples use the default prepared roots `disk/data/` and `square/data/`.

`tools/esa/requirements.txt` includes the pinned competitor Python requirements
and the pinned CSV/data-preparation packages. Ensure Cargo and Bazel/Bazelisk are
on PATH; set `BAZEL` to the actual launcher if it is not named `bazel`. The build
report records relevant cache/environment choices. `tools/setup_arch.sh` remains
an Arch convenience bootstrap; the explicit commands above also avoid assuming
an unversioned `python` command exists before the environment is activated.

The fixed nonempty disk MortonPlus kernels require AVX512F/BMI2. Generic
dimensional Morton uses AVX2. Do not remove compiler flags or substitute a
portable algorithm to make a host appear compatible. A first-operation startup
receipt can precede expensive ISA-specific work and does not prove that full
queries run on that host. `--startup-points 0` belongs only to the older empty
fixture check and is not accepted as real-input startup proof.

## 1. Regenerate archived paper results without running experiments

This route needs archived repository files and analysis dependencies, not native
binaries or downloaded point sets. It never uses a historical local working-data
cache or runs a benchmark.

```sh
python3 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r config/requirements-analysis.txt
.venv-analysis/bin/python tools/paper_results.py --output "$audit_dir/paper" --companion ../square
# Separately reproduce the historical as-written selection:
.venv-analysis/bin/python tools/paper_results.py --selection-contract historical --output "$audit_dir/paper-historical" --companion ../square
```

The separate analysis environment preserves the scientific/input-preparation
package pins in the active `.venv`; do not install the two requirement sets
over each other. The output must be absent or empty. Read `reproduction-report.json`,
`unresolved-selection.json`, the selected-run/source provenance and the figure
manifest before calling the output complete. Default `current_native` mode
currently identifies 1,454 algorithm-instance pairs without complete eligible
current-version measurements and exits 2. Source-version gaps and unresolved
source selections are explicit; generated partial products do not make a complete
reproduction. `--allow-unresolved` is an explicitly partial diagnostic, not a way
to certify the paper. Do not copy old checked-in PDFs into the output directory.
`historical` mode reproduces the older as-written selection in a separate empty
directory and labels those figures and records. Historical completion is not
current-native completion; old numeric timings never fill current-version gaps.
See [PAPER-RESULTS.md](PAPER-RESULTS.md) for exact products and selection rules.

## 2. Build both selected backend graphs

After system/Python/Rust provisioning:

```sh
python3 reproduce.py build --square ../square --report-dir "$audit_dir/build"
```

This invokes the companion CMake build, disk base/dimensional/selected builds,
frozen parity/PH-PSI profiles and current precision/dispatch extensions. It does
not launch experimental runs. Inspect `build.json` and all step logs: missing
optional executables, prerequisite errors and later skipped/unreached targets
must not be labeled successful. Build reports do not certify every runtime route.
The report directory must not already exist. Use the same source versions and
scientific environment for subsequent verification.

Bind the shipped reviewed constructor/source recipes to this fresh build:

```sh
python3 tools/bind_disk_operations.py --disk . --square ../square --build-report "$audit_dir/build" --include-square --output "$audit_dir/reviewed-operations.json"
```

The build automatically captures both source trees, recipes, environment,
generated sources, step logs and artifacts. The binder writes the reviewed
registry and a `.missing.json` ledger; nonzero exit means missing/unbound routes
or invalid provenance. Do not hand-author approvals from controller candidates.
For non-CMake targets, flags are derived declarations from the successful pinned
recipe and recorded environment, not traced individual compiler executions.
This assumes an honest compiler/build environment. Fresh project outputs and
declared dependency caches are distinct from universal compiler-cache attestation.

## 3. Prepare the real scientific inputs

Follow [INPUT-REPRODUCTION.md](INPUT-REPRODUCTION.md), retaining original source
and prepared-manifest checksums and licensing/attribution. Source preparation is
separate from startup and from offline result regeneration. Never use `--smoke`
input preparation to certify a scheduled full-size paper instance.

The input universe is 819 disk instances and 540 companion instances. A companion
instance is a separate square/cube query file, not a disk file with a new label.
From the square repository root, convert available certified disk campaigns with:

```sh
python3 tools/prepare_campaigns.py --disk-data-root "$PWD/../disk/data" --data-root "$PWD/data"
```

Retain the conversion reports and compare prepared hashes with the published
campaign identities. A missing disk source remains a missing companion input.
The exact GeographyLarge source URL was unavailable during the December 2026
review. Until a checksum-identical permitted cache/mirror is available, retain
that missing-input scope explicitly; a current OSM extract is a new experiment.

## 4. Audit all real-input startup keys

Preview the complete declared key universe without builds or input downloads:

```sh
python3 reproduce.py plan --square ../square --report-dir "$audit_dir/plan"
python3 tools/audit_startup_coverage.py --disk . --square ../square --plan "$audit_dir/independent-plan.jsonl"
```

The second plan is generated independently of the execution controller. Planning
does not launch or certify any algorithm.

Use the actual prepared roots. Keep each complete campaign directory and its
manifest together; paths are resolved relative to those manifests.

```sh
challenge=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
python3 reproduce.py startup --square ../square --data-root "$PWD/data" --square-data-root "$PWD/../square/data" --operation-specs "$audit_dir/reviewed-operations.json" --report-dir "$audit_dir/startup" --challenge "$challenge" --cpu 1
python3 tools/audit_startup_coverage.py --disk . --square ../square --plan "$audit_dir/independent-plan.jsonl" --receipts "$audit_dir/startup/receipts.jsonl" --certificates "$audit_dir/startup/certificates.json" --operation-specs "$audit_dir/reviewed-operations.json" --challenge "$challenge" --report "$audit_dir/startup-verification.json"
```

With no geometry/campaign/case/algorithm/limit filter, and the default three
repetitions, the declared startup target is **51,231 pairs and 153,693 slots**:
35,166 disk pairs and 16,065 square/cube pairs. Controls and compiler auxiliaries
remain in this target. The paper comparison's explicit disk-only exclusions
(`naive`, `brute_force`, and `esa_sprk_RUST_EXACT_NOSIMD`) yield **50,067 pairs / 150,201 slots**; square scan
remains included. Do not silently drop unsupported, unavailable or failed keys
from either denominator. Literal imported-dimensional variants are not aliases
for specialized static 3D implementations.

The controller report binds original input certificates and native receipts, but
is not independent signoff. Independently generate expected keys and reconcile
with `tools/audit_startup_coverage.py`. See its `--help` and the
[independent receipt protocol](STARTUP-AUDIT.md)
for required `--certificates`, `--operation-specs` and challenge inputs. An
`operation-candidates.json` emitted by the controller is **not** an independently
reviewed operation registry. Keep missing/extra/duplicate keys and failure logs.
Source/default/build review and independent certificate provenance remain trust
assumptions; JSON alone is not machine-code attestation.

The proof is limited to the first nonempty selected implementation operation on
an actual record from the certified original file, before expensive full loading,
construction, query loops or timers. It proves neither full query support nor
membership correctness, complete workloads, ISA compatibility or speed. The old
`run_benchmark.py --startup-check` deliberately generates a tiny fixture and
remains a separate smoke interface; it does not certify these real input keys.

For debugging only, `startup` accepts `--geometry`, `--campaign`, `--case`,
`--algorithm` and `--limit-pairs`. Filtered reports must remain labeled partial.
Do not use a partial success as the all-combination result.

## 5. Launch the full production suite only when intended

**This command launches the long experiment; it is not a smoke test.** It runs
correctness, screening and final repetitions through the disk theater controllers,
then the companion campaigns, serially in the foreground on the selected CPU.
Use a fresh run label; no source or old measurements are overwritten.
Campaign failures are recorded in `results/<run-label>-campaign-outcomes.json`;
the command continues the remaining campaigns and returns nonzero after the
schedule completes if any campaign failed. Native timing files keep their
original format. A failed correctness check does not justify silently dropping
the remaining algorithms or labeling their timings as correct.

The companion's current production route performs external adversarial native-
oracle admission, then attempts all selected candidates and all three timed
repetitions, retaining failures and mismatches. It compares timed answer totals
against the scheduled Scan control after timing. Per-instance `protocol.json`
stores flags separately from unchanged native JSON; aggregate failures return
nonzero while later work continues. This does not reconstruct historical Square
screening exclusions. A standalone subset omitting Scan remains explicitly
unchecked for batch-count agreement.

```sh
python3 reproduce.py run --square ../square --run "paper-$(date -u +%Y%m%dT%H%M%SZ)" --cpu 1 --execute
```

By default production reads prepared manifests under `disk/data/` and
`square/data/`. The `run` command also accepts `--data-root` and
`--square-data-root`. It binds those complete external campaign directories
under the expected locations without replacing existing different data, and
records the bindings and manifest SHA256 values in
`results/<run-label>-input-bindings.json`. Use the same certified roots for
startup and production.

The full disk paper suite comprises `static`, `static-3d`, `small` and `d-dim`;
`dynamic` is supplementary. Native user systemd applies one worker, one selected
CPU, three scheduled final repetition slots, 180-second final job limits and 64GiB/job without
swap. Correctness/screening limits and failures remain explicit.
Disk [PairPolicy](../tools/job_policy.py) may record `skipped_after_timeout` or
`skipped_after_error` for remaining slots instead of launching more processes.
Historical follow-up attempts are separate source/version evidence; the public
default does not replay them automatically. Square currently attempts all its
selected repetitions. This production policy is separate from startup auditing.
Actual elapsed
reproduction time depends on failed attempts, preparation/build policy and host;
the historical approximately31-day statement is not a local runtime guarantee.
This review does not certify that the complete production suite has been rerun.

## Lower-level interfaces and evidence

`run_theater.py` is the production disk theater controller; `run_benchmark.py`
selects hierarchy instances and supports lower-level native timing/startup checks.
Their modes are not equivalent: direct hierarchy timing records
`correctness_admission=not_checked_by_this_timing_entrypoint`. Keep admission and
screening evidence if reproducing scientific timings. The companion's
`run_theater.py` is a different native box runner; use the combined startup
audit to check the complete declared roster and input universe.

[RUNNING.md](RUNNING.md), [BUILD-CURRENT-BACKENDS.md](BUILD-CURRENT-BACKENDS.md),
[EXPERIMENTS.md](EXPERIMENTS.md), [REPORTING.md](REPORTING.md) and
[INPUT-REPRODUCTION.md](INPUT-REPRODUCTION.md) give the detailed contracts,
preparation and legacy build commands. Individual build targets and tiny fixtures
remain useful diagnostics, but cannot replace complete per-key receipts.
