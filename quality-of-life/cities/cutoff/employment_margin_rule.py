#!/usr/bin/env python3
"""Uniform margin for Black-alone employment, ages 16 to 64, tested against margins the Census Bureau publishes itself.
Census 2020-2024 five-year data only. NO scores and NO ranks. It writes margins, not employment rates.

Why: Census publishes no margin for this exact rate, and its replicate tables do not include table C23002B.
Rule, the same for every place. Two approximations, and the LARGER one is used:
  1. Census's proportion formula:  sqrt(Ma^2 - p^2 Mb^2) / b        (skipped when the value under the root is not positive)
  2. Two-parts formula:            sqrt((1-p)^2 Ma^2 + p^2 Mc^2) / b
     a = has a job, c = does not (unemployed + not in labor force), b = everyone 16 to 64, p = a / b. a and c never overlap, so nothing cancels.
     It is Census's ratio formula for a divided by c, restated as a share of a + c.
  When cells are added, cells that are zero contribute only their single largest margin (Census guidance).
Test: the same rule on ages 16 and over, where Census publishes the margin (S2301_C03_013M).
Run: put this beside city_coverage_audit.py, then  python employment_margin_rule.py --out results
"""
import argparse, concurrent.futures as cf, csv, json, math, os, re, time, urllib.request
import city_coverage_audit as A
POINTS = 0.45    # 45 percentage points wide on the scale, so 0.45 percentage points = 1 point
TARGET = ([5, 7, 18, 20], [3, 16], [8, 9, 21, 22])                                        # ages 16 to 64, armed forces count as having a job
CHECK = ([7, 12, 20, 25], [2, 15], [5, 8, 9, 13, 14, 18, 21, 22, 26, 27])                # ages 16 and over, civilian jobs only, as in S2301

def add(c, ids):
    e = [c[i] for i in ids]
    if any(v is None or m is None or v < 0 or m < 0 for v, m in e): return None
    zero = [m for v, m in e if not v]
    return sum(v for v, _ in e), math.hypot(*[m for v, m in e if v], *([max(zero)] if zero else []))

def rule(c, s):
    a, b, k = (add(c, x) for x in s)
    if not (a and b and k and b[0]): return None
    assert a[0] + k[0] == b[0]
    p = a[0] / b[0]; q = a[1] ** 2 - p * p * b[1] ** 2
    one = 100 * math.sqrt(q) / b[0] if q > 0 else None
    two = 100 * math.hypot((1 - p) * a[1], p * k[1]) / b[0]
    return {"p": 100 * p, "one": one, "two": two, "use": max(one or 0, two)}

def published(g):
    u = f"https://data.census.gov/api/access/data/table?id=ACSST5Y2024.S2301&g={g.replace('1600000US', '160XX00US')}"
    for i in range(6):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["response"]["data"]
            w = dict(zip(d[0], d[1])); return g, float(w["S2301_C03_013E"]), float(w["S2301_C03_013M"])
        except Exception: time.sleep(3 * (i + 1))
    return g, None, None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results"); ap.add_argument("--cache", default="acs-cache"); O = ap.parse_args()
    os.makedirs(O.out, exist_ok=True); os.makedirs(O.cache, exist_ok=True); log = {}
    def load(t):
        L = A.fetch(f"{A.BASE}/data/5YRData/acsdt5y2024-{t.lower()}.dat", O.cache, log).splitlines(); h = L[0].split("|")
        return {x.split("|", 1)[0]: dict(zip(h, x.split("|"))) for x in L[1:] if x.startswith(("1600000US", "310M700US"))}
    T, N, B = load("C23002B"), load("B02009"), load("B02001")
    names = {x.split("|")[h.index("GEO_ID")]: x.split("|")[h.index("NAME")] for L in [A.fetch(f"{A.BASE}/documentation/Geos20245YR.txt", O.cache, log).splitlines()] for h in [L[0].split("|")] for x in L[1:]}
    pick = [g for g in T if (A.num(N.get(g, {}).get("B02009_E001")) or 0) >= A.CUTOFF or g in A.NAMED]
    with cf.ThreadPoolExecutor(5) as x: pub = {g: (e, m) for g, e, m in x.map(published, pick)}
    rows, ratio = [], []
    for g in sorted(pick):
        c = {i: (A.num(T[g][f"C23002B_E{i:03d}"]), A.num(T[g][f"C23002B_M{i:03d}"])) for i in range(1, 28)}
        t, k = rule(c, TARGET), rule(c, CHECK); e, m = pub[g]
        if k and m and m > 0:
            assert abs(k["p"] - e) <= .051, (g, k["p"], e); ratio.append(k["use"] / m)
        rows.append([g, names[g], int(A.num(B[g]["B02001_E003"]) or 0), int(A.num(N[g]["B02009_E001"])), t, k, m])
    ratio.sort(); at = lambda f: ratio[round(f * (len(ratio) - 1))]; lo, hi = at(.05), at(.95)
    f = lambda v: "" if v is None else round(v, 3)
    with open(f"{O.out}/employment-margin-test.csv", "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["geoid", "name", "black_alone", "black_alone_or_combination", "ages16to64_proportion_formula", "ages16to64_two_parts_formula", "ages16to64_margin_used", "ages16to64_margin_used_points", "status_at_25_points", "test_ages16plus_rule_margin", "test_ages16plus_census_published_margin"])
        for g, n, al, co, t, k, m in rows:
            pts = t and t["use"] / POINTS; s = "missing" if not t else "pass" if pts / lo <= 25 else "fail" if pts / hi > 25 else "unresolved"
            w.writerow([g, n, al, co, f(t and t["one"]), f(t and t["two"]), f(t and t["use"]), f(pts), s, f(k and k["use"]), f(m)])
    s = {"compared": len(ratio), "asked": len(pick), "no_published_margin": [n for g, n, _, _, _, _, m in rows if not m], "ratio_to_published": {x: round(at(v), 3) for x, v in (("lowest", 0), ("5th percentile", .05), ("middle", .5), ("95th percentile", .95), ("highest", 1))}}
    json.dump(s, open(f"{O.out}/employment-margin-summary.json", "w"), indent=1); print(json.dumps(s))
if __name__ == "__main__": main()
