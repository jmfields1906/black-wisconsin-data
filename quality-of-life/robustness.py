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
json.dump(out, open(P("robustness_results.json"), "w"), indent=1)
print(json.dumps(out))
