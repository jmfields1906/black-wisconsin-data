"""The Fields Institute data project: turns the data files in this folder into one page, index.html.

Run:  python build.py          (add --no-open to skip opening it)
To refresh the numbers from their sources first, run update.py. Needs only Python 3.8 or newer.
"""
import csv, datetime, json, math, os, sys, webbrowser, re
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
    if v is None or moe is None or (floor or v) <= 0:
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
    """The newest one-year Census survey figures, worked out from the counts and margins in newest.json."""
    with open(os.path.join(HERE, "newest.json"), encoding="utf-8") as f:
        d = json.load(f)
    rows = []
    for m in d["measures"]:
        if len(m["cells"]) != len(d["places"]):
            raise Problem(f"newest.json: {m['title']} needs one entry for each place.")
        cells = []
        for c in m["cells"]:
            if "value" in c:
                cells.append(grade(*c["value"]))
                continue
            part, whole = sum(x[0] for x in c["parts"]), c["of"][0]
            p, sq = part / whole, sum(x[1] ** 2 for x in c["parts"])
            inside = sq - (p * c["of"][1]) ** 2
            e = math.sqrt(inside if inside >= 0 else sq + (p * c["of"][1]) ** 2) / whole
            cells.append(dict(grade(p, e, min(p, 1 - p)), v=up(100 * p, 1), m=up(100 * e, 1)))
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


def data():
    d = census()
    return {"meta": {k: d[k] for k in ("year", "period", "prior", "loans", "loans_prior")}, "topics": TOPICS, "measures": MEASURES, "places": d["places"], "nation": d["nation"],
            "featured": FEATURED, "published": figures(d["places"]), "diaspora": diaspora(), "sources": [s for s in sheet("sources.csv") if s["sections"] != "home page"]}


def main():
    try:
        out = write(data())
    except (Problem, OSError) as e:
        print("\nStopped: " + str(e))
        return 1
    print("\nDone. Your page is " + out)
    if "--no-open" not in sys.argv:
        webbrowser.open("file:///" + out.replace("\\", "/").lstrip("/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
