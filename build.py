"""The Fields Institute data project: turns the data files in this folder into one page, index.html.

Run:  python build.py          (add --no-open to skip opening it)
To refresh the numbers from their sources first, run update.py. Needs only Python 3.8 or newer.
"""
import csv, datetime, html, json, math, os, sys, webbrowser, re
from decimal import Decimal, ROUND_HALF_UP

# Change the platform name here. It appears everywhere on the page.
NAME = "Black Wisconsin Data Project"
SPONSOR = "The Fields Institute for Equity, Literacy, and Economic Power"
SITE = "https://www.fieldsinstitute.org/"
HERE = os.path.dirname(os.path.abspath(__file__))
FEATURED = ["079", "025", "101", "059"]  # Milwaukee, Dane, Racine, Kenosha

# Sections, in menu order. "blurb" appears on the front page.
TOPICS = [
    # "parts" makes an overview page out of other sections. Its figures live in those sections, not here.
    {"id": "economy", "t": "Economy", "blurb": "Income, jobs, businesses and lending in one place", "lead": "Black share of all private-sector jobs",
     "parts": ["money", "jobs", "business", "poverty", "housing", "technology", "biohealth"], "skip": ["nobroadband"], "table": ["income", "unemployed", "poverty", "own", "denial"]},
    {"id": "housing", "t": "Housing", "blurb": "Owning a home", "lead": "own"},
    {"id": "homelessness", "t": "Homelessness", "blurb": "People without a home", "lead": "Black residents, not Hispanic, counted as homeless on one night"},
    {"id": "poverty", "t": "Poverty", "blurb": "Families and children below the poverty line", "lead": "poverty"},
    {"id": "education", "t": "Education", "blurb": "From third-grade reading to college", "lead": "bachelors"},
    {"id": "families", "t": "Families", "blurb": "Parents, couples and children"},
    {"id": "childcare", "t": "Childcare", "blurb": "What care costs and where to get help", "lead": "Black share of children getting federal childcare aid"},
    {"id": "babies", "t": "Mothers and Babies", "blurb": "Births and infant deaths", "lead": "Infant deaths per 1,000 live births"},
    {"id": "health", "t": "Health", "blurb": "Coverage, care and life expectancy", "lead": "uninsured"},
    {"id": "diseases", "t": "Diseases", "blurb": "Heart disease, cancer, diabetes, HIV and more", "lead": "Adults told they have high blood pressure"},
    {"id": "safety", "t": "Injury and Safety", "blurb": "Overdoses, gun deaths, homicide and crashes"},
    {"id": "trials", "t": "Clinical Trials", "blurb": "Finding and joining health studies", "lead": "Black share of people in Wisconsin-only studies"},
    {"id": "biohealth", "t": "Bio Health", "blurb": "Who works in Wisconsin's biohealth industry", "lead": "Black share of biohealth-industry jobs"},
    {"id": "technology", "t": "Technology", "blurb": "Internet at home and jobs in tech", "lead": "nobroadband"},
    {"id": "jobs", "t": "Jobs and Careers", "blurb": "Work, professions and unemployment", "lead": "unemployed"},
    {"id": "money", "t": "Income and Lending", "blurb": "Household income and home loans", "lead": "income"},
    {"id": "business", "t": "Business", "blurb": "Black-owned businesses", "lead": "Black-owned businesses with employees"},
    {"id": "diaspora", "t": "Black Diaspora", "blurb": "African, Caribbean and Afro-Latino communities"},
    {"id": "faith", "t": "Faith", "blurb": "Religion among Black adults", "note": "No survey we found reports the religion of Black Wisconsin residents. Here are national figures on Black adults."},
    {"id": "lgbtq", "t": "LGBTQ+", "blurb": "Sexual orientation and gender identity", "note": "These estimates come from surveys of a small number of people, so use the ranges. The Census surveyed too few Black same-sex couples to give a reliable count."},
    {"id": "incarceration", "t": "Incarceration", "blurb": "State prisons and coming home"},
]

# Census and home loan measures kept in census.json. "table" is the Census table each figure comes from.
MEASURES = [
    {"id": "own", "area": "housing", "t": "Homeownership rate", "table": "B25003B", "better": "high", "goal": "more Black households owning a home", "of": "households"},
    {"id": "poverty", "area": "poverty", "t": "Poverty rate", "table": "B17001B", "better": "low", "goal": "fewer Black residents in poverty", "of": "residents"},
    {"id": "childpov", "area": "poverty", "t": "Child poverty rate", "table": "B17020B", "better": "low", "goal": "fewer Black children in poverty", "of": "children"},
    {"id": "bachelors", "area": "education", "t": "Adults with a bachelor's degree or higher", "table": "C15002B", "better": "high", "goal": "more Black adults with a bachelor's degree", "of": "adults"},
    {"id": "nodiploma", "area": "education", "t": "Adults without a high school diploma", "table": "C15002B", "better": "low", "goal": "more Black adults with a diploma or equivalent", "of": "adults"},
    {"id": "uninsured", "area": "health", "t": "Without health insurance", "table": "C27001B", "better": "low", "goal": "more Black residents with health insurance", "of": "residents"},
    {"id": "nobroadband", "area": "technology", "t": "Homes without broadband internet", "table": "B28009B", "better": "low", "goal": "more Black households with broadband", "of": "households"},
    {"id": "unemployed", "area": "jobs", "t": "Unemployment rate", "table": "C23002B", "better": "low", "goal": "more Black workers employed", "of": "workers"},
    {"id": "income", "area": "money", "t": "Median household income", "table": "B19013B", "better": "high"},
    {"id": "denial", "area": "money", "t": "Home loan applications denied", "better": "low"},
]


class Problem(Exception):
    pass


def up(x, digits):
    """Round once, with halves going up, the way the publishers do. Pass the full number, never one already rounded."""
    return float(Decimal(repr(x)).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP))


def grade(v, moe, floor=None):
    # A margin of zero means the Census Bureau could not measure one, such as when all 3 households counted own their home.
    if not v or not moe or moe < 0 or (floor or v) <= 0:
        return {"v": v or 0, "m": moe or 0, "q": "low"}
    cv = moe / 1.645 / (floor or v)
    return {"v": v, "m": moe, "q": "ok" if cv <= .15 else "care" if cv <= .30 else "low"}


def census():
    with open(os.path.join(HERE, "census.json"), encoding="utf-8") as f:
        return json.load(f)


def sheet(name):
    """Rows from a CSV file that people edit in Excel, with plain errors when something is off."""
    with open(os.path.join(HERE, name), "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", "replace")
    out = []
    for i, r in enumerate(csv.DictReader(text.splitlines()), 2):
        r = {(k or "").strip().lower(): v.strip() if isinstance(v, str) else "" for k, v in r.items()}
        if not any(r.values()):
            continue
        if not r.get("link", "").startswith(("https://", "http://")):
            raise Problem(f"{name}, row {i}: the link must start with https://")
        r["row"] = i
        out.append(r)
    return out


def resources():
    out = sheet("resources.csv")
    for r in out:
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
            try:
                r["checked"] = datetime.datetime.strptime(r.get("checked", ""), fmt).strftime("%Y-%m-%d")
                break
            except ValueError:
                pass
        else:
            raise Problem(f"resources.csv, row {r['row']}: 'checked' must be a date such as 12/31/2026.")
    return out


def colleges():
    out = []
    for r in sheet("colleges.csv"):
        try:
            out.append({"n": r["college"], "b": int(r["black students"].replace(",", "")), "all": int(r["all students"].replace(",", "")), "year": r["year"], "src": r["source"], "u": r["link"]})
        except (KeyError, ValueError):
            raise Problem(f"colleges.csv, row {r['row']}: student counts must be plain numbers.")
    return out


def figures(places):
    """Numbers copied by hand from sites that have no automatic download. Place is Wisconsin or a county name."""
    ids = {g["name"].lower(): g["id"] for g in places}
    out = []
    for r in sheet("figures.csv"):
        where = "figures.csv, row %d: " % r["row"]
        place = "state" if r.get("place", "").lower() == "wisconsin" else ids.get(r.get("place", "").lower())
        if not place:
            raise Problem(where + "'place' must be Wisconsin or a county name such as Dane County.")
        if r.get("area") not in [t["id"] for t in TOPICS if "parts" not in t]:
            raise Problem(where + "'area' must be one of: " + ", ".join(t["id"] for t in TOPICS if "parts" not in t))
        if not r.get("measure") or not r.get("source") or not r.get("year"):
            raise Problem(where + "'measure', 'year' and 'source' cannot be blank.")
        def num(col, need=False):
            x = r.get(col, "").replace(",", "")
            if not x and not need:
                return None
            try:
                return float(x)
            except ValueError:
                raise Problem(where + f"'{col}' must be a plain number.")
        out.append({"area": r["area"], "t": r["measure"], "place": place, "year": r["year"], "better": r.get("better", ""), "b": num("black", True),
                    "pb": num("black before"), "pyear": r.get("before year", ""), "all": num("everyone"), "h": num("hispanic"), "a": num("asian"),
                    "w": num("white"), "us": num("black nationwide"), "q": "care" if r.get("caution", "").lower() in ("yes", "y", "x") else "ok",
                    "unit": r.get("unit", ""), "note": r.get("note", ""), "src": r["source"], "u": r["link"]})
    extra = more_sources({(x["t"], x["place"]) for x in out})
    for x in out:
        if (x["t"], x["place"]) in extra:
            x["also"] = extra[x["t"], x["place"]]
    return out


def more_sources(found):
    """Second links for figures that take a number from more than one report. Kept apart so the updaters cannot drop them."""
    out = {}
    for r in sheet("more_sources.csv"):
        k = (r["measure"], "state" if r["place"].lower() == "wisconsin" else r["place"])
        if k not in found:
            raise Problem(f"more_sources.csv, row {r['row']}: no figure has this measure and place.")
        out.setdefault(k, []).append({"w": r["what it covers"], "t": r["source"], "u": r["link"]})
    return out


def diaspora():
    out = []
    for r in sheet("diaspora.csv"):
        try:
            out.append({"k": r["measure"], "g": r["group"], "p": r["place"], "y": r["year"], "n": int(r["count"].replace(",", "")), "m": int(r["margin of error"] or 0) or None,
                        "c": r["caution"].lower() == "yes", "s": r["source"], "u": r["link"]})
        except (KeyError, ValueError):
            raise Problem(f"diaspora.csv, row {r['row']}: counts must be plain numbers.")
    return out


def tables():
    """Short lists such as causes of death, from tables.csv."""
    out = {}
    for r in sheet("tables.csv"):
        try:
            out.setdefault(r["table"], []).append({"t": r["label"], "v": float(r["value"].replace(",", "")), "y": r["year"], "s": r["source"], "u": r["link"]})
        except (KeyError, ValueError):
            raise Problem(f"tables.csv, row {r['row']}: 'value' must be a plain number.")
    return out


def library():
    """The searchable list of outside sources, from Pep's inventory. Links that moved or could not be confirmed are left out."""
    out = []
    for r in sheet(os.path.join("kit", "sources.csv")):
        if r["status"].startswith(("Confirmed", "Partly")):
            api = r["api_or_data_link"] if r["connection_type"].startswith(("API", "Bulk", "Published")) else ""
            out.append({"n": r["name"], "p": r["publisher"], "t": r["topic"], "w": r["what_it_has"], "u": r["link"], "k": r["connection_type"], "a": api, "c": r["checked"], "b": r["black_coverage"][:1]})
    seen = {re.sub(r"^https?://(www\.)?", "", x["u"]).rstrip("/").lower() for x in out}
    for r in sheet(os.path.join("kit", "sources_alfred.csv")):
        if re.sub(r"^https?://(www\.)?", "", r["link"]).rstrip("/").lower() not in seen:
            out.append({"n": r["name"], "p": "", "t": r["topic"], "w": r["what"], "u": r["link"], "k": r["how"], "a": "", "c": r["checked"], "b": "9"})
    return sorted(out, key=lambda x: (x["b"], x["n"]))


def more():
    with open(os.path.join(HERE, "more.json"), encoding="utf-8") as f:
        return json.load(f)


def lists():
    with open(os.path.join(HERE, "lists.json"), encoding="utf-8") as f:
        d = json.load(f)
    return {"sections": d["sections"], "infant": d["infantDeaths"]}


def trials():
    with open(os.path.join(HERE, "trials.json"), encoding="utf-8") as f:
        return json.load(f)


def people():
    with open(os.path.join(HERE, "people.json"), encoding="utf-8") as f:
        return json.load(f)


def newest():
    """The newest one-year Census survey figures and the population estimate, from newest.json."""
    with open(os.path.join(HERE, "newest.json"), encoding="utf-8") as f:
        d = json.load(f)
    rows = []
    for m in d["measures"]:
        if len(m["cells"]) != len(d["places"]):
            raise Problem(f"newest.json: {m['title']} needs one entry for each place.")
        cells = [grade(*c["value"], min(c["value"][0], 100 - c["value"][0]) if m["unit"] == "%" else None) for c in m["cells"]]
        geo = "_".join(x["g"] for x in d["places"])
        rows.append({"t": m["title"], "unit": m["unit"], "who": m["who"], "table": m["table"], "u": f"https://data.census.gov/table/ACSDT1Y{d['year']}.{m['table']}?g={geo}", "c": cells})
    return {"pop": d["population"], "year": d["year"], "places": [[x["name"], x["kind"]] for x in d["places"]], "rows": rows,
            "sources": [s for s in sheet("sources.csv") if s["sections"] == "home page"]}  # kept apart: other programs read the main list by its order


def write(data):
    data["resources"] = resources()
    data["colleges"] = colleges()
    data.update(tables=tables(), library=library(), more=more(), people=people(), trials=trials(), lists=lists())
    data["meta"].update(name=NAME, sponsor=SPONSOR, site=SITE)
    data["meta"]["built"] = datetime.date.today().strftime("%B %d, %Y").replace(" 0", " ")
    with open(os.path.join(HERE, "template.html"), encoding="utf-8") as f:
        page = f.read()
    a, rest = page.split("/*NEWEST*/", 1)
    page = a + json.dumps(newest()).replace("</", "<\\/") + rest.split("/*ENDNEWEST*/", 1)[1]
    head, rest = page.split("/*DATA*/", 1)
    tail = rest.split("/*END*/", 1)[1]
    out = os.path.join(HERE, "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(head + json.dumps(data).replace("</", "<\\/") + tail)
    return out


QUALITY = os.path.join(HERE, "quality-of-life")
SHARED = {"income": "income", "poverty": "poverty", "employment": "jobs", "homeowners": "homeownership", "bachelors": "bachelor's degrees", "life": "life expectancy", "infant": "infant deaths", "uninsured": "health insurance"}
EU_CAREFUL = ("Luxembourg", "Sweden")  # the EU agency asks readers to take these two with caution


def quality_rows(*name):
    with open(os.path.join(QUALITY, *name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def quality():
    """Figures for the Black Quality of Life Explorer. World averages are left out: they are not about Black residents."""
    load = lambda n: json.load(open(os.path.join(QUALITY, n), encoding="utf-8"))
    all_rules, P = load("rules.json"), load("places.json")
    rules = all_rules["inputs"]
    rows, by, key = quality_rows("state_inputs.csv"), {}, {r["name"]: k for k, r in rules.items()}
    for r in rows:
        by.setdefault(r["code"], {})[key[r["measure"]]] = r
    first = next(iter(by.values()))
    src = lambda k, u: "CDC linked birth and infant death records" if "wonder.cdc" in u else "County Health Rankings" if "countyhealth" in u else "Bureau of Justice Statistics" if "bjs.ojp" in u else "Census Bureau, 2024; Census Bureau, 2020" if "; " in u else "Census Bureau" + (f", table {u.rsplit('.', 1)[1]}" if "data.census" in u else "")
    note = {"prison": "Not comparable for Alaska, Connecticut, Delaware, D.C., Hawaii, Rhode Island and Vermont", "voted": "Some states have no reliable figure for both elections", "infant": "New source since January 2027. Do not compare with the figure shown here before"}
    n = lambda x: None if x in ("NOT AVAILABLE", "none published") else float(x)
    whole = lambda x: None if x is None else int(x) if x == int(x) and x >= 1000 else x
    places = []
    scores = {r["code"]: r for r in quality_rows("state_scores.csv")}
    for p in P["us"]["places"]:
        s, m = scores[p["code"]], {}
        for k in rules:
            r, q = by[p["code"]][k], p["measures"].get(k)
            m[k] = [whole(n(r["value"])), whole(n(r["margin_of_error_90"])), q and q["points"], "" if q else r["note"], q and q["margin"]]
        t = lambda *c: [n(s[x]) for x in c]
        places.append({"name": p["name"], "code": p["code"], "black": p["black_residents"], "note": p["note"], "n": int(s["inputs_scored"]), "m": m,
                       "a": t("index_a_material", "a_low", "a_high"), "c": t("combined_50_50", "combined_low", "combined_high"),
                       "s": n(s["same_measures_score"]), "sr": [n(s["same_measures_low"]), n(s["same_measures_high"])], "sw": n(s["same_measures_white_residents"]), "sg": n(s["same_measures_gap"])})
    eu = quality_rows("data", "fra_black_residents_2022.csv")
    names = {p["code"]: p["name"] for p in P["world"]["places"]}
    return {"retrieved": datetime.date.fromisoformat(P["retrieved"]).strftime("%B %d, %Y").replace(" 0", " "),
            "measures": [{"k": k, "name": r["name"], "unit": r["unit"], "part": r["part"], "index": r["index"], "zero": r["zero"], "hundred": r["hundred"], "note": note.get(k, ""),
                          "who": first[k]["population"], "when": first[k]["period"], "u": first[k]["link"], "src": src(k, first[k]["link"])} for k, r in rules.items()],
            "wiPlace": [int(x) for x in re.match(r"(\d+) to (\d+) of", scores["WI"]["same_measures_likely_place"]).groups()], "runs": all_rules["simulations"], "seed": all_rules["seed"], "shared": ", ".join(SHARED[k] for k in next(iter(scores.values()))["same_measures_used"].split("; ")), "places": places, "euLink": "https://fra.europa.eu/en/publication/2023/being-black-eu",
            "eu": sorted(([names[r["code"]], float(r["percent"]) if float(r["percent"]) % 1 else int(float(r["percent"])), names[r["code"]] in EU_CAREFUL] for r in eu), key=lambda x: (x[1], x[0]))}


RELEASE = "2027-01-01-amendment-3.json"  # the newest release that can be rebuilt exactly, in quality-of-life/replay
HOW = {  # how each Explorer figure is made, for the methodology page
    "income": "Median household income and its margin, divided by the state's {price} price level (all items, U.S. = 100), times 100. {bea}",
    "poverty": "People below the poverty level ÷ everyone whose poverty status is known.",
    "employment": "People age 16 to 64 who are employed or in the armed forces ÷ all people age 16 to 64. Men and women are added.",
    "homeowners": "Homes lived in by their owner ÷ all occupied homes.",
    "bachelors": "Adults 25 and over with a bachelor's degree or higher ÷ all adults 25 and over. Men and women are added.",
    "life": "Used as published for each state ({chr}).",
    "infant": "Infant deaths ÷ births, times 1,000, from counts in {cdc}. Rates based on fewer than 20 deaths are not scored. Margin: 1.645 × rate ÷ √deaths.",
    "uninsured": "People with no coverage, all ages added ÷ everyone in the table.",
    "homicide": "Used as published for each state ({chr}).",
    "prison": "Black, non-Hispanic people under the state's prison authority ÷ Black, non-Hispanic residents ({b03002}), times 100,000. The source gives no margin.",
    "voted": "Percent of citizens age 18 and over who said they voted, averaged equally over two elections. Both must be published. Margin: √(first margin² + second margin²) ÷ 2.",
    "firms": "Firms with employees, all industries ÷ residents who are Black alone or with another race ({b02009}), times 1,000. Margin: 1.645 × relative standard error ÷ 100 × the figure. The survey publishes the relative standard error as a percent.",
}


def write_methodology(q, site):
    """The questions and answers page. Its figures, years and marks come from the same data as the Explorer, so they cannot drift apart."""
    import hashlib
    esc = lambda s: html.escape(str(s))
    link = lambda u, t: f'<a href="{esc(u)}">{esc(t)}</a>'
    repo = "https://github.com/jmfields1906/black-wisconsin-data"
    M, acs = {m["k"]: m for m in q["measures"]}, next(m["u"] for m in q["measures"] if m["k"] == "income").rsplit(".", 1)[0]
    links = {"bea": link("https://apps.bea.gov/regional/zip/SARPP.zip", "Bureau of Economic Analysis price data"), "b03002": link(acs + ".B03002", "table B03002"), "b02009": link(acs + ".B02009", "table B02009"),
             "chr": link(repo + "/blob/main/quality-of-life/data/county_health_rankings_states_final_edition.csv", "the saved file"), "price": M["income"]["when"][-4:],
             "cdc": link(repo + "/blob/main/quality-of-life/data/cdc_linked_infant_deaths_2017_2024.csv", "the saved file")}
    source = {"voted": ", voting survey, Table 4b", "firms": ", Annual Business Survey"}
    show = lambda m, v: f"${v:,.0f}" if m["unit"] == "dollars" else f"{v:g}%" if m["unit"] == "percent" else f"{v:,g} years" if m["unit"] == "years" else f"{v:,g}"
    rows = "".join(f'<tr><td><strong>{esc(m["name"])}</strong></td><td>{esc(m["who"])}</td><td>{esc(m["when"])}</td><td>{show(m, m["zero"])} and {show(m, m["hundred"])}</td><td>{HOW[k].format(**links)}</td><td>{"<br>".join(link(u, t + source.get(k, "")) for u, t in zip(m["u"].split("; "), m["src"].split("; ")))}</td></tr>' for k, m in M.items())
    full = [p for p in q["places"] if all(v[2] is not None for v in p["m"].values())]
    ex, parts, lines = max(full, key=lambda p: p["black"]), {}, ""
    for k, m in M.items():
        parts.setdefault(m["part"], []).append(k)
    mean = {t: sum(ex["m"][k][2] for k in ks) / len(ks) for t, ks in parts.items()}
    for t, ks in parts.items():
        for n, k in enumerate(ks):
            lines += f'<tr><td>{esc(t) if not n else ""}</td><td>{esc(M[k]["name"])}</td><td class="n">{show(M[k], ex["m"][k][0])}</td><td class="n">{ex["m"][k][2]:.1f}</td><td class="n">{f"{mean[t]:.1f}" if not n else ""}</td></tr>'
    side = lambda i: [mean[t] for t, ks in parts.items() if M[ks[0]]["index"] == i]
    a, b = (sum(side(i)) / 3 for i in "AB")
    add = lambda L: " + ".join(f"{x:.1f}" for x in L)
    text = (f'<ul><li><strong>Material score:</strong> ({add(side("A"))}) ÷ 3 = {a:.1f}</li><li><strong>Safety, voice and ownership score:</strong> ({add(side("B"))}) ÷ 3 = {b:.1f}</li>'
            f'<li><strong>Combined score:</strong> √({a:.1f} × {b:.1f}) = {(a * b) ** .5:.1f}. The published score is {ex["c"][0]:.1f}, with a range of {ex["c"][1]:.1f} to {ex["c"][2]:.1f}.</li></ul>')
    with open(os.path.join(QUALITY, "replay", RELEASE), encoding="utf-8") as f:
        saved = json.load(f)
    same = all(hashlib.sha256(open(os.path.join(QUALITY, n), "rb").read()).hexdigest() == h for n, h in saved["expected"].items())
    status = (f"<p><strong>The numbers now on the Explorer are the {saved['name']} release.</strong> Every score, range and likely place in it, for all 51 places, has been rebuilt exactly.</p>" if same else
              "<p><strong>The Explorer has been updated since the last release that can be rebuilt exactly.</strong> " f"The steps below rebuild the {saved['name']} release, not the numbers now on the page.</p>")
    raw = quality_rows("state_scores.csv")
    page = open(os.path.join(QUALITY, "methodology.html"), encoding="utf-8").read()
    fill = {"STYLE": open(os.path.join(HERE, "template.html"), encoding="utf-8").read().split("<style>", 1)[1].split("</style>", 1)[0], "REPO": repo + "/blob/main/quality-of-life/", "GIT": repo, "NSHARED": len(q["shared"].split(", ")),
            "SHARED": esc(q["shared"]), "NFULL": len(full), "RUNS": f'{q["runs"]:,}', "SEED": q["seed"], "RETRIEVED": q["retrieved"], "ROWS": rows, "EXNAME": esc(ex["name"]), "EXROWS": lines, "EXTEXT": text,
            "STATUS": status, "RELEASE": RELEASE, "ARCHIVE": saved["archive"]["url"], "MB": round(saved["archive"]["bytes"] / 1e6), "SHA": saved["archive"]["sha256"],
            "RAWC": sum(r["combined_50_50"] != "NOT AVAILABLE" for r in raw), "RAWM": sum(r["index_a_material"] != "NOT AVAILABLE" for r in raw), "NMAT": sum(all(p["m"][k][2] is not None for k, m in M.items() if m["index"] == "A") for p in q["places"])}
    for k, v in fill.items():
        page = page.replace(f"/*{k}*/", str(v))
    os.makedirs(os.path.join(site, "methodology"), exist_ok=True)
    with open(os.path.join(site, "methodology", "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def write_cities(site):
    """The cities and metros page is a fixed release. It is copied byte for byte, and only if it is exactly the reviewed file."""
    import hashlib
    here, there = os.path.join(QUALITY, "cities"), os.path.join(site, "cities")
    os.makedirs(there, exist_ok=True)
    for line in open(os.path.join(here, "release.sha256"), encoding="utf-8"):
        want, name = line.split()
        with open(os.path.join(here, name), "rb") as f:
            page = f.read()
        if hashlib.sha256(page).hexdigest() != want:
            raise Problem(f"cities/{name} is not the reviewed release. Nothing was built.")
        os.makedirs(os.path.dirname(os.path.join(there, name)), exist_ok=True)
        with open(os.path.join(there, name), "wb") as f:
            f.write(page)


PLAIN = {"income": "Income", "poverty": "Poverty", "employment": "Jobs", "homeowners": "Owning a home", "bachelors": "College degrees", "uninsured": "No health insurance", "life": "Length of life",
         "infant": "Baby deaths for every 1,000 births", "homicide": "Killings for every 100,000 people", "prison": "People in prison for every 100,000", "voted": "Voting", "firms": "Black-owned firms for every 1,000 residents"}
MADE_UP = {"income": 52000, "poverty": 19, "employment": 62.5, "homeowners": 45, "bachelors": 23, "uninsured": 12}  # Sampleville is not a real place


def write_how_we_measure(q, site):
    """The plain-words page. Its marks and counts come from the same files as the two views, so they cannot drift apart. It calculates no real score."""
    M, C = {m["k"]: m for m in q["measures"]}, os.path.join(QUALITY, "cities")
    show = lambda m, v: f"${v:,.0f}" if m["unit"] == "dollars" else f"{v:g}%" if m["unit"] == "percent" else f"{v:g} years" if m["unit"] == "years" else f"{v:,g}"
    have = lambda ks: sum(all(p["m"][k][2] is not None for k in ks) for p in q["places"])
    with open(os.path.join(C, "city_scores.csv"), encoding="utf-8", newline="") as f:
        cities = list(csv.DictReader(f))
    with open(os.path.join(C, "sensitivity_weights.json"), encoding="utf-8") as f:
        moves = json.load(f)["lists"]["city"]
    n = lambda c, ranked: sum(r["cohort"] == c and (r["ranked"] == "yes" or not ranked) for r in cities)
    points = {k: 100 * (v - M[k]["zero"]) / (M[k]["hundred"] - M[k]["zero"]) for k, v in MADE_UP.items()}
    fill = {"MARKS": "".join(f'<tr><th scope="row">{PLAIN[k]}</th><td>{show(m, m["zero"])}</td><td>{show(m, m["hundred"])}</td></tr>' for k, m in M.items()),
            "EXAMPLE": "".join(f'<tr><th scope="row">{PLAIN[k]}</th><td>{show(M[k], v)}</td><td>{points[k]:g}</td><td>{M[k]["part"]}</td></tr>' for k, v in MADE_UP.items()),
            "SS": len(q["places"]), "SM": have([k for k, m in M.items() if m["index"] == "A"]), "SC": have(M), "REPO": "https://github.com/jmfields1906/black-wisconsin-data/blob/main/quality-of-life/",
            "EQ": f'{moves["equal"]["typical_move"]:g}', "EQMAX": moves["equal"]["largest_move"], "NO": f'{moves["no_uninsured"]["typical_move"]:g}', "NOMAX": moves["no_uninsured"]["largest_move"],
            **{c.upper(): n(c, True) for c in ("city", "metro", "micro")}, **{c.upper() + "ALL": n(c, False) for c in ("city", "metro", "micro")},
            **{"T:" + t: f'<a href="https://data.census.gov/table/ACSDT5Y2024.{t}">Census table {t}</a>' for t in ("B19013B", "B17001B", "C23002B", "B25003B", "C15002B", "C27001B")}}
    with open(os.path.join(QUALITY, "how_we_measure.html"), encoding="utf-8") as f, open(os.path.join(HERE, "template.html"), encoding="utf-8") as s:
        page = f.read().replace("/*STYLE*/", s.read().split("<style>", 1)[1].split("</style>", 1)[0])
    for k, v in fill.items():
        if "{{" + k + "}}" not in page:
            raise Problem(f"how_we_measure.html no longer uses {k}")
        page = page.replace("{{" + k + "}}", str(v))
    if "{{" in page:
        raise Problem("how_we_measure.html has a blank that nothing fills")
    os.makedirs(os.path.join(site, "how-we-measure"), exist_ok=True)
    with open(os.path.join(site, "how-we-measure", "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def write_quality():
    """The explorer page and its two downloads, in quality-of-life/site. Publishing copies that folder."""
    q, site = quality(), os.path.join(QUALITY, "site")
    os.makedirs(site, exist_ok=True)
    text = lambda *p: open(os.path.join(*p), encoding="utf-8").read()
    page = text(QUALITY, "template.html").replace("/*STYLE*/", text(HERE, "template.html").split("<style>", 1)[1].split("</style>", 1)[0]).replace("/*CHOOSER*/", text(QUALITY, "chooser.js"))
    a, rest = page.split("/*QUALITY*/", 1)
    with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
        f.write(a + json.dumps(q).replace("</", "<\\/") + rest.split("/*ENDQUALITY*/", 1)[1])
    write_methodology(q, site)
    write_cities(site)
    write_how_we_measure(q, site)
    eight = [m["k"] for m in q["measures"] if m["index"] == "A"]
    full = {p["code"]: all(p["m"][k][2] is not None for k in eight) for p in q["places"]}
    for name in ("state_scores.csv", "state_inputs.csv"):
        rows = quality_rows(name)
        for r in rows:
            if name == "state_scores.csv" and r["inputs_scored"] != r["inputs_total"]:  # the page shows a combined score only when every measure is there
                r.update({c: "NOT AVAILABLE" for c in r if c.startswith("combined")})
            if name == "state_scores.csv" and not full[r["code"]]:
                r.update({c: "NOT AVAILABLE" for c in r if c.startswith(("index_a", "a_"))})
        cols = [c for c in rows[0] if c not in ("status", "likely_rank_range_all_weights")]
        with open(os.path.join(site, name), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)


def data():
    d = census()
    return {"meta": {k: d[k] for k in ("year", "period", "prior", "loans", "loans_prior")}, "topics": TOPICS, "measures": MEASURES, "places": d["places"], "nation": d["nation"],
            "featured": FEATURED, "published": figures(d["places"]), "diaspora": diaspora(), "sources": [s for s in sheet("sources.csv") if s["sections"] != "home page"]}


def main():
    try:
        out = write(data())
        write_quality()
    except (Problem, OSError) as e:
        print("\nStopped: " + str(e))
        return 1
    print("\nDone. Your page is " + out)
    if "--no-open" not in sys.argv:
        webbrowser.open("file:///" + out.replace("\\", "/").lstrip("/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
