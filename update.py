"""Refresh the numbers from their official sources. No key or password is needed.

Run:  python update.py            (everything)
      python update.py census     (one part: census, diaspora, business, jobs, loans, schools, survey, people, sales, lending, health, reading, families, professions, trials, oneyear, estimates, quality, or a part listed under KIT below)
Each part is saved only if it downloads and passes its checks. A part that fails is left as it was.
"""
import csv, datetime, gzip, io, json, math, os, re, sys, urllib.error, urllib.parse, urllib.request, zipfile
import subprocess
import build
import kit_merge
import update_newest
import update_people
import update_schools
import update_trials

HERE = build.HERE
ACS = "https://www2.census.gov/programs-surveys/acs/summary_file"
ABS = "https://www2.census.gov/programs-surveys/abs/data"
QWI = "https://lehd.ces.census.gov/data/qwi/latest_release/wi/qwi_wi_rh_f_gs_{}_op_u.csv.gz"
HMDA = "https://ffiec.cfpb.gov/v2/data-browser-api/view/aggregations?"
RACES = {"b": "B", "h": "I", "a": "D", "w": "H"}  # Census table letters
Stop = build.Problem


def span(a, b, s=1):
    return list(range(a, b + 1, s))


# measure: table, lines added together, lines they are a share of, then the same for everyone
MEASURES = {
    "uninsured": ("C27001", [4, 7, 10], [1], "B27001", span(5, 29, 3) + span(33, 57, 3), [1]),
    "bachelors": ("C15002", [6, 11], [1], "B15003", "degree", [1]),
    "nodiploma": ("C15002", [3, 8], [1], "B15003", "no diploma", [1]),
    "unemployed": ("C23002", [8, 13, 21, 26], [7, 8, 12, 13, 20, 21, 25, 26], "B23025", [5], [3]),
    "income": ("B19013", [1], None, "B19013", [1], None),
    "poverty": ("B17001", [2], [1], "B17001", [2], [1]),
    "childpov": ("B17020", [3, 4, 5], [3, 4, 5, 11, 12, 13], "B17020", [3, 4, 5], [3, 4, 5, 11, 12, 13]),
    "own": ("B25003", [2], [1], "B25003", [2], [1]),
    "nobroadband": ("B28009", [3, 5, 6], [1], "B28003", [3, 5, 6], [1]),
}
# What the official label of a line must start with (lower case). Checked before the numbers are used.
KIDS = {3: "under 6", 4: "6 to 11", 5: "12 to 17", 11: "under 6", 12: "6 to 11", 13: "12 to 17"}
LABELS = {"C27001": {i: "no health insurance" for i in (4, 7, 10)}, "B27001": {i: "no health insurance" for i in span(5, 29, 3) + span(33, 57, 3)},
          "C15002": {3: "less than high school", 6: "bachelor", 8: "less than high school", 11: "bachelor"},
          "C23002": {7: "employed", 8: "unemployed", 12: "employed", 13: "unemployed", 20: "employed", 21: "unemployed", 25: "employed", 26: "unemployed"},
          "B23025": {3: "civilian labor force", 5: "unemployed"}, "B19013": {1: "median household income"},
          "B17001": {2: "income in the past 12 months below"}, "B17020": KIDS, "B25003": {2: "owner"},
          "B28009": {3: "with dial-up", 5: "without", 6: "no computer"}, "B28003": {3: "with dial-up", 5: "without", 6: "no computer"}}


def get(url, tries=2):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Black Wisconsin Data Project)"})
    for i in range(tries):
        try:
            return urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404):  # the Census site answers 401 for a file that is not there yet
                return None
            err = e
        except (urllib.error.URLError, OSError) as e:
            err = e
    raise Stop(f"could not reach {urllib.parse.urlparse(url).netloc} ({err})")


def table(year, name):
    """{place: [estimate, error, estimate, error...]} for the nation, Wisconsin and its counties."""
    for folder in ("table-based-SF/data/5YRData", "prototype/5YRData"):
        r = get(f"{ACS}/{year}/{folder}/acsdt5y{year}-{name.lower()}.dat")
        if r:
            break
    else:
        return None
    out = {}
    with r:
        for line in io.TextIOWrapper(r, "utf-8"):
            if line.startswith(("0100000US|", "0400000US55|", "0500000US55")):
                k, *v = line.strip().split("|")
                out[k[9:] or "us"] = [float(x) if x not in ("", ".") else -1 for x in v]
            elif line > "0500000US56" and line[0] == "0":
                break  # the files are in order, so nothing more is needed
    return out


def shells(year):
    r = get(f"{ACS}/{year}/table-based-SF/documentation/ACS{year}5YR_Table_Shells.txt")
    if not r:
        raise Stop("the Census label file was not found")
    out = {}
    with r:
        for line in io.TextIOWrapper(r, "utf-8", errors="replace"):
            c = line.strip().split("|")
            m = re.fullmatch(r"\w+_(\d+)", c[3]) if len(c) > 4 else None
            if m:
                out.setdefault(c[0], {})[int(m.group(1))] = c[4].strip().rstrip(":")
    return out


def check(labels, name):
    want = LABELS.get(name if name in LABELS else name[:-1], {})
    bad = [i for i, w in want.items() if not labels.get(name, {}).get(i, "").lower().startswith(w)]
    if bad:
        raise Stop(f"the layout of Census table {name} changed")


GRADES = ["1st grade", "2nd grade", "3rd grade"] + [f"{n}th grade" for n in range(4, 12)] + ["12th grade, no diploma"]
BELOW_DIPLOMA = (["no schooling completed", "nursery school", "kindergarten"] + GRADES, ["less than grade 1"] + GRADES)  # up to 2024, and from 2025


def schooling(labels):
    """Lines of table B15003, found by label. The Census Bureau dropped two of them in 2025, so the numbers moved.
    Every category has to be there, in order. One missing from the middle would make the count too low without any other sign."""
    x = labels.get("B15003", {})
    t = [x.get(i, "").lower() for i in range(1, max(x, default=0) + 1)]
    at = lambda w: [i for i, y in enumerate(t, 1) if y.startswith(w)]
    diploma, bachelor = at("regular high school diploma"), at("bachelor")
    if (len(diploma) != 1 or len(bachelor) != 1 or t[0] != "total" or t[1:diploma[0] - 1] not in BELOW_DIPLOMA
            or [y.split()[:1] for y in t[bachelor[0] - 1:]] != [["bachelor's"], ["master's"], ["professional"], ["doctorate"]]):
        raise Stop("the layout of Census table B15003 changed")
    return {"no diploma": span(2, diploma[0] - 1), "degree": span(bachelor[0], len(t))}


def total(row, lines):
    e = m = 0
    for i in lines:
        a, b = row[2 * i - 2], row[2 * i - 1]
        if a < 0 or b < 0:
            return None
        e, m = e + a, m + b * b
    return e, math.sqrt(m)


def figure(row, part, whole, digits=4):
    a = total(row, part) if row else None
    if not a or not a[0]:
        return None
    if not whole:
        return dict(build.grade(a[0], a[1]), v=round(a[0]), m=round(a[1]))
    b = total(row, whole)
    if not b or not b[0]:
        return None
    p = a[0] / b[0]
    inside = a[1] ** 2 - (p * b[1]) ** 2
    m = math.sqrt(inside if inside >= 0 else a[1] ** 2 + (p * b[1]) ** 2) / b[0]
    return dict(build.grade(p, m, min(p, 1 - p) if p < 1 else None), v=build.up(p, digits), m=build.up(m, digits), n=round(b[0]))


def keep(f):
    return f if f and f["q"] != "low" else None


LOW = {"v": 0, "m": None, "q": "low"}


def newest():
    this = datetime.date.today().year
    for year in range(this - 1, this - 5, -1):
        t = table(year, "B02001")
        if t:
            return year, t
    raise Stop("no recent Census release was found")


def census():
    year, pop = newest()
    labels = shells(year)
    school = schooling(labels)
    names = {g["id"]: g["name"] for g in build.census()["places"]}
    got = {}
    for t, _, _, e, _, _ in MEASURES.values():
        for name in [t + r for r in RACES.values()] + [e]:
            if name not in got:
                check(labels, name)
                got[name] = table(year, name)
                if not got[name]:
                    raise Stop(f"Census table {name} is missing for {year}")
    old = {t: table(year - 5, t + "B") or {} for t in {m[0] for m in MEASURES.values()}}
    if not any(old.values()):
        print("  No earlier period was found, so change over time is left out.")

    def measures(k):
        out = {}
        for mid, (t, part, whole, e, ep, ew) in MEASURES.items():
            f = {x: keep(figure(got[t + r].get(k), part, whole)) for x, r in RACES.items()}
            f["b"] = f["b"] or dict(LOW)
            f["all"] = keep(figure(got[e].get(k), school[ep] if isinstance(ep, str) else ep, ew))
            f["pb"] = None if mid == "income" else keep(figure(old[t].get(k), part, whole))
            out[mid] = f
        return out
    places = [{"id": "state" if k == "55" else k[2:], "name": names.get("state" if k == "55" else k[2:], k), "pop": round(v[0]), "black": round(v[4]), "m": measures(k)}
              for k, v in pop.items() if k.startswith("55")]
    if len(places) != 73:
        raise Stop(f"expected 72 counties, found {len(places) - 1}")
    places.sort(key=lambda g: (g["id"] != "state", -g["black"]))
    now = build.census()
    loans = {g["id"]: g["m"].get("denial") for g in now["places"]}
    for g in places:
        g["m"]["denial"] = loans.get(g["id"]) or {"b": dict(LOW)}
    now.update(year=year, period=f"{year - 4}-{year}", prior=f"{year - 9}-{year - 5}", places=places, nation={i: f["b"] for i, f in measures("us").items()})
    save_census(now)
    return f"{year - 4}-{year}"


def save_census(d):
    with open(os.path.join(HERE, "census.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, separators=(",", ":"))


def loans():
    d = build.census()
    races = {"b": "Black or African American", "a": "Asian", "w": "White"}

    def ask(year, where):
        q = urllib.parse.urlencode({**where, "years": year, "actions_taken": "1,2,3", "races": ",".join(races.values())}, quote_via=urllib.parse.quote, safe=",")
        r = get(HMDA + q)
        if not r:
            return {}
        with r:
            rows = json.load(r).get("aggregations", [])
        n = {(x["races"], str(x["actions_taken"])): int(x["count"]) for x in rows}
        out = {}
        for k, race in races.items():
            t = sum(n.get((race, a), 0) for a in "123")
            out[k] = {"v": build.up(n.get((race, "3"), 0) / t, 4), "m": None, "n": t, "q": "ok" if t >= 100 else "care"} if t >= 50 else None
        return out
    this = datetime.date.today().year
    year = next((y for y in range(this - 1, this - 4, -1) if ask(y, {"states": "WI"}).get("b")), None)
    if not year:
        raise Stop("no home loan data was found")
    before = ask(year - 5, {"states": "WI"}).get("b")
    for g in d["places"]:
        state = g["id"] == "state"
        x = ask(year, {"states": "WI"} if state else {"counties": "55" + g["id"]}) if state or g["black"] >= 2000 else {}
        g["m"]["denial"] = {"b": x.get("b") or dict(LOW), "pb": before if state else None, "all": None, "h": None, "a": x.get("a"), "w": x.get("w")}
    d.update(loans=year, loans_prior=year - 5)
    save_census(d)
    return str(year)


def replace(name, head, match, new):
    """Swap the rows of a CSV that match, keeping every other row as it is."""
    path = os.path.join(HERE, name)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out = [[r.get(h, "") for h in head] for r in rows if not match(r)] + new
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([head] + out)


FIG = update_schools.HEAD
DIA = ["measure", "group", "place", "year", "count", "margin of error", "caution", "source", "link"]


def old_rows():
    return {(r["measure"], r["place"]): r for r in build.sheet("figures.csv")}


def fig(old, area, title, place, year, b, all_="", a="", w="", unit="", care="", before=None):
    """A row for figures.csv. Notes and sources carry over from the row it replaces."""
    o = old.get((title, place)) or next((r for (t, p), r in old.items() if t == title and p != "Wisconsin"), None) or old.get((title, "Wisconsin"))
    pb, py = before if before else (o["black before"], o["before year"]) if (title, place) in old else ("", "")
    return [area, title, place, year, b, pb, py, all_, "", a, w, "", "high", unit, care, o["note"], o["source"], o["link"]]


def business():
    this = datetime.date.today().year
    for year in range(this - 1, this - 6, -1):
        r = get(f"{ABS}/{year}/AB00MYNESD01C.zip")
        if r:
            break
    else:
        raise Stop("no business file was found")
    with zipfile.ZipFile(io.BytesIO(r.read())) as z, z.open(next(n for n in z.namelist() if n.endswith(".dat"))) as f:
        lines = io.TextIOWrapper(f, "utf-8")
        head = next(lines).strip().lstrip("#").split("|")
        got = {}
        for line in lines:
            if line.startswith(("0400000US55|", "0500000US55")):
                c = dict(zip(head, line.strip().split("|")))
                sector = next(v for k, v in c.items() if re.fullmatch(r"NAICS\d{4}", k))
                if sector == "00" and c["SEX"] == c["ETH_GROUP"] == c["VET_GROUP"] == "001" and c["RACE_GROUP"] in ("00", "40"):
                    got.setdefault(c["GEO_ID"][9:], {})[c["RACE_GROUP"]] = c
    names = {("55" if g["id"] == "state" else "55" + g["id"]): g["name"] for g in build.census()["places"]}
    num = lambda c, k: int(float(c[k])) if c.get(k) else 0
    if not num(got.get("55", {}).get("40", {}), "FIRMNOPD"):
        raise Stop("the business file has a new layout")
    old, new = old_rows(), []
    E, S, J = "Black-owned businesses with employees", "Black-owned businesses without employees", "People working for Black-owned businesses"
    for k, v in got.items():
        b, al = v.get("40"), v.get("00")
        if not b or not al:
            continue
        if num(b, "FIRMNOPD") >= 50:
            new.append(fig(old, "business", S, names[k], b["YEAR"], num(b, "FIRMNOPD"), num(al, "FIRMNOPD")))
        rse = float(b["FIRMPDEMP_S"] or 999)
        if num(b, "FIRMPDEMP") >= 10 and rse <= 30:
            new.append(fig(old, "business", E, names[k], b["YEAR"], num(b, "FIRMPDEMP"), num(al, "FIRMPDEMP"), care="yes" if rse > 15 else ""))
        if k == "55" and num(b, "EMP"):
            new.append(fig(old, "business", J, names[k], b["YEAR"], num(b, "EMP"), num(al, "EMP"), care="yes" if float(b["EMP_S"] or 999) > 15 else ""))
    replace("figures.csv", FIG, lambda r: r["measure"] in (E, S, J), new)
    return str(year)


INDUSTRIES = {"biohealth": {"3254", "3345", "3391", "5417", "6215"}, "technology": {"5132", "5182", "5415", "3341", "3344"}}


def jobs():
    def read(level, wanted):
        r = get(QWI.format(level))
        if not r:
            raise Stop("the jobs file was not found")
        out = {}
        with gzip.open(r, "rt", encoding="utf-8") as f:
            rows = csv.reader(f)
            ix = {k: i for i, k in enumerate(next(rows))}
            for c in rows:
                if c[ix["year"]] >= "2015" and c[ix["ethnicity"]] == "A0" and c[ix["race"]] in ("A0", "A1", "A2", "A4") and wanted(c, ix) and c[ix["Emp"]]:
                    out.setdefault((int(c[ix["year"]]), c[ix["race"]]), []).append((c[ix["industry"]], c[ix["quarter"]], float(c[ix["Emp"]]), float(c[ix["EarnS"]]) if c[ix["EarnS"]] else None))
        return out
    detail = read("n4", lambda c, ix: c[ix["industry"]] in INDUSTRIES["biohealth"] | INDUSTRIES["technology"])
    whole = read("ns", lambda c, ix: c[ix["ind_level"]] == "A")
    old, new, done = old_rows(), [], None

    def year_of(rows, codes):
        """Average jobs and pay for one year, or None unless every industry has all four quarters."""
        rows = [x for x in rows or [] if x[0] in codes]
        if len(rows) != 4 * len(codes) or any(x[3] is None for x in rows):
            return None
        n = sum(x[2] for x in rows)
        return n / 4, sum(x[2] * x[3] for x in rows) / n
    for area, codes in INDUSTRIES.items():
        y = next((y for y in sorted({k[0] for k in detail}, reverse=True) if all(year_of(detail.get((y, r)), codes) for r in ("A0", "A1", "A2", "A4"))), None)
        if not y:
            raise Stop("the jobs file has a new layout")
        now, was = ({r: year_of(detail.get((t, r)), codes) for r in ("A0", "A1", "A2", "A4")} for t in (y, y - 5))
        share = lambda d: build.up(100 * d["A2"][0] / d["A0"][0], 1)
        ok, done = bool(was["A0"] and was["A2"]), y
        word = "technology" if area == "technology" else "biohealth"
        a = fig(old, area, f"Black share of {word}-industry jobs", "Wisconsin", y, share(now), unit="%", before=(share(was), y - 5) if ok else ("", ""))
        a[15] = re.sub(r"^About [\d,]+ of [\d,]+ jobs\.", f"About {round(now['A2'][0], -1):,.0f} of {round(now['A0'][0], -2):,.0f} jobs.", a[15])
        new += [a, fig(old, area, f"Average monthly pay in {word} industries", "Wisconsin", y, round(now["A2"][1]), round(now["A0"][1]), round(now["A4"][1]), round(now["A1"][1]), "$",
                       before=(round(was["A2"][1]), y - 5) if ok else ("", ""))]
    tot = lambda y, r: sum(x[2] for x in whole.get((y, r), []))
    title = "Black share of all private-sector jobs"
    s = build.up(100 * tot(done, "A2") / tot(done, "A0"), 1)
    new.append(fig(old, "jobs", title, "Wisconsin", done, s, unit="%", before=(build.up(100 * tot(done - 5, "A2") / tot(done - 5, "A0"), 1), done - 5)))
    for r in new[:-1]:
        r[15] = re.sub(r"hold [\d.]+% of all", f"hold {s}% of all", r[15])
    mine = {r[1] for r in new}
    replace("figures.csv", FIG, lambda r: r["measure"] in mine, new)
    return str(done)


def diaspora():
    """Birthplace, ancestry and nativity. The 2020 Census group counts change only once a decade."""
    year, _ = newest()
    labels = shells(year)
    names = {"55" if g["id"] == "state" else "55" + g["id"]: g["name"] for g in build.census()["places"]}
    period, new = f"{year - 4}-{year}", []
    BIRTH = ["Africa", "Caribbean", "Nigeria", "Somalia", "Dominican Republic", "Jamaica", "Ethiopia", "Kenya", "Cuba", "Democratic Republic of Congo (Zaire)", "Ghana", "Haiti", "Tanzania",
             "Sudan", "South Africa", "Egypt", "Brazil", "Liberia", "Eritrea", "Cameroon", "Uganda", "Trinidad and Tobago"]
    ANC = {"Subsaharan African": "Sub-Saharan African (all)", "African": "African (no country given)", "West Indian (except Hispanic groups)": "West Indian, not Hispanic (all)",
           **{x: x for x in ("Nigerian", "Somali", "Ethiopian", "Kenyan", "Ghanaian", "Jamaican", "Haitian", "Liberian")}}
    NAT = {"Born in state of residence": "Born in Wisconsin", "Born in other state in the United States": "Born in another state",
           "Native; born outside the United States": "U.S. citizen at birth, born outside the 50 states", "Foreign born": "Born in another country"}

    def add(kind, t, line, name, k, v, y=year, p=period):
        e, m = v[2 * line - 2], v[2 * line - 1]
        cv = m / 1.645 / e if e > 0 and m >= 0 else 9
        if cv <= .30 and e >= 100:
            g = "040XX00US55" if k == "55" else "050XX00US" + k
            new.append([kind, name, names[k], p, round(e), round(m), "yes" if cv > .15 else "", f"Census Bureau, American Community Survey, table {t}", f"https://data.census.gov/table/ACSDT5Y{y}.{t}?g={g}"])
    for t, kind, want in (("B05006", "birthplace", {x: x.replace(" (Zaire)", "") + (" (all countries)" if x in ("Africa", "Caribbean") else "") for x in BIRTH}), ("B04006", "ancestry", ANC), ("B06004B", "nativity", NAT)):
        rows = table(year, t)
        find = {want[l]: i for i, l in labels.get(t, {}).items() if l in want}
        if not rows or len(find) != len(want):
            raise Stop(f"the layout of Census table {t} changed")
        for name, i in sorted(find.items(), key=lambda x: -rows["55"][2 * x[1] - 2]):
            for k in rows:
                if k == "55" or k in names and (name.endswith("(all countries)") or name == "Born in another country"):
                    add(kind, t, i, name, k, rows[k])
        if kind == "nativity":
            old = table(year - 5, t)
            for name, i in find.items() if old else []:
                add(kind, t, i, name, "55", old["55"], year - 5, f"{year - 9}-{year - 5}")
    rows = table(year, "B03002")
    if labels["B03002"].get(14) != "Black or African American alone":
        raise Stop("the layout of Census table B03002 changed")
    for k in rows:
        if k in names:
            add("afrolatino", "B03002", 14, "Black and Hispanic or Latino", k, rows[k])
    replace("diaspora.csv", DIA, lambda r: r["measure"] in ("birthplace", "ancestry", "nativity", "afrolatino"), new)
    return period


def schools():
    if update_schools.main():
        raise Stop("see the message above")
    return next(r["year"] for r in build.sheet("figures.csv") if r["measure"].startswith("Finished high school"))


def kit(name, part):
    """Refresh one part of Pep's connection kit, then move its figures into the platform."""
    def run():
        if subprocess.call([sys.executable, os.path.join(HERE, "kit", "refresh_data.py"), part]):
            raise Stop("see the message above")
        return kit_merge.merge()[name]
    return run


def quality():
    """Pep's state scores for the Quality of Life Explorer. His script saves nothing if a source fails, and its tests must pass."""
    folder = os.path.join(HERE, "quality-of-life")
    for command in (["build_index.py"], ["-m", "unittest", "test_all"]):
        if subprocess.call([sys.executable, *command], cwd=folder):
            raise Stop("see the message above")
    with open(os.path.join(folder, "data", "releases.json")) as f:
        return f"Census survey through {json.load(f)['acs']}"


KIT = {"survey": "acs", "people": "people", "sales": "business", "lending": "hmda", "health": "brfss", "reading": "naep", "joblevels": "joblevels", "work": "work",
       "parents": "families", "childcare": "childcare", "supply": "supply", "births": "births", "cancer": "cancer", "deaths": "deaths", "tracking": "tracking", "trialrace": "trials",
       "homeless": "homeless", "nationality": "nationality", "orientation": "orientation"}
PARTS = {"census": census, "loans": loans, "diaspora": diaspora, "business": business, "jobs": jobs, "schools": schools, **{k: kit(k, v) for k, v in KIT.items()},
         "families": update_people.families, "professions": update_people.professions, "trials": update_trials.update,
         "oneyear": update_newest.one_year, "estimates": update_newest.estimates, "quality": quality}


def no_older(part, year):
    """Stops a source that found only data from earlier years than the site already shows."""
    last = lambda t: max(map(int, re.findall(r"(?:19|20)\d\d", str(t))), default=0)
    for r in build.sheet("sources.csv"):
        if r["updater"] == part and last(year) < last(r["newest data"]):
            raise Stop(f"only older data was found ({year}), and the site already has {r['newest data']}")


def stamp(part, year):
    path = os.path.join(HERE, "sources.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        d = csv.DictReader(f)
        head, rows = d.fieldnames, list(d)
    for r in rows:
        if r["updater"] == part:
            r["last updated"] = datetime.date.today().isoformat()
            if not r["newest data"].startswith("2020 Census"):
                r["newest data"] = year
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, head)
        w.writeheader()
        w.writerows(rows)


DATA_FOLDERS = [os.path.join(HERE, *p) for p in (("kit", "data"), ("quality-of-life",), ("quality-of-life", "data"))]


def snapshot():
    """Every data file as it is now, so a source that fails halfway cannot leave some of its numbers behind."""
    data = ["census.json", "figures.csv", "diaspora.csv", "sources.csv", "more.json", "people.json", "trials.json", "lists.json", "newest.json"]
    paths = [os.path.join(HERE, n) for n in data] + [e.path for d in DATA_FOLDERS for e in os.scandir(d) if e.is_file()]
    out = {}
    for p in paths:
        with open(p, "rb") as f:
            out[p] = f.read()
    return out


def restore(saved):
    for d in DATA_FOLDERS:
        for e in os.scandir(d):
            if e.is_file() and e.path not in saved:
                os.remove(e.path)
    for p, raw in saved.items():
        with open(p, "wb") as f:
            f.write(raw)


def main():
    want = [a for a in sys.argv[1:] if a in PARTS] or [p for p in PARTS if p != "orientation"]
    failed = 0
    for part in want:
        print(f"Updating {part}...", flush=True)
        saved = snapshot()
        try:
            year = PARTS[part]()
            no_older(part, year)
            stamp(part, year)
            print(f"  Done. Newest data: {year}.")
        except Exception as e:  # any failure at all: put the old numbers back and go on to the next source
            failed += 1
            restore(saved)
            print(f"  Not updated, and the old numbers were kept: {e or type(e).__name__}")
    print("\nNow building the page..." if len(want) > failed else "\nNothing was updated.")
    return (build.main() if len(want) > failed else 1) or bool(failed)


if __name__ == "__main__":
    sys.exit(main())
