# Campaigns, suites, configurations, instances and runs

The paper benchmark has **14 campaigns and 819 input instances**. The separate
`dynamic-circles` campaign is supplementary. [The campaign index](index.json)
lists both; [the instance catalogue](instances.json) retains original case IDs.

```text
campaigns/<campaign>/
  campaign.json                         paper-facing campaign and suites
  generation.json                       unchanged generator recipe
  suites/<suite>/
    suite.json
    parameter-configurations/<configuration>/
      configuration.json
      input-instances/<instance>/
        instance.json                   n, m, d, seed/source and original case ID
        runs/index.json                 retained runs, native timings and versions
```

A campaign collects suites. A suite collects parameter configurations. A
configuration fixes the sampling and radius settings; the five original seeds
give five synthetic input instances. Each instance fixes the points and queries.
One run constructs one implementation and answers all queries; final measurements
use three repetitions and a 180-second limit. Imported artifact instances retain
their original exports rather than acquiring invented random seeds.

The static synthetic campaigns have five suites: uniform/uniform, normal/uniform,
normal/normal, skewed/uniform and skewed/skewed. The geographic campaign has one
suite per input size. Scaling campaigns have one suite each. Legacy case prefixes
such as `distributions/` and `selectivity/` remain immutable instance identifiers;
they are not the paper's suite names. Graph suites group exports with identical recorded graph-generation parameters; their configurations vary the embedding dimension. Original export IDs and stopping iterations remain in the input-instance metadata.

Synthetic radius calibration is unchanged: an instance retains the exact radius
in its original prepared manifest. The hierarchy does not replace that radius
with a newly calibrated or rounded value.

`runs/index.json` links observations to their source archive and implementation
version. Missing, timed-out and incorrect runs retain their statuses. Different
versions and repeated archive captures are not additional repetitions of one
experiment. The original files in [measurements/](../measurements/README.md)
remain authoritative and are not rewritten by this organisation.

Use `python run_benchmark.py --campaign static` to preview selections. Add
`--suite normal-normal --configuration k100 --instance seed-1` to select one
instance. Actual execution requires prepared inputs, a fresh `--run LABEL` and
`--execute`; it writes native result bytes below the corresponding hierarchy
in `results/by-instance/`. See [running the benchmark](../docs/RUNNING.md).

Refresh the derived run view after importing result archives with `python tools/rebuild_run_index.py`. This reads existing files only.

Theater files remain compatibility groups for older commands; they are not an
additional level in the paper's experimental hierarchy.

The [30 November capture](../measurements/2026-11-30/README.md) updates the run views. Where present, `current_profiles` selects only the declared implementation and labels incomplete or unsupported cases explicitly. Captures of the same repetition are not additional runs.
