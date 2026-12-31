"""Pull the newest official Census figures for Black Wisconsin. No key or password is needed.

Run:  python pull_current.py
Finds the newest release by itself, checks the official label of every line it uses, and saves
current_figures.csv. If anything fails, or a release is older than the one already saved, the
saved file is left alone. Every row is marked "proposed": nothing here publishes to the site.
"""
import csv, datetime, io, math, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "current_figures.csv")
ACS = "https://www2.census.gov/programs-surveys/acs/summary_file"
PEP = "https://www2.census.gov/programs-surveys/popest/datasets"
UA = {"User-Agent": "Mozilla/5.0 (Black Wisconsin Data Project)"}
PLACES = {"Wisconsin": r"0400000US55", "Milwaukee metro area": r"310M\d00US33340", "Milwaukee city": r"1600000US5553000",
          "Milwaukee County": r"0500000US55079"}
COLS = ["id", "measure", "geography", "value", "margin_of_error", "unit", "population", "period", "program", "release",
        "table", "link", "retrieved", "status", "note"]


class Stop(Exception):
    pass


def get(url, first_byte=False, tries=3):
    h = dict(UA, **({"Range": "bytes=0-99"} if first_byte else {}))
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404):  # the Census site answers 401 for a file that is not there yet
                return None
            err = e
        except OSError as e:
            err = e
        time.sleep(2 * (i + 1))
    raise Stop(f"could not read {url} ({err})")


def need(url):
    b = get(url)
    if b is None:
        raise Stop(f"file not found: {url}")
    return b


# ---- finding the newest release ----
def newest_acs(span):
    for y in range(datetime.date.today().year, 2020, -1):
        if get(f"{ACS}/{y}/table-based-SF/data/{span}YRData/acsdt{span}y{y}-b02001.dat", True):
            return y
    raise Stop("no survey release was found")


def newest_pep():
    """The newest year for which the state, metro, county and city files are all out."""
    for y in range(datetime.date.today().year, 2020, -1):
        for start in (y // 10 * 10, y // 10 * 10 - 10):
            if start < y and all(get(u, True) for u in pep_files(start, y).values()):
                return start, y
    raise Stop("no complete set of population estimates was found")


def pep_files(start, y):
    b = f"{PEP}/{start}-{y}"
    return {"alone": f"{b}/state/asrh/sc-est{y}-alldata6.csv", "any": f"{b}/state/asrh/sc-est{y}-alldata5.csv",
            "metro": f"{b}/metro/asrh/cbsa-est{y}-alldata-char.csv", "county": f"{b}/counties/asrh/cc-est{y}-alldata-55.csv",
            "city": f"{b}/cities/totals/sub-est{y}_55.csv"}


def rows(url):
    return list(csv.DictReader(io.StringIO(need(url).decode("utf-8-sig", "replace"))))


# ---- American Community Survey ----
BA = r"(bachelor's degree|master's degree|professional school degree|doctorate degree)"
FT = r": > worked full-time, year-round in the past 12 months:$"
# id, measure, table, lines on top, lines on the bottom (None = the line itself), unit, population
A = "Black alone"
SPEC = [
    ("black_alone", "Black population", "B02001", r"black or african american alone$", None, "people", A),
    ("black_any", "Black population, alone or with another race", "B02009", r"^total:$", None, "people", "Black alone or with another race"),
    ("black_alone_share", "Black share of the population", "B02001", r"black or african american alone$", r"^total:$", "percent", A),
    ("income_black", "Median household income", "B19013B", r"^median household income", None, "dollars", "Households headed by someone Black alone"),
    ("income_all", "Median household income", "B19013", r"^median household income", None, "dollars", "All households"),
    ("bachelors_black", "Bachelor's degree or higher, age 25 and over", "C15002B", r"> bachelor's degree or higher$", r"^total:$", "percent", A),
    ("bachelors_all", "Bachelor's degree or higher, age 25 and over", "B15003", "> " + BA + "$", r"^total:$", "percent", "Everyone"),
    ("family_poverty_black", "Families below the poverty line", "B17010B", r"^total: > income in the past 12 months below poverty level:$", r"^total:$", "percent", "Families headed by someone Black alone"),
    ("family_poverty_all", "Families below the poverty line", "B17010", r"^total: > income in the past 12 months below poverty level:$", r"^total:$", "percent", "All families"),
    ("married_black", "Households headed by a married couple", "B11001B", r"> married-couple family$", r"^total:$", "percent", "Households headed by someone Black alone"),
    ("married_all", "Households headed by a married couple", "B11001", r"> married-couple family$", r"^total:$", "percent", "All households"),
    ("own_black", "Households that own their home", "B25003B", r"> owner occupied$", r"^total:$", "percent", "Households headed by someone Black alone"),
    ("own_all", "Households that own their home", "B25003", r"> owner occupied$", r"^total:$", "percent", "All households"),
    ("home_work_black", "Workers who worked from home", "B08105B", r"> worked from home$", r"^total:$", "percent", "Black alone workers age 16 and over"),
    ("home_work_all", "Workers who worked from home", "B08301", r"> worked from home$", r"^total:$", "percent", "All workers age 16 and over"),
    ("foreign_born_black", "Born outside the United States", "B05003B", r"> foreign-born:$", r"^total:$", "percent", A),
    ("men_per_100_women", "Black men working full time, year-round, per 100 Black women", "B20005B", r"^total: > male" + FT, r"^total: > female" + FT, "ratio", A),
]
LINES = {"bachelors_black": 2, "bachelors_all": 4, "foreign_born_black": 4}  # how many lines must be found; 1 otherwise


def labels(year, span):
    """{table: {line number: full official label}}, built from the label file for that release."""
    out, path = {}, []
    t = need(f"{ACS}/{year}/table-based-SF/documentation/ACS{year}{span}YR_Table_Shells.txt").decode("utf-8", "replace")
    want = {s[2] for s in SPEC}
    for r in csv.reader(io.StringIO(t), delimiter="|", quoting=csv.QUOTE_NONE):
        if len(r) > 4 and r[0] in want and re.fullmatch(r[0] + r"_\d+", r[3]):
            d = int(float(r[2]))
            path = path[:d] + [r[4].strip().lower().replace("\u2019", "'")]
            out.setdefault(r[0], {})[int(r[3][-3:])] = " > ".join(path)
    if want - set(out):
        raise Stop("labels missing for " + ", ".join(sorted(want - set(out))))
    return out


def add(cells):
    if any(e < 0 for e, _ in cells):
        return None
    return sum(e for e, _ in cells), (None if any(m < 0 for _, m in cells) else math.sqrt(sum(m * m for _, m in cells)))


def divide(top, bot, ratio):
    """Share and margin of error, by the Census Bureau's published formulas."""
    (a, ma), (b, mb) = top, bot
    p = a / b
    if ma is None or mb is None:
        return 100 * p, None
    q = ma * ma - p * p * mb * mb
    if ratio or q < 0:
        q = ma * ma + p * p * mb * mb
    return 100 * p, 100 * math.sqrt(q) / b


def acs(span, today):
    y = newest_acs(span)
    lab, data, out = labels(y, span), {}, []
    period = str(y) if span == 1 else f"{y - 4}-{y}"
    for t in sorted({s[2] for s in SPEC}):
        L = need(f"{ACS}/{y}/table-based-SF/data/{span}YRData/acsdt{span}y{y}-{t.lower()}.dat").decode().splitlines()
        h = L[0].split("|")
        for pl, rx in PLACES.items():
            hit = [x for x in L[1:] if re.fullmatch(rx, x.split("|", 1)[0])]
            if len(hit) > 1:
                raise Stop(f"{t}: more than one row for {pl}")
            data[t, pl] = dict(zip(h, hit[0].split("|"))) if hit else None
    for id_, name, t, top, bot, unit, pop in SPEC:
        pick = lambda rx: [n for n, l in lab[t].items() if re.search(rx, l)]
        a, b = pick(top), pick(bot) if bot else None
        if len(a) != LINES.get(id_, 1) or (bot and len(b) != 1):
            raise Stop(f"{t}: the official labels changed, so {id_} was not computed")
        for pl in PLACES:
            r, v, note = data[t, pl], None, ""
            if r:
                num = lambda x: 0 if x == "-555555555" else float(x) if x not in ("", ".", None) else -1  # that code means no sampling error
                cell = lambda ns: add([(num(r[f"{t}_E{n:03d}"]), num(r[f"{t}_M{n:03d}"])) for n in ns])
                v = cell(a)
                if bot and v:
                    d = cell(b)
                    v = divide(v, d, unit == "ratio") if d and d[0] else None
            if v is None:
                note = "The Census Bureau does not publish this figure for this place in this release."
            dp = 1 if unit in ("percent", "ratio") else 0
            fm = lambda x: "NOT AVAILABLE" if x is None else f"{math.floor(x * 10 ** dp + .5) / 10 ** dp:.{dp}f}"
            geo = {"Wisconsin": "040XX00US55", "Milwaukee metro area": "310XX00US33340", "Milwaukee city": "160XX00US5553000", "Milwaukee County": "050XX00US55079"}[pl]
            out.append([f"acs{span}.{id_}.{slug(pl)}", name, pl, fm(v[0] if v else None), fm(v[1] if v else None), unit, pop, period,
                        f"American Community Survey, {span}-year", str(y), t, f"https://data.census.gov/table/ACSDT{span}Y{y}.{t}?g={geo}", today, "proposed", note])
    return y, out


def slug(s):
    return s.lower().replace(" ", "_")


# ---- population estimates ----
def pep(today):
    start, y = newest_pep()
    F = pep_files(start, y)
    end, base = f"POPESTIMATE{y}", f"POPESTIMATE{start}"
    out = []

    def row(id_, name, pl, v, unit, pop, src, note="", period=None):
        dp = 1 if unit == "percent" else 0
        out.append([f"pep.{id_}.{slug(pl)}", name, pl, f"{math.floor(v * 10 ** dp + .5) / 10 ** dp:.{dp}f}", "NOT APPLICABLE", unit, pop,
                    period or f"July 1, {y}", "Population Estimates Program", str(y), os.path.basename(F[src]), F[src], today, "proposed", note])
    st = {k: rows(F[k]) for k in ("alone", "any")}

    def tot(k, col, race="2", origin="0", sex="0", age=0):
        d = {}
        for r in st[k]:
            if r["RACE"] in race and r["ORIGIN"] == origin and r["SEX"] == sex and int(r["AGE"]) >= age:
                d[r["NAME"]] = d.get(r["NAME"], 0) + int(r[col])
        return d
    everyone = tot("alone", end, race="123456")
    if len(everyone) != 51:
        raise Stop("the state file does not hold 50 states and the District of Columbia")
    W = "Wisconsin"
    for k, pop in (("alone", A), ("any", "Black alone or with another race")):
        s = tot(k, end)
        row(f"black_{k}", "Black population", W, s[W], "people", pop, k)
        row(f"black_{k}_share", "Black share of the population", W, 100 * s[W] / everyone[W], "percent", pop, k)
        row(f"black_{k}_rank", "Rank among the 50 states and D.C. by Black population", W, 1 + sum(v > s[W] for v in s.values()), "rank", pop, k)
        row(f"black_{k}", "Black population", "United States", sum(s.values()), "people", pop, k)
    row("black_alone_nonhispanic", "Black population, not Hispanic", "United States", sum(tot("alone", end, origin="1").values()), "people", "Black alone, not Hispanic", "alone")
    row("black_alone_hispanic", "Black population, Hispanic", "United States", sum(tot("alone", end, origin="2").values()), "people", "Black alone, Hispanic", "alone")
    v1, v0 = (tot("alone", c, age=18)[W] for c in (end, base))
    w1, w0 = (tot("alone", c, age=18, sex="2")[W] for c in (end, base))
    all18 = tot("alone", end, race="123456", age=18)[W]
    ch = f"July 1, {start} to July 1, {y}"
    row("voting_age", "Black population age 18 and over", W, v1, "people", A, "alone", "Counts residents of voting age, not registered voters or citizens.")
    row("voting_age_share", "Black share of residents age 18 and over", W, 100 * v1 / all18, "percent", A, "alone")
    row("voting_age_change", "Change in Black residents age 18 and over", W, v1 - v0, "people", A, "alone", period=ch)
    if v1 - v0 > 0 and 0 <= w1 - w0 <= v1 - v0:
        row("voting_age_women", "Women's share of that growth", W, 100 * (w1 - w0) / (v1 - v0), "percent", A, "alone", period=ch)

    m = [r for r in rows(F["metro"]) if r["SUMLEV"] == "310" and r["AGEGRP"] == "0"]
    last = max(int(r["YEAR"]) for r in m)
    if last != y - start + 2:  # 1 is the April base, 2 is the first July, then one a year
        raise Stop("the year codes in the metro file changed")
    mk = "Milwaukee metro area"
    for k, c, pop in (("alone", "BA", A), ("any", "BAC", "Black alone or with another race")):
        val = lambda yr: {r["CBSA"]: int(r[c + "_MALE"]) + int(r[c + "_FEMALE"]) for r in m if int(r["YEAR"]) == yr}
        s, s0 = val(last), val(2)
        people = next(int(r["TOT_POP"]) for r in m if r["CBSA"] == "33340" and int(r["YEAR"]) == last)
        row(f"black_{k}", "Black population", mk, s["33340"], "people", pop, "metro")
        row(f"black_{k}_share", "Black share of the population", mk, 100 * s["33340"] / people, "percent", pop, "metro")
        row(f"black_{k}_rank", "Rank among metro and micro areas by Black population", mk, 1 + sum(v > s["33340"] for v in s.values()), "rank", pop, "metro")
        row(f"black_{k}_change", "Change in Black population", mk, s["33340"] - s0["33340"], "people", pop, "metro", period=ch)

    # the county file must add up to the state file for both counts, or neither is trusted
    c = [r for r in rows(F["county"]) if r["AGEGRP"] == "0" and int(r["YEAR"]) == last]
    if len(c) != 72:
        raise Stop(f"the county file has {len(c)} Wisconsin counties, not 72")
    for k, col, pop in (("alone", "BA", "Black alone"), ("any", "BAC", "Black alone or with another race")):
        if sum(int(r[col + "_MALE"]) + int(r[col + "_FEMALE"]) for r in c) != tot(k, end)[W]:
            raise Stop(f"Wisconsin's 72 counties do not add up to the state total for {pop}")
    for r in c:
        n = int(r["BA_MALE"]) + int(r["BA_FEMALE"]), int(r["BAC_MALE"]) + int(r["BAC_FEMALE"])
        row("black_alone", "Black population", r["CTYNAME"], n[0], "people", A, "county")
        row("black_any", "Black population", r["CTYNAME"], n[1], "people", "Black alone or with another race", "county")
    city = [r for r in rows(F["city"]) if r["SUMLEV"] == "162" and r["PLACE"] == "53000"]
    if len(city) != 1:
        raise Stop("Milwaukee city was not found once in the city file")
    row("everyone", "Total population", "Milwaukee city", int(city[0][end]), "people", "Everyone", "city")
    return y, out


def main():
    today, new = datetime.date.today().isoformat(), []
    old = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8-sig", newline="") as f:
            old = {r["id"]: r for r in csv.DictReader(f)}
    for f in (pep, lambda t: acs(1, t), lambda t: acs(5, t)):
        y, r = f(today)
        print(f"{r[0][8]}: newest release {y}, {len(r)} figures")
        new += r
    ids = [r[0] for r in new]
    if len(set(ids)) != len(ids):
        raise Stop("two figures share an id")
    back = [r[0] for r in new if r[0] in old and int(r[9]) < int(old[r[0]]["release"])]
    if back:
        raise Stop(f"{len(back)} figures came from an older release than the saved ones")
    with open(OUT + ".new", "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([COLS] + new)
    os.replace(OUT + ".new", OUT)
    moved = sum(1 for r in new if r[0] in old and old[r[0]]["value"] != r[3])
    print(f"Saved {len(new)} figures. {moved} changed since the last run." if old else f"Saved {len(new)} figures.")


if __name__ == "__main__":
    try:
        main()
    except Stop as e:
        sys.exit(f"Stopped: {e}. The saved figures were not changed.")
