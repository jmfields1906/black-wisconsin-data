"""Save every source file the Explorer reads, and write the manifest that replay_release.py needs.

Run:  python capture_sources.py path/to/quality-of-life COMMIT BUILD_DATE path/to/new-folder
It downloads, so run it on the day of a release. It stops if the result differs from the files in that release.
"""
import datetime, hashlib, json, shutil, sys, tempfile
from pathlib import Path
from replay_release import OUTPUTS, digest


def main(explorer, commit, day, out):
    explorer, out, requests = Path(explorer), Path(out), {}
    (out / "files").mkdir(parents=True)
    real = datetime.date
    now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

    class ReleaseDate(real):
        @classmethod
        def today(cls):
            return cls.fromisoformat(day)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "quality-of-life"
        shutil.copytree(explorer, work)
        datetime.date = ReleaseDate  # before build_index loads, because it reads the year as it loads
        sys.path.insert(0, str(work))
        import build_index
        download = build_index.get

        def keep(url, limit=None):
            data = download(url, limit)
            r = {"url": url, "limit": limit, "status": "unavailable" if data is None else "ok", "retrieved_utc": now()}
            if data is not None:
                h = hashlib.sha256(data).hexdigest()
                r.update(file=f"files/{h}", sha256=h, bytes=len(data))
                (out / r["file"]).write_bytes(data)
            if requests.setdefault((url, limit), r).get("sha256") != r.get("sha256"):
                raise SystemExit(f"{url} changed during the run")
            return data
        build_index.get = keep
        build_index.main()
        datetime.date = real
        expected = {n: digest(explorer / n) for n in sorted(OUTPUTS)}
        different = [n for n in expected if digest(work / n) != expected[n]]
    if different:
        raise SystemExit(f"Today's source files do not reproduce the release: {different}")
    pinned = {str(f.relative_to(explorer)): digest(f) for f in sorted(explorer.rglob("*")) if f.is_file() and "__pycache__" not in f.parts}
    (out / "manifest.json").write_text(json.dumps({"python_version": sys.version.split()[0], "build_date": day, "requests": list(requests.values()), "expected": expected,
                                                   "provenance": f"Downloaded {now()}. Rebuilt outputs are byte-identical to the commit.", "commit": commit, "pinned_files": pinned}, indent=1))
    shutil.copy(Path(__file__).with_name("replay_release.py"), out)
    print(f"{len(requests)} requests saved. They reproduce the release exactly.")


if __name__ == "__main__":
    main(*sys.argv[1:])
