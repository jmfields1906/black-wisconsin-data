"""Lists what a refresh changed, old number next to new, for the person who approves it.

python review.py [log of the updater] [git version to compare with, default HEAD]"""
import csv, io, json, subprocess, sys
import build

LIMIT = 60000  # GitHub refuses longer text
KEYS = {"b": "Black", "pb": "Black, earlier", "all": "everyone", "h": "Hispanic", "a": "Asian", "w": "White"}


def before(name, ref):
    return subprocess.run(["git", "show", f"{ref}:{name}"], capture_output=True, check=True, cwd=build.HERE).stdout.decode("utf-8-sig")


def now(name):
    with open(f"{build.HERE}/{name}", encoding="utf-8-sig", newline="") as f:
        return f.read()


def rows(text, name):
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        k = (r["measure"], r["place"]) if name == "figures.csv" else (r["measure"], r["group"], r["place"], r["year"])
        cols = ("year", "black", "black before", "everyone", "hispanic", "asian", "white", "black nationwide", "caution") if name == "figures.csv" else ("count", "margin of error", "caution")
        out[k] = {c: r[c] for c in cols}
    return out


def census(text):
    d = json.loads(text)
    out = {("Years covered", "all"): {"period": d["period"], "loans": str(d["loans"])}}
    for m, x in d["nation"].items():
        out[m, "Nation"] = {k: str(v) for k, v in x.items()} if isinstance(x, dict) else {"Black nationwide": str(x)}
    for g in d["places"]:
        out["Population", g["name"]] = {"everyone": str(g["pop"]), "Black": str(g["black"])}
        for m, x in g["m"].items():
            out[m, g["name"]] = {f"{KEYS[k]} {n}": str(x[k][j]) if x.get(k) else "" for k in KEYS for j, n in (("v", "figure"), ("m", "margin"), ("q", "quality"))}
    return out


def main():
    log = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else ""
    ref = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
    changed, gone, new = [], [], []
    for name in ("figures.csv", "diaspora.csv", "census.json"):
        read = census if name == "census.json" else lambda t: rows(t, name)
        a, b = read(before(name, ref)), read(now(name))
        gone += [", ".join(k) for k in a if k not in b]
        new += [", ".join(k) for k in b if k not in a]
        changed += [f"| {', '.join(k)} | {c} | {a[k][c] or 'blank'} | {b[k].get(c) or '**blank**'} |" for k in a if k in b for c in a[k] if a[k][c] != b[k].get(c, "")]
    a, b = json.loads(before("more.json", ref)), json.loads(now("more.json"))
    changed += [f"| Black residents, alone or with another race, Wisconsin | {c} | {a[k]} | {b[k]} |" for k, c in (("any", "count"), ("anyYear", "period")) if a[k] != b[k]]
    names = subprocess.run(["git", "diff", "--name-only", ref], capture_output=True, text=True, check=True, cwd=build.HERE).stdout.split()
    lines = log.splitlines()
    failed, part = [], ""
    for l in lines:
        if l.startswith("Updating "):
            part = l.removeprefix("Updating ").rstrip(".")
        elif "Not updated" in l:
            failed.append(f"- {part}: {l.split('kept: ', 1)[-1].strip()}")
    out = ["Merging this publishes the new numbers to the live site. Check the changes against their sources first.", "",
           f"**{len(changed)} changed, {len(new)} added, {len(gone)} removed** in the main figures. Files changed: {', '.join(names) or 'none'}.", ""]
    out += ["### Sources that did not update (old numbers kept)", *failed, ""] if failed else []
    out += ["### Removed: check these first", *(f"- {x}" for x in gone), ""] if gone else []
    out += ["### Changed", "| Figure | Column | Old | New |", "|---|---|---|---|", *changed, ""] if changed else []
    out += ["### Added", *(f"- {x}" for x in new), ""] if new else []
    out.append("Longer tables, trials and the source kit are not listed here. See the Files changed tab.")
    text = "\n".join(out)
    print(text if len(text) < LIMIT else text[:LIMIT].rsplit("\n", 1)[0] + "\n\nThe list was cut here. See the Files changed tab.")


if __name__ == "__main__":
    main()
