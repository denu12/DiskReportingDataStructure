# Publication status

The repository includes the source, documented adaptations and [dated measurement snapshots](../measurements/README.md). Audit findings and validation are recorded in [audit resolution](AUDIT-RESOLUTION.md). Development history is retained separately; the `anonymous-review` branch has anonymous root history. See [anonymous review](ANONYMOUS-REVIEW.md).

## Third-party permissions in the review snapshot

Checked 3 December 2026. These implementations are retained for anonymous
verification of the experiments. No written redistribution permission has been
provided, and the checked sources do not establish an explicit redistribution
grant for the following entries:

| Entry | Source identity | Evidence checked |
|---|---|---|
| Chan | [`sss-original.cc`](../src/third_party/chan_sss/sss-original.cc), from the [author's source](https://tmc.web.engr.illinois.edu/sss.cc) | The source has an author/date comment but no license grant. The adaptation and attribution are recorded in its [notice](../src/third_party/chan_sss/NOTICE.txt). |
| STANN | [Recovered mirror](https://github.com/charlesmcclendon/stann-for-python/tree/bec41d66ce75a12cf696d018f640905fc50ad00d), STANN 0.74 | The mirrored headers preserve copyright notices; no explicit license was found. The original Google Sites page was unavailable, and Google Code archive metadata/source requests returned HTTP 403. See its [notice](../src/third_party/stann/NOTICE.txt). |
| PostgreSQL range refinement | [Upstream revision `5162f870`](https://github.com/dbgroup-nagoya-u/psql-refine-z-range/tree/5162f8700a150cdb0dba77159c5cc9b6bbb47a82) | The parent repository contains a pinned Git submodule reference, rather than a vendored copy of the SQL. No explicit license was found in the pinned upstream tree. See [integration and attribution](THIRD_PARTY.md#sugiuraishikawa-z-ordered-range-refinement). |

Anonymous verification describes the purpose of this snapshot; it does not
establish redistribution permission. The project's MIT license does not
relicense these sources. The permission status remains **unverified**, rather
than cleared. Closing an entry requires a documented applicable upstream
license or a rights-holder grant covering the distributed source and adaptations.
The source and measurements have not been removed or changed by this review.

See [third-party credits](THIRD_PARTY.md). For the distinction between public
source availability and a redistribution license, see [GitHub's licensing
guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).

## Release contents

- Six retained standalone Morton implementations under `src/morton/2d`, `3d`, and `d_dim`; `dynamic` documents the absence of an active dynamic Morton.
- Paper-facing campaigns, suites, parameter configurations, input instances and run views under `campaigns/`; theaters remain compatibility groups.
- Combined reproduction commands through `reproduce.py`, production disk theaters through `run_theater.py`, and per-instance hierarchy access through `run_benchmark.py`.
- Explicit adapter provenance and both SPRK output contracts.
- Arch build scripts, dependency pins, Dockerfile and upstream notices.

Generated inputs, private documents, binaries and local toolchains are excluded from Git and Docker. Recorded measurements and logs are published separately under `measurements/`, with local machine identities redacted. Measurement bundles are excluded from Docker builds.
The checked Git history has no paths under `historical_data/`, `data/` or `results/`.
A source snapshot does not erase older source revisions from Git history.

## Validation and limits

Repository checks cover Python syntax, JSON definitions, documentation links and theater previews. Native validation uses benchmark-host's cached pinned dependencies in an isolated source workspace; this does not establish a fresh online dependency download or a clean Docker image build. Targeted correctness checks and small end-to-end runner exercises are summarized in [audit resolution](AUDIT-RESOLUTION.md).

The Dockerfile builds the 2D programs; full imported and dimensional theaters use native user systemd as documented in [RUNNING.md](RUNNING.md).

Many published experiment results predate current source changes. Identify each recorded revision and reporting contract before comparing runs. Historical failures and partial runs are retained; their presence does not establish correctness or completed coverage. Publishing a snapshot does not restart or alter experiments.
