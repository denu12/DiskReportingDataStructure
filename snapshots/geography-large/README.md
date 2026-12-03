# Frozen European points of interest

Run `python3 tools/prepare_geography_large.py` from the repository root with Python 3.11+ and NumPy. The script verifies the pool hash, then writes the 100 prepared binaries and campaign manifest under `data/GeographyLarge/` (about 2.4 GB). Use a fresh destination. The 28 smaller ESA geography instances follow the [ESA preparation guide](../../docs/ESA-WORKLOADS.md).

The snapshot contains 11,207,219 projected coordinate pairs as consecutive little-endian float32 values, in original extraction order. [pool.json](pool.json) records the SHA256 and counts per category. The [recipe](../../campaigns/GeographyLarge/generation.json) identifies the 30 September 2026 Geofabrik Europe extract, its checksum, the ESA extractor revision, sizes, radii and seeds. Each seed selects 1,000 held-out queries and nested samples of one to five million points.

Geographic data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), distributed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The pool is derived from the [Geofabrik Europe extract](https://download.geofabrik.de/europe.html) using the upstream POI extractor and float32 conversion.
