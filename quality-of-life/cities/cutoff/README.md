# The jobs-margin limit

These files rebuild the 21.49172027276991 limit in decision CM-1, and the Greenacres example. Nothing here is a score or a rank.

    python reproduce_cutoff.py

It needs Python 3 and no extra packages, and it works offline. It stops with an error if any result differs. To compare every cell with the official Census file as well, download the C23002B file listed in `source_manifest.json` and run:

    python reproduce_cutoff.py acsdt5y2024-c23002b.dat

| File | What it is |
|---|---|
| `cells.csv` | The Census Bureau's own counts and margins from table C23002B for the 1,010 places, and its published margin for ages 16 and over from table S2301 |
| `reproduce_cutoff.py` | Rebuilds the limit, with 1,010 places and with 1,009 |
| `employment-margin-test.csv` | The output of the original test, which the program must match |
| `employment_margin_rule.py`, `city_coverage_audit.py` | The original code, kept as it was run on January 1, 2027. Running it again downloads live data |
| `source_manifest.json` | Source links and fingerprints |

## What is not here

The published margins came from a Census web service, one place at a time. **The raw replies used on January 1, 2027 were not saved.** The values are in `cells.csv`. Any raw replies fetched later are a separate check. They must be kept and labeled apart from these files, and they did not set the limit.
