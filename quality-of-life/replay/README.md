# Rebuild a published Explorer release

This rebuilds every score, range and figure in a release from saved source files, with no internet, and checks that the results are identical.

| Release | File | Code | What changed |
|---|---|---|---|
| January 1, 2027 (amendment 3) | `2027-01-01-amendment-3.json` | the commit that added this file | Infant deaths come from CDC linked records |
| January 1, 2027 | `2027-01-01.json` | the commit that added this file | Turnout averages two elections (pull request #18) |
| December 31, 2026 | `2026-12-31.json` | commit `2539500` | First release |

All use one [source archive](https://github.com/jmfields1906/black-wisconsin-data/releases/tag/explorer-sources-2026-12-31), `explorer-sources-2026-12-31.zip` (99 MB, SHA-256 `83a2a325616e493a74707407b98a78db3c5f40f6ff248d8fe82e255cee80aa8e`). The January 1 releases need one more file, the 2020 voting table, which is already in `sources`. Amendment 3 also uses the CDC infant death file in `quality-of-life/data`, which a person downloaded by hand.

```bash
git clone https://github.com/jmfields1906/black-wisconsin-data
cd black-wisconsin-data
# put the zip in the folder that holds black-wisconsin-data, then:
unzip ../explorer-sources-2026-12-31.zip -d quality-of-life/replay
python3.12 quality-of-life/replay/replay_release.py quality-of-life quality-of-life/replay/2027-01-01-amendment-3.json --any-python
```

You should see "IDENTICAL" three times. No other packages are needed. The releases were checked on Python 3.12.16. The first also matched on 3.14.4. Without `--any-python`, the command insists on 3.12.16.

**If it says a file is not from the release,** the Explorer has been updated since. Get the older code in a second folder, and point the command at it:

```bash
git worktree add ../older $(git log -1 --format=%h -- quality-of-life/replay/2027-01-01.json)   # or 2539500 for the first release
python3.12 quality-of-life/replay/replay_release.py ../older/quality-of-life quality-of-life/replay/2027-01-01.json --any-python
```

**What it checks:** the code and rules are the ones in the release, every saved file is unchanged, and `state_scores.csv`, `state_inputs.csv` and `places.json` come out identical.

**Why the counts differ from the site:** the code gives a score when at least half the measures in each part are there. The site blanks any score that is missing a measure. So `state_scores.csv` here has more scores than the site's download.

**Where the files came from:** the release job did not keep its downloads. Claude and Pep each downloaded the sources again, separately, on the night of the release. All the data files are the same in both. Three web pages differ: two Census folder listings and one Justice Department page that the script skips. Both sets reproduce the first release exactly. Claude's set is the one in the archive, and Pep accepted it.

**What is saved:** each file as the code read it. The code reads only the first 6 MB of each Census survey table, which covers the nation and the states.

**For the next release:** on release day, run `capture_sources.py`. It downloads the sources, writes the release file, and stops if they do not reproduce the release. Publish the saved files, add a row above, and change `RELEASE` in `build.py`.
