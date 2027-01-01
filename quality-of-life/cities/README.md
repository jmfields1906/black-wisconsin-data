# Cities and metros

Method version **city-draft-1-correction-1**, release **cities-1.0**. Separate from the State rankings.

The full method is in `methodology/index.html`, and on the site at `/quality-of-life/cities/methodology/`. It covers who is counted, the scoring marks, decision record CM-1 on the jobs margin, every weight test, the limits, and what is not in place yet.

## Read first

- **Trial scores were seen before the final rules were written.** The trial counted Black alone or in combination and included 685 of the 750 places ranked here, with the same scores. The marks and weights came from the State rules. The Black-alone choice came after the trial and changed coverage. The method page has the full disclosure.
- **Correction 1** changed two displayed numbers: Bartlett, Tennessee's lower score bound, 80.3 to 80.4, and the Ozark, Alabama micropolitan area's health insurance margin, 2.2 to 2.1 points. No score, rank or eligibility changed. It was written after the scores had been seen.

## Rebuild

You need Python 3.12 and about 400 MB of space. In this folder:

    python city_scores_correction_1.py score
    python build_page.py
    python verify_fingerprints.py index.html city_scores.csv

The first command should make `city_scores_draft_correction_1.csv`: 3,713 places, 2,693,811 bytes, SHA-256 `3fbb845ccc99760c6a16605db0c1dac2cc40ed4817254eccef98fcf29e2a1368`. The pages and the download should match `release.sha256`. `release_manifest.json` lists every source, file, version, seed and fingerprint.

## Files

| File | What it is |
|---|---|
| `index.html`, `methodology/index.html`, `city_scores.csv` | The release, copied to the site byte for byte |
| `city_method_correction_1.json` | The exact rules |
| `city_manifest_correction_1.json` | Sources and fingerprints recorded with correction 1, before the corrected run |
| `city_scores_correction_1.py` | The scoring code |
| `cutoff/` | The raw cells and a short program that rebuild the jobs-margin limit. Run `python cutoff/reproduce_cutoff.py` |
| `sensitivity_weights.py`, `sensitivity_weights.json` | The weight tests shown on the pages |
| `sensitivity_extended.py`, `sensitivity_extended_results.txt` | Random weights, linked survey errors and moved marks. Needs numpy 2.5.3. Run with `--check` to confirm the results byte for byte |
| `build_page.py`, `page_template.html`, `methodology_template.html`, `style.css` | Builds the pages. Calculates no scores |
| `verify_fingerprints.py` | Checks the fingerprints and all 750 places |
