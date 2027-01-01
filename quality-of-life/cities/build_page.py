"""Builds index.html and city_scores.csv from the file the scoring code makes. Copies displayed values exactly and calculates nothing.
  python city_scores_correction_1.py score
  python build_page.py"""
import csv, hashlib, io, json, os, re, runpy, sys
RELEASE = "cities-1.0"
os.chdir(os.path.dirname(os.path.abspath(__file__)))
src = "city_scores_draft_correction_1.csv"; M = json.load(open("city_method_correction_1.json")); R = list(csv.DictReader(open(src, encoding="utf-8")))
K = list(M["measures"]); css = open("style.css", encoding="utf-8").read()
def short(r):
    n = r["name"]
    if r["cohort"] != "city": return re.sub(r" (Metro|Micro) Area$", "", n)
    a, st = n.rsplit(", ", 1)
    a = re.sub(r" (city|town|village|borough|municipality|urban county)$| (metropolitan|metro|consolidated|unified)? ?government \(balance\)$| city \(balance\)$", "", a)
    return f"{a}, {st}"
def num(k, v): return f"${round(float(v)):,}" if k == "income" else f"{float(v):.1f}%"
def mar(k, v): return f"${round(float(v)):,}" if k == "income" else f"{float(v):.1f}"
rows, out = [], []
for r in R:
    big = int(r["black_alone"]) >= M["minimum_black_alone"]
    wi = r["name"].endswith(", Wisconsin") if r["cohort"] == "city" else bool(re.search(r"\bWI\b", r["name"]))
    if r["eligible"] == "yes":
        rows.append([r["cohort"], short(r), r["geoid"], int(r["rank"]), int(r["places_sharing_rank"]), r["six_measure_score"], r["score_low"], r["score_high"], int(r["rank_low"]), int(r["rank_high"]), int(r["places_ranked"]), int(r["black_alone"]), int(wi), int(r["cutoff_inside_margin"] == "yes"),
            [[num(k, r[k]), mar(k, r[k + "_margin"]), f"{float(r[k + '_points']):.1f}"] for k in K], r["price_area"]])
    elif big or (wi and int(r["black_alone"]) >= 5000):
        why = []
        for x in r["withholding_reasons"].split("; "):
            k, _, t = x.partition(": "); nm = {"income": "income", "poverty": "poverty", "employment": "jobs", "homeowners": "homeownership", "bachelors": "bachelor's degree", "uninsured": "health insurance"}.get(k)
            why.append("Fewer than 10,000 Black-alone residents." if x.startswith("fewer") else "No approved price rule for a place that crosses metro or state lines." if "no approved rule" in t else "No federal price level is published for this area." if "price level" in t else
                f"The {nm} figure is not precise enough to score." if "over 25" in t and "fallback" not in t or "band" in t else "The jobs figure's margin could not be settled, so it is held back as a precaution." if "fallback" in t else sys.exit(x))
        out.append([r["cohort"], short(r), r["geoid"], int(r["black_alone"]), int(wi), " ".join(dict.fromkeys(why))])
names = [(r[0], r[1]) for r in rows + out]; assert len(set(names)) == len(names), "two places would show the same name"
order = {"city": 0, "metro": 1, "micro": 2}; rows.sort(key=lambda r: (order[r[0]], r[3], r[1])); out.sort(key=lambda r: (order[r[0]], r[1]))
D = {"rows": rows, "out": out, "measures": [[M["measures"][k]["name"], M["measures"][k]["who"]] for k in K]}
W = [("Money", "one third", "Income, poverty and jobs count one ninth each"), ("Home and school", "one third", "Homeownership and bachelor's degrees count one sixth each"), ("Health", "one third", "Health insurance is the only health measure, so it counts the full third")]
SRC = [("Median household income", "B19013B"), ("Poverty", "B17001B"), ("People 16 to 64 with a job", "C23002B"), ("Homeownership", "B25003B"), ("Bachelor's degree or higher", "C15002B"), ("No health insurance", "C27001B"), ("Black-alone population", "B02001")]
# The download: places with 10,000 or more Black-alone residents. Places that are not ranked carry their reason and no figures.
keep = ["geoid", "name", "cohort", "black_alone", "black_alone_margin", "black_alone_or_combination", "cutoff_inside_margin", "eligible", "withholding_reasons", "six_measure_score", "score_low", "score_high", "rank", "places_sharing_rank", "rank_low", "rank_high", "places_ranked",
        "price_level", "price_area", "price_basis", "income_unadjusted", "income_unadjusted_margin"] + [f"{k}{x}" for k in K for x in ("", "_margin", "_margin_points", "_points")] + ["measure_years", "price_year", "method_version"]
o = io.StringIO(); w = csv.writer(o); w.writerow(["ranked" if c == "eligible" else "reason_not_ranked" if c == "withholding_reasons" else c for c in keep])
first = keep.index("price_level"); last = keep.index("measure_years")
for r in R:
    if int(r["black_alone"]) >= M["minimum_black_alone"]: w.writerow([("NOT AVAILABLE" if r["eligible"] != "yes" and first <= i < last else r[c]) for i, c in enumerate(keep)])
pub = o.getvalue().encode("utf-8"); open("city_scores.csv", "wb").write(pub)
runpy.run_path("sensitivity_weights.py"); X = json.load(open("sensitivity_weights.json")); label = {r["name"]: short(r) for r in R}
trim = lambda L: {"first": label[L["first_in_release"]], **{t: {"typical_move": L[t]["typical_move"], "largest_move": L[t]["largest_move"], "first": [label[x] for x in L[t]["first_place"]]} for t in ("equal", "no_uninsured")}}
weights = json.dumps({"lists": {c: trim(L) for c, L in X["lists"].items()}, "places": X["places"]}, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
page = open("page_template.html", encoding="utf-8").read()
raw = open(src, "rb").read(); assert raw.endswith(b"\r\n"); h = lambda x: hashlib.sha256(x).hexdigest(); data = json.dumps(D, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/").encode("utf-8")
for a, b in {"/*STYLE*/": css, "/*DATA*/": data.decode("utf-8"), "/*WEIGHTS*/": weights, "{{VERSION}}": M["version"], "{{SHA}}": h(raw), "{{FBYTES}}": f"{len(raw):,}", "{{PSHA}}": h(pub), "{{PBYTES}}": f"{len(pub):,}", "{{DSHA}}": h(data), "{{DBYTES}}": f"{len(data):,}",
    "{{WEIGHTS}}": "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in W),
    "{{SOURCES}}": "".join(f'<tr><td>{a}</td><td>Census Bureau, American Community Survey, 2020-2024</td><td><a href="https://data.census.gov/table/ACSDT5Y2024.{t}">Table {t}</a></td></tr>' for a, t in SRC)}.items():
    assert a in page, a; page = page.replace(a, b)
assert "{{" not in page; open("index.html", "w", encoding="utf-8", newline="").write(page)

# ---- the method page ----
NAME = {"city": "Cities and towns", "metro": "Metro areas", "micro": "Micropolitan areas"}; big = [r for r in R if int(r["black_alone"]) >= M["minimum_black_alone"]]
coh = "".join(f"<tr><td>{NAME[c]}</td><td>{len(g)}</td><td>{sum(r['eligible'] == 'yes' for r in g)}</td><td>{sum(r['eligible'] != 'yes' for r in g)}</td></tr>" for c in NAME for g in [[r for r in big if r["cohort"] == c]])
unit = lambda k, v: f"${v:,}" if k == "income" else f"{v}%"
share = {"1/9": "one ninth", "1/6": "one sixth", "1/3": "one third"}
marks = "".join(f"<tr><td>{m['part']}</td><td>{m['name']}</td><td>{unit(k, m['zero'])}</td><td>{unit(k, m['hundred'])}</td><td>{share[M['effective_weights'][k]]}</td></tr>" for k, m in M["measures"].items())
num2 = lambda v: f"{v:g}"
sens = ""
for c, L in X["lists"].items():
    sens += f'<h3>{NAME[c]} ({L["places"]})</h3><div class="scroll"><table class="src"><thead><tr><th scope="col">Change in weights</th><th scope="col">Typical move</th><th scope="col">Largest move</th><th scope="col">Top 10 that stay</th><th scope="col">First place</th></tr></thead><tbody>' + "".join(f"<tr><td>{t['name']}</td><td>{num2(L[t['id']]['typical_move'])}</td><td>{L[t['id']]['largest_move']}</td><td>{L[t['id']]['top_10_kept']}</td><td>{' and '.join(label[x] for x in L[t['id']]['first_place'])}</td></tr>" for t in X["tests"][1:]) + "</tbody></table></div>"
S0 = json.load(open("city_manifest_correction_1.json")); fp = lambda f: h(open(f, "rb").read())
files = "".join(f'<tr><td><code>{f}</code></td><td class="hash">{fp(f)}</td></tr>' for f in ("index.html", "city_scores.csv", "city_method_correction_1.json", "city_manifest_correction_1.json", "city_scores_correction_1.py", "sensitivity_weights.json"))
meth = open("methodology_template.html", encoding="utf-8").read()
for a, c in {"/*STYLE*/": css, "{{VERSION}}": M["version"], "{{RELEASE}}": RELEASE, "{{COHORTS}}": coh, "{{MARKS}}": marks, "{{SENS}}": sens, "{{NSRC}}": str(len(S0["sources"])), "{{FILES}}": files}.items():
    assert a in meth, a; meth = meth.replace(a, c)
assert "{{" not in meth; os.makedirs("methodology", exist_ok=True); open("methodology/index.html", "w", encoding="utf-8", newline="").write(meth)

# ---- the manifest ----
out_files = ["index.html", "methodology/index.html", "city_scores.csv"] + ["cutoff/" + f for f in ("reproduce_cutoff.py", "cells.csv", "employment-margin-test.csv", "source_manifest.json", "employment_margin_rule.py", "city_coverage_audit.py")]
kept = ["README.md", "cutoff/README.md", "build_page.py", "city_manifest_correction_1.json", "city_method_correction_1.json", "city_scores_correction_1.py", "methodology_template.html", "page_template.html", "sensitivity_extended.py", "sensitivity_extended_results.txt", "sensitivity_weights.json", "sensitivity_weights.py", "style.css", "verify_fingerprints.py"]
info = lambda f: {"sha256": fp(f), "bytes": os.path.getsize(f)}
json.dump({"release": RELEASE, "method_version": M["version"], "scores_calculated": "2027-01-01", "method_recorded_at_utc": S0["frozen_at_utc"], "decisions": {"CM-1": "Jobs margin, January 1, 2027, in methodology/index.html#margin-decision"}, "python": "3.12", "numpy_for_extended_tests": "2.5.3", "seed": M["uncertainty"]["seed"], "draws": M["uncertainty"]["draws"],
    "correction_1": {"date": "2027-01-01", "rule": "Cells with a zero count add only their single largest margin, for every measure.", "displayed_changes": ["Bartlett city, Tennessee: lower score bound 80.3 to 80.4", "Ozark, AL Micro Area: health insurance margin 2.2 to 2.1 points"], "scores_ranks_or_eligibility_changed": 0},
    "trial_disclosure": {"trial_seen_before_final_rules": True, "trial_population": "Black alone or in combination", "release_places_in_trial": 685, "of_release_places": 750, "identical_scores": 685, "marks_and_weights_from": "State rules", "final_black_alone_choice": "After the trial. It changed coverage.", "source_of_trial_counts": "The research tool's own check of its trial file. The release code author has not seen that file.", "trial_tool_recommended_coverage_rules": True, "release_code_author_saw_city_scores_before_first_recorded_rules": False, "first_recorded_at_utc": "2027-01-01T19:42:50+00:00", "correction_1_written_after_scores_were_seen": True, "where": "methodology/index.html#trial"},
    "records": {"ranked": len(rows), "not_ranked": len(big) - len(rows)}, "data_inside_index_html": {"block": "the bytes between the tags of the block marked id=data", "sha256": h(data), "bytes": len(data)}, "full_scoring_output": {"file": src, "sha256": h(raw), "bytes": len(raw), "geoids": len(R), "note": "Made by the scoring code. Not on the public site, because it also lists figures for places that are not ranked."},
    "published_files": {f: info(f) for f in out_files}, "supporting_files": {f: info(f) for f in kept}, "sources": S0["sources"],
    "jobs_margin_limit": {"value": 21.49172027276991, "rebuild": "python cutoff/reproduce_cutoff.py", "raw_replies_with_published_margins": "Not saved and not included. See cutoff/source_manifest.json."},
    "rebuild": ["python city_scores_correction_1.py score", "python build_page.py", "python verify_fingerprints.py index.html city_scores.csv"]}, open("release_manifest.json", "w"), indent=1)
open("release.sha256", "w").write("".join(f"{fp(f)}  {f}\n" for f in out_files))
print(len(rows), "ranked,", len(big) - len(rows), "not ranked")
