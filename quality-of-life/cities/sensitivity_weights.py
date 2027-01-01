"""How much do ranks depend on the weights? Writes sensitivity_weights.json from city_scores.csv. Changes no score.
Standard Python only.   python sensitivity_weights.py"""
import csv, json, os, statistics as st
os.chdir(os.path.dirname(os.path.abspath(__file__)))
M = json.load(open("city_method_correction_1.json"))["measures"]; K = list(M)
R = [r for r in csv.DictReader(open("city_scores.csv", encoding="utf-8")) if r["ranked"] == "yes"]
PARTS = [["income", "poverty", "employment"], ["homeowners", "bachelors"], ["uninsured"]]
def parts(leave=None, shares=(1 / 3, 1 / 3, 1 / 3)):
    w = dict.fromkeys(K, 0.0); P = [[k for k in p if k != leave] for p in PARTS]; total = sum(s for s, p in zip(shares, P) if p)
    for s, p in zip(shares, P):
        for k in p: w[k] = s / total / len(p)
    return w
TESTS = [("release", "Weights used in this release", parts()), ("equal", "All six measures count the same", dict.fromkeys(K, 1 / 6)), ("half", "Health insurance counts half as much", parts(shares=(5 / 12, 5 / 12, 1 / 6)))] + [
    (f"no_{k}", "Without " + n, parts(k)) for k, n in (("uninsured", "health insurance"), ("bachelors", "bachelor's degrees"), ("homeowners", "homeownership"), ("poverty", "poverty"), ("income", "income"), ("employment", "jobs"))]
def score(r, w): return float(f"{sum(w[k] * max(0.0, min(100.0, 100 * (float(r[k]) - M[k]['zero']) / (M[k]['hundred'] - M[k]['zero']))) for k in K):.1f}")
out = {"note": "Ranks use displayed scores and shared ties, the same as the release. A typical move is the median.", "tests": [{"id": i, "name": n, "weights": {k: round(v, 6) for k, v in w.items()}} for i, n, w in TESTS], "lists": {}, "places": {}}
for c in ("city", "metro", "micro"):
    G = [r for r in R if r["cohort"] == c]; ranks = {}
    for i, _, w in TESTS:
        s = [score(r, w) for r in G]; ranks[i] = [1 + sum(y > x for y in s) for x in s]
    assert ranks["release"] == [int(r["rank"]) for r in G], "the release ranks were not reproduced"
    first = next(r["name"] for r in G if r["rank"] == "1"); L = {"places": len(G), "first_in_release": first}
    for i, _, _ in TESTS[1:]:
        m = [abs(a - b) for a, b in zip(ranks[i], ranks["release"])]
        L[i] = {"typical_move": st.median(m), "largest_move": max(m), "first_place": [r["name"] for r, x in zip(G, ranks[i]) if x == 1], "top_10_kept": sum(a <= 10 and b <= 10 for a, b in zip(ranks[i], ranks["release"]))}
    out["lists"][c] = L
    for n, r in enumerate(G): out["places"][r["geoid"]] = [ranks["equal"][n], ranks["no_uninsured"][n]]
json.dump(out, open("sensitivity_weights.json", "w"), indent=1); print(json.dumps(out["lists"], indent=0))
