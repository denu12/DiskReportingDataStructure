# Experiment infrastructure

The paper-facing entry point is [`run_benchmark.py`](../run_benchmark.py). It selects campaigns, suites, parameter configurations and input instances. [`run_theater.py`](../run_theater.py) retains older selection groups and CLI compatibility. The tools here implement preparation, dispatch and collection; they do not define another level of the experimental hierarchy.

| Tools | Responsibility |
|---|---|
| `setup_arch.sh`, `build_arch.sh`, `build_ddim.py` | Install the Python/Rust environment and compile benchmark programs. No experiments are launched. |
| `prepare.py`, `prepare_synthetic_ddim.py` | Generate reproducible synthetic integer inputs. |
| `esa/fetch.py`, `esa/prepare.py`, `esa/catalog.py` | Download, convert and describe imported workload families. |
| `prepare_geography_large.py` | Prepare the large real-POI extension. |
| `campaign_paths.py`, `benchmark_layout.py`, `theaters.py` | Resolve unchanged generator recipes, paper hierarchy and compatibility groups. |
| `benchmark_backend.py`, `rebuild_run_index.py` | Resolve selected backend profiles and refresh run/timing views without rewriting archives. |
| `run.py`, `esa/run.py` | Execute individual campaign phases; preserve outcomes and enforce limits. |
| `budget.py`, `plan.py`, `worker.py` | Persistent budgets, synthetic final planning and the container process backend. |
| `collect.py` | Export completed phase rows for analysis. |

`workloads.py` holds current rosters and binary serialization helpers; `backends.py` resolves dimensional executables. Obsolete controllers, combined-campaign preparation tools and compatibility paths have been removed. Existing data are held privately in `historical_data/`; current tools do not read that folder implicitly.

See [running experiments](../docs/RUNNING.md) and the [protocol](../docs/EXPERIMENTS.md). Keep algorithm correctness fixes out of experiment-controller changes.
