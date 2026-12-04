# GeographyLarge campaign

A campaign is a collection of suites. [Browse the suites](suites/) or open the [campaign index](campaign.json).

Each suite contains [parameter configurations](index.json); a configuration contains input instances; each instance has `instance.json` and `runs/index.json` with retained construction/query timings, status and source version. Original case IDs, input bytes and raw measurement archives are unchanged. Imported artifact instances retain their original sampling; no artificial seeds are added.

The [generation recipe](generation.json) retains the legacy seed-stream keys and definition checksum. The paper-facing [campaign metadata](campaign.json) uses the suite organisation above.
Run `python3 tools/prepare_geography_large.py` from the repository root to regenerate all 100 inputs from the [frozen point pool](../../snapshots/geography-large/README.md).
