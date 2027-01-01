# Rebuild a published Explorer release

This rebuilds every score, range and figure in a release from saved source files, with no internet, and checks that the results are identical.

| Release | Code | Source files |
|---|---|---|
| December 31, 2026 | commit `2539500` | [explorer-sources-2026-12-31.zip](https://github.com/jmfields1906/black-wisconsin-data/releases/tag/explorer-sources-2026-12-31) (99 MB) |

```bash
git clone https://github.com/jmfields1906/black-wisconsin-data
cd black-wisconsin-data
git worktree add ../release 2539500
# download the zip, then:
unzip explorer-sources-2026-12-31.zip -d quality-of-life/replay/releases/2026-12-31
python quality-of-life/replay/replay_release.py ../release/quality-of-life quality-of-life/replay/releases/2026-12-31/manifest.json
```

Use Python 3.12.16, or add `--any-python`. It also matched on Python 3.14.4. No other packages are needed.

**What it checks:** the code and rules are the ones in the release, every saved file is unchanged, and `state_scores.csv`, `state_inputs.csv` and `places.json` come out identical. It stops on any difference, or if anything tries to use the internet.

**Where the saved files came from:** the computer that made the release did not keep its downloads. These were downloaded again from the same addresses the same night, using the release's own code. They reproduce the release exactly. They are not the original downloads.

**What is saved:** each file as the code read it. The code reads only the first 6 MB of each Census survey table, which covers the nation and the states, so that is what is saved.

**County Health Rankings and the European survey** are already in `quality-of-life/data`. The manifest lists their fingerprints.

**For the next release:** on release day, run `capture_sources.py`. It downloads the sources, writes the manifest, and stops if they do not reproduce the release. Then publish the zip and add a row above.
