"""Replay a pinned Explorer checkout against a manifest of original HTTP response bytes."""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

OUTPUTS = {"state_scores.csv", "state_inputs.csv", "places.json"}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("explorer_directory", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    if sys.version.split()[0].split(".")[:2] != manifest["python_version"].split(".")[:2]:
        parser.error("Python version differs from the release manifest")
    if set(manifest["expected"]) != OUTPUTS:
        parser.error("Expected checksums must cover all three release outputs")
    root = args.manifest.resolve().parent
    responses = {}
    for request in manifest["requests"]:
        key = (request["url"], request.get("limit"))
        if key in responses:
            parser.error(f"Duplicate request {key}")
        path = None
        if request["status"] == "ok":
            path = (root / request["file"]).resolve()
            if not path.is_relative_to(root) or digest(path) != request["sha256"]:
                parser.error(f"Archive path or checksum is invalid for {key}")
        elif request["status"] != "unavailable":
            parser.error(f"Unknown status for {key}")
        responses[key] = path

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "quality-of-life"
        shutil.copytree(args.explorer_directory, work)
        import datetime
        import socket

        def archived_get(url, limit=None):
            key = (url, limit)
            if key not in responses:
                raise RuntimeError(f"Unrecorded source request {key}")
            path = responses[key]
            return path.read_bytes() if path else None

        class ReleaseDate(datetime.date):
            @classmethod
            def today(cls):
                return cls.fromisoformat(manifest["build_date"])

        def no_network(*args, **kwargs):
            raise RuntimeError("Replay must not use the network")

        # Set the release date before the import: build_index reads the year once, when it loads.
        datetime.date = ReleaseDate
        socket.socket.connect = no_network
        sys.path.insert(0, str(work))
        import build_index
        build_index.get = archived_get
        build_index.main()
        for output, expected in sorted(manifest["expected"].items()):
            actual = digest(work / output)
            print(f"{output}: {actual}")
            if actual != expected:
                raise SystemExit(f"Replay differs for {output}")
        print("Exact match for scores, score ranges, ranks, and Explorer data.")

if __name__ == "__main__":
    main()
