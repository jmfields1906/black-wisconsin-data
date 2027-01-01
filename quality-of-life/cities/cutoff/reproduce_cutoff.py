"""Rebuilds the 21.49172027276991 limit in decision CM-1, and the Greenacres example, from the raw Census cells. Standard Python only.
  python reproduce_cutoff.py                                works offline, from cells.csv
  python reproduce_cutoff.py path/to/acsdt5y2024-c23002b.dat    also compares every cell with the official Census file"""
import csv, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); bad = []
def check(name, ok, x=""): print("PASS" if ok else "FAIL", name, x); ok or bad.append(name)
LIMIT, BELOIT, GREENACRES, WIDTH = 21.49172027276991, "1600000US5506500", "1600000US1227322", 0.45
WORK, ALL, NOT = [5, 7, 18, 20], [3, 16], [8, 9, 21, 22]                                       # ages 16 to 64
T_WORK, T_ALL, T_NOT = [7, 12, 20, 25], [2, 15], [5, 8, 9, 13, 14, 18, 21, 22, 26, 27]         # ages 16 and over, as in Census table S2301
R = list(csv.DictReader(open(os.path.join(HERE, "cells.csv"), encoding="utf-8")))
cells = {r["geoid"]: {i: (float(r[f"E{i:03d}"]), float(r[f"M{i:03d}"])) for i in range(1, 28)} for r in R}
def add(c, ids, one_zero=True):
    """Sum and its margin. Current rule: cells with a zero count add only their single largest margin."""
    e = [c[i] for i in ids]; ms = [m for v, m in e if v or not one_zero] + ([max([m for v, m in e if not v] or [0])] if one_zero else [])
    return sum(v for v, _ in e), math.sqrt(sum(m * m for m in ms))
def margins(c, work, everyone, rest, one_zero=True):
    a, b, n = (add(c, x, one_zero) for x in (work, everyone, rest)); assert a[0] + n[0] == b[0]
    p = a[0] / b[0]; root = a[1] ** 2 - p * p * b[1] ** 2
    return {"percent": 100 * p, "root": root, "first": 100 * math.sqrt(root) / b[0] if root > 0 else None,
            "second": 100 * math.sqrt((1 - p) ** 2 * a[1] ** 2 + p * p * n[1] ** 2) / b[0], "fallback": 100 * math.sqrt(a[1] ** 2 + p * p * b[1] ** 2) / b[0]}
def kind(r):
    n, g = r["name"], r["geoid"]
    if (g.startswith("160") and g[9:11] == "72") or ", PR " in n: return "Puerto Rico"
    return "metro" if n.endswith("Metro Area") else "micro" if n.endswith("Micro Area") else "unincorporated community" if " CDP" in n else "city or town"
def limit(rows):
    x = []
    for r in rows:
        m = margins(cells[r["geoid"]], T_WORK, T_ALL, T_NOT); x.append(max(m["first"] or 0, m["second"]) / float(r["census_published_margin_16plus"]))
    x.sort(); at = lambda f: x[round(f * (len(x) - 1))]; return 25 * at(.05), at(.05), at(.5), at(.95)
big = [r for r in R if int(r["black_alone_or_combination"]) >= 10000]; small = [r["geoid"] for r in R if r not in big]
n = {k: sum(kind(r) == k for r in big) for k in ("city or town", "unincorporated community", "metro", "micro", "Puerto Rico")}
check("1,010 places = 1,009 with 10,000 or more Black alone or in combination, plus Beloit", len(R) == 1010 and len(big) == 1009 and small == [BELOIT])
check("The 1,009: 556 cities and towns, 94 unincorporated communities, 271 metros, 76 micros, 12 in Puerto Rico", list(n.values()) == [556, 94, 271, 76, 12], n)
a, b = limit(R), limit(big)
check("The limit with all 1,010 places", a[0] == LIMIT, repr(a[0])); check("The limit with 1,009 places, without Beloit", b[0] == LIMIT, repr(b[0]))
check("Middle 0.99, nine in ten from 0.86 to 1.22", [f"{v:.2f}" for v in a[1:]] == ["0.86", "0.99", "1.22"] == [f"{v:.2f}" for v in b[1:]])
g = cells[GREENACRES]; old, new = (margins(g, WORK, ALL, NOT, z) for z in (False, True))
check("Greenacres, earlier calculation no longer used: 0.43 points", f"{old['first'] / WIDTH:.2f}" == "0.43", old["first"] / WIDTH)
check("Greenacres, current rule: first formula can't be used", new["root"] < 0 and new["first"] is None, new["root"])
check("Greenacres, current rule: second formula 12.41 points", f"{new['second'] / WIDTH:.2f}" == "12.41", new["second"] / WIDTH)
check("Greenacres, current rule: fallback 31.78 points, over 25, so held back", f"{new['fallback'] / WIDTH:.2f}" == "31.78", new["fallback"] / WIDTH)
T = {r["geoid"]: r for r in csv.DictReader(open(os.path.join(HERE, "employment-margin-test.csv"), encoding="utf-8"))}
def used(c, *s): m = margins(c, *s); return str(round(max(m["first"] or 0, m["second"]), 3))
check("The original test output is reproduced for every place", set(T) == set(cells) and all(used(cells[x], T_WORK, T_ALL, T_NOT) == T[x]["test_ages16plus_rule_margin"] and used(cells[x], WORK, ALL, NOT) == T[x]["ages16to64_margin_used"] for x in T))
if len(sys.argv) > 1:
    L = open(sys.argv[1], encoding="utf-8", errors="replace"); h = next(L).rstrip("\r\n").split("|"); seen = 0; off = []
    for l in L:
        v = dict(zip(h, l.rstrip("\r\n").split("|")))
        if v["GEO_ID"] in cells:
            seen += 1
            if any((float(v[f"C23002B_E{i:03d}"]), float(v[f"C23002B_M{i:03d}"])) != cells[v["GEO_ID"]][i] for i in range(1, 28)): off.append(v["GEO_ID"])
    check("All 54 cells for every place match the official Census file", seen == 1010 and not off, (seen, off[:3]))
print("ALL PASSED" if not bad else f"{len(bad)} FAILED"); sys.exit(bool(bad))
