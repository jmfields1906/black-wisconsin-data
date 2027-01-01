#!/usr/bin/env python3
"""Coverage audit: which U.S. places, metro areas and micro areas have usable Black figures for six measures.

Source: U.S. Census Bureau, American Community Survey 2020-2024 five-year data, table-based summary file. Nothing else is used.
It calculates NO scores and NO ranks, and the table it writes leaves out the measured values themselves.
To check one place's values against data.census.gov:  --show-values 1600000US5553000

Run:  python city_coverage_audit.py --out results      (Python 3.9+, no extra packages; files are kept in --cache)
"""
import argparse, collections, csv, hashlib, io, json, math, os, re, sys, time, urllib.request
Y = 2024
BASE = f"https://www2.census.gov/programs-surveys/acs/summary_file/{Y}/table-based-SF"
COHORT, CUTOFF, LIMIT = 1000, 10000, 25.0
# measure: table, numerator label, cells expected, denominator label, cells expected, zero and hundred points of rules.json v1.3
SPEC = {
 "income": ("B19013B", r"median household income", 1, None, 0, 20000, 100000, "Median household income, dollars, not adjusted for local prices", "Households with a Black alone householder"),
 "poverty": ("B17001B", r"^total: > income in the past 12 months below poverty level:$", 1, r"^total:$", 1, 40, 5, "People below the poverty line, percent", "Black alone people whose poverty status is determined"),
 "employment": ("C23002B", r"16 to 64 years: > in labor force: > (in armed forces|civilian: > employed)$", 4, r"16 to 64 years:$", 2, 40, 85, "People 16 to 64 with a job, armed forces included, percent", "Black alone people 16 to 64"),
 "homeowners": ("B25003B", r"> owner occupied$", 1, r"^total:$", 1, 10, 80, "Households that own their home, percent", "Occupied homes with a Black alone householder"),
 "bachelors": ("C15002B", r"> bachelor's degree or higher$", 2, r"^total:$", 1, 5, 50, "Adults 25 and over with a bachelor's degree or higher, percent", "Black alone adults 25 and over"),
 "uninsured": ("C27001B", r"> no health insurance coverage$", 3, r"^total:$", 1, 30, 0, "People with no health insurance, percent", "Black alone civilians not living in institutions"),
}
POP = {"black_alone": ("B02001", "003"), "black_alone_or_combo": ("B02009", "001")}
NAMED = {"1600000US5553000": "Milwaukee", "1600000US5548000": "Madison", "1600000US5566000": "Racine", "1600000US5539225": "Kenosha", "1600000US5506500": "Beloit"}

def fetch(url, cache, log):
    f = os.path.join(cache, url.rsplit("/", 1)[1])
    if not os.path.exists(f):
        for i in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (coverage audit)"}), timeout=300) as r: data = r.read()
                break
            except OSError as e: err = e; time.sleep(5 * (i + 1))
        else: sys.exit(f"could not fetch {url}: {err}")
        with open(f, "wb") as h: h.write(data)
    data = open(f, "rb").read()
    log[url] = (hashlib.sha256(data).hexdigest(), len(data))
    return data.decode("utf-8", "replace")

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def figure(row, t, top, bot):
    """(value, margin, base, base margin, problem). Census marks missing or special values with large negative numbers."""
    def cells(cs):
        o = [(num(row.get(f"{t}_E{c}")), num(row.get(f"{t}_M{c}"))) for c in cs]
        if any(e is None or e < 0 for e, _ in o): return None, "value missing"
        if any(m is None or m < 0 for _, m in o): return None, "margin missing"
        return (sum(e for e, _ in o), math.sqrt(sum(m * m for _, m in o))), None
    if row is None: return None, None, None, None, "no row in table"
    a, why = cells(top)
    if why: return None, None, None, None, why
    if not bot: return a[0], a[1], None, None, None
    z, why = cells(bot)
    if why: return None, None, None, None, why
    if not z[0]: return None, None, 0, z[1], "no people in the base"
    p = a[0] / z[0]; q = a[1] ** 2 - p * p * z[1] ** 2     # Census formula for a proportion; ratio formula if the root is negative
    if q < 0: q = a[1] ** 2 + p * p * z[1] ** 2
    return 100 * p, 100 * math.sqrt(q) / z[0], z[0], z[1], None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results"); ap.add_argument("--cache", default="acs-cache"); ap.add_argument("--show-values", nargs="*", default=[])
    A = ap.parse_args(); os.makedirs(A.out, exist_ok=True); os.makedirs(A.cache, exist_ok=True); log = {}
    shells = fetch(f"{BASE}/documentation/ACS{Y}5YR_Table_Shells.txt", A.cache, log)
    want = [s[0] for s in SPEC.values()] + [t for t, _ in POP.values()]; lab, path = {}, []
    for r in csv.reader(io.StringIO(shells), delimiter="|", quoting=csv.QUOTE_NONE):
        if len(r) > 4 and r[0] in want and re.fullmatch(re.escape(r[0]) + r"_\d+", r[3]):
            d = int(float(r[2])); path = path[:d] + [r[4].strip().replace("\u2019", "'")]; lab.setdefault(r[0], {})[r[3][-3:]] = " > ".join(path)
    def find(t, rx, n):
        ks = [c for c, l in lab[t].items() if re.search(rx, l.lower())]
        if len(ks) != n: sys.exit(f"{t}: expected {n} cells for {rx}, found {ks}")
        return ks
    cell = {m: (find(s[0], s[1], s[2]), find(s[0], s[3], s[4]) if s[3] else []) for m, s in SPEC.items()}
    g = [l.split("|") for l in fetch(f"{BASE}/documentation/Geos{Y}5YR.txt", A.cache, log).splitlines()]
    gi, ni = g[0].index("GEO_ID"), g[0].index("NAME")
    geo = {x[gi]: x[ni] for x in g[1:] if re.match(r"(1600000US|310\w*US)", x[gi])}
    def load(t):
        L = fetch(f"{BASE}/data/5YRData/acsdt5y{Y}-{t.lower()}.dat", A.cache, log).splitlines(); h = L[0].split("|")
        return {x.split("|", 1)[0]: dict(zip(h, x.split("|"))) for x in L[1:] if x.startswith(("1600000US", "310"))}
    D = {t: load(t) for t in want}
    pop = {k: {n: (num(D[t].get(k, {}).get(f"{t}_E{c}")), num(D[t].get(k, {}).get(f"{t}_M{c}"))) for n, (t, c) in POP.items()} for k in geo}
    keep = sorted((k for k in geo if (pop[k]["black_alone_or_combo"][0] or 0) >= COHORT), key=lambda k: (-pop[k]["black_alone_or_combo"][0], k))
    kind = lambda k: "Census place" if k.startswith("160") else "Metro area" if geo[k].endswith("Metro Area") else "Micro area" if geo[k].endswith("Micro Area") else "UNKNOWN"
    rows = []
    for k in keep:
        r = {"geoid": k, "name": geo[k], "type": kind(k)}
        r["place_kind"] = "" if k[:3] != "160" else "Census-designated place" if re.search(r" CDP(,| \()", geo[k]) else "Incorporated place or equivalent"
        r["geography_vintage"] = "January 1, 2024" if k[:3] == "160" else "July 21, 2023 (OMB Bulletin 23-01)"  # census.gov, 2024 Geographic Boundaries
        r["puerto_rico"] = "yes" if re.search(r"Puerto Rico|, PR ", geo[k]) else "no"
        for n in POP: r[n], r[n + "_margin"] = pop[k][n]
        for n in POP: r[f"{n}_10000_plus"] = "yes" if (r[n] or 0) >= CUTOFF else "no"
        b, a = [], []
        for m, s in SPEC.items():
            v, q, base, bq, why = figure(D[s[0]].get(k), s[0], *cell[m]); pts = None if q is None else 100 * q / abs(s[6] - s[5])
            old = pts is not None and pts <= LIMIT
            why = why or ("zero margin" if q == 0 else "margin over 25 points" if pts > LIMIT else "")
            r.update({f"{m}_result": "fail" if why else "pass", f"{m}_reason": why, f"{m}_margin": q, f"{m}_margin_points": pts, f"{m}_base": base, f"{m}_base_margin": bq})
            r[f"_{m}"] = v; r[f"_{m}_old"] = old; b.append(old); a.append(not why)
        r["passes_all_six_before"] = "yes" if all(b) else "no"; r["passes_all_six_after"] = "yes" if all(a) else "no"; r["measures_passed_after"] = sum(a)
        r["fail_reasons"] = "; ".join(f"{m}: {r[m + '_reason']}" for m in SPEC if r[m + "_reason"]); rows.append(r)
    cols = [c for c in rows[0] if c[0] != "_"]; lead = ["geoid", "name", "type", "place_kind", "puerto_rico", "geography_vintage"] + [c for c in cols if c.startswith("black_")] + ["passes_all_six_before", "passes_all_six_after", "measures_passed_after", "fail_reasons"]
    cols = lead + [c for c in cols if c not in lead]; f2 = lambda v: "" if v is None else round(v, 3) if isinstance(v, float) and v % 1 else int(v) if isinstance(v, float) else v
    with open(f"{A.out}/coverage-table.csv", "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(cols); w.writerows([[f2(r[c]) for c in cols] for r in rows])
    with open(f"{A.out}/field-mapping.csv", "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["used_for", "census_table", "part", "estimate_field", "margin_field", "census_label", "who_is_counted", "zero_points_at", "hundred_points_at"])
        for n, (t, c) in POP.items(): w.writerow([n, t, "count", f"{t}_E{c}", f"{t}_M{c}", lab[t][c], "Total population", "", ""])
        for m, s in SPEC.items():
            for part, cs in (("top number" if s[3] else "value", cell[m][0]), ("bottom number", cell[m][1])):
                for c in cs: w.writerow([f"{m}: {s[7]}", s[0], part, f"{s[0]}_E{c}", f"{s[0]}_M{c}", lab[s[0]][c], s[8], s[5], s[6]])
    with open(f"{A.out}/sources.csv", "w", newline="") as h:
        w = csv.writer(h); w.writerow(["url", "sha256", "bytes"]); w.writerows([u, *v] for u, v in log.items())
    S = {"cohort": dict(collections.Counter(r["type"] for r in rows)), "geography_codes": dict(collections.Counter(re.match(r"[^U]*US", r["geoid"])[0] for r in rows)), "groups": []}
    for t in ("Census place", "Metro area", "Micro area"):
        for name, test in [("1,000+ cohort", lambda r: True)] + [(f"10,000+ {n}", lambda r, n=n: r[f"{n}_10000_plus"] == "yes") for n in POP]:
            G = [r for r in rows if r["type"] == t and test(r)]
            S["groups"].append({"type": t, "group": name, "tested": len(G), "before": sum(r["passes_all_six_before"] == "yes" for r in G), "after": sum(r["passes_all_six_after"] == "yes" for r in G),
              "fail_by_measure": {m: dict(collections.Counter(r[m + "_reason"] for r in G if r[m + "_reason"])) for m in SPEC}})
    S["changed_by_zero_rule"] = [[r["geoid"], r["name"], r["black_alone"], r["black_alone_or_combo"], r["fail_reasons"]] for r in rows if r["passes_all_six_before"] != r["passes_all_six_after"]]
    S["in_one_definition_only"] = dict(collections.Counter(r["type"] + (" passes" if r["passes_all_six_after"] == "yes" else " fails") for r in rows if r["black_alone_10000_plus"] != r["black_alone_or_combo_10000_plus"]))
    S["cutoff_inside_margin"] = {n: dict(collections.Counter(r["type"] for r in rows if abs((r[n] or 0) - CUTOFF) <= max(r[n + "_margin"] or 0, 0))) for n in POP}
    big = [r for r in rows if r["black_alone_or_combo_10000_plus"] == "yes"]
    S["zero_value_passes_10k"] = [[r["name"], m] for r in big for m in SPEC if r[f"_{m}"] == 0 and r[m + "_result"] == "pass"]
    S["margin_under_1_point_10k"] = [[r["name"], m, round(r[m + "_margin_points"], 2)] for r in big for m in SPEC if r[m + "_margin_points"] is not None and r[m + "_margin_points"] < 1 and r["black_alone_or_combo"] < 100000]
    S["after_by_precision_limit"] = [{"limit": L, "type": t, "population": n, "pass": sum(all(r[m + "_result"] == "pass" and r[m + "_margin_points"] <= L for m in SPEC) for r in rows if r["type"] == t and r[f"{n}_10000_plus"] == "yes")} for L in (25, 20, 15, 10) for t in ("Census place", "Metro area", "Micro area") for n in POP]
    S["named"] = []
    for k, n in NAMED.items():
        r = next(r for r in rows if r["geoid"] == k)
        if not r["name"].startswith(n): sys.exit(f"{k} is {r['name']}, expected {n}")
        S["named"].append({c: f2(r[c]) for c in lead} | {m: round(r[m + "_margin_points"], 1) for m in SPEC})
    with open(f"{A.out}/summary.json", "w") as h: json.dump(S, h, indent=1)
    for k in A.show_values:
        r = next(r for r in rows if r["geoid"] == k); print(r["name"], {m: (round(r["_" + m], 2), round(r[m + "_margin"], 2)) for m in SPEC})
    print(json.dumps(S["groups"] and [[x[c] for c in ("type", "group", "tested", "before", "after")] for x in S["groups"]]))
if __name__ == "__main__": main()
