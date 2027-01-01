"""Rebuild a published Explorer release from saved source files, with no internet, and check it is identical.

Run:  python replay_release.py path/to/quality-of-life path/to/release.json
The folder must come from the release named in the file. It is copied first, so nothing in it changes.
"""
import argparse, datetime, hashlib, json, shutil, socket, sys, tempfile
from pathlib import Path

OUTPUTS = {"state_scores.csv", "state_inputs.csv", "places.json"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def on(day):
    """A date class whose today() is the release day. It must be in place before build_index loads, because that file reads the year as it loads."""
    class ReleaseDate(datetime.date):
        @classmethod
        def today(cls):
            return cls.fromisoformat(day)
    return ReleaseDate


def no_internet(*a, **k):
    raise RuntimeError("the replay tried to use the internet")


def load(path):
    """The saved answer for each request. Stops if a file is missing or was changed."""
    manifest, root, answers = json.loads(path.read_text(encoding="utf-8")), path.resolve().parent, {}
    if set(manifest["expected"]) != OUTPUTS:
        raise SystemExit("The manifest must list a fingerprint for all three results.")
    for r in manifest["requests"]:
        key = (r["url"], r["limit"])
        if key in answers or r["status"] not in ("ok", "unavailable"):
            raise SystemExit(f"The manifest entry is wrong for {key}")
        file = None
        if r["status"] == "ok":
            file = (root / r["file"]).resolve()
            if not file.is_relative_to(root) or not file.is_file():
                raise SystemExit(f"Saved file missing: {r['file']}. Unpack the source archive into the folder that holds the manifest.")
            if digest(file.read_bytes()) != r["sha256"]:
                raise SystemExit(f"Saved file changed: {r['file']}")
        answers[key] = file
    return manifest, answers


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("explorer", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("--any-python", action="store_true", help="try a different Python version than the release used")
    a = p.parse_args()
    manifest, answers = load(a.manifest)
    if sys.version.split()[0] != manifest["python_version"] and not a.any_python:
        raise SystemExit(f"Use Python {manifest['python_version']}. This is {sys.version.split()[0]}. Add --any-python to try anyway.")
    for name, want in manifest["code"].items():
        if digest((a.explorer / name).read_bytes()) != want:
            raise SystemExit(f"{name} is not the file from the release of {manifest['name']}. Check out the code from that release first.")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "quality-of-life"
        shutil.copytree(a.explorer, work, ignore=shutil.ignore_patterns("replay", "site"))
        for name in OUTPUTS:
            (work / name).unlink()  # so a match can only come from the rebuild
        real, sys.dont_write_bytecode = datetime.date, True
        datetime.date = on(manifest["build_date"])
        sys.path.insert(0, str(work))
        import build_index
        socket.create_connection = socket.getaddrinfo = no_internet

        def saved(url, limit=None):
            if (url, limit) not in answers:
                raise RuntimeError(f"No saved file for {url}")
            f = answers[url, limit]
            return f.read_bytes() if f else None
        build_index.get = saved
        build_index.main()
        datetime.date = real
        bad = []
        for name, want in sorted(manifest["expected"].items()):
            same = digest((work / name).read_bytes()) == want
            print(f"{'IDENTICAL' if same else 'DIFFERENT'}  {name}")
            bad += [] if same else [name]
    if bad:
        raise SystemExit("The replay does not match the release.")
    print(f"Replay matches the release of {manifest['name']}: every score, range, rank range and figure, all 51 places.")


if __name__ == "__main__":
    main()
