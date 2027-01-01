"""Alfred's requested tests, run by the locked test_plan.json. Reads saved files; changes no score."""
import csv, hashlib, json, math, random
import build_index as b
P = b.P
want = open(P("test_plan.sha256")).read().split()[0]
assert hashlib.sha256(open(P("test_plan.json"), "rb").read()).hexdigest() == want
R = json.load(open(P("rules.json"))); I = R["inputs"]
name2 = {r["name"]: i for i, r in I.items()}
val, moe = {s: {} for s in b.NAME}, {s: {} for s in b.NAME}
for x in csv.DictReader(open(P("state_inputs.csv"), encoding="utf-8")):
    if x["points_0_to_100"] != "NOT SCORED":
        val[x["code"]][name2[x["measure"]]] = float(x["value"])
    if x["value"] != b.NA and x["margin_of_error_90"] not in ("none published", b.NA):
        moe[x["code"]][name2[x["measure"]]] = float(x["value"]), float(x["margin_of_error_90"])
A = [i for i in I if I[i]["index"] == "A"]


def on(s, keys, rules=I):
    p = {}
    for i in keys: p.setdefault(I[i]["part"], []).append(b.points(rules[i], val[s][i]))
    return sum(sum(v) / len(v) for v in p.values()) / len(p)


def order(d): return sorted(d, key=lambda s: -d[s])
base = {s: b.index(R, "A", val[s]) for s in val}
o0 = order(base); out = {"original": {"first": o0[:5], "last": o0[-5:]}}
core = [i for i in A if all(i in val[s] for s in val)]
c = {s: on(s, core) for s in val}; o1 = order(c)
full = {s: on(s, A) for s in val if all(i in val[s] for i in A)}; o2 = order(full)
wins = {}
for s in val:
    wins[s] = 0
    for t in val:
        k = [i for i in A if i in val[s] and i in val[t]]
        wins[s] += s != t and on(s, k) > on(t, k)
o3 = order(wins)
f = lambda o, d: [f"{s} {d[s]:.1f}" for s in o]
out["1_core"] = {"measures": core, "parts_dropped": sorted({I[i]["part"] for i in A} - {I[i]["part"] for i in core}), "first": f(o1[:5], c), "last": f(o1[-5:], c)}
out["2_complete"] = {"states": len(full), "left_out": sorted(set(val) - set(full)), "first": f(o2[:5], full), "last": f(o2[-5:], full)}
out["3_pairs"] = {"first": f(o3[:5], wins), "last": f(o3[-5:], wins)}
out["claims_that_hold"] = {"first": o0[0] if o0[0] == o1[0] == o2[0] == o3[0] else None, "last": o0[-1] if o0[-1] == o1[-1] == o2[-1] == o3[-1] else None}
out["combined_places_with_all_12"] = sum(len(val[s]) == 12 for s in val)
out["combined_missing"] = {s: [i for i in I if i not in val[s]] for s in val if b.index(R, "B", val[s]) is not None and len(val[s]) < 12}
# marks
out["clipping"] = {i: {"at_0": [s for s in val if i in val[s] and b.points(I[i], val[s][i]) == 0], "at_100": [s for s in val if i in val[s] and b.points(I[i], val[s][i]) == 100]} for i in I}


def alt(lo, hi):
    r = {}
    for i in I:
        v = sorted(val[s][i] for s in val if i in val[s]); up = I[i]["hundred"] > I[i]["zero"]
        q = lambda p: v[round(p * (len(v) - 1))]
        r[i] = dict(I[i], zero=q(lo if up else hi), hundred=q(hi if up else lo))
    return r


def both(rules):
    RR = dict(R, inputs=rules)
    a = {s: b.index(RR, "A", val[s]) for s in val}
    c = {s: b.together(a[s], b.index(RR, "B", val[s]), .5) for s in val}
    return order(a), order({s: v for s, v in c.items() if v is not None})


for n, (lo, hi) in {"observed_range": (0, 1), "middle_80": (.1, .9)}.items():
    a, k = both(alt(lo, hi)); out[n] = {"A_first": a[:5], "A_last": a[-3:], "combined_first": k[:5], "combined_last": k[-3:], "WI_A_rank": a.index("WI") + 1, "HI_A_rank": a.index("HI") + 1}
rng = random.Random(20261231); ra, rc = {s: [] for s in val}, {}
for _ in range(5000):
    rr = {}
    for i, r in I.items():
        w = r["hundred"] - r["zero"]; rr[i] = dict(r, zero=r["zero"] + rng.uniform(-.25, .25) * w, hundred=r["hundred"] + rng.uniform(-.25, .25) * w)
    a, k = both(rr)
    for n, s in enumerate(a, 1): ra[s].append(n)
    for n, s in enumerate(k, 1): rc.setdefault(s, []).append(n)
g = lambda L: f"{sorted(L)[int(.05*len(L))]} to {sorted(L)[int(.95*len(L))]}"
out["shifted"] = {"A": {s: g(ra[s]) for s in o0[:5] + o0[-5:]}, "WI_last_share": sum(x == 51 for x in ra["WI"]) / 5000, "HI_first_share": sum(x == 1 for x in ra["HI"]) / 5000,
                  "combined": {s: g(rc[s]) for s in sorted(rc, key=lambda s: sum(rc[s]))}, "MD_combined_first_share": sum(x == 1 for x in rc["MD"]) / 5000}
# turnout
old = {}; st = ""
for r in b.sheet(b.get("https://www2.census.gov/programs-surveys/cps/tables/p20/585/table04b.xlsx")):
    st = (r.get("A") or st).strip(); s = b.AB.get(st.title().replace(" Of ", " of "))
    if s and (r.get("B") or "").strip() == "Black alone":
        try: old[s] = float(r["M"]), float(r["N"])
        except (KeyError, ValueError): pass
rows, v2 = [], {s: dict(val[s]) for s in val}
for s in sorted(val):
    n = moe[s].get("voted"); o = old.get(s); v2[s].pop("voted", None)
    m = ((n[0] + o[0]) / 2, math.hypot(n[1], o[1]) / 2) if n and o else None
    ok = bool(m) and 2 * m[1] <= R["max_margin_in_points"]
    if ok: v2[s]["voted"] = m[0]
    rows.append([b.NAME[s], s, *(o or (b.NA,) * 2), *(n or (b.NA,) * 2), *([f"{x:.1f}" for x in m] if m else (b.NA,) * 2), "yes" if "voted" in val[s] else "no", "yes" if ok else "no"])
def comb(v): return {s: b.together(b.index(R, "A", v[s]), b.index(R, "B", v[s]), .5) for s in v if b.index(R, "B", v[s]) is not None}
c0, c1 = comb(val), comb(v2); q0, q1 = order(c0), order(c1); same = [s for s in q1 if s in c0]
both_ok = [s for s in val if "voted" in val[s] and "voted" in v2[s]]
out["turnout"] = {"covered_before": len(c0), "covered_after": len(c1), "added": sorted(set(c1) - set(c0)), "lost": sorted(set(c0) - set(c1)), "WI": [r for r in rows if r[1] == "WI"][0],
                  "WI_combined": c1.get("WI"), "WI_rank": q1.index("WI") + 1 if "WI" in c1 else None, "first": f(q1[:5], c1), "last": f(q1[-4:], c1),
                  "largest_rank_change_same_states": max(((abs(q0.index(s) - same.index(s)), s) for s in same)) if len(same) == len(q0) else "n/a",
                  "median_margin_before": sorted(moe[s]["voted"][1] for s in both_ok)[len(both_ok) // 2], "median_margin_after": round(sorted(math.hypot(moe[s]["voted"][1], old[s][1]) / 2 for s in both_ok)[len(both_ok) // 2], 1)}
with open(P("turnout_test.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow("state,code,turnout_2020,margin_2020,turnout_2024,margin_2024,pooled_test,pooled_margin,scored_now,scored_if_pooled".split(",")); w.writerows(rows)
json.dump(out, open(P("robustness_results.json"), "w"), indent=1)
print(json.dumps(out))
