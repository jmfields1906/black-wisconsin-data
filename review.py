"""Lists what a refresh changed, old number next to new, for the person who approves it.

python review.py [log of the updater] [git version to compare with, default HEAD]"""
import collections, csv, io, json, subprocess, sys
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
        cols = ("year", "black", "black before", "everyone", "hispanic", "asian", "white", "black nationwide", "caution", "unit", "note", "source", "link") if name == "figures.csv" else ("count", "margin of error", "caution", "source", "link")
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


def text(x):
    """One table cell as plain text. Links keep their name and address."""
    if isinstance(x, dict):
        x = f"{x.get('t', '')} ({x.get('u', '')})"
    elif isinstance(x, (list, tuple)):
        x = ", ".join(text(y) for y in x)
    return "" if x is None else str(x).replace("|", "/").replace("\n", " ")


def put(out, table, row, cells):
    """Adds a row. A second row with the same name gets a number, so neither is lost."""
    name, n = text(row), 2
    while (table, name) in out:
        name, n = f"{text(row)} ({n})", n + 1
    out[table, name] = {c: text(v) for c, v in cells.items()}


def newest(unit, cell, year):
    """A home page figure with its margin and year in one cell, so a new Census year shows all three, old next to new."""
    if "value" not in cell:  # versions that kept the Census counts instead
        return f"{cell}, {year}"
    return "{} ±{}, {}".format(*(f"${x:,}" if unit == "$" else f"{x}{s}" for x, s in zip(cell["value"], ("%", " points"))), year)


def longer(read):
    """Every row of the longer tables on the topic pages: (table, row) to its cells."""
    out, L, M, P = {}, *(json.loads(read(n)) for n in ("lists.json", "more.json", "people.json"))
    for section, tables in L["sections"].items():
        for t in tables:
            for r in t["rows"]:
                put(out, f"{t['title']} ({section})", r[0], dict(zip(t["heads"][1:], r[1:])))
            put(out, f"{t['title']} ({section})", "Note and sources", {"text": t["note"], "sources": t["sources"]})
    put(out, "Black babies who died, count on the babies page", "Wisconsin", {"count": L["infantDeaths"][0], "year": L["infantDeaths"][1]})
    for r in M["industry"]:
        put(out, "Black-owned businesses by industry", r[0], {"without employees": r[1], "with employees": r[2]})
    for r in M["loans"]:
        put(out, "Home loans to Black borrowers by year", r[0], {"decided": r[1], "loans made": r[2], "dollars": r[3], "denied (%)": r[4]})
    for m, x in M["conditions"].items():
        put(out, "Black residents by birthplace", m, x)
    put(out, "Years covered", "Industry and birthplace tables", {"industry": M["industryYear"], "birthplace": M["conditionsYear"]})
    for k, title in (("occ", "Most common jobs"), ("cow", "Who Black workers work for"), ("cit", "Citizenship"), ("kids", "Who children live with"), ("lan", "Languages at home")):
        for r in P[k]:
            put(out, title, r[0], {f"value {i}": v for i, v in enumerate(r[1:], 1)} if k == "cit" else dict(zip(("people", "margin", "use with caution", "share (%)"), r[1:])))
    put(out, "Years covered", "Jobs, citizenship, children and languages", {"period": P["period"]})
    for s in json.loads(read("trials.json"))["studies"]:
        put(out, "Health studies looking for volunteers", f"{s[0]}, {s[1]}", {"details": s[2:]})
    try:
        N = json.loads(read("newest.json"))
    except (OSError, subprocess.CalledProcessError):  # versions before this file was added
        N = {"population": {}, "year": "", "places": [], "measures": []}
    put(out, "Newest figures on the home page", "Population", N["population"])
    for m in N["measures"]:
        for p, c in zip(N["places"], m["cells"]):
            put(out, "Newest figures on the home page", f"{m['title']}, {p['name']}", {"figure, margin and year": newest(m["unit"], c, N["year"])})
    try:
        scores, inputs = (list(csv.DictReader(io.StringIO(read(f"quality-of-life/{n}")))) for n in ("state_scores.csv", "state_inputs.csv"))
    except (OSError, subprocess.CalledProcessError):  # versions before the explorer was added
        scores = inputs = []
    span = lambda r, a, lo, hi: f"{r[a]} ({r[lo]} to {r[hi]})"
    for r in scores:
        put(out, "Quality of Life Explorer, scores", r["state"], {"shared": f"{r.get('same_measures_score', '')}, gap {r.get('same_measures_gap', '')}", "material": span(r, "index_a_material", "a_low", "a_high"), "combined": span(r, "combined_50_50", "combined_low", "combined_high"),
                                                                  "measures scored": r["inputs_scored"], "note": r["note"]})
    for r in inputs:
        put(out, "Quality of Life Explorer, figures", f"{r['measure']}, {r['state']}", {"figure, margin and years": f"{r['value']} ±{r['margin_of_error_90']}, {r['period']}", "points": r["points_0_to_100"], "note": r["note"], "link": r["link"]})
    for r in csv.DictReader(io.StringIO(read("sources.csv"))):  # the date of the last update always moves, so it is left out
        put(out, "Sources page", f"{r['source']}: {r['what it gives']}", {k: v for k, v in r.items() if k and k not in ("source", "what it gives", "last updated")})
    return out


def compare(a, b):
    """Rows gone, rows new, and each cell that is different."""
    cells = [(*k, c, a[k].get(c, ""), b[k].get(c, "")) for k in a if k in b for c in {**a[k], **b[k]} if a[k].get(c, "") != b[k].get(c, "")]
    return [", ".join(k) for k in a if k not in b], [", ".join(k) for k in b if k not in a], cells


def pair(x, y):
    """Old and new side by side. Long text is cut to the part that is different."""
    x, y = text(x), text(y)
    if max(len(x), len(y)) > 160:
        i = next((i for i, (a, b) in enumerate(zip(x, y)) if a != b), min(len(x), len(y)))
        i = max(0, i - 40)
        x, y = ("..." * (i > 0) + v[i:i + 120] + "..." * (len(v) > i + 120) for v in (x, y))
    return f"{x or 'blank'} | {y or '**blank**'}"


def kit_rows(old, new):
    """How many rows of a background file are different, not counting the date of the last update."""
    def bag(t):
        return collections.Counter(tuple(v for k, v in r.items() if k != "last successful update") for r in csv.DictReader(io.StringIO(t)))
    a, b = bag(old), bag(new)
    return sum((a - b).values()), sum((b - a).values())


def report(old, new, names, log=""):
    """The text to review. old and new take a file name and give its text."""
    changed, gone, added = [], [], []
    for name in ("figures.csv", "diaspora.csv", "census.json"):
        read = census if name == "census.json" else lambda t: rows(t, name)
        g, n, cells = compare(read(old(name)), read(new(name)))
        gone += g
        added += n
        changed += [f"| {', '.join(k)} | {c} | {pair(x, y)} |" for *k, c, x, y in cells]
    a, b = json.loads(old("more.json")), json.loads(new("more.json"))
    changed += [f"| Black residents, alone or with another race, Wisconsin | {c} | {a[k]} | {b[k]} |" for k, c in (("any", "count"), ("anyYear", "period")) if a[k] != b[k]]
    t_gone, t_added, cells = compare(longer(old), longer(new))
    t_changed = [f"| {t} | {r} | {c} | {pair(x, y)} |" for t, r, c, x, y in cells]
    kit = []
    for name in names:
        if name.endswith(".csv") and (name.startswith("kit/data/") or name == "quality-of-life/world_measures.csv"):
            out, in_ = kit_rows(old(name), new(name))
            kit.append(f"- {name}: {out} rows replaced or removed, {in_} rows new or replaced" if out or in_ else f"- {name}: only the date of the last update")
    failed, part = [], ""
    for l in log.splitlines():
        if l.startswith("Updating "):
            part = l.removeprefix("Updating ").rstrip(".")
        elif "Not updated" in l:
            failed.append(f"- {part}: {l.split('kept: ', 1)[-1].strip()}")
    out = ["Merging this publishes the new numbers to the live site. Check the changes against their sources first.", "",
           f"**Main figures:** {len(changed)} changed, {len(added)} added, {len(gone)} removed.",
           f"**Longer tables, health studies and the Sources page:** {len(t_changed)} changed, {len(t_added)} added, {len(t_gone)} removed.", "",
           f"Files changed: {', '.join(names) or 'none'}.", ""]
    out += ["### Sources that did not update (old numbers kept)", *failed, ""] if failed else []
    out += ["### Removed: check these first", *(f"- {x}" for x in gone + t_gone), ""] if gone or t_gone else []
    out += ["### Changed in the main figures", "| Figure | Column | Old | New |", "|---|---|---|---|", *changed, ""] if changed else []
    out += ["### Changed in the longer tables", "| Table | Row | Column | Old | New |", "|---|---|---|---|---|", *t_changed, ""] if t_changed else []
    out += ["### Added", *(f"- {x}" for x in added + t_added), ""] if added or t_added else []
    out += ["### Background files, not shown on the site", *kit, ""] if kit else []
    body = "\n".join(out)
    return body if len(body) < LIMIT else body[:LIMIT].rsplit("\n", 1)[0] + "\n\nThe list was cut here. The counts at the top are complete. See the Files changed tab for the rest."


def main():
    log = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else ""
    ref = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
    names = subprocess.run(["git", "diff", "--name-only", ref], capture_output=True, text=True, check=True, cwd=build.HERE).stdout.splitlines()
    print(report(lambda n: before(n, ref), now, names, log))


if __name__ == "__main__":
    main()
