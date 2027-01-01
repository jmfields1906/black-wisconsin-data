#!/usr/bin/env python3
"""PRIVATE DRAFT, CORRECTION 1 to city-draft-1 (zero-count margins). Six-measure scores for Black residents of U.S. cities, metros and micros.

  python city_scores_correction_1.py freeze     download sources, save their fingerprints, list who is eligible. NO scores.
  python city_scores_correction_1.py score      refuses to run unless every source, the method and this script match the freeze.
Python 3.9 or later, no extra packages. Files: city_method_correction_1.json (rules), city_manifest_correction_1.json (fingerprints).
"""
import collections, csv, datetime, hashlib, io, json, math, os, random, re, sys, time, urllib.request, zipfile
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); P = lambda *a: os.path.join(HERE, *a)
M = json.load(open(P("city_method_correction_1.json"), encoding="utf-8")); MS = M["measures"]; K = list(MS)
SF = "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF"
DEL = "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files"
TABLES = [m["table"] for m in MS.values()] + ["B02001", "B02009"]
URL = {t: f"{SF}/data/5YRData/acsdt5y2024-{t.lower()}.dat" for t in TABLES}
URL.update(geos=f"{SF}/documentation/Geos20245YR.txt", counties=f"{DEL}/list1_2023.xlsx", principal=f"{DEL}/list2_2023.xlsx",
           metro_prices="https://apps.bea.gov/regional/zip/MARPP.zip", state_prices="https://apps.bea.gov/regional/zip/PARPP.zip")
STATES = dict(zip("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
                  [f"{n:02d}" for n in range(1, 57) if n not in (3, 7, 14, 43, 52)]))
sha = lambda b: hashlib.sha256(b).hexdigest()

def sources():
    os.makedirs(P("sources"), exist_ok=True); out = {}
    for k, u in URL.items():
        f = P("sources", u.rsplit("/", 1)[1])
        if not os.path.exists(f):
            for i in range(4):
                try:
                    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=300) as r: b = r.read()
                    break
                except OSError as e: err = e; time.sleep(5 * (i + 1))
            else: sys.exit(f"STOPPED: could not read {u}: {err}")
            open(f, "wb").write(b)
        out[k] = open(f, "rb").read()
    return out

def sheet(b):
    """First sheet of an .xlsx file as rows of {column letter: text}."""
    N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"; z = zipfile.ZipFile(io.BytesIO(b))
    ss = ["".join(t.text or "" for t in si.iter(N + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(N + "row"):
        yield {re.match("[A-Z]+", c.get("r"))[0]: ss[int(c.find(N + "v").text)] if c.get("t") == "s" else c.find(N + "v").text for c in row if c.find(N + "v") is not None}

def prices(b, name):
    L = io.StringIO(zipfile.ZipFile(io.BytesIO(b)).read(name).decode("latin-1")); d = {}
    for r in csv.DictReader(L, skipinitialspace=True):
        if (r.get("LineCode") or "").strip() == "1":
            try: d[r["GeoFIPS"].strip(' "')] = float(r["2024"])
            except ValueError: pass          # "(NA)": not published
    return d

def load(S):
    """Every listed place with its figures, margins, price level and reasons. No scores."""
    places, touch = {}, collections.defaultdict(set)
    g = S["geos"].decode("utf-8", "replace").splitlines(); h = g[0].split("|"); I = {c: h.index(c) for c in ("SUMLEVEL", "COMPONENT", "STATE", "COUNTY", "PLACE", "GEO_ID", "NAME")}
    for l in g[1:]:
        x = l.split("|"); s, n, gid = x[I["SUMLEVEL"]], x[I["NAME"]], x[I["GEO_ID"]]
        if x[I["COMPONENT"]] != "00": continue
        if s == "155": touch[x[I["STATE"]] + x[I["PLACE"]]].add(x[I["STATE"]] + x[I["COUNTY"]])
        elif s == "160" and gid[9:11] != "72" and not re.search(r" CDP(,| \()", n): places[gid] = (n, "city")
        elif s == "310" and not re.search(r", PR ", n): places[gid] = (n, "metro" if n.endswith("Metro Area") else "micro" if n.endswith("Micro Area") else sys.exit(f"STOPPED: {n}"))
    D = {}
    for t in TABLES:
        L = S[t].decode("utf-8", "replace").splitlines(); h = L[0].split("|")
        D[t] = {x.split("|", 1)[0]: dict(zip(h, x.split("|"))) for x in L[1:] if x.split("|", 1)[0] in places}
    def cell(t, gid, n):
        r = D[t].get(gid, {})
        try: return float(r[f"{t}_E{n:03d}"]), float(r[f"{t}_M{n:03d}"])
        except (KeyError, ValueError): return -1.0, -1.0
    def add(t, gid, ns, one_zero=False):
        c = [cell(t, gid, n) for n in ns]
        if any(e < 0 or m < 0 for e, m in c): return None
        ms = [m for e, m in c if e or not one_zero] + ([max([m for e, m in c if not e] or [0])] if one_zero else [])
        return sum(e for e, _ in c), math.sqrt(sum(m * m for m in ms))
    metro = {}; rows = list(sheet(S["counties"]))
    for r in rows:
        if r.get("E") == "Metropolitan Statistical Area": metro[r["J"] + r["K"]] = r["A"]
    main = {r["E"] + r["F"]: r["A"] for r in sheet(S["principal"]) if r.get("C") == "Metropolitan Statistical Area"}
    if len(set(metro.values())) != 393 or not main: sys.exit(f"STOPPED: metro list has {len(set(metro.values()))} metros")
    mp, sp = prices(S["metro_prices"], "MARPP_MSA_2008_2025.csv"), prices(S["state_prices"], "PARPP_PORT_2008_2025.csv")
    def price(gid, n, kind):
        if kind == "metro": return mp.get(gid[-5:]), f"metro {gid[-5:]}", "its own metro price level"
        if kind == "micro":
            st = re.search(r", ([A-Z-]+) Micro Area$", n)[1].split("-")
            return (sp.get(STATES[st[0]] + "999"), f"{st[0]} nonmetro", "state nonmetro price level") if len(st) == 1 else (None, "", "no approved rule: micro crosses state lines")
        k = gid[9:]
        if k in main: return mp.get(main[k]), f"metro {main[k]}", "principal city of its metro"
        s = {metro.get(c) for c in touch[k]}
        if len(s) == 1 and None not in s: m = s.pop(); return mp.get(m), f"metro {m}", "every county is in one metro"
        if s == {None}: return sp.get(k[:2] + "999"), f"state {k[:2]} nonmetro", "outside any metro, state nonmetro price level"
        return None, "", "no approved rule: touches " + (" and ".join(sorted(f"metro {m}" if m else "nonmetro counties" for m in s)) or "no listed county")
    out, lo, hi = [], *M["employment_margin"]["withhold_band_points"]
    for gid in sorted(places):
        n, kind = places[gid]; al, co = cell("B02001", gid, 3), cell("B02009", gid, 1)
        if max(al[0], co[0]) < M["listed_from"]: continue
        pr, area, how = price(gid, n, kind); q = dict(geoid=gid, name=n, kind=kind, alone=al, combo=co, price=pr, area=area, how=how if pr or "no approved" in how else "price level not published", m={})
        for k, r in MS.items():
            width, why, extra = abs(r["hundred"] - r["zero"]) / 100, [], False; v = mar = raw = None
            if k == "income":
                raw = add(r["table"], gid, r["top"])
                if not raw: why = ["estimate or margin missing"]
                elif not pr: why = [q["how"]]
                else: v, mar = raw[0] / pr * 100, raw[1] / pr * 100
            else:
                z1 = k == "employment"; a, b = add(r["table"], gid, r["top"], True), add(r["table"], gid, r["bottom"], True)  # correction 1: was z1
                if not a or not b or not b[0]: why = ["estimate or margin missing"]
                else:
                    p = a[0] / b[0]; rad = a[1] ** 2 - p * p * b[1] ** 2; ratio = 100 * math.sqrt(a[1] ** 2 + p * p * b[1] ** 2) / b[0]; v = 100 * p
                    if z1:
                        c = add(r["table"], gid, r["rest"], True)
                        if not c or a[0] + c[0] != b[0]: sys.exit(f"STOPPED: employment parts do not add up for {gid}")
                        mar = max(100 * math.sqrt((1 - p) ** 2 * a[1] ** 2 + p * p * c[1] ** 2) / b[0], 100 * math.sqrt(rad) / b[0] if rad > 0 else 0)
                        extra = rad <= 0 and ratio / width > hi
                    else: mar = 100 * math.sqrt(rad) / b[0] if rad >= 0 else ratio
            if mar is not None:
                pts = mar / width
                if pts == 0: why.append("margin is zero")
                elif pts > M["precision"]["limit_points"]: why.append("margin over 25 points")
                elif k == "employment" and pts > lo: why.append("margin in the employment uncertainty band")
                if extra: why.append("employment ratio fallback over 25 points")
            q["m"][k] = dict(v=v, mar=mar, pts=None if mar is None else mar / width, why=why, raw=raw)
        q["reasons"] = ([f"fewer than {M['minimum_black_alone']:,} Black-alone residents"] if al[0] < M["minimum_black_alone"] else []) + [f"{k}: {w}" for k in K for w in q["m"][k]["why"]]
        q["eligible"] = not q["reasons"]; out.append(q)
    return out

def points(k, v): r = MS[k]; return max(0.0, min(100.0, 100 * (v - r["zero"]) / (r["hundred"] - r["zero"])))
PARTS = {}
for k, r in MS.items(): PARTS.setdefault(r["part"], []).append(k)
def score(v): return sum(sum(points(k, v[k]) for k in ks) / len(ks) for ks in PARTS.values()) / len(PARTS)
show = lambda x: f"{x:.1f}"

def run(Q):
    U = M["uncertainty"]; at = lambda L, p: sorted(L)[min(len(L) - 1, int(p * len(L)))]
    for kind in M["cohorts"]:
        G = [q for q in Q if q["kind"] == kind and q["eligible"]]; rng = random.Random(U["seed"])
        for q in G: q["score"] = score({k: q["m"][k]["v"] for k in K}); q["S"], q["R"] = [], []
        for _ in range(U["draws"]):
            s = [score({k: rng.gauss(q["m"][k]["v"], q["m"][k]["mar"] / 1.645) for k in K}) for q in G]
            place, last = {}, None
            for n, x in enumerate(sorted(s, reverse=True), 1): place.setdefault(x, n)
            for q, x in zip(G, s): q["S"].append(x); q["R"].append(place[x])
        d = [float(show(q["score"])) for q in G]
        for q, x in zip(G, d):
            q.update(rank=1 + sum(y > x for y in d), tied=d.count(x), size=len(G), low=at(q["S"], .05), high=at(q["S"], .95), rlow=at(q["R"], .05), rhigh=at(q["R"], .95)); del q["S"], q["R"]

def table(Q, path, scored):
    f = lambda v, n=3: "" if v is None else round(v, n)
    H = ["geoid", "name", "cohort", "black_alone", "black_alone_margin", "black_alone_or_combination", "cutoff_inside_margin", "eligible", "withholding_reasons"]
    if scored: H += ["six_measure_score", "score_low", "score_high", "rank", "places_sharing_rank", "rank_low", "rank_high", "places_ranked", "score_unrounded"]
    H += ["price_level", "price_area", "price_basis", "income_unadjusted", "income_unadjusted_margin"]
    for k in K: H += ([k, f"{k}_margin"] if scored else []) + [f"{k}_margin_points"] + ([f"{k}_points"] if scored else []) + [f"{k}_status"]
    H += ["measure_years", "price_year", "method_version", "status"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(H)
        for q in sorted(Q, key=lambda q: (list(M["cohorts"]).index(q["kind"]), q.get("rank", 1e9), q["name"])):
            al, raw = q["alone"], q["m"]["income"]["raw"]
            r = [q["geoid"], q["name"], q["kind"], int(al[0]), int(al[1]), int(q["combo"][0]), "yes" if abs(al[0] - M["minimum_black_alone"]) <= al[1] else "no", "yes" if q["eligible"] else "no", "; ".join(q["reasons"])]
            if scored: r += [show(q["score"]), show(q["low"]), show(q["high"]), q["rank"], q["tied"], q["rlow"], q["rhigh"], q["size"], q["score"]] if q["eligible"] else ["NOT AVAILABLE"] * 9
            r += [f(q["price"]), q["area"], q["how"]] + (([int(raw[0]), int(raw[1])] if raw else ["NOT AVAILABLE"] * 2) if scored else ["", ""])
            for k in K:
                m = q["m"][k]; ok = not m["why"]
                r += ([f(m["v"]), f(m["mar"])] if ok else ["NOT AVAILABLE"] * 2) * scored + [f(m["pts"], 6)] + ([f(points(k, m["v"]))] if ok else ["NOT AVAILABLE"]) * scored + ["ok" if ok else "withheld: " + "; ".join(m["why"])]
            w.writerow(r + [M["source_years"]["measures"], "2024", M["version"], "private draft"])

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""; S = sources(); now = {"sources": {k: {"url": URL[k], "sha256": sha(b), "bytes": len(b)} for k, b in S.items()}, "files": {n: sha(open(P(n), "rb").read()) for n in ("city_method_correction_1.json", "city_scores_correction_1.py")}}
    if mode == "freeze":
        now["frozen_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"); json.dump(now, open(P("city_manifest_correction_1.json"), "w"), indent=1)
        Q = load(S); table(Q, P("city_eligibility_correction_1.csv"), False)
    elif mode == "score":
        old = json.load(open(P("city_manifest_correction_1.json")))
        bad = [k for p in ("sources", "files") for k in now[p] if now[p][k] != old[p].get(k)]
        if bad: sys.exit(f"STOPPED, nothing scored. Changed since the freeze: {bad}")
        Q = load(S); run(Q); table(Q, P("city_scores_draft_correction_1.csv"), True)
    else: sys.exit(__doc__)
    C = collections.Counter((q["kind"], q["eligible"]) for q in Q if q["alone"][0] >= M["minimum_black_alone"])
    print("10,000+ Black alone:", {k: {"candidates": C[k, True] + C[k, False], "eligible": C[k, True]} for k in M["cohorts"]})
    for q in Q:
        if q["alone"][0] >= M["minimum_black_alone"] and q["reasons"]: print("WITHHELD", q["geoid"], q["name"], q["kind"], "|", "; ".join(q["reasons"]))
if __name__ == "__main__": main()
