# Rebuild a published Explorer release

This rebuilds every score, range and figure in a release from saved source files, with no internet, and checks that the results are identical.

| Release | Commit | Source archive | Archive SHA-256 |
|---|---|---|---|
| December 31, 2026 | `2539500` | [zip, 99 MB](https://github.com/jmfields1906/black-wisconsin-data/releases/tag/explorer-sources-2026-12-31) | `44a7e1c9825cf40df3447d6558b7cb21abb326e94b4a25c463e72037572ffda7` |

Unpack the zip, open a terminal in that folder, and run:

```bash
git clone https://github.com/jmfields1906/black-wisconsin-data
git -C black-wisconsin-data checkout 2539500c0c7a316bb888151cdd319c50e0e05412
python3.12 replay_release.py black-wisconsin-data/quality-of-life manifest.json
```

The last line should be "Exact match for scores, score ranges, ranks, and Explorer data." No other packages are needed.

**Where the files came from:** Pep made the archive from fresh downloads on the night of the release. The release job did not keep its own downloads, so these are not the original files. Claude made a second archive separately that night. All 29 data requests returned the same bytes in both. Three requests differ: two Census folder listings and one Justice Department web page that the script skips. Both archives reproduce the release exactly.

**What is saved:** each file as the code read it. The code reads only the first 6 MB of each Census survey table, which covers the nation and the states.

**For the next release:** on release day, run `capture_sources.py`, zip the folder it makes, publish it, and add a row above.
