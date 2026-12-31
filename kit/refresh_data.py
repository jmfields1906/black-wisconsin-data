#!/usr/bin/env python3
"""Refreshes the Black Wisconsin figures from their original sources.

Run:   python refresh_data.py                 everything below
       python refresh_data.py acs hmda        only the parts you name
       python refresh_data.py links           checks every link and API address in sources.csv

Parts: acs        Census survey: measures, African and Caribbean groups, birthplaces
       people     Black residents by birthplace and Hispanic origin (Census person records)
       census2020 2020 Census counts of African and Caribbean groups (changes once a decade)
       business   Black-owned businesses, with and without employees
       hmda       home loan decisions
       brfss      CDC adult health survey, Black Wisconsin residents
       naep       national reading and math test scores by race
       bls        Wisconsin unemployment rate, all residents
       births     births, infant deaths, low birth weight, prenatal care
       deaths     death rates: all causes, heart disease, stroke
       disease    CDC chronic disease measures
       cancer     new cancers and cancer deaths, state and county
       tracking   asthma, chronic lung disease, childhood lead
       vaccines   childhood and seasonal shots
       trials     clinical trials open in Wisconsin, and who took part in finished ones
       childcare  young children, working parents, preschool, child care workers
       supply     licensed child care by county, and Wisconsin Shares monthly counts
       nationality citizenship, ancestry, language and arrival years of Black residents
       work       career fields, occupations, type of employer and pay
       joblevels  executives to service workers at large employers (EEO-1)
       families   single mothers, single fathers, couples
       homeless   yearly homeless count by race
       orientation adult sexual orientation, four survey years together (large downloads)
       links      link and API check
No keys are needed. Files go in data/. A failed part is reported and its old file is kept.
Python 3.8 or newer; nothing to install.
"""
import csv, datetime, io, json, math, os, re, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data")
W2 = "https://www2.census.gov/programs-surveys"
TODAY = datetime.date.today()
UA = {"User-Agent": "Mozilla/5.0 (Black Wisconsin Data Project)"}

# id: (title, area, table stem, part columns, whole columns, better, unit)
M = {
    "population": ("Black residents (Black alone)", "population", "b02001", [3], None, "", "people"),
    "population_any": ("Black residents (alone or with another race)", "population", "b02009", [1], None, "", "people"),
    "median_age": ("Median age", "population", "b01002b", [1], None, "", "years"),
    "foreign_born": ("Black residents born outside the U.S.", "population", "b05003b", [5, 10, 16, 21], [1], "", "%"),
    "income": ("Median household income", "money", "b19013b", [1], None, "high", "$"),
    "per_capita": ("Income per person", "money", "b19301b", [1], None, "high", "$"),
    "earnings": ("Median earnings of workers", "money", "b20017b", [1], None, "high", "$"),
    "poverty": ("Poverty rate", "poverty", "b17001b", [2], [1], "low", "%"),
    "child_poverty": ("Child poverty rate", "poverty", "b17020b", [3, 4, 5], [3, 4, 5, 11, 12, 13], "low", "%"),
    "snap": ("Households receiving FoodShare/SNAP", "poverty", "b22005b", [2], [1], "", "%"),
    "own": ("Homeownership rate", "housing", "b25003b", [2], [1], "high", "%"),
    "unemployed": ("Unemployment rate (Census survey)", "jobs", "c23002b", [8, 13, 21, 26], [7, 8, 12, 13, 20, 21, 25, 26], "low", "%"),
    "professional": ("Workers in management, business, science and arts jobs", "jobs", "c24010b", [3, 9], [1], "high", "%"),
    "transit": ("Workers who commute by public transportation", "jobs", "b08105b", [4], [1], "", "%"),
    "bachelors": ("Adults with a bachelor's degree or higher", "education", "c15002b", [6, 11], [1], "high", "%"),
    "no_diploma": ("Adults without a high school diploma", "education", "c15002b", [3, 8], [1], "low", "%"),
    "uninsured": ("Without health insurance", "health", "c27001b", [4, 7, 10], [1], "low", "%"),
    "disability": ("Residents with a disability", "health", "b18101b", [3, 6, 9], [1], "", "%"),
    "no_internet": ("People in homes with no computer or no internet subscription", "education", "b28009b", [5, 6], [1], "low", "%"),
    "veterans": ("Adults who are veterans", "population", "c21001b", [4, 7, 11, 14], [1], "", "%"),
}
AFRICAN = ["Cameroonian", "Congolese", "Eritrean", "Ethiopian", "Ghanaian", "Kenyan", "Liberian", "Nigerian", "Sierra Leonean", "Somali", "Sudanese"]
CARIB = ["Bahamian", "Barbadian", "Haitian", "Jamaican", "Trinidadian and Tobagonian", "West Indian"]


def get(url, timeout=60, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404) or i == tries - 1:
                raise
        except OSError:
            if i == tries - 1:
                raise
        time.sleep(3 * (i + 1))


def big(url, plain=False):
    """Download to a temporary file so large Census files do not fill memory."""
    f = tempfile.TemporaryFile()
    with urllib.request.urlopen(urllib.request.Request(url, headers={} if plain else UA), timeout=120) as r:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    f.seek(0)
    return f


# ---- Who each figure counts ----------------------------------------------
ALONE = "Black or African American alone, including Hispanic. "
WHO = {
    "C15002B": "Adults 25 and older", "B28009B": "People living in households", "B18101B": "Civilians not in institutions",
    "C27001B": "Civilians not in institutions", "B25003B": "Occupied homes with a Black householder", "C23002B": "Civilian labor force, 16 and older",
    "C24010B": "Employed civilians, 16 and older", "B08105B": "Workers 16 and older", "B19301B": "All residents", "B20017B": "People 16 and older with earnings",
    "B19013B": "Households with a Black householder", "C21001B": "Civilians 18 and older", "B02001": "All residents", "B05003B": "All residents", "B01002B": "All residents",
    "B17020B": "Children under 18 whose poverty status is known", "B22005B": "Households with a Black householder", "B17001B": "People whose poverty status is known",
}
SURVEY = {"B02023": (191, "identity", "Black alone, one detailed group reported"), "B02025": (192, "identity", "Black alone or with another race; group reported alone or with others, so groups overlap"),
          "B04006": (193, "ancestry", "Residents of any race who report this ancestry"), "B05006": (194, "birthplace", "Residents of any race born outside the U.S.")}
TABLE = {"B02009": 132, "B19013B": 189}


def about(name, r):
    """source number, kind of measure, population counted, connection type"""
    if name == "black_wisconsin_measures.csv":
        t = r["source"].split()[-1]
        who = "Black or African American alone or with another race. All residents" if t == "B02009" else ALONE + WHO[t]
        return TABLE.get(t, 132), "identity" if t in ("B02009", "B02001") else "birthplace" if t == "B05003B" else "condition", who, "Bulk download"
    if name == "diaspora_census_survey.csv":
        i, kind, who = SURVEY[r["source"].split()[-1]]
        return i, kind, who, "Bulk download"
    if name == "diaspora_black_by_birthplace.csv":
        kind = "condition" if r["grouped by"].startswith("Conditions") else "birthplace" if r["grouped by"].startswith("Birth") else "identity"
        return 230, kind, r["who is counted"] + ", Wisconsin residents", "Bulk download"
    if name == "diaspora_2020_census.csv":
        return 196, "identity", "Residents who reported this group, " + r["how counted"].lower(), "Bulk download"
    if name == "black_owned_businesses.csv":
        emp = r["type"] == "Businesses with employees"
        return 134 if emp else 135, "business", "Businesses majority-owned by Black or African American people, " + ("with paid employees" if emp else "without paid employees"), "Bulk download"
    if name == "home_loans.csv":
        return 127, "lending", "Loan applications recorded as Black or African American, and as White, any ethnicity", "API"
    if name == "adult_health_survey.csv":
        return 147, "condition", "Adults 18 and older, Black, not Hispanic", "API"
    if name == "school_reading_math.csv":
        return 62, "condition", f"Public school students in grade {r['grade']}, {r['group']}", "API"
    if name == "wisconsin_unemployment_monthly.csv":
        return 116, "condition", "All Wisconsin residents in the labor force, all races", "API"
    if name == "refugee_arrivals.csv":
        return 198, "arrivals", "Refugees placed in Wisconsin, by nationality; race not stated", "Published export"
    if name == "green_cards.csv":
        return 199, "green cards", "People granted permanent residence, by birthplace; race not stated", "Published export"

    if name == "births_and_infant_deaths.csv":
        return 32, "condition", "Births to Wisconsin residents, by race of mother; Black is not Hispanic. Infant deaths are grouped the way the state table groups them" , "Bulk download"
    if name == "chronic_disease.csv":
        return 234, "condition", "Black, not Hispanic, Wisconsin residents of the ages named in the measure", "API"
    if name == "deaths.csv":
        i = 235 if r["cause"] == "All causes" else 236 if r["cause"].startswith("Heart") else 237
        return i, "condition", "Black, not Hispanic, residents" + (", all ages" if i == 235 else " 35 and older"), "Bulk download" if i == 235 else "API"
    if name == "cancer.csv":
        return 150, "condition", "Black, not Hispanic, residents of all ages", "Published export"
    if name == "asthma_lung_lead.csv":
        i = {"A": 238, "C": 239}[r["condition"][0]] if "lead" not in r["condition"] else 240
        return i, "condition", "Children under 6 with a blood lead test, recorded as Black or African American" if i == 240 else "Wisconsin residents recorded as Black in hospital records", "Bulk download"
    if name == "vaccination.csv":
        return 241 if r["who"].startswith("Children") else 242, "condition", "Black, not Hispanic, Wisconsin residents surveyed" + (", young children" if r["who"].startswith("Children") else ", 6 months and older unless the vaccine row says otherwise"), "API"
    if name == "clinical_trials_open.csv":
        return 243, "clinical trial", "Studies recruiting at a Wisconsin site; not a count of people", "API"
    if name == "clinical_trials_race.csv":
        return 243, "clinical trial", "People recorded as Black or African American in the study, " + ("all at Wisconsin sites" if r["all sites in Wisconsin"] == "Yes" else "at every site worldwide, not Wisconsin alone"), "API"
    if name == "child_care.csv":
        return 230, "condition", "Black alone or with another race, including Hispanic, Wisconsin residents", "Bulk download"
    if name == "citizenship_ancestry_language.csv":
        k = {"Citizenship": "citizenship", "Ancestry named": "ancestry", "Language at home": "language"}.get(r["topic"], "arrival year")
        return 230, k, r["group"] + ", Black alone or with another race, including Hispanic, Wisconsin residents" + (" 5 and older" if k == "language" else ""), "Bulk download"
    if name == "jobs_and_careers.csv":
        return 230, "condition", r["group"] + ", employed Wisconsin residents 16 and older" + ("" if r["group"].startswith("White") else "; Black alone or with another race, including Hispanic"), "Bulk download"
    if name == "job_levels_large_employers.csv":
        return 260, "condition", "Jobs at private employers with 100 or more workers and some federal contractors; Black is not Hispanic; counted where the job is", "Bulk download"
    if name == "families_and_couples.csv":
        return (132 if "B17010B" in r["source"] else 230), "condition", ("Families with a related child under 18, who may be a grandchild or other relative; the householder may live with an unmarried partner. " if "B17010B" in r["source"] else "") + r["group"] + ("" if "B17010B" in r["source"] or r["group"] in ("Everyone", "White, not Hispanic") else ", Black alone or with another race, including Hispanic") + (", by race of child" if r["unit"] == "children" else ", by race of the person who heads the household"), "Bulk download"
    if name == "adult_sexual_orientation.csv":
        return 147, "sexual orientation", f"Wisconsin adults 18 and older, {r['group']}, who answered the question", "Bulk download"
    if name == "homelessness.csv":
        return 261, "condition", "People homeless on one night in January. " + ("Black, including people who are also Hispanic; people of two or more races are counted separately" if int(r["january of"]) >= 2024 else "Black alone, any ethnicity"), "Bulk download"
    if name == "child_care_supply.csv":
        return 244, "service supply", "Licensed child care programs and the children they are licensed to hold; not a count of children served, race not stated", "Bulk download"
    if name == "child_care_subsidy.csv":
        return 245, "program participation", "Families and children in Wisconsin Shares, all races; race not stated", "Published export"
    if name == "child_care_prices.csv":
        return 246, "price", "Full-time weekly prices at licensed programs that answered the survey; race of families not stated", "Report"
    if name == "published_health_family_figures.csv":
        return int(r["source number"]), "condition", r["who is counted"], "Report"


def stamp(name, head, rows):
    out = []
    for r in rows:
        d = about(name, dict(zip(head, map(str, r))))
        if d is None:
            return head, rows
        out.append(list(r) + [f"BWD-{d[0]:03d}", d[1], d[2], d[3], TODAY.isoformat()])
    return head + ["source_id", "kind of measure", "population counted", "connection", "last successful update"], out


def missing(e):
    """True when the publisher says a file is not there. A slow or broken site is not the same thing as no file."""
    return isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404)


def latest(head, rows):
    """The newest year for each source in a table, and for the whole table under ""."""
    cols = [i for i, h in enumerate(head) if h in ("year", "years", "fiscal year", "january of", "years or season")]
    src, out = head.index("source") if "source" in head else None, {}
    for r in rows:
        y = max((int(x) for i in cols for x in re.findall(r"(?:19|20)\d\d", str(r[i]))), default=0)
        for k in {"", str(r[src]) if src is not None else ""}:
            out[k] = max(out.get(k, 0), y)
    return out


def no_older(name, head, rows):
    """Stops a refresh that would replace a table with data from earlier years."""
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig", newline="") as f:
        old_head, *old = csv.reader(f)
    a, b = latest(old_head, old), latest(head, rows)
    for k in a:
        if k in b and b[k] < a[k]:
            raise RuntimeError(f"only older data was found, {b[k]} instead of {a[k]}, for {k or name}")


def save(name, head, rows):
    if not rows:
        raise RuntimeError("no rows for " + name)
    no_older(name, head, rows)
    head, rows = stamp(name, list(head), rows)
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, name + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    os.replace(tmp, os.path.join(OUT, name))
    print(f"  {name}: {len(rows)} rows")


def newest(make, back=5):
    for y in range(TODAY.year, TODAY.year - back, -1):
        try:
            get(make(y), timeout=60)
            return y
        except OSError as e:
            if not missing(e):
                raise
            continue
    raise RuntimeError("no published year found")


# ---- Census survey -------------------------------------------------------
def table_url(y, t):
    return f"{W2}/acs/summary_file/{y}/table-based-SF/data/5YRData/acsdt5y{y}-{t}.dat"


def table(y, t):
    keep, head = {}, None
    f = big(table_url(y, t))
    for line in io.TextIOWrapper(f, "utf-8"):
        p = line.rstrip("\n").split("|")
        if head is None:
            head = p
        elif p[0] == "0100000US" or p[0].startswith(("0400000US55", "0500000US55", "1600000US55")):
            keep[p[0]] = dict(zip(head, p))
    return keep


def val(row, t, c, kind="E"):
    try:
        v = float(row[f"{t.upper()}_{kind}{c:03d}"])
    except (KeyError, ValueError, TypeError):
        return None
    if kind == "M" and v in (-555555555, -333333333):   # fixed total or open-ended median
        return 0.0
    return v if v > -100000000 else None


def grade(v, moe):
    """Same rule as the platform: over 15% relative error is marked, over 30% is not reliable."""
    if v is None or moe is None or v == 0:
        return "not reliable"
    r = moe / 1.645 / abs(v)
    return "ok" if r <= .15 else "use with care" if r <= .30 else "not reliable"


def measure(row, t, part, whole):
    ps = [val(row, t, c) for c in part]
    if None in ps:
        return None, None
    pm = math.sqrt(sum((val(row, t, c, "M") or 0) ** 2 for c in part))
    if not whole:
        return ps[0], val(row, t, part[0], "M")
    ws = [val(row, t, c) for c in whole]
    if None in ws or not sum(ws):
        return None, None
    p, w = sum(ps) / sum(ws), sum(ws)
    wm = math.sqrt(sum((val(row, t, c, "M") or 0) ** 2 for c in whole))
    x = pm ** 2 - p ** 2 * wm ** 2
    if x < 0:
        x = pm ** 2 + p ** 2 * wm ** 2
    return 100 * p, 100 * math.sqrt(x) / w


def labels(y, t):
    d = json.loads(get(f"https://api.census.gov/data/{y}/acs/acs5/groups/{t.upper()}.json"))["variables"]
    return {k[len(t) + 1:-1]: v["label"].replace("Estimate!!", "") for k, v in d.items() if k.upper().startswith(t.upper()) and k.endswith("E") and k[-4:-1].isdigit()}


def names(y):
    out = {}
    raw = get(f"{W2}/acs/summary_file/{y}/table-based-SF/documentation/Geos{y}5YR.txt", timeout=120).decode("utf-8", "replace").splitlines()
    head = raw[0].split("|")
    g, n = head.index("GEO_ID"), head.index("NAME")
    for l in raw[1:]:
        p = l.split("|")
        if len(p) > max(g, n) and (p[g] == "0100000US" or p[g].startswith(("0400000US55", "0500000US55", "1600000US55"))):
            out[p[g]] = p[n].replace(", Wisconsin", "")
    return out


def acs():
    y = newest(lambda y: f"https://api.census.gov/data/{y}/acs/acs5/groups/B02001.json")
    while True:
        try:
            nm = names(y)
            break
        except urllib.error.HTTPError as e:
            if not missing(e):
                raise
            y -= 1
    period = f"{y - 4}-{y}"
    need = sorted({m[2] for m in M.values()})
    allt = need + [t[:-1] + "h" for t in need if t.endswith("b")] + ["b02023", "b02025", "b04006", "b05006"]
    with ThreadPoolExecutor(6) as ex:
        T = dict(zip(allt, ex.map(lambda t: table(y, t), allt)))
    kind = lambda g: "Nation" if g == "0100000US" else {"04": "State", "05": "County", "16": "City or village"}[g[:2]]
    black = {g: val(r, "b02001", 3) or 0 for g, r in T["b02001"].items()}
    rows = []
    for mid, (title, area, t, part, whole, better, unit) in M.items():
        us = measure(T[t]["0100000US"], t, part, whole)[0]
        for g, r in T[t].items():
            if black.get(g, 0) < 250:
                continue
            v, e = measure(r, t, part, whole)
            q = grade(v, e)
            if v is not None and unit == "%" and q != "ok" and v > 50:   # judge high rates by their smaller side
                q = grade(100 - v, e) if v < 100 else "not reliable"
            wv = measure(T[t[:-1] + "h"][g], t[:-1] + "h", part, whole)[0] if t.endswith("b") and g in T[t[:-1] + "h"] else None
            f = lambda x: "" if x is None else round(x, 1) if unit in ("%", "years") else int(round(x))
            rows.append([area, title, nm.get(g, g), kind(g), period, f(v), f(e), q, f(us) if unit != "people" else "", f(wv), better, unit, int(black[g]),
                         f"U.S. Census Bureau, American Community Survey 5-year, table {t.upper()}", f"https://data.census.gov/table/ACSDT5Y{y}.{t.upper()}?g={g}", table_url(y, t), g])
    order = {"Nation": 0, "State": 1, "County": 2, "City or village": 3}
    rows.sort(key=lambda r: (r[0], r[1], order[r[3]], -r[12]))
    save("black_wisconsin_measures.csv", ["area", "measure", "place", "place type", "years", "black", "margin of error (90%)", "reliability", "black nationwide", "white not hispanic", "better", "unit", "black residents (alone)", "source", "link", "data file", "census place id"], rows)

    rows = []
    for t, what in (("b02023", "Black alone, one group reported"), ("b02025", "Black alone or with another race, group reported alone or with others"), ("b04006", "Reported ancestry, any race"), ("b05006", "Birthplace of residents born outside the U.S., any race")):
        lab = labels(y, t)
        for c, l in sorted(lab.items()):
            l = l.replace("Total:!!", "").replace(":", "")
            parts = l.split("!!")
            if t == "b04006" and not parts[0].startswith(("Subsaharan African", "West Indian")):
                continue
            if t == "b05006" and not ("Africa" in parts[0] or "Caribbean" in l):
                continue
            region = "All" if l == "Total" else "Caribbean" if "Caribbean" in l or "West Indian" in parts[0] or parts[-1] in CARIB else "Africa" if "African" in parts[0] and parts[0] != "African American" or parts[0] == "Africa" or parts[-1] in AFRICAN else "African American or not specified"
            for g, r in T[t].items():
                if g == "0100000US":
                    continue
                v, e = val(r, t, int(c)), val(r, t, int(c), "M")
                if v:
                    rows.append([what, region, "Total" if l == "Total" else parts[-1], " > ".join(parts), nm.get(g, g), kind(g), period, int(v), "" if e is None else int(e), grade(v, e), f"Table {t.upper()}", f"https://data.census.gov/table/ACSDT5Y{y}.{t.upper()}?g={g}", table_url(y, t), g])
    rows.sort(key=lambda r: (r[0], order[r[5]], r[4], -r[7]))
    save("diaspora_census_survey.csv", ["how counted", "region", "group", "full label", "place", "place type", "years", "people", "margin of error (90%)", "reliability", "source", "link", "data file", "census place id"], rows)


def census2020():
    pop = json.loads(get("https://api.census.gov/data/2020/dec/ddhca/variables/POPGROUP.json"))["values"]["item"]
    want = {k: v.strip() for k, v in pop.items() if k.isdigit() and 1224 <= int(k) <= 1359}
    nm = names(2024)
    url = f"{W2}/decennial/2020/data/detailed-dhc-a/2020-ddhc-a.zip"
    z = zipfile.ZipFile(big(url))
    rows = []
    for r in csv.DictReader(io.TextIOWrapper(z.open("ddhca_t01001.csv"), "utf-8")):
        if r["ST"] == "55" and r["REGION_TYPE"] in ("STATE", "COUNTY", "PLACE") and r["ITERID"].lstrip("0") in want and r["COUNT"] not in ("", "0"):
            lab = want[r["ITERID"].lstrip("0")]
            how = "Alone or in any combination" if "alone or in any combination" in lab else "Alone"
            grp = lab.replace(" alone or in any combination", "").replace(" alone", "")
            rows.append([grp, how, nm.get(r["GEOID"], r["GEOID"]), {"STATE": "State", "COUNTY": "County", "PLACE": "City or village"}[r["REGION_TYPE"]], 2020, int(r["COUNT"]), "2020 Census Detailed DHC-A, table T01001", "https://www.census.gov/library/stories/2023/10/2020-census-dhc-a-black-population.html", url, r["GEOID"]])
    o = {"State": 0, "County": 1, "City or village": 2}
    rows.sort(key=lambda r: (r[1], o[r[3]], r[2], -r[5]))
    save("diaspora_2020_census.csv", ["group", "how counted", "place", "place type", "year", "people", "source", "link", "data file", "census place id"], rows)


def people():
    """Black residents by birthplace and Hispanic origin, from Census person records (PUMS), with replicate-weight margins."""
    u = lambda y: f"{W2}/acs/data/pums/{y}/5-Year/csv_pwi.zip"
    for y in range(TODAY.year, TODAY.year - 5, -1):
        try:
            urllib.request.urlopen(urllib.request.Request(u(y), headers=UA, method="HEAD"), timeout=30)
            break
        except OSError as e:
            if not missing(e):
                raise
            continue
    else:
        raise RuntimeError("no person file found")
    d = get(f"{W2}/acs/tech_docs/pums/data_dict/PUMS_Data_Dictionary_{y - 4}-{y}.csv").decode("utf-8", "replace")
    lab = {}
    for r in csv.reader(io.StringIO(d)):
        if len(r) > 6 and r[0] == "VAL" and r[1] in ("POBP", "HISP"):
            lab[r[1], int(r[4]) if r[4].isdigit() else r[4]] = r[6]
    z = zipfile.ZipFile(big(u(y)))
    f = io.TextIOWrapper(z.open([n for n in z.namelist() if n.endswith("p55.csv")][0]), "utf-8")
    rd = csv.reader(f)
    h = {c: i for i, c in enumerate(next(rd))}
    W = [h["PWGTP"]] + [h[f"PWGTP{i}"] for i in range(1, 81)]
    T = {}

    def add(key, w):
        t = T.setdefault(key, [0] * 82)
        t[81] += 1
        for i in range(81):
            t[i] += w[i]
    for r in rd:
        if r[h["RACBLK"]] != "1":
            continue
        w = [int(r[i]) for i in W]
        b, his, age = int(r[h["POBP"]]), int(r[h["HISP"]]), int(r[h["AGEP"]])
        region = ("Born in the U.S. or to U.S. parents abroad" if r[h["NATIVITY"]] == "1" else "Born in Africa" if 400 <= b <= 469 else
                  "Born in the Caribbean" if 321 <= b <= 344 else "Born in Latin America" if 303 <= b <= 374 else "Born elsewhere abroad")
        for race in ["Black alone or with another race"] + (["Black alone"] if r[h["RAC1P"]] == "2" else []):
            add((race, "Everyone", "All Black residents", ""), w)
            add((race, "Birth region", region, ""), w)
            if r[h["NATIVITY"]] == "2":
                add((race, "Birth country", lab.get(("POBP", b), str(b)), ""), w)
            add((race, "Hispanic origin", "Not Hispanic or Latino" if his == 1 else "Hispanic or Latino, any origin", ""), w)
            if his > 1:
                add((race, "Hispanic origin detail", lab.get(("HISP", his), str(his)), ""), w)
            for grp in ("All Black residents", region):
                def o(name, inn, yes):
                    if inn:
                        add((race, "whole", grp, name), w)
                        if yes:
                            add((race, "part", grp, name), w)
                o("Adults 25+ with a bachelor's degree or higher", age >= 25, (r[h["SCHL"]] or "0") >= "21")
                o("Below the poverty line", r[h["POVPIP"]] != "", int(r[h["POVPIP"]] or 0) < 100)
                o("Unemployment rate, age 16+", r[h["ESR"]] in "123" and r[h["ESR"]] != "", r[h["ESR"]] == "3")
                if r[h["NATIVITY"]] == "2" or grp == "All Black residents":
                    o("U.S. citizens, adults 18+", age >= 18, r[h["CIT"]] != "5")
    moe = lambda a: 1.645 * math.sqrt(4 / 80 * sum((x - a[0]) ** 2 for x in a[1:81]))
    src = ["Census Bureau, ACS 5-year person records (PUMS)", "https://www.census.gov/programs-surveys/acs/microdata.html", u(y)]
    rows = []

    def q(v, e, n):
        return "not reliable" if n < 30 else grade(v, e)
    for (race, k, g, m), t in T.items():
        if k == "part":
            continue
        if k == "whole":
            p = T.get((race, "part", g, m), [0] * 82)
            v = [100 * a / b if b else 0 for a, b in zip(p[:81], t[:81])]
            c = grade(min(v[0], 100 - v[0]), moe(v)) if t[81] >= 30 else "not reliable"
            rows.append([race, "Conditions by birth region", g, m, f"{y - 4}-{y}", round(v[0], 1), round(moe(v), 1), "%", t[81], c] + src)
        else:
            rows.append([race, k, g, "People", f"{y - 4}-{y}", t[0], round(moe(t)), "people", t[81], q(t[0], moe(t), t[81])] + src)
    rows.sort(key=lambda r: (r[0] == "Black alone", ["Everyone", "Birth region", "Birth country", "Hispanic origin", "Hispanic origin detail", "Conditions by birth region"].index(r[1]), r[3], -r[5]))
    save("diaspora_black_by_birthplace.csv", ["who is counted", "grouped by", "group", "measure", "years", "value", "margin of error (90%)", "unit", "people surveyed", "reliability", "source", "link", "data file"], rows)


def business():
    base = lambda y, k: f"{W2}/abs/data/{y}/AB{y % 100}00{k}01.zip"
    y = None
    for t in range(TODAY.year, TODAY.year - 5, -1):
        try:
            urllib.request.urlopen(urllib.request.Request(base(t, "CSA"), headers=UA, method="HEAD"), timeout=30)
            y = t
            break
        except OSError as e:
            if not missing(e):
                raise
            continue
    if not y:
        raise RuntimeError("no business file found")
    rows = []
    for k, title in (("CSA", "Businesses with employees"), ("NESD", "Businesses without employees")):
        try:
            z = zipfile.ZipFile(big(base(y, k)))
        except urllib.error.HTTPError as e:
            if not missing(e):
                raise
            print("  not published yet:", base(y, k))
            continue
        with z.open([n for n in z.namelist() if n.endswith(".dat")][0]) as raw:
            f = io.TextIOWrapper(raw, "utf-8")
            head = f.readline().lstrip("#").rstrip("\n").split("|")
            for line in f:
                if "|40|Black or African American|" not in line or "US" not in line[:14]:
                    continue
                r = dict(zip(head, line.rstrip("\n").split("|")))
                wis = r["GEO_ID"].startswith(("0400000US55", "0500000US55", "E600000US55")) or r["GEO_ID"].startswith("31") and re.search(r"\bWI\b", r["GEO_LABEL"])
                if not wis or r["ETH_GROUP"] != "001" or r["VET_GROUP"] != "001" or len(r["NAICS2022"]) > 2 and "-" not in r["NAICS2022"]:
                    continue
                firm, rev = ("FIRMPDEMP", "RCPPDEMP") if k == "CSA" else ("FIRMNOPD", "RCPNOPD")
                if not r[firm]:
                    continue
                num = lambda c: int(float(r[c])) if r.get(c) else ""
                rows.append([title, r["GEO_LABEL"].replace(", Wisconsin", ""), {"04": "State", "05": "County", "31": "Metro area", "E6": "City, village or town"}.get(r["GEO_ID"][:2], "Other area"), r["SEX_LABEL"], r["NAICS2022_LABEL"], r["YEAR"], num(firm), num(rev), num("EMP") if k == "CSA" else "", num("PAYANN") if k == "CSA" else "", r.get("FIRMPDEMP_S", "") if k == "CSA" else "", f"Census Bureau, {'Annual Business Survey' if k == 'CSA' else 'Nonemployer Statistics by Demographics'}", "https://www.census.gov/programs-surveys/abs.html" if k == "CSA" else "https://www.census.gov/programs-surveys/abs/data/nesd.html", base(y, k), r["GEO_ID"]])
    o = {"State": 0, "Metro area": 1, "County": 2, "City, village or town": 3, "Other area": 4}
    rows.sort(key=lambda r: (r[0], o[r[2]], r[1], r[3] != "Total", r[4] != "Total for all sectors", -r[6]))
    save("black_owned_businesses.csv", ["type", "place", "place type", "owner sex", "industry", "year", "businesses", "sales ($1,000)", "employees", "payroll ($1,000)", "relative standard error of businesses (%)", "source", "link", "data file", "census place id"], rows)


def hmda():
    api = "https://ffiec.cfpb.gov/v2/data-browser-api/view/aggregations?"
    B, W = "Black or African American", "White"

    def ask(where, y):
        u = api + urllib.parse.urlencode({**where, "years": y, "actions_taken": "1,2,3", "races": f"{B},{W}"}, quote_via=urllib.parse.quote, safe=",")
        d = json.loads(get(u))
        c = {(a["races"], a["actions_taken"]): (int(a["count"]), a["sum"]) for a in d["aggregations"]}
        r = []
        for race in (B, W):
            made, no, den = (c.get((race, a), (0, 0)) for a in "123")
            t = made[0] + no[0] + den[0]
            r += [t, made[0], int(made[1]), den[0], round(100 * den[0] / t, 1) if t else ""]
        return r, u
    rows, last = [], None
    for y in range(2018, TODAY.year + 1):
        try:
            r, u = ask({"states": "WI"}, y)
        except (OSError, KeyError, ValueError):
            continue
        if r[0]:
            rows.append(["Wisconsin", "State", y] + r + ["ok", "FFIEC HMDA Data Browser", "https://ffiec.cfpb.gov/data-browser/", u])
            last = y
        time.sleep(.5)
    pops = {}
    p = os.path.join(OUT, "black_wisconsin_measures.csv")
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8-sig")):
            if r["place type"] == "County" and int(r["black residents (alone)"]) >= 1000:
                pops[r["census place id"][-5:]] = r["place"]
    for f, name in pops.items():
        r, u = ask({"counties": f}, last)
        rows.append([name, "County", last] + r + ["ok" if r[0] >= 100 else "use with care" if r[0] >= 50 else "not reliable", "FFIEC HMDA Data Browser", "https://ffiec.cfpb.gov/data-browser/", u])
        time.sleep(.5)
    save("home_loans.csv", ["place", "place type", "year", "black applications decided", "black loans made", "black dollars loaned", "black denied", "black denial rate (%)", "white applications decided", "white loans made", "white dollars loaned", "white denied", "white denial rate (%)", "reliability", "source", "link", "api"], rows)


def brfss():
    q = urllib.parse.urlencode({"locationabbr": "WI", "break_out": "Black, non-Hispanic", "$limit": 5000})
    u = "https://data.cdc.gov/resource/dttw-5yxu.json?" + q
    d = [r for r in json.loads(get(u)) if r.get("data_value")]
    d = sorted(d, key=lambda r: (r["class"], r["topic"], r["question"], r.get("response", ""), -int(r["year"])))
    save("adult_health_survey.csv", ["topic", "detail", "question", "answer", "year", "black, not hispanic (%)", "low (95%)", "high (95%)", "people surveyed", "source", "link", "api"],
         [[r["class"], r["topic"], r["question"], r.get("response", ""), r["year"], r["data_value"], r.get("confidence_limit_low", ""), r.get("confidence_limit_high", ""), r.get("sample_size", ""), "CDC BRFSS prevalence data", "https://data.cdc.gov/d/dttw-5yxu", u] for r in d])


def naep():
    """National reading and math test, Wisconsin and nation, by race."""
    rows = []
    for subj, scale in (("reading", "RRPCM"), ("mathematics", "MRPCM")):
        for grade_ in (4, 8):
            for y in range(2003, TODAY.year + 1):
                if y not in (2003, 2005, 2007, 2009, 2011, 2013, 2015, 2017, 2019) and y < 2022:
                    continue
                if y > 2022 and y % 2:
                    continue
                u = f"https://www.nationsreportcard.gov/Dataservice/GetAdhocData.aspx?type=data&subject={subj}&grade={grade_}&subscale={scale}&variable=SDRACE&jurisdiction=WI,NP&stattype=MN:MN&Year={y}"
                try:
                    d = json.loads(get(u, tries=2))["result"]
                except (OSError, ValueError, KeyError):
                    continue
                if isinstance(d, str):
                    continue
                for r in d:
                    if r["isStatDisplayable"] == 1 and r["varValueLabel"] in ("Black", "White", "Hispanic", "Asian/Pacific Islander"):
                        rows.append([subj, grade_, y, "Wisconsin" if r["jurisdiction"] == "WI" else "Nation (public schools)", r["varValueLabel"], round(r["value"], 1), "NCES, Nation's Report Card", "https://www.nationsreportcard.gov/", u])
    save("school_reading_math.csv", ["subject", "grade", "year", "place", "group", "average score", "source", "link", "api"], rows)


def bls():
    u = "https://api.bls.gov/publicAPI/v2/timeseries/data/LASST550000000000003"
    a = json.loads(get(u))
    if a.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError("BLS daily limit reached; try again tomorrow" if "threshold" in str(a.get("message")) else str(a.get("message")))
    d = a["Results"]["series"][0]["data"]
    save("wisconsin_unemployment_monthly.csv", ["year", "month", "all residents (%)", "source", "api"], [[r["year"], r["periodName"], r["value"] if r["value"] != "-" else "NOT AVAILABLE", "BLS Local Area Unemployment Statistics, seasonally adjusted", u] for r in d])


# ---- Health, birth, trials and child care --------------------------------
def csvrows(url):
    return list(csv.DictReader(io.StringIO(get(url, timeout=120).decode("utf-8-sig", "replace"))))


def workbook(url):
    """Read an Excel file into {sheet name: [[cell, ...], ...]} without extra software."""
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(io.BytesIO(get(url, timeout=120)))
    n = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    st = ["".join(t.text or "" for t in s.iter(n + "t")) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    rel = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for s in ET.fromstring(z.read("xl/workbook.xml")).iter(n + "sheet"):
        p = rel[s.get(rid)].lstrip("/")
        rows = []
        for r in ET.fromstring(z.read(p if p.startswith("xl/") else "xl/" + p)).iter(n + "row"):
            row = []
            for c in r:
                col = 0
                for ch in re.match("[A-Z]+", c.get("r")).group():
                    col = col * 26 + ord(ch) - 64
                v = c.find(n + "v")
                x = "" if v is None else v.text or ""
                if c.get("t") == "s" and x:
                    x = st[int(x)]
                elif c.get("t") == "inlineStr":
                    x = "".join(t.text or "" for t in c.iter(n + "t"))
                row += [""] * (col - len(row) - 1) + [x.strip()]
            rows.append(row)
        out[s.get("name")] = rows
    return out


def tidy(x, places=1):
    try:
        f = round(float(x), places)
        return int(f) if f == int(f) and places == 0 else f
    except (TypeError, ValueError):
        return "NOT SHOWN" if str(x).startswith(("<", "-", "*")) or x in ("", None) else x


def tables(html):
    """Every table on a web page as rows of plain text."""
    out = []
    for t in re.findall(r"<table.*?</table>", html, re.S | re.I):
        out.append([[re.sub(r"\s+", " ", re.sub(r"<[^>]+>|&nbsp;", " ", c)).strip() for c in re.findall(r"<t[hd][ >].*?</t[hd]>", r, re.S | re.I)] for r in re.findall(r"<tr.*?</tr>", t, re.S | re.I)])
    return out


def births():
    base = "https://www.dhs.wisconsin.gov/stats/births/{}-birth-table.xlsx"
    y = newest(lambda y: base.format(y))
    u = base.format(y)
    W = workbook(u)
    src = ["Wisconsin DHS, Annual Birth and Infant Mortality tables", "https://www.dhs.wisconsin.gov/stats/births/index.htm", u]
    rows = []

    def sheet(title):
        for k, r in W.items():
            if r and r[0] and title.lower() in r[0][0].lower():
                head = next(i for i, x in enumerate(r) if len([c for c in x if c]) > 3)
                return k, [c.replace("\n", " ") for c in r[head]], [x + [""] * 25 for x in r[head + 1:] if x and x[0]]
        raise RuntimeError("table not found: " + title)

    def put(topic, detail, place, kind, years, black, white, everyone, unit, tab, places=1):
        rows.append([topic, detail, place, kind, years, tidy(black, places), tidy(white, places), tidy(everyone, places), unit, tab] + src)
    k, h, R = sheet("Infant Deaths and Mortality Rates by Race")
    b = [h.index(x) for x in ("WI Black Num", "WI Black Rate", "WI White Num", "WI White Rate", "WI Num", "WI Rate", "U.S. Black Rate")]
    for r in R:
        if re.fullmatch(r"\d{4}", r[0]):
            put("Infant deaths", "Babies who died before age 1", "Wisconsin", "State", r[0], r[b[0]], r[b[2]], r[b[4]], "deaths", k, 0)
            put("Infant deaths", "Infant mortality rate", "Wisconsin", "State", r[0], r[b[1]], r[b[3]], r[b[5]], "per 1,000 births", k)
            put("Infant deaths", "Infant mortality rate, Black babies nationwide", "United States", "Nation", r[0], r[b[6]], "", "", "per 1,000 births", k)
    k, h, R = sheet("Three-year infant death rates")
    c = [next(i for i, x in enumerate(h) if x.startswith(s)) for s in ("Black", "White", "Total")]
    for r in R:
        if re.match(r"\d{4}", r[0]):
            put("Infant deaths", "Infant mortality rate, three-year average", "Wisconsin", "State", r[0].replace("\u2013", "-"), r[c[0]], r[c[1]], r[c[2]], "per 1,000 births", k)
    k, h, R = sheet("Percentage of low birth weight births by race")
    c = [next(i for i, x in enumerate(h) if x.startswith(s)) for s in ("Black", "White", "Total")]
    for r in R:
        if re.fullmatch(r"\d{4}", r[0]):
            put("Low birth weight", "Babies under 5.5 pounds", "Wisconsin", "State", r[0], r[c[0]], r[c[1]], r[c[2]], "%", k)
    k, h, R = sheet("Births by Race/Ethnicity of Mother and Selected Characteristics")
    c = [h.index(x) for x in ("Num Non-Hispanic Black", "Pct Non-Hispanic Black", "Num Non-Hispanic White", "Pct Non-Hispanic White", "Num Total", "Pct Total")]
    for r in R:
        d = f"{r[0]}: {r[1]}" if r[0] != r[1] else "All births"
        put("Births by characteristic", d, "Wisconsin", "State", y, r[c[0]], r[c[2]], r[c[4]], "births", k, 0)
        if r[0] != r[1]:
            put("Births by characteristic", d, "Wisconsin", "State", y, r[c[1]], r[c[3]], r[c[5]], "% of births", k)
    k, h, R = sheet("Births by Race/Ethnicity of Mother and County")
    c = [h.index(x) for x in ("Num Non-Hispanic Black", "Num Non-Hispanic White", "Total")]
    for r in R:
        if r[0] != "Total" and r[2] and r[c[0]] not in ("", "0"):
            put("Births by county", "All births", r[0], "County", y, r[c[0]], r[c[1]], r[c[2]], "births", k, 0)
    k, h, R = sheet("Births by Principal Source of Payment")
    d = {r[1]: r for r in R}
    for i in range(3, len(h) - 1, 2):
        if h[i + 1].endswith("Pct"):
            who = h[i + 1][:-4].replace("Medicare", "Medicaid (printed as Medicare in the source)")
            put("Who paid for the birth", who, "Wisconsin", "State", y, d["Non-Hispanic Black"][i + 1], d["Non-Hispanic White"][i + 1], d["Total"][i + 1], "% of births", k)
    web = "https://www.dhs.wisconsin.gov/wish/infant-mortality/measures.htm"
    for r in tables(get(web).decode("utf-8", "replace"))[0][1:]:
        if re.fullmatch(r"\d{4}", r[0]):
            rows.append(["Infant deaths", "Infant mortality rate, long series", "Wisconsin", "State", r[0], tidy(r[1], 1), tidy(r[2], 1), "", "per 1,000 births", "First table on the page", "Wisconsin DHS, WISH infant mortality results", web, web])
    save("births_and_infant_deaths.csv", ["topic", "detail", "place", "place type", "years", "black", "white", "everyone", "unit", "table in file", "source", "link", "data file"], rows)


def soc(ds, **q):
    u = f"https://data.cdc.gov/resource/{ds}.json?" + urllib.parse.urlencode({"$" + k: v for k, v in {**q, "limit": 50000}.items()})
    return json.loads(get(u, timeout=120)), u


def disease():
    ds = "hksd-2xuw"
    d, u = soc(ds, where="locationabbr='WI' and stratification1 in('Black, non-Hispanic','White, non-Hispanic') and datavalue is not null")
    key = lambda r: tuple(r.get(k, "") for k in ("topic", "question", "yearstart", "yearend", "datavaluetype", "datavalueunit"))
    white = {key(r): r["datavalue"] for r in d if r["stratification1"].startswith("White")}
    rows = []
    for r in d:
        if r["stratification1"].startswith("Black"):
            t, q, a, b, vt, unit = key(r)
            rows.append([t, q, a if a == b else f"{a}-{b}", vt, r["datavalue"], r.get("lowconfidencelimit", ""), r.get("highconfidencelimit", ""), white.get(key(r), ""), unit, "CDC Chronic Disease Indicators", f"https://data.cdc.gov/d/{ds}", u])
    rows.sort(key=lambda r: (r[0], r[1], r[3], -int(r[2][:4])))
    save("chronic_disease.csv", ["topic", "measure", "years", "how measured", "black, not hispanic", "low (95%)", "high (95%)", "white, not hispanic", "unit", "source", "link", "api"], rows)


def deaths():
    rows = []
    base = "https://www.dhs.wisconsin.gov/stats/deaths/{}-death-tables.xlsx"
    y = newest(lambda y: base.format(y))
    u, page = base.format(y), "https://www.dhs.wisconsin.gov/stats/deaths/index.htm"
    for k, R in workbook(u).items():
        if R and R[0] and "mortality rates by race/ethnicity" in R[0][0].lower():
            h = next(r for r in R if r and r[0].startswith("Race"))
            f = {r[0]: r for r in R if r}
            for i, yr in enumerate(h):
                if re.fullmatch(r"\d{4}(\.0)?", yr):
                    rows.append(["All causes", "Wisconsin", "State", yr[:4], tidy(f["Non-Hispanic Black"][i]), tidy(f["Non-Hispanic White"][i]), "", "per 100,000, age-adjusted", "Wisconsin DHS, Annual Death tables", page, u])
        if R and R[0] and "number of deaths and age-adjusted rates by demographics" in R[0][0].lower():
            f = {r[0]: r for r in R if r}
            rows.append(["All causes", "Wisconsin", "State", str(y), tidy(f["Non-Hispanic Black"][1], 0), tidy(f["Non-Hispanic White"][1], 0), "", "deaths", "Wisconsin DHS, Annual Death tables", page, u])
    for ds, what in (("mri7-5jtw", "Heart disease, adults 35 and older"), ("y5ii-knwc", "Stroke, adults 35 and older")):
        d, u = soc(ds, where="locationabbr='WI' and data_value is not null and (stratification2 like '%Black%' or stratification2 like '%White%')")
        us, _ = soc(ds, where="geographiclevel='Nation' and stratification2 like '%Black%' and data_value is not null")
        nat = {r["stratification1"]: r["data_value"] for r in us}
        w = {(r["locationid"], r["stratification1"]): r["data_value"] for r in d if "White" in r["stratification2"]}
        for r in d:
            if "Black" in r["stratification2"]:
                s = r["stratification1"]
                mid = int(r["year"])
                place = "Wisconsin" if r["geographiclevel"] == "State" else r["locationdesc"]
                rows.append([what + ("" if s == "Overall" else ", " + {"Male": "men", "Female": "women"}.get(s, s.lower())), place, r["geographiclevel"], f"{mid - 1}-{mid + 1}", r["data_value"], w.get((r["locationid"], s), ""), nat.get(s, ""), "per 100,000, age-adjusted", "CDC, " + r["topic"] + " by county", f"https://data.cdc.gov/d/{ds}", u])
    rows.sort(key=lambda r: (r[0], r[2] != "State", r[1], r[3]))
    save("deaths.csv", ["cause", "place", "place type", "years", "black", "white", "black nationwide", "unit", "source", "link", "data file"], rows)


SITES = {"001": "All cancers", "071": "Bladder", "076": "Brain and nervous system", "055": "Breast (women)", "057": "Cervix (women)", "020": "Colon and rectum", "017": "Esophagus", "072": "Kidney", "090": "Leukemia", "035": "Liver", "047": "Lung", "053": "Melanoma", "086": "Non-Hodgkin lymphoma", "003": "Mouth and throat", "061": "Ovary (women)", "040": "Pancreas", "066": "Prostate (men)", "018": "Stomach", "080": "Thyroid", "058": "Uterus (women)"}


def cancer():
    def ask(kind, area, fips, site, race, sex):
        page = "incidencerates" if kind == "New cases" else "deathrates"
        q = {"stateFIPS": fips, "areatype": area, "cancer": site, "race": race, "sex": sex, "age": "001", "year": "0", "type": "incd" if kind == "New cases" else "death", "sortVariableName": "rate", "sortOrder": "default"}
        if kind == "New cases":
            q["stage"] = "999"
        link = f"https://statecancerprofiles.cancer.gov/{page}/index.php?" + urllib.parse.urlencode(q)
        raw = get(link + "&output=1").decode("utf-8", "replace").splitlines()
        i = next((i for i, l in enumerate(raw) if l.startswith(("State,FIPS", "County,FIPS", "State, FIPS", "County, FIPS"))), None)
        if i is None:
            return {}, "", link
        years = re.search(r"\d{4}-\d{4}", "\n".join(raw[:i])).group()
        R = list(csv.reader(raw[i:]))
        c = next(j for j, x in enumerate(R[0]) if x.startswith("Age-Adjusted"))
        n = next(j for j, x in enumerate(R[0]) if x.startswith("Average Annual Count"))
        t = next(j for j, x in enumerate(R[0]) if x.startswith("Recent Trend"))
        out = {}
        for r in R[1:]:
            if len(r) > t and re.fullmatch(r"\d{5}", r[1].strip()):
                v = lambda x: re.sub(r"[^\d.]", "", x) if re.match(r"\s*[\d.,]+", x) else ""
                if v(r[c]):
                    out[r[1].strip()] = (re.sub(r"\s*\(\d+\)$", "", r[0]), v(r[c]), v(r[c + 1]), v(r[c + 2]), v(r[n]), r[t].strip() if r[t].strip() in ("rising", "falling", "stable") else "")
        return out, years, link
    jobs = []
    for kind in ("New cases", "Deaths"):
        for s, name in SITES.items():
            sex = "2" if "(women)" in name else "1" if "(men)" in name else "0"
            jobs.append((kind, "state", "00", s, name, sex))
            if s in ("001", "055", "020", "047", "066"):
                jobs.append((kind, "county", "55", s, name, sex))

    def one(j):
        kind, area, fips, s, name, sex = j
        b, years, link = ask(kind, area, fips, s, "28", sex)
        w = ask(kind, area, fips, s, "07", sex)[0]
        o = []
        for f, r in b.items():
            if f in ("55000", "00000") if area == "state" else f.startswith("55") and f != "55000":
                rank = ""
                if f == "55000":
                    order = sorted((float(x[1]) for g, x in b.items() if g != "00000"), reverse=True)
                    rank = f"{order.index(float(r[1])) + 1} of {len(order)}"
                o.append([kind, name, {"55000": "Wisconsin", "00000": "United States"}.get(f, r[0]), "Nation" if f == "00000" else "State" if f == "55000" else "County", years, r[1], r[2], r[3], w.get(f, ("", ""))[1], r[4], r[5], rank, "per 100,000 a year, age-adjusted", "NCI and CDC, State Cancer Profiles", link])
        return o
    with ThreadPoolExecutor(4) as ex:
        rows = [r for o in ex.map(one, jobs) for r in o]
    p = {"State": 0, "Nation": 1, "County": 2}
    rows.sort(key=lambda r: (r[0] == "Deaths", r[1] != "All cancers", r[1], p[r[3]], -float(r[5])))
    save("cancer.csv", ["new cases or deaths", "cancer", "place", "place type", "years", "black, not hispanic", "low (95%)", "high (95%)", "white, not hispanic", "black cases or deaths a year", "recent trend", "rank among states shown (1 is highest)", "unit", "source", "link"], rows)


def tracking():
    """Wisconsin environmental health tracking: asthma, chronic lung disease and childhood lead."""
    rows = []
    for f, name in (("asthma", "Asthma"), ("copd", "Chronic lung disease (COPD), adults")):
        u, page = f"https://www.dhs.wisconsin.gov/epht/{f}-state.csv", f"https://www.dhs.wisconsin.gov/epht/{f}.htm"
        T = {}
        for r in csvrows(u):
            r = {re.sub("[^a-z]", "", k.lower()): v for k, v in r.items() if k}
            v = r.get("ageadjustedrate") or r.get("ageadjrate")
            if r["race"] in ("Black", "White") and v:
                T.setdefault((r["topic"], r["year"]), {})[r["race"]] = v
        for (t, y), v in T.items():
            if "Black" in v:
                rows.append([name, t, y, tidy(v["Black"]), tidy(v.get("White", "")), "", "per 10,000 people, age-adjusted", "Wisconsin DHS, Environmental Public Health Tracking", page, u])
    u, page = "https://www.dhs.wisconsin.gov/epht/childhood-lead-state.csv", "https://www.dhs.wisconsin.gov/epht/lead.htm"
    T = {}
    for r in csvrows(u):
        if r["Race Ethnicity"]:
            T.setdefault((r["BLL"], r["Year"]), {})[r["Race Ethnicity"]] = r
    for (b, y), v in T.items():
        k, w = v.get("Black or African American"), v.get("White")
        if k:
            rows.append(["Childhood lead poisoning", f"Tested children at or above {b.replace('mcg/dL', 'micrograms per deciliter')}", y, tidy(k["Perc Poisoned"]), tidy(w["Perc Poisoned"]) if w else "", tidy(k["Poisoned"], 0), "% of children tested", "Wisconsin DHS, Environmental Public Health Tracking", page, u])
    rows.sort(key=lambda r: (r[0], r[1], -int(r[2])))
    save("asthma_lung_lead.csv", ["condition", "measure", "year", "black", "white", "black children counted", "unit", "source", "link", "data file"], rows)


def vaccines():
    rows = []
    for ds, who in (("fhky-rtsk", "Children, by birth year"), ("vh55-3he6", "Flu and other seasonal shots")):
        d, u = soc(ds, where="geography='Wisconsin' and (dimension like 'Black%' or dimension like 'White%')")
        key = lambda r: (r["vaccine"], r.get("dose", ""), r["year_season"], r.get("month", ""))
        w = {key(r): r.get("coverage_estimate", "") for r in d if r["dimension"].startswith("White")}
        b = [r for r in d if r["dimension"].startswith("Black")]
        if ds == "vh55-3he6":      # keep the last month of each season, all ages where given
            last = {}
            for r in b:
                k = (r["vaccine"], r["year_season"])
                m = (int(r["month"]) - 8) % 12
                if m > last.get(k, (-1, 0))[0]:
                    last[k] = (m, r["month"])
            b = [r for r in b if r["month"] == last[r["vaccine"], r["year_season"]][1]]
        for r in b:
            n = str(r.get("population_sample_size", ""))
            v = r.get("coverage_estimate", "")
            try:
                if float(v) == 0:      # the source prints 0 where it has no usable estimate
                    continue
            except ValueError:
                continue
            ci = r.get("_95_ci", "")
            rows.append([who, r["vaccine"], r.get("dose", ""), r["year_season"], v, ci, w.get(key(r), "") if re.fullmatch(r"[\d.]+", w.get(key(r), "")) else "NOT AVAILABLE", n, "use with care" if n.isdigit() and int(n) < 100 else "ok", "CDC vaccination surveys", f"https://data.cdc.gov/d/{ds}", u])
    rows.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
    save("vaccination.csv", ["who", "vaccine", "dose", "years or season", "black, not hispanic (%)", "range (95%)", "white, not hispanic (%)", "people surveyed", "reliability", "source", "link", "api"], rows)


GROUPS = [("Sickle cell", r"sickle"), ("Kidney", r"kidney|renal|nephro|dialysis"), ("Breast cancer", r"breast"), ("Prostate cancer", r"prostat"), ("Lung cancer", r"lung (cancer|carc|neop)|non.?small|small cell"), ("Colorectal cancer", r"colorectal|colon |rectal"),
          ("Blood cancers", r"leuk|lymph|myelo|hematologic"), ("Other cancers", r"cancer|carcin|tumou?r|neoplas|sarcoma|glio|melanoma|metasta|oncolog"), ("Pregnancy and birth", r"pregnan|preterm|postpartum|labor|preeclamp|birth|matern"), ("Newborns and infants", r"neonat|infant|newborn|prematur"),
          ("Heart, stroke and blood pressure", r"heart|cardi|hypertens|stroke|atrial|coronary|blood pressure|aort|vascular"), ("Diabetes and obesity", r"diabet|obes|glyc|overweight"), ("Lupus", r"lupus"), ("Asthma and lung disease", r"asthma|copd|pulmon|respirat|cystic fib"),
          ("Alzheimer's and brain health", r"alzheim|dement|cognit|parkinson|multiple scler|epilep|migraine"), ("Mental health", r"depress|anxiety|ptsd|post.?traumatic|schizo|bipolar|suicid|psych|autis|adhd"), ("Substance use", r"opioid|alcohol|smok|tobacco|nicotine|substance|addict|vaping|cannabis"),
          ("HIV and infections", r"hiv|hepatitis|infect|covid|sepsis|influenza|vaccin|pneumonia"), ("Transplant", r"transplant"), ("Injury and pain", r"injur|trauma|pain|fractur|concuss")]
BLACK_WORDS = r"african[ -]american|\bblack (women|men|adults|people|patients|communit|birth|mother|youth|famil|individual|participants|and |or |american)|race disparit|racial"


def trials():
    base = "https://clinicaltrials.gov/api/v2/studies?"

    def pull(size, **q):
        out, tok = [], None
        while True:
            u = base + urllib.parse.urlencode({"query.locn": "AREA[LocationState]Wisconsin", "pageSize": size, **q, **({"pageToken": tok} if tok else {})})
            d = json.loads(get(u, timeout=180))
            out += d["studies"]
            tok = d.get("nextPageToken")
            if not tok:
                return out
    api = base + "query.locn=AREA%5BLocationState%5DWisconsin&filter.overallStatus=RECRUITING"
    sec = lambda s, m: s["protocolSection"].get(m, {})
    group = lambda t: next((g for g, x in GROUPS if re.search(x, t.lower())), "Other")
    rows = []
    for s in pull(500, **{"filter.overallStatus": "RECRUITING", "fields": "NCTId,BriefTitle,OfficialTitle,Keyword,BriefSummary,Condition,LeadSponsorName,LocationCity,LocationState,LocationFacility,LocationStatus,StudyType,Phase,MinimumAge,MaximumAge,LastUpdatePostDate"}):
        i = sec(s, "identificationModule")
        loc = [l for l in sec(s, "contactsLocationsModule").get("locations", []) if l.get("state") == "Wisconsin" and l.get("status", "RECRUITING") == "RECRUITING"]
        if not loc:
            continue
        cond = sec(s, "conditionsModule")
        c = "; ".join(cond.get("conditions", []))
        text = " ".join([i.get("briefTitle", ""), i.get("officialTitle", ""), " ".join(cond.get("keywords", [])), sec(s, "descriptionModule").get("briefSummary", "")])
        e, g = sec(s, "eligibilityModule"), sec(s, "designModule")
        rows.append([group(c + " " + i.get("briefTitle", "")), i["briefTitle"], c[:300], "Yes" if re.search(BLACK_WORDS, text, re.I) else "No", "; ".join(sorted({l.get("city", "") for l in loc})), "; ".join(sorted({l.get("facility", "") for l in loc}))[:300], f"{e.get('minimumAge', 'Any age')} to {e.get('maximumAge', 'no upper limit')}", g.get("studyType", "").title(), ", ".join(g.get("phases", [])).replace("PHASE", "Phase ").replace("NA", "").replace("EARLY_", "Early "), sec(s, "sponsorCollaboratorsModule").get("leadSponsor", {}).get("name", ""), sec(s, "statusModule").get("lastUpdatePostDateStruct", {}).get("date", ""), i["nctId"], "ClinicalTrials.gov", "https://clinicaltrials.gov/study/" + i["nctId"], api])
    o = {g: n for n, (g, _) in enumerate(GROUPS)}
    rows.sort(key=lambda r: (r[3] != "Yes", o.get(r[0], 99), r[1]))
    save("clinical_trials_open.csv", ["health area", "study", "conditions", "names Black people or race in its description", "wisconsin cities", "wisconsin sites", "ages", "type", "phase", "lead organization", "record last updated", "trial number", "source", "link", "api"], rows)

    rows = []
    for s in pull(100, aggFilters="results:with", fields="NCTId,BriefTitle,Condition,LeadSponsorName,LocationState,LocationCountry,PrimaryCompletionDate,BaselineCharacteristicsModule"):
        m = s.get("resultsSection", {}).get("baselineCharacteristicsModule", {})
        got = None
        for x in m.get("measures", []):
            if not re.search("race|ethnic", x["title"], re.I) or not re.search("participant|subject|patient|people", x.get("unitOfMeasure", ""), re.I) or re.search("percent", x.get("unitOfMeasure", ""), re.I) or x.get("paramType") not in ("COUNT_OF_PARTICIPANTS", "NUMBER"):
                continue
            val_ = {}
            for cl in x.get("classes", []):
                for ca in cl.get("categories", []):
                    lab = (cl.get("title", "") + " " + ca.get("title", "")).lower()
                    if re.search(r"\bblacks?\b|african.american", lab) and not re.search(r"non.?black|not black|other than black", lab):
                        for z in ca.get("measurements", []):
                            if str(z.get("value", "")).replace(".", "", 1).isdigit():
                                val_[z["groupId"]] = val_.get(z["groupId"], 0) + float(z["value"])
            if not val_:
                continue
            den = next(({c["groupId"]: float(c["value"]) for c in d["counts"] if c["value"].isdigit()} for d in x.get("denoms", []) + m.get("denoms", []) if d["units"].lower() == "participants"), {})
            tot = [g["id"] for g in m.get("groups", []) if g["title"].strip().lower().startswith("total")]
            use = tot[:1] if tot and tot[0] in val_ else list(val_)
            if all(g in den for g in use) and sum(den[g] for g in use):
                b_, n_ = sum(val_[g] for g in use), sum(den[g] for g in use)
                if b_ <= n_:
                    got = int(b_), int(n_)
                    break
        if not got:
            continue
        i = sec(s, "identificationModule")
        c = "; ".join(sec(s, "conditionsModule").get("conditions", []))
        L = sec(s, "contactsLocationsModule").get("locations", [])
        only = all(l.get("state") == "Wisconsin" for l in L)
        rows.append([group(c + " " + i["briefTitle"]), i["briefTitle"], c[:300], "Yes" if only else "No", got[0], got[1], round(100 * got[0] / got[1], 1), len(L), sec(s, "statusModule").get("primaryCompletionDateStruct", {}).get("date", "")[:7], sec(s, "sponsorCollaboratorsModule").get("leadSponsor", {}).get("name", ""), i["nctId"], "ClinicalTrials.gov, posted results", "https://clinicaltrials.gov/study/" + i["nctId"] + "?tab=results", base + "query.locn=AREA%5BLocationState%5DWisconsin&aggFilters=results%3Awith"])
    rows.sort(key=lambda r: (r[3] != "Yes", o.get(r[0], 99), -r[5]))
    save("clinical_trials_race.csv", ["health area", "study", "conditions", "all sites in Wisconsin", "black participants, all sites", "participants, all sites", "black share (%)", "study sites", "main completion date", "lead organization", "trial number", "source", "link", "api"], rows)


def childcare():
    """Black children, working parents, preschool and the child care workforce, from Census person records (PUMS)."""
    u = lambda y: f"{W2}/acs/data/pums/{y}/5-Year/csv_pwi.zip"
    for y in range(TODAY.year, TODAY.year - 5, -1):
        try:
            urllib.request.urlopen(urllib.request.Request(u(y), headers=UA, method="HEAD"), timeout=30)
            break
        except OSError as e:
            if not missing(e):
                raise
            continue
    else:
        raise RuntimeError("no person file found")
    z = zipfile.ZipFile(big(u(y)))
    rd = csv.reader(io.TextIOWrapper(z.open([n for n in z.namelist() if n.endswith("p55.csv")][0]), "utf-8"))
    h = {c: i for i, c in enumerate(next(rd))}
    W = [h["PWGTP"]] + [h[f"PWGTP{i}"] for i in range(1, 81)]
    T = {}

    def add(key, w):
        t = T.setdefault(key, [0] * 82)
        t[81] += 1
        for i in range(81):
            t[i] += w[i]
    JOB = {"4600": "Child care workers", "2300": "Preschool and kindergarten teachers"}
    for r in rd:
        age = int(r[h["AGEP"]])
        occ = r[h["OCCP"]].zfill(4) if r[h["OCCP"]] else ""
        work = r[h["ESR"]] in ("1", "2", "4", "5") and occ in JOB
        if age > 12 and not work:
            continue
        w = [int(r[i]) for i in W]
        gs = (["Black"] if r[h["RACBLK"]] == "1" else []) + (["White"] if r[h["RAC1P"]] == "1" and r[h["HISP"]] in ("1", "01") else []) + ["Everyone"]
        for g in gs:
            def share(m, yes):
                add((m, g, "whole"), w)
                if yes:
                    add((m, g, "part"), w)
            if age < 5:
                add(("Children under 5", g, "count"), w)
            if age <= 12:
                add(("Children 12 and younger", g, "count"), w)
            if age < 6 and r[h["ESP"]]:
                share("Children under 6 whose parents at home all work or are looking for work", r[h["ESP"]] in ("1", "5", "7"))
                share("Children under 6 living with one parent", r[h["ESP"]] in ("5", "6", "7", "8"))
            if 6 <= age <= 12 and r[h["ESP"]]:
                share("Children 6 to 12 whose parents at home all work or are looking for work", r[h["ESP"]] in ("1", "5", "7"))
            if age < 6 and r[h["POVPIP"]] != "":
                share("Children under 6 below the poverty line", int(r[h["POVPIP"]]) < 100)
                share("Children under 6 below twice the poverty line", int(r[h["POVPIP"]]) < 200)
            if 3 <= age <= 4:
                share("Children 3 and 4 enrolled in school or preschool", r[h["SCH"]] in ("2", "3"))
            if age < 6:
                share("Children under 6 without health insurance", r[h["HICOV"]] == "2")
            if work:
                add((JOB[occ], g, "count"), w)
                if r[h["POVPIP"]] != "":
                    share(JOB[occ] + " below twice the poverty line", int(r[h["POVPIP"]]) < 200)
                if occ == "4600":
                    share("Child care workers who are self-employed", r[h["COW"]] in ("6", "7"))
    moe = lambda a: 1.645 * math.sqrt(4 / 80 * sum((x - a[0]) ** 2 for x in a[1:81]))

    def calc(m, g):
        if (m, g, "count") in T:
            t = T[m, g, "count"]
            return t[0], round(moe(t)), t[81], "people", grade(t[0], moe(t)) if t[81] >= 30 else "not reliable"
        t = T.get((m, g, "whole"))
        if not t:
            return "", "", 0, "%", "not reliable"
        p = T.get((m, g, "part"), [0] * 82)
        v = [100 * a / b if b else 0 for a, b in zip(p[:81], t[:81])]
        return round(v[0], 1), round(moe(v), 1), t[81], "%", grade(min(v[0], 100 - v[0]), moe(v)) if t[81] >= 30 else "not reliable"
    rows = []
    src = ["Census Bureau, ACS 5-year person records (PUMS)", "https://www.census.gov/programs-surveys/acs/microdata.html", u(y)]
    for m in dict.fromkeys(k[0] for k in T):
        b, w = calc(m, "Black"), calc(m, "White")
        rows.append([m, f"{y - 4}-{y}", b[0], b[1], b[3], b[2], b[4], w[0], w[1], calc(m, "Everyone")[0]] + src)
    for m in JOB.values():
        a, b = T[m, "Everyone", "count"], T[m, "Black", "count"]
        v = [100 * p / q for p, q in zip(b[:81], a[:81])]
        rows.append([f"Share of {m[0].lower() + m[1:]} who are Black", f"{y - 4}-{y}", round(v[0], 1), round(moe(v), 1), "%", a[81], grade(v[0], moe(v)), "", "", ""] + src)
    rows.sort(key=lambda r: (not r[0].startswith("Children"), r[4] == "%", r[0]))
    save("child_care.csv", ["measure", "years", "black", "margin of error (90%)", "unit", "people surveyed", "reliability", "white, not hispanic", "white margin of error (90%)", "everyone", "source", "link", "data file"], rows)


ELSEWHERE = "Outside Wisconsin"


def tally(h, rows):
    """{(place, type of care): [programs, capacity, take babies, 4 or 5 stars, rated]} from the state's licensed directory.

    The directory also lists programs in other states. They get a row of their own and stay out of the Wisconsin total."""
    c = {k: h.index(k) for k in ("County", "Application Type", "Capacity", "From Age", "Star Level", "Facility Number")}
    seen, t = set(), {}
    for x in rows:
        x = x + [""] * (len(h) - len(x))
        if not x[c["Capacity"]].isdigit() or x[c["Facility Number"]] in seen:
            continue
        seen.add(x[c["Facility Number"]])
        county = re.sub(r"^\d+\.\s*", "", x[c["County"]]).strip().title()
        kind = x[c["Application Type"]].strip().capitalize()
        away = kind.startswith("Out of state")
        baby = x[c["From Age"]].startswith("0 Year")
        star = x[c["Star Level"]][:1]
        for key in [(ELSEWHERE, "Out of state program")] if away else [(p, k) for p in (["Wisconsin"] if county in ("", "No County") else ["Wisconsin", county]) for k in ("All licensed care", kind)]:
            a = t.setdefault(key, [0, 0, 0, 0, 0])
            a[0] += 1
            a[1] += int(x[c["Capacity"]])
            a[2] += baby
            a[3] += star in ("4", "5")
            a[4] += star in ("1", "2", "3", "4", "5")
    return t


def supply():
    page = "https://dcf.wisconsin.gov/cclicensing/lcc-directories"
    u = "https://dcf.wisconsin.gov/files/ccdir/lic/excel/LCC%20Directory.xlsx"
    r = next(iter(workbook(u).values()))
    i = next(i for i, x in enumerate(r) if "Capacity" in x and "County" in x)
    asof = next((re.search(r"\d+/\d+/\d+", c).group() for x in r[:i] for c in x if re.search(r"\d+/\d+/\d+", c)), "NOT AVAILABLE")
    h = r[i]
    t = tally(h, r[i + 1:])
    if t[("Wisconsin", "All licensed care")][0] < 2000:
        raise RuntimeError("licensed directory looks incomplete")
    rows = [[p, {"Wisconsin": "State", ELSEWHERE: "Other states"}.get(p, "County"), k, asof] + v + ["Wisconsin DCF, Licensed Child Care Directory", page, u] for (p, k), v in sorted(t.items(), key=lambda z: (z[0][0] != "Wisconsin", z[0]))]
    save("child_care_supply.csv", ["place", "place type", "type of care", "directory date", "programs", "licensed capacity", "programs that take babies under 1", "programs rated 4 or 5 stars", "programs with a star rating", "source", "link", "data file"], rows)
    u = "https://dcf.wisconsin.gov/wishares/stats"
    page_text = get(u).decode("utf-8", "replace")
    T = [x for x in tables(page_text) if x and x[0][:1] == ["Yr./Mo."]]
    if len(T) != 3:
        raise RuntimeError("Wisconsin Shares page layout changed")
    num = lambda v: int(re.sub(r"[^\d]", "", v))
    T.sort(key=lambda x: -num(x[1][2]))
    # Largest first: the state, then Milwaukee County, then the rest of the state.
    if abs(num(T[1][1][2]) + num(T[2][1][2]) - num(T[0][1][2])) > 50 or "Milwaukee" not in page_text:
        raise RuntimeError("Wisconsin Shares tables do not add up; check the page")
    names = ["Wisconsin", "Milwaukee County", "Rest of Wisconsin"]
    rows = []
    for name, x in zip(names, T):
        for r in x[1:]:
            y, m = r[0].split("/")
            rows.append([name, f"{y}-{m}", num(r[1]), num(r[2]), num(r[3]), "Wisconsin DCF, Wisconsin Shares statistics", u])
    save("child_care_subsidy.csv", ["place", "month", "families served", "children served", "subsidy issued ($)", "source", "link"], rows)


# ---- Citizenship, work, families, homelessness --------------------------
def census_people():
    """Newest Census person file: year, column positions, row reader, code labels, address."""
    u = lambda y: f"{W2}/acs/data/pums/{y}/5-Year/csv_pwi.zip"
    for y in range(TODAY.year, TODAY.year - 5, -1):
        try:
            urllib.request.urlopen(urllib.request.Request(u(y), headers=UA, method="HEAD"), timeout=30)
            break
        except OSError as e:
            if not missing(e):
                raise
            continue
    else:
        raise RuntimeError("no person file found")
    lab = {}
    d = get(f"{W2}/acs/tech_docs/pums/data_dict/PUMS_Data_Dictionary_{y - 4}-{y}.csv").decode("utf-8", "replace")
    for r in csv.reader(io.StringIO(d)):
        if len(r) > 6 and r[0] == "VAL":
            lab.setdefault(r[1], {})[r[4].lstrip("0") or "0"] = r[6]
    z = zipfile.ZipFile(big(u(y)))
    rd = csv.reader(io.TextIOWrapper(z.open([n for n in z.namelist() if n.endswith("p55.csv")][0]), "utf-8"))
    h = {c: i for i, c in enumerate(next(rd))}
    return y, h, rd, lab, u(y)


def who(r, h):
    """The groups one person belongs to. The Black groups overlap: do not add them."""
    out = ["Everyone"]
    if r[h["RACBLK"]] == "1":
        b = int(r[h["POBP"]])
        out.append("All Black residents")
        out.append("Black, born in the U.S. or to U.S. parents abroad" if r[h["NATIVITY"]] == "1" else "Black, born in Africa" if 400 <= b <= 469 else
                   "Black, born in the Caribbean" if 321 <= b <= 344 else "Black, born elsewhere abroad")
    if r[h["RAC1P"]] == "1" and r[h["HISP"]].lstrip("0") == "1":
        out.append("White, not Hispanic")
    return out


class Tally:
    """Weighted counts with the Census Bureau's 80 replicate weights."""
    def __init__(self, h, w="PWGTP"):
        self.W = [h[w]] + [h[f"{w}{i}"] for i in range(1, 81)]
        self.T = {}

    def weights(self, r):
        return [int(r[i] or 0) for i in self.W]

    def add(self, key, w):
        t = self.T.setdefault(key, [0] * 82)
        t[81] += 1
        for i in range(81):
            t[i] += w[i]

    @staticmethod
    def moe(v):
        return 1.645 * math.sqrt(4 / 80 * sum((x - v[0]) ** 2 for x in v[1:81]))

    def count(self, key):
        t = self.T.get(key, [0] * 82)
        e = self.moe(t)
        return t[0], round(e), t[81], grade(t[0], e) if t[81] >= 30 else "not reliable"

    def share(self, part, whole):
        p, t = self.T.get(part, [0] * 82), self.T.get(whole, [0] * 82)
        if not t[0]:
            return "", "", "not reliable"
        v = [100 * a / b if b else 0 for a, b in zip(p[:81], t[:81])]
        return round(v[0], 1), round(self.moe(v), 1), grade(min(v[0], 100 - v[0]), self.moe(v)) if t[81] >= 30 and p[81] >= 5 else "not reliable"


PUMS_SRC = ["Census Bureau, ACS 5-year person records (PUMS)", "https://www.census.gov/programs-surveys/acs/microdata.html"]


def nationality():
    y, h, rd, lab, u = census_people()
    t = Tally(h)
    for r in rd:
        if r[h["RACBLK"]] != "1":
            continue
        w = t.weights(r)
        cit = lab["CIT"].get(r[h["CIT"]], "")
        b = lab["POBP"].get(r[h["POBP"]].lstrip("0"), "")
        foreign = r[h["NATIVITY"]] == "2"
        for g in who(r, h)[1:]:
            t.add((g, "Citizenship", cit), w)
            t.add((g, "Citizenship", ""), w)
            if int(r[h["AGEP"]]) >= 5:
                t.add((g, "Language at home", ""), w)
                lang = "English only" if r[h["LANX"]] == "2" else lab["LANP"].get(r[h["LANP"]].lstrip("0"), "Another language")
                t.add((g, "Language at home", lang), w)
            if foreign and r[h["YOEP"]]:
                e = int(r[h["YOEP"]])
                t.add((g, "Year came to live in the U.S.", ""), w)
                t.add((g, "Year came to live in the U.S.", "Before 1990" if e < 1990 else f"{e // 10 * 10} to {min(e // 10 * 10 + 9, y)}"), w)
        g = "All Black residents"
        if foreign:
            t.add((f"Black, born in {b}", "Citizenship", cit), w)
            t.add((f"Black, born in {b}", "Citizenship", ""), w)
        t.add((g, "Ancestry named", ""), w)
        for a in {lab["ANC1P"].get(r[h["ANC1P"]].lstrip("0"), ""), lab["ANC1P"].get(r[h["ANC2P"]].lstrip("0"), "")} - {""}:
            t.add((g, "Ancestry named", a), w)
    rows = []
    for (g, m, item), v in t.T.items():
        if not item or v[81] < 5 or re.search("Not reported|N/A|Uncodable", item):
            continue
        n, e, k, q = t.count((g, m, item))
        s = t.share((g, m, item), (g, m, ""))
        rows.append([m, g, item, f"{y - 4}-{y}", n, e, s[0], s[1], k, q] + PUMS_SRC + [u])
    first = ["All Black residents", "Black, born in the U.S. or to U.S. parents abroad", "Black, born in Africa", "Black, born in the Caribbean", "Black, born elsewhere abroad"]
    rows.sort(key=lambda r: (["Citizenship", "Year came to live in the U.S.", "Language at home", "Ancestry named"].index(r[0]), first.index(r[1]) if r[1] in first else 9, r[1], -r[4]))
    save("citizenship_ancestry_language.csv", ["topic", "group", "answer", "years", "people", "margin of error (90%)", "share of group (%)", "share margin of error (90%)", "people surveyed", "reliability", "source", "link", "data file"], rows)


FIELD = {"MGR": "Management", "BUS": "Business operations", "FIN": "Finance", "CMM": "Computers and math", "ENG": "Architecture and engineering", "SCI": "Science", "CMS": "Community and social services, clergy", "LGL": "Law",
         "EDU": "Education and libraries", "ENT": "Arts, media and sports", "MED": "Doctors, nurses and health technicians", "HLS": "Health aides and support", "PRT": "Police, fire and security", "EAT": "Food preparation and serving",
         "CLN": "Building cleaning and grounds", "PRS": "Personal care and service", "SAL": "Sales", "OFF": "Office and administrative support", "FFF": "Farming, fishing and forestry", "CON": "Construction", "EXT": "Mining and drilling",
         "RPR": "Installation and repair", "PRD": "Production and factory work", "TRN": "Transportation and warehousing", "MIL": "Military"}
TIER = {"Management, business and professional": "MGR BUS FIN CMM ENG SCI CMS LGL EDU ENT MED", "Service": "HLS PRT EAT CLN PRS", "Sales and office": "SAL OFF", "Construction, farming and repair": "FFF CON EXT RPR", "Production and transportation": "PRD TRN", "Military": "MIL"}
TIER = {c: k for k, v in TIER.items() for c in v.split()}
OWNER = {"1": "Private company employee", "2": "Nonprofit employee", "3": "Local government employee", "4": "State government employee", "5": "Federal government employee", "6": "Self-employed, business not incorporated", "7": "Self-employed, own incorporated business", "8": "Unpaid family worker"}


def wmedian(pairs, i):
    pairs = sorted(pairs, key=lambda p: p[0])
    half, run = sum(p[1][i] for p in pairs) / 2, 0
    for v, w in pairs:
        run += w[i]
        if run >= half:
            return v
    return 0


def work():
    y, h, rd, lab, u = census_people()
    t = Tally(h)
    pay = {}
    for r in rd:
        occ = r[h["OCCP"]]
        if r[h["ESR"]] not in ("1", "2", "4", "5") or not occ:
            continue
        name = lab["OCCP"].get(occ.lstrip("0"), "")
        code, _, title = name.partition("-")
        if code not in FIELD:
            continue
        w = t.weights(r)
        full = int(r[h["WKHP"]] or 0) >= 35 and int(r[h["WKWN"]] or 0) >= 50 and int(r[h["PERNP"]] or 0) > 0
        for g in who(r, h):
            for m, item in (("All workers", "All workers"), ("Occupation group", TIER[code]), ("Career field", FIELD[code]), ("Occupation", title), ("Type of employer", OWNER.get(r[h["COW"]], "Not stated"))):
                t.add((g, m, item), w)
            if full and g != "Everyone":
                e = int(r[h["PERNP"]]) * int(r[h["ADJINC"]]) / 1e6
                for item in ("All full-time, year-round workers", FIELD[code]):
                    pay.setdefault((g, item), []).append((e, w))
    rows = []
    for (g, m, item), v in t.T.items():
        if g == "Everyone" or (m == "Occupation" and v[81] < (1 if g == "All Black residents" else 10)) or (m == "Occupation" and g == "White, not Hispanic"):
            continue
        n, e, k, q = t.count((g, m, item))
        s = t.share((g, m, item), (g, "All workers", "All workers"))
        p = t.share((g, m, item), ("Everyone", m, item))
        rows.append([m, item, g, f"{y - 4}-{y}", n, e, "people", s[0], p[0], p[1], k, q] + PUMS_SRC + [u])
    for (g, item), v in pay.items():
        if len(v) < 10:
            continue
        a = [wmedian(v, i) for i in range(81)]
        e = Tally.moe(a)
        rows.append(["Median pay, full-time and year-round", item, g, f"{y - 4}-{y}", round(a[0], -2), round(e, -2), "$", "", "", "", len(v), grade(a[0], e) if len(v) >= 30 else "not reliable"] + PUMS_SRC + [u])
    gs = ["All Black residents", "Black, born in the U.S. or to U.S. parents abroad", "Black, born in Africa", "Black, born in the Caribbean", "Black, born elsewhere abroad", "White, not Hispanic"]
    ms = ["All workers", "Occupation group", "Career field", "Occupation", "Type of employer", "Median pay, full-time and year-round"]
    rows.sort(key=lambda r: (ms.index(r[0]), gs.index(r[2]), -r[4]))
    rows = [[int(c) if isinstance(c, float) and c == int(c) and i in (4, 5) else c for i, c in enumerate(r)] for r in rows]
    save("jobs_and_careers.csv", ["topic", "occupation", "group", "years", "value", "margin of error (90%)", "unit", "share of the group's workers (%)", "group's share of everyone in this job (%)", "that share's margin of error (90%)", "people surveyed", "reliability", "source", "link", "data file"], rows)


def bigsheet(url, sheet):
    """Read one large Excel sheet row by row, without filling memory."""
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(big(url))
    n = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    st = []
    if "xl/sharedStrings.xml" in z.namelist():
        for _, e in ET.iterparse(z.open("xl/sharedStrings.xml")):
            if e.tag == n + "si":
                st.append("".join(x.text or "" for x in e.iter(n + "t")))
                e.clear()
    rel = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    S = [(s.get("name"), rel[s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")].lstrip("/")) for s in ET.fromstring(z.read("xl/workbook.xml")).iter(n + "sheet")]
    p = S[sheet][1] if isinstance(sheet, int) else dict(S)[sheet]
    for _, e in ET.iterparse(z.open(p if p.startswith("xl/") else "xl/" + p)):
        if e.tag == n + "row":
            row = []
            for i, c in enumerate(e):
                ref = re.match("[A-Z]+", c.get("r") or "")
                col = i + 1
                if ref:
                    col = 0
                    for ch in ref.group():
                        col = col * 26 + ord(ch) - 64
                v = c.find(n + "v")
                x = "" if v is None else v.text or ""
                if c.get("t") == "s" and x:
                    x = st[int(x)]
                elif c.get("t") == "inlineStr":
                    x = "".join(q.text or "" for q in c.iter(n + "t"))
                row += [""] * (col - len(row) - 1) + [x.strip()]
            yield row
            e.clear()


# The file gives these codes one shared name; the code keeps them apart.
INDUSTRY = {"31": "Manufacturing: food, drink, clothing (code 31)", "32": "Manufacturing: wood, paper, chemicals, plastics (code 32)", "33": "Manufacturing: metal, machinery, electronics, vehicles (code 33)",
            "44": "Retail (code 44)", "45": "Retail (code 45)", "48": "Transportation (code 48)", "49": "Mail, delivery and warehousing (code 49)"}


def joblevels():
    page = "https://www.eeoc.gov/data/job-patterns-minorities-and-women-private-industry-eeo-1-0"
    got = {}
    for m in re.finditer(r'href="([^"]*EEO1[^"]*?(20\d\d)[^"]*?PUF\.xlsx)', get(page).decode("utf-8", "replace").replace("%20", " ")):
        f = re.search(r"EEO1[ _](20\d\d)", m.group(1))
        if f:
            got[int(f.group(1))] = urllib.parse.urljoin(page, m.group(1).replace(" ", "%20"))
    y = max(got)
    J = [("10", "All jobs"), ("1", "Executives and senior managers"), ("1_2", "First and mid-level managers"), ("2", "Professionals"), ("3", "Technicians"), ("4", "Sales workers"), ("5", "Office and clerical workers"), ("6", "Craft workers"), ("7", "Operatives"), ("8", "Laborers and helpers"), ("9", "Service workers")]
    it, h, rows = bigsheet(got[y], 0), None, []
    for r in it:
        if h is None:
            h = {c.upper(): i for i, c in enumerate(r)}
            continue
        r = r + [""] * (len(h) - len(r))
        v = lambda c: r[h[c.upper()]].strip()
        if v("STATE").upper() not in ("WI", "WISCONSIN") and not re.search(r"\bWI\b|WISCONSIN", (v("CBSA") + " " + v("COUNTY")).upper()):
            continue
        if v("COUNTY") and v("STATE").upper() not in ("WI", "WISCONSIN"):
            continue
        if v("NAICS3"):
            continue
        if v("NAICS2") and (v("CBSA") or v("COUNTY")):
            continue
        place, kind = (v("COUNTY"), "County") if v("COUNTY") else (v("CBSA"), "Metro area") if v("CBSA") else ("Wisconsin", "State")
        for k, name in J:
            a, b, c = v("BLKT" + k), v("TOTAL" + k), v("WHT" + k)
            if not re.fullmatch(r"\d+(\.0)?", a) or not re.fullmatch(r"\d+(\.0)?", b) or not int(float(b)):
                continue
            a, b = int(float(a)), int(float(b))
            g = lambda s: int(float(v(s + k))) if re.fullmatch(r"\d+(\.0)?", v(s + k)) else "NOT AVAILABLE"
            rows.append([place, kind, INDUSTRY.get(v("NAICS2"), v("NAICS2_NAME")) or "All industries", name, y, a, g("BLKM"), g("BLKF"), int(float(c)) if re.fullmatch(r"\d+(\.0)?", c) else "NOT AVAILABLE", b, round(100 * a / b, 1), "EEOC, EEO-1 public use file", page, got[y]])
    o = [n for _, n in J]
    rows.sort(key=lambda r: (["State", "Metro area", "County"].index(r[1]), r[0], r[2] != "All industries", r[2], o.index(r[3])))
    save("job_levels_large_employers.csv", ["place", "place type", "industry", "job level", "year", "black workers", "black men", "black women", "white workers", "all workers", "black share of job level (%)", "source", "link", "data file"], rows)


def families():
    y, h, rd, lab, u = census_people()
    kid = Tally(h)
    head = {}
    ESP = {"1": "Two parents", "2": "Two parents", "3": "Two parents", "4": "Two parents", "5": "Father only", "6": "Father only", "7": "Mother only", "8": "Mother only"}
    for r in rd:
        if r[h["RELSHIPP"]] == "20":
            pov = r[h["POVPIP"]]
            head[r[h["SERIALNO"]]] = (who(r, h), int(pov) < 100 if pov else None, r[h["ESR"]] in ("1", "2", "4", "5"))
        if int(r[h["AGEP"]]) < 18 and r[h["ESP"]]:
            w = kid.weights(r)
            for g in who(r, h):
                kid.add((g, ESP[r[h["ESP"]]]), w)
                kid.add((g, ""), w)
    hu = f"{W2}/acs/data/pums/{y}/5-Year/csv_hwi.zip"
    z = zipfile.ZipFile(big(hu))
    rd = csv.reader(io.TextIOWrapper(z.open([n for n in z.namelist() if n.endswith("h55.csv")][0]), "utf-8"))
    k = {c: i for i, c in enumerate(next(rd))}
    t = Tally(k, "WGTP")
    HH = {"1": "Married couple", "3": "Unmarried couple living together", "6": "Single mother", "10": "Single father"}
    CP = {"1": "Married, opposite sex", "2": "Married, same sex", "3": "Unmarried, opposite sex", "4": "Unmarried, same sex"}
    for r in rd:
        p = head.get(r[k["SERIALNO"]])
        ht = r[k["HHT2"]].lstrip("0")
        if not p or not ht:
            continue
        w = t.weights(r)
        for g in p[0]:
            if ht in HH:
                t.add((g, "H", ""), w)
                t.add((g, "H", HH[ht]), w)
                if p[1] is not None:
                    t.add((g, "Pw", HH[ht]), w)
                    if p[1]:
                        t.add((g, "P", HH[ht]), w)
                if p[2]:
                    t.add((g, "E", HH[ht]), w)
            if r[k["CPLT"]] in CP:
                t.add((g, "C", ""), w)
                t.add((g, "C", CP[r[k["CPLT"]]]), w)
                if r[k["CPLT"]] in "24":
                    t.add((g, "C", "All same-sex couples"), w)
    rows, yrs = [], f"{y - 4}-{y}"
    gs = ["All Black residents", "Black, born in the U.S. or to U.S. parents abroad", "Black, born in Africa", "Black, born in the Caribbean", "Black, born elsewhere abroad", "White, not Hispanic", "Everyone"]

    def put(topic, g, item, c, s, unit):
        if not c[2]:
            return
        rows.append([topic, item, g, "Wisconsin", "State", yrs, c[0], c[1], unit, s[0], s[1], c[2], s[2] if c[2] >= 30 else "not reliable", "Census Bureau, ACS 5-year person and household records (PUMS)", PUMS_SRC[1], hu if unit == "households" else u])
    for g in gs:
        for i in HH.values():
            put("Households with children under 18, by who heads them", g, i, t.count((g, "H", i)), t.share((g, "H", i), (g, "H", "")), "households")
        for i in ("Two parents", "Mother only", "Father only"):
            put("Children under 18, by parents they live with", g, i, kid.count((g, i)), kid.share((g, i), (g, "")), "children")
        for i in ("Single mother", "Single father"):
            put("Single parents who are working", g, i, t.count((g, "E", i)), t.share((g, "E", i), (g, "H", i)), "households")
            put("Single-parent households below the poverty line", g, i, t.count((g, "P", i)), t.share((g, "P", i), (g, "Pw", i)), "households")
        for i in ["All same-sex couples"] + list(CP.values()):
            put("Couples who live together", g, i, t.count((g, "C", i)), t.share((g, "C", i), (g, "C", "")), "households")
    ay = newest(lambda y: f"https://api.census.gov/data/{y}/acs/acs5/groups/B02001.json")
    nm = None
    while nm is None:
        try:
            nm = names(ay)
        except urllib.error.HTTPError as e:
            if not missing(e):
                raise
            ay -= 1
    L = labels(ay, "b17010b")
    T, pop = table(ay, "b17010b"), table(ay, "b02001")
    want = {"Married couple": r"Married-couple family", "Female householder, no spouse present": r"Female householder, no spouse", "Male householder, no spouse present": r"Male householder, no spouse"}
    cols = {k2: [c for c, l in L.items() if re.search(p, l) and l.rstrip(":").endswith("With related children of the householder under 18 years")] for k2, p in want.items()}
    if any(len(c) != 2 for c in cols.values()):
        raise RuntimeError("family table layout changed")
    cols = {a: [int(x) if str(x).isdigit() else x for x in b] for a, b in cols.items()}
    every = [c for b in cols.values() for c in b]
    for g, r in T.items():
        if g == "0100000US" or (val(pop[g], "b02001", 3) or 0) < 250:
            continue
        for i, c in cols.items():
            v, e = measure(r, "b17010b", c, every)
            n = sum(val(r, "b17010b", x) or 0 for x in c)
            m = math.sqrt(sum((val(r, "b17010b", x, "M") or 0) ** 2 for x in c))
            if v is None:
                continue
            rows.append(["Families with related children under 18, by county and city", i, "Black alone, including Hispanic", nm.get(g, g), {"04": "State", "05": "County", "16": "City or village"}[g[:2]], f"{ay - 4}-{ay}", int(n), round(m), "families", round(v, 1), round(e, 1), "", grade(min(v, 100 - v), e) if 0 < v < 100 else "not reliable",
                         "U.S. Census Bureau, American Community Survey 5-year, table B17010B", f"https://data.census.gov/table/ACSDT5Y{ay}.B17010B?g={g}", table_url(ay, "b17010b")])
    save("families_and_couples.csv", ["topic", "household or parent", "group", "place", "place type", "years", "number", "margin of error (90%)", "unit", "share (%)", "share margin of error (90%)", "households or people surveyed", "reliability", "source", "link", "data file"], rows)


def xlsb(data):
    """Read an Excel binary workbook into {sheet name: rows of (column, value)}."""
    import struct
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(io.BytesIO(data))

    def records(b):
        i = 0
        while i < len(b):
            t = b[i]
            i += 1
            if t & 128:
                t = (t & 127) | (b[i] & 127) << 7
                i += 1
            n = s = 0
            while True:
                x = b[i]
                i += 1
                n |= (x & 127) << s
                s += 7
                if not x & 128:
                    break
            yield t, b[i:i + n]
            i += n
    text = lambda b, o: b[o + 4:o + 4 + 2 * struct.unpack_from("<I", b, o)[0]].decode("utf-16-le", "replace")
    st = [text(b, 1) for t, b in records(z.read("xl/sharedStrings.bin")) if t == 19]
    rel = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.bin.rels"))}
    out = {}
    for t, b in records(z.read("xl/workbook.bin")):
        if t != 156:
            continue
        rid = text(b, 8)
        name = text(b, 12 + 2 * len(rid))
        rows, row = [], None
        for t2, c in records(z.read("xl/" + rel[rid].lstrip("/").replace("xl/", ""))):
            if t2 == 0:
                row = {}
                rows.append(row)
            elif t2 in (2, 5, 6, 7, 8, 9) and row is not None:
                col = struct.unpack_from("<I", c, 0)[0]
                if t2 == 2:
                    q = struct.unpack_from("<I", c, 8)[0]
                    v = (q >> 2) - (1 << 30 if q >> 31 else 0) if q & 2 else struct.unpack("<d", b"\0\0\0\0" + struct.pack("<I", q & 0xFFFFFFFC))[0]
                    v = v / 100 if q & 1 else v
                elif t2 in (5, 9):
                    v = struct.unpack_from("<d", c, 8)[0]
                elif t2 == 7:
                    v = st[struct.unpack_from("<I", c, 8)[0]]
                else:
                    v = text(c, 8)
                row[col] = v
        out[name] = rows
    return out


def homeless():
    page = "https://www.huduser.gov/portal/datasets/ahar.html"
    f = lambda y, k: f"https://www.huduser.gov/portal/sites/default/files/xls/2007-{y}-PIT-Counts-by-{k}.xlsb"
    for y in range(TODAY.year, TODAY.year - 5, -1):
        try:
            data = {k: get(f(y, k), timeout=180, tries=1) for k in ("State", "CoC")}
            break
        except OSError as e:
            if not missing(e):
                raise
            continue
    else:
        raise RuntimeError("no HUD file found")
    rows = []
    P = {"WI": ("Wisconsin", "State"), "WI-500": ("Rest of Wisconsin (69 counties)", "Homeless service area"), "WI-501": ("Milwaukee County", "Homeless service area"), "WI-502": ("Racine County", "Homeless service area"), "WI-503": ("Dane County", "Homeless service area")}
    HOW = {"": "All", "Sheltered Total ": "In shelter", "Unsheltered ": "Outside or in places not meant for sleeping"}
    WHO = {"": "Everyone counted", " - People in Families": "People in families with children", " Individuals": "People not in families", " - Under 18": "Children under 18"}
    for k in data:
        for name, R in xlsb(data[k]).items():
            if not re.fullmatch(r"20\d\d", name) or int(name) < 2015:
                continue
            h = {re.sub(r"\s+", " ", str(v)).strip(): c for c, v in R[0].items()}
            for r in R[1:]:
                key = str(r.get(0, "")).strip()
                if key not in P:
                    continue
                for pre, how in HOW.items():
                    base = (pre or "Overall ") + "Homeless"
                    num = lambda s: (lambda v: int(v) if isinstance(v, (int, float)) else None)(r.get(h.get(s, -1), None))
                    tot = num(base)
                    B = next((s for s in (base + " - Black, African American, or African", base + " - Black or African American", base + " - Black") if s in h), None)
                    W = base + " - White"
                    if B is None or num(B) is None or not tot:
                        continue
                    plus = next((num(c) for c in h if c.startswith(B + " and Hispanic")), "")
                    rows.append(P[key] + (int(name), how, num(B), num(W), tot, round(100 * num(B) / tot, 1), plus, num(B) - plus if plus != "" else "",
                                "Not a full count: many places skipped the outdoor count because of COVID-19" if name == "2021" else "Race categories changed in 2024; do not compare with earlier years" if int(name) >= 2024 else "", "HUD, Point-in-Time counts", page, f(y, k)))
    rows = [list(r) for r in rows]
    rows.sort(key=lambda r: (r[1] != "State", r[0], -r[2], list(HOW.values()).index(r[3])))
    save("homelessness.csv", ["place", "place type", "january of", "where", "black people counted", "white people counted", "everyone counted", "black share (%)", "also hispanic", "black and not hispanic", "note", "source", "link", "data file"], rows)


# ---- Adult sexual orientation, from CDC survey records --------------------
def xport(f, want, keep):
    """Read chosen numeric columns from a SAS transport file, keeping rows where keep(column) is true."""
    import struct
    head = f.read(80 * 8)
    size = 140
    names_at = b""
    while b"NAMESTR HEADER" not in names_at:
        names_at = head[-80:] if b"NAMESTR HEADER" in head[-80:] else f.read(80)
    n = int(names_at[54:58])
    raw = f.read(-(-n * size // 80) * 80)
    col, width = {}, 0
    for i in range(n):
        r = raw[i * size:(i + 1) * size]
        length = struct.unpack(">h", r[4:6])[0]
        pos = struct.unpack(">i", r[84:88])[0]
        col[r[8:16].decode().strip()] = (pos, length)
        width = max(width, pos + length)
    f.read(80)

    def number(b):
        if not b[0] or b[0] in b"._ABCDEFGHIJKLMNOPQRSTUVWXYZ" and not any(b[1:]):
            return None
        b = b.ljust(8, b"\0")
        v = int.from_bytes(b[1:], "big") / 2 ** 56 * 16.0 ** ((b[0] & 127) - 64)
        return -v if b[0] & 128 else v
    miss = [w for w in want if w not in col]
    if miss:
        raise RuntimeError("survey file has no column " + ", ".join(miss))
    test, tl = col[keep[0]]
    buf = b""
    while True:
        more = f.read(width * 4000)
        buf += more
        i = 0
        while i + width <= len(buf):
            if number(buf[i + test:i + test + tl]) == keep[1]:
                yield [number(buf[i + col[w][0]:i + col[w][0] + col[w][1]]) for w in want]
            i += width
        buf = buf[i:]
        if not more:
            return


def orientation():
    page = "https://www.cdc.gov/brfss/annual_data/annual_data.htm"
    f = lambda y: f"https://www.cdc.gov/brfss/annual_data/{y}/files/LLCP{y}XPT.zip"
    recs, years, y = [], [], TODAY.year
    while len(years) < 4 and y > TODAY.year - 9:
        try:
            z = zipfile.ZipFile(big(f(y), plain=True))
        except OSError as e:
            if not missing(e):
                raise
            y -= 1
            continue
        race = "_RACE1" if y == 2022 else "_RACE"
        try:
            for r in xport(z.open(z.namelist()[0]), ["_STSTR", "_PSU", "_LLCPWT", race, "SOMALE", "SOFEMALE"], ("_STATE", 55)):
                recs.append([y] + r)
            years.append(y)
        except RuntimeError as e:
            print("  skipped", y, e)
        y -= 1
    if len(years) < 4 or years[0] - years[-1] != 3:
        raise RuntimeError("four back-to-back survey years were not available")
    span, rows = f"{years[-1]}-{years[0]}", []
    SO = [("Gay, lesbian or bisexual", (1, 3)), ("Gay or lesbian", (1,)), ("Bisexual", (3,)), ("Straight, that is, not gay", (2,)), ("Something else", (4,))]
    for group, code in (("Black, not Hispanic", 2), ("White, not Hispanic", 1)):
        ans = [(r[0], r[1], r[2], r[3] / 4, r[4] == code and (r[5] or r[6]) in (1, 2, 3, 4), r[5] or r[6]) for r in recs]
        base = sum(a[3] for a in ans if a[4])
        for name, codes in SO:
            p = sum(a[3] for a in ans if a[4] and a[5] in codes) / base
            units = {}
            for a in ans:
                u = units.setdefault((a[0], a[1]), {})
                u[a[2]] = u.get(a[2], 0) + (a[3] * ((a[5] in codes) - p) / base if a[4] else 0)
            every = [v for u in units.values() for v in u.values()]
            mean, var = sum(every) / len(every), 0
            for u in units.values():
                v, k = list(u.values()), len(u)
                m = sum(v) / k
                var += k / (k - 1) * sum((x - m) ** 2 for x in v) if k > 1 else (v[0] - mean) ** 2
            se = math.sqrt(var)
            half = 1.96 * se / (p * (1 - p))
            lo, hi = [100 / (1 + math.exp(-(math.log(p / (1 - p)) + s * half))) for s in (-1, 1)]
            n, e = sum(a[4] for a in ans), sum(a[4] and a[5] in codes for a in ans)
            q = "not reliable" if e < 20 or se / min(p, 1 - p) > .3 else "use with care" if se / min(p, 1 - p) > .15 else "ok"
            rows.append([group, name, span, round(100 * p, 1), round(lo, 1), round(hi, 1), n, e, q, "Calculated from CDC BRFSS survey records; not a figure CDC published", page, " ; ".join(f(x) for x in years)])
    save("adult_sexual_orientation.csv", ["group", "answer", "years", "share of adults who answered (%)", "low (95%)", "high (95%)", "people who answered", "people giving this answer", "reliability", "source", "link", "data files"], rows)


def links():
    src = list(csv.DictReader(open(os.path.join(HERE, "sources.csv"), encoding="utf-8-sig")))

    def one(a):
        i, name, kind, u = a
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                body = r.read(400).decode("utf-8", "replace")
                note = "needs a key" if "Missing Key" in body or "Invalid Key" in body else ""
                return [i, name, kind, u, r.status, "needs key" if note else "works", note]
        except urllib.error.HTTPError as e:
            t = {401: "needs key", 403: "blocks automated visits or needs key", 429: "too many requests", 404: "NOT FOUND, find the new address"}.get(e.code, "check by hand")
            return [i, name, kind, u, e.code, t, ""]
        except Exception as e:
            return [i, name, kind, u, "", "no answer, try again", str(e)[:80]]
    jobs = [(s["source_id"], s["name"], k, s[k]) for s in src for k in ("link", "api_or_data_link") if s.get(k, "").startswith("http")]
    with ThreadPoolExecutor(10) as ex:
        rows = list(ex.map(one, jobs))
    for r in rows:
        r.append(TODAY.isoformat())
    save("link_check.csv", ["source_id", "name", "which link", "address", "code", "result", "note", "checked"], rows)


PARTS = {"acs": acs, "people": people, "census2020": census2020, "business": business, "hmda": hmda, "brfss": brfss, "naep": naep, "bls": bls, "births": births, "deaths": deaths, "disease": disease, "cancer": cancer, "tracking": tracking, "vaccines": vaccines, "trials": trials, "childcare": childcare, "supply": supply, "nationality": nationality, "work": work, "joblevels": joblevels, "families": families, "homeless": homeless, "orientation": orientation, "links": links}
if __name__ == "__main__":
    pick = sys.argv[1:] or list(PARTS)
    bad = [p for p in pick if p not in PARTS]
    if bad:
        sys.exit(f"Unknown part: {', '.join(bad)}. Choose from: {', '.join(PARTS)}")
    failed = []
    for p in pick:
        print(p)
        try:
            PARTS[p]()
        except Exception as e:
            failed.append(p)
            print(f"  could not update: {type(e).__name__}: {str(e)[:150]}. The old file was kept.")
    print("Finished." if not failed else "Finished, but these need another try: " + ", ".join(failed))
    sys.exit(1 if failed else 0)
