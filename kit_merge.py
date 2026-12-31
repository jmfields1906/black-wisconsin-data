"""Move figures from Pep's connection kit (kit/data) into the platform's own files. Run by update.py."""
import csv, json, os
import build

KIT = os.path.join(build.HERE, "kit")
SURVEY = {"Median earnings of workers": "money", "Income per person": "money", "Households receiving FoodShare/SNAP": "poverty",
          "Residents with a disability": "health", "Workers in management, business, science and arts jobs": "jobs"}
# title: detail and answer in the CDC survey, better
HEALTH = {"Adults told they have high blood pressure": ("High Blood Pressure", "Yes", "low"), "Adults told they have diabetes": ("Diabetes", "Yes", "low"),
          "Adults who currently have asthma": ("Asthma", "Yes", "low"), "Adults told they have depression": ("Depression", "Yes", "low"),
          "Adults who smoke": ("Current Smoker Status", "Yes", "low"), "Adults who skipped a doctor visit because of cost": ("Health Care Cost", "Yes", "low"),
          "Adults who had a checkup in the past year": ("Last Checkup", "Within the past year", "high")}
SALES = {"Businesses with employees": "Sales of Black-owned businesses with employees", "Businesses without employees": "Sales of Black-owned businesses without employees"}
LENT = "Home loan dollars to Black borrowers"
TITLES = set(SURVEY) | set(HEALTH) | set(SALES.values()) | {LENT} | {f"Grade {g} {s} score" for g in (4, 8) for s in ("reading", "math")}
KINDS = ("blackborn", "blackhispanic", "unspecified", "arrivals", "greencards")


def read(name):
    with open(os.path.join(KIT, "data", name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def swap(name, match, new):
    path = os.path.join(build.HERE, name)
    with open(path, encoding="utf-8-sig", newline="") as f:
        d = csv.DictReader(f)
        head, rows = d.fieldnames, [r for r in d if not match(r)]
    with open(path + ".tmp", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, head, restval="")
        w.writeheader()
        w.writerows(rows + new)
    os.replace(path + ".tmp", path)


def merge():
    places = {g["name"] for g in build.census()["places"]}
    fig, dia = [], []
    measures = read("black_wisconsin_measures.csv")
    for r in measures:
        if r["measure"] in SURVEY and r["place"] in places and r["place type"] in ("State", "County") and r["reliability"] != "not reliable":
            m = f"{int(float(r['margin of error (90%)'])):,}" if r["unit"] == "$" else r["margin of error (90%)"] + " points"
            extra = " In the past 12 months." if "SNAP" in r["measure"] else ""
            fig.append({"area": SURVEY[r["measure"]], "measure": r["measure"], "place": r["place"], "year": r["years"], "black": r["black"], "white": r["white not hispanic"],
                        "black nationwide": r["black nationwide"], "better": r["better"], "unit": r["unit"], "caution": "yes" if r["reliability"] != "ok" else "",
                        "note": f"Margin of error: ±{('$' if r['unit'] == '$' else '') + m}.{extra}" + (" A type of work, not a measure of seniority." if r["measure"].startswith("Workers in management") else ""), "source": "Census Bureau, table " + r["source"].split()[-1], "link": r["link"]})
    health = read("adult_health_survey.csv")
    for title, (detail, answer, better) in HEALTH.items():
        rows = [r for r in health if r["detail"] == detail and r["answer"] == answer and not (detail == "Asthma" and "currently" not in r["question"])]
        r = max(rows, key=lambda r: int(r["year"]))
        v, lo, hi = (float(r[k]) for k in ("black, not hispanic (%)", "low (95%)", "high (95%)"))
        rse = (hi - lo) / 3.92 / min(v, 100 - v)
        if rse <= .30:
            fig.append({"area": "health" if title.startswith(("Adults who smoke", "Adults who skipped", "Adults who had")) else "diseases", "measure": title, "place": "Wisconsin", "year": r["year"], "black": build.up(v, 1), "better": better, "unit": "%", "caution": "yes" if rse > .15 else "",
                        "note": f"Statewide phone survey of Black adults who are not Hispanic. Likely range: {lo:.0f}% to {hi:.0f}%.", "source": "CDC, Behavioral Risk Factor Surveillance System", "link": r["link"]})
    tests = {(r["subject"], r["grade"], r["year"], r["place"], r["group"]): r for r in read("school_reading_math.csv")}
    for s, name in (("reading", "reading"), ("mathematics", "math")):
        for g in ("4", "8"):
            t = lambda y, race="Black", p="Wisconsin": tests.get((s, g, y, p, race), {}).get("average score")
            years = sorted(k[2] for k in tests if k[:2] == (s, g) and k[3] == "Wisconsin" and k[4] == "Black")
            y, y0 = years[-1], [x for x in years if int(x) <= int(years[-1]) - 5][-1]
            n = lambda x: round(float(x)) if x else ""
            fig.append({"area": "education", "measure": f"Grade {g} {name} score", "place": "Wisconsin", "year": y, "black": n(t(y)), "black before": n(t(y0)), "before year": y0, "hispanic": n(t(y, "Hispanic")),
                        "white": n(t(y, "White")), "black nationwide": n(t(y, "Black", "Nation (public schools)")), "better": "high",
                        "note": "Average score from 0 to 500 on the national test, not a percentage. A sample of students, so small changes may be chance.", "source": "Nation's Report Card", "link": "https://www.nationsreportcard.gov/"})
    biz, industry = read("black_owned_businesses.csv"), {}
    for r in biz:
        if r["place"] != "Wisconsin" or r["owner sex"] != "Total":
            continue
        emp = r["type"] == "Businesses with employees"
        if r["industry"] == "Total for all sectors":
            fig.append({"area": "business", "measure": SALES[r["type"]], "place": "Wisconsin", "year": r["year"], "black": round(int(r["sales ($1,000)"]) / 1000), "better": "high", "unit": "$M", "caution": "yes" if emp else "",
                        "note": "A few large firms can move this total. We have not confirmed its margin of error." if emp else "One-person firms and similar.", "source": "Census Bureau, business owner statistics", "link": r["link"]})
        else:
            rse = float(r["relative standard error of businesses (%)"] or 0)
            if rse <= 30:
                industry.setdefault(r["industry"], {})["e" if emp else "n"] = [int(r["businesses"]), rse > 15]
    loans = read("home_loans.csv")
    state = sorted((r for r in loans if r["place"] == "Wisconsin"), key=lambda r: int(r["year"]))
    for r in [state[-1]] + [r for r in loans if r["place type"] == "County" and r["reliability"] != "not reliable"]:
        first = next((x for x in state if int(x["year"]) == int(r["year"]) - 5), None) if r["place"] == "Wisconsin" else None
        n = lambda x: round(float(x["black dollars loaned"]) / 1e6, 1)
        fig.append({"area": "money", "measure": LENT, "place": r["place"], "year": r["year"], "black": n(r), "black before": n(first) if first else "", "before year": first["year"] if first else "", "better": "high", "unit": "$M",
                    "caution": "yes" if r["reliability"] != "ok" else "", "note": f"{int(r['black loans made']):,} loans of all types, including refinancing. Not adjusted for inflation.", "source": "Federal home loan data (HMDA)", "link": r["link"]})
    who = "Black alone or with another race"
    people = [r for r in read("diaspora_black_by_birthplace.csv") if r["who is counted"] == who]
    row = lambda k, g, y, n, m, c, s, u: {"measure": k, "group": g, "place": "Wisconsin", "year": y, "count": n, "margin of error": m, "caution": c, "source": s, "link": u}
    rec = "Census Bureau, survey person records"
    for r in people:
        k = {"Birth region": "blackborn", "Birth country": "blackborn", "Hispanic origin detail": "blackhispanic", "Hispanic origin": "blackhispanic"}.get(r["grouped by"])
        if k and r["reliability"] != "not reliable" and r["group"] != "Not Hispanic or Latino":
            g = {"Hispanic or Latino, any origin": "All Black Hispanic residents", "All Other Spanish/Hispanic/Latino": "Other Hispanic origin", "Born in the U.S. or to U.S. parents abroad": "Born in the U.S. or to U.S. parents abroad"}.get(r["group"], r["group"])
            dia.append(row(k, g, r["years"], r["value"], r["margin of error (90%)"], "yes" if r["reliability"] != "ok" else "", rec, r["link"]))
    for r in read("diaspora_census_survey.csv"):
        if r["place"] == "Wisconsin" and r["group"].endswith("not specified") and r["how counted"].startswith("Black alone, one"):
            dia.append(row("unspecified", "Black residents with no specific group listed", r["years"], r["people"], r["margin of error (90%)"], "", "Census Bureau, table B02023", r["link"]))
    for r in read("refugee_arrivals.csv"):
        if r["region"] in ("Africa", "Caribbean"):
            dia.append(row("arrivals", r["nationality"].replace("Dem. Rep. Congo", "Democratic Republic of Congo"), r["fiscal year"], r["people"], "", "", "State Department, refugee arrivals", r["link"]))
    for r in read("green_cards.csv"):
        g, n = r["country or region of birth"], int(r["people (rounded to 10)"])
        if g != "Total" and n >= 10:
            dia.append(row("greencards", g + (" (all countries)" if g in ("Africa", "Caribbean") else ""), r["fiscal year"], n, "", "", "Homeland Security, green cards", r["link"]))
    any_ = next(r for r in measures if r["measure"] == "Black residents (alone or with another race)" and r["place"] == "Wisconsin")
    cond = {}
    for r in people:
        if r["grouped by"] == "Conditions by birth region" and r["group"] in ("Born in Africa", "Born in the Caribbean", "Born in the U.S. or to U.S. parents abroad") and not r["measure"].startswith("U.S. citizens") and r["reliability"] != "not reliable":
            cond.setdefault(r["measure"], {})[r["group"]] = [float(r["value"]), float(r["margin of error (90%)"]), r["reliability"] != "ok"]
    out = {"any": int(any_["black"]), "anyYear": any_["years"], "anyLink": any_["link"],
           "industry": sorted(([k, v.get("n"), v.get("e")] for k, v in industry.items()), key=lambda x: -((x[1] or [0])[0])), "industryYear": biz[0]["year"], "industryLink": "https://www.census.gov/programs-surveys/abs.html",
           "loans": [[r["year"], int(r["black applications decided"]), int(r["black loans made"]), float(r["black dollars loaned"]), float(r["black denial rate (%)"])] for r in state],
           "conditions": cond, "conditionsYear": people[0]["years"], "conditionsLink": people[0]["link"]}
    swap("figures.csv", lambda r: r["measure"] in TITLES, fig)
    swap("diaspora.csv", lambda r: r["measure"] in KINDS, dia)
    with open(os.path.join(build.HERE, "more.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    import kit_extra
    return {**kit_extra.run(), "survey": any_["years"], "sales": biz[0]["year"], "lending": state[-1]["year"], "health": max(r["year"] for r in health), "reading": max(k[2] for k in tests), "people": people[0]["years"]}


if __name__ == "__main__":
    print(merge())
