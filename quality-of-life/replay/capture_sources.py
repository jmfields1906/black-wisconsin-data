"""Save every source file the Explorer reads, and write the manifest that replay_release.py needs.

Run:  python capture_sources.py path/to/quality-of-life "RELEASE NAME" BUILD_DATE path/to/new-folder
It downloads, so run it on the day of a release. It stops if the result differs from the files in that release.
"""
import datetime, json, re, shutil, sys, tempfile
from pathlib import Path
from replay_release import OUTPUTS, digest, on

CODE = ["build_index.py", "rules.json", "rules_world.json", "data/county_health_rankings_states_final_edition.csv", "data/fra_black_residents_2022.csv", "data/cdc_linked_infant_deaths_2017_2024.csv"]


def main(explorer, release, day, out):
    explorer, out, requests = Path(explorer), Path(out), {}
    (out / "sources").mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "quality-of-life"
        shutil.copytree(explorer, work, ignore=shutil.ignore_patterns("replay", "site"))
        real, datetime.date = datetime.date, on(day)
        sys.path.insert(0, str(work))
        import build_index
        download = build_index.get

        def keep(url, limit=None):
            data = download(url, limit)
            r = {"url": url, "limit": limit, "status": "unavailable" if data is None else "ok"}
            if data is not None:
                h = digest(data)
                r.update(file=f"sources/{h[:8]}-{re.sub(r'[^A-Za-z0-9._-]+', '_', url.split('?')[0].rstrip('/').rsplit('/', 1)[1])}{'' if limit is None else f'.first{limit}'}", sha256=h, bytes=len(data))
                (out / r["file"]).write_bytes(data)
            if requests.setdefault((url, limit), r) != r:
                raise SystemExit(f"{url} changed during the run")
            return data
        build_index.get = keep
        build_index.main()
        datetime.date = real
        expected = {n: digest((explorer / n).read_bytes()) for n in sorted(OUTPUTS)}
        different = [n for n in expected if digest((work / n).read_bytes()) != expected[n]]
    json.dump({"name": release, "build_date": day, "python_version": sys.version.split()[0], "captured": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
               "code": {n: digest((explorer / n).read_bytes()) for n in CODE}, "expected": expected, "requests": list(requests.values())},
              open(out / "manifest.json", "w"), indent=1)
    if different:
        raise SystemExit(f"Today's source files do not reproduce the release: {different}")
    print(f"{len(requests)} requests saved. They reproduce the release exactly.")


if __name__ == "__main__":
    main(*sys.argv[1:])
