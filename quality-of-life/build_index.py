"""Build the Black Quality of Life Index for the 50 states and D.C. from official data. No key is needed.

Run:  python build_index.py
Reads the locked rules in rules.json, finds the newest release of each source, and saves state_scores.csv,
state_inputs.csv and world_measures.csv. If any source fails or goes backward, nothing is saved.
Every row is marked "proposed": nothing here publishes to the site.
"""
import csv, datetime, hashlib, io, json, math, os, random, re, sys, time, urllib.error, urllib.request, zipfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(HERE, *a)
UA = {"User-Agent": "Mozilla/5.0 (Black Wisconsin Data Project)"}
ACS = "https://www2.census.gov/programs-surveys/acs/summary_file"
CHR = "https://www.countyhealthrankings.org/health-data/methodology-and-sources/data-documentation"
LINKED = "https://wonder.cdc.gov/lbd-current-expanded.html"
NA = "NOT AVAILABLE"
THIS_YEAR = datetime.date.today().year
AB = dict(zip("""Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware District_of_Columbia Florida Georgia Hawaii Idaho
Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota Mississippi Missouri Montana Nebraska Nevada
New_Hampshire New_Jersey New_Mexico New_York North_Carolina North_Dakota Ohio Oklahoma Oregon Pennsylvania Rhode_Island South_Carolina
South_Dakota Tennessee Texas Utah Vermont Virginia Washington West_Virginia Wisconsin Wyoming""".replace("_", "~").split(),
    """AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT
VT VA WA WV WI WY""".split()))
AB = {k.replace("~", " "): v for k, v in AB.items()}
NAME = {v: k for k, v in AB.items()}


class Stop(Exception):
    pass


def get(url, limit=None):
    """Bytes, or None when the file is not published yet."""
    for i in range(3):
        try:
            h = dict(UA, **({"Range": f"bytes=0-{limit}"} if limit else {}))
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404):
                return None
            err = e
        except OSError as e:
            err = e
        time.sleep(2 * (i + 1))
    raise Stop(f"could not read {url} ({err})")


def newest(make, check, first=THIS_YEAR, last=2020):
    for y in range(first, last, -1):
        b = get(make(y), 200)
        if b and check(b):
            return y, make(y)
    raise Stop(f"no release found for {make(first)}")


def everyone(d, what):
    if set(d) != set(NAME):
        raise Stop(f"{what}: expected 50 states and D.C., got {len(d)}")
    return d


# ---- American Community Survey, five-year ----
def acs():
    y, _ = newest(lambda y: f"{ACS}/{y}/table-based-SF/data/5YRData/acsdt5y{y}-b19013b.dat", lambda b: b.startswith(b"GEO_ID"))
    lab, path = {}, []
    want = [t + r for t in ("B19013", "B25003", "B17001", "C23002", "C15002", "C27001") for r in "BH"] + ["B02009", "B03002"]
    shells = get(f"{ACS}/{y}/table-based-SF/documentation/ACS{y}5YR_Table_Shells.txt").decode("utf-8", "replace")
    for r in csv.reader(io.StringIO(shells), delimiter="|", quoting=csv.QUOTE_NONE):
        if len(r) > 4 and r[0] in want and re.fullmatch(r[0] + r"_\d+", r[3]):
            d = int(float(r[2]))
            path = path[:d] + [r[4].strip().lower().replace("\u2019", "'")]
            lab.setdefault(r[0], {})[r[3][-3:]] = " > ".join(path)
    data = {}
    for t in want:
        L = get(f"{ACS}/{y}/table-based-SF/data/5YRData/acsdt5y{y}-{t.lower()}.dat", 6000000).decode("utf-8", "replace").splitlines()
        h = L[0].split("|")
        data[t] = {x.split("|", 1)[0][-2:]: dict(zip(h, x.split("|"))) for x in L[1:] if re.match(r"0400000US\d\d\|", x)}

    def cells(t, rx, n, fips):
        ks = [k for k, l in lab[t].items() if re.search(rx, l)]
        if len(ks) != n:
            raise Stop(f"{t}: the official labels changed")
        out = [(float(data[t][fips][f"{t}_E{k}"] or -1), float(data[t][fips][f"{t}_M{k}"] or -1)) for k in ks]
        return None if any(e < 0 or m < 0 for e, m in out) else (sum(e for e, _ in out), math.sqrt(sum(m * m for _, m in out)))

    def share(t, top, n, bot, nb, f):
        a, b = cells(t, top, n, f), cells(t, bot, nb, f)
        if not a or not b or not b[0]:
            return None
        p, q = a[0] / b[0], a[1] ** 2 - (a[0] / b[0]) ** 2 * b[1] ** 2
        q = q if q >= 0 else a[1] ** 2 + p * p * b[1] ** 2
        return 100 * p, 100 * math.sqrt(q) / b[0]
    fips = {s: f for f, s in FIPS.items()}
    out = {}
    for g in "BH":
        out[g] = {s: {
            "income": cells("B19013" + g, "median household income", 1, f),
            "poverty": share("B17001" + g, r"^total: > income in the past 12 months below poverty level:$", 1, r"^total:$", 1, f),
            "employment": share("C23002" + g, r"16 to 64 years: > in labor force: > (in armed forces|civilian: > employed)$", 4, r"16 to 64 years:$", 2, f),
            "homeowners": share("B25003" + g, r"> owner occupied$", 1, r"^total:$", 1, f),
            "bachelors": share("C15002" + g, r"> bachelor's degree or higher$", 2, r"^total:$", 1, f),
            "uninsured": share("C27001" + g, r"> no health insurance coverage$", 3, r"^total:$", 1, f)} for s, f in fips.items()}
    pop = {s: {"any": cells("B02009", r"^total:$", 1, f)[0], "nh": cells("B03002", r"^total: > not hispanic or latino: > black or african american alone$", 1, f)[0]}
           for s, f in fips.items()}
    return y, out, pop


FIPS = {f"{n:02d}": s for n, s in zip([x for x in range(1, 57) if x not in (3, 7, 14, 43, 52)],
        "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())}


def prices(y):
    z = zipfile.ZipFile(io.BytesIO(get("https://apps.bea.gov/regional/zip/SARPP.zip")))
    n = [x for x in z.namelist() if x.startswith("SARPP_STATE")][0]
    d = {}
    for r in csv.DictReader(io.StringIO(z.read(n).decode("latin-1")), skipinitialspace=True):
        if (r.get("LineCode") or "").strip() == "1" and r["GeoName"].strip(" *") in AB:
            d[AB[r["GeoName"].strip(" *")]] = float(r[str(y)])
    return everyone(d, "state prices")


def health():
    d, Z = {}, 1.645 / 1.96  # their ranges are 95 percent; everything here is 90 percent
    for r in csv.DictReader(open(P("data", "county_health_rankings_states_final_edition.csv"))):
        if r["state"] in NAME:
            for g, k in (("black", "B"), ("white", "H")):
                for v, i in (("147", "life"), ("015", "homicide")):
                    b = f"v{v}_race_{g}"
                    d.setdefault(r["state"], {}).setdefault(k, {})[i] = (float(r[b]), Z * (float(r[b + "_cihigh"]) - float(r[b + "_cilow"])) / 2) if r[b] else None
    return everyone(d, "health")


def infant(R):
    """CDC linked birth and infant death records, downloaded by hand because CDC's automated service has no state figures."""
    f, d = R["infant_deaths"], {}
    b = open(P("data", f["file"]), "rb").read()
    if hashlib.sha256(b).hexdigest() != f["sha256"]:
        raise Stop("the saved CDC infant death file changed without a new recorded fingerprint")
    for r in csv.DictReader(io.StringIO(b.decode("utf-8-sig"))):
        for g, k in (("black", "B"), ("white", "H")):
            n, births = r[g + "_deaths"], r[g + "_births"]
            d.setdefault(r["code"], {})[k] = (1000 * int(n) / int(births), 1.645 * 1000 * math.sqrt(int(n)) / int(births), int(n)) if n != NA else None
    return everyone(d, "infant deaths")


def prison():
    y, u = newest(lambda y: f"https://bjs.ojp.gov/document/p{y % 100}st.zip", lambda b: b[:2] == b"PK")
    z = zipfile.ZipFile(io.BytesIO(get(u)))
    n = [x for x in z.namelist() if x.endswith("stat01.csv")][0]
    num = lambda x: int(x.replace(",", "")) if re.fullmatch(r"[\d,]+", x.strip()) else 0
    d, head = {}, None
    for r in csv.reader(io.StringIO(z.read(n).decode("latin-1"))):
        if r and r[0] == "Jurisdiction":
            head = r
            if head[4] != "Black/a" or head[11] != "Unknown" or head[12] != "Did not report":
                raise Stop("prison table columns changed")
        s = AB.get(re.sub(r"/.*", "", r[1]).strip()) if head and len(r) > 12 else None
        if s:
            d[s] = {"total": num(r[2]), "black": num(r[4]), "unknown": num(r[11]) + num(r[12])}
    d.setdefault("DC", None)
    return y, u, everyone(d, "prison")


def sheet(b):
    z = zipfile.ZipFile(io.BytesIO(b))
    N = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    ss = ["".join(t.text or "" for t in si.iter(N + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    for row in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(N + "row"):
        o = {}
        for c in row:
            v = c.find(N + "v")
            if v is not None:
                o[re.match("[A-Z]+", c.get("r"))[0]] = ss[int(v.text)] if c.get("t") == "s" else v.text
        yield o


def voting_table(u, year):
    """Black alone citizen turnout and its 90 percent margin from one Census Table 4b."""
    b, d, st, head, years = get(u), {}, None, False, False
    if not b or b[:2] != b"PK":
        raise Stop(f"no voting table for {year}")
    for r in sheet(b):
        years |= f"November {year}" in (r.get("A") or "")
        if r.get("M", "").startswith("Percent"):
            head = "Citizen" in r["M"]
        st = (r.get("A") or st or "").strip()
        s = AB.get(st.title().replace(" Of ", " of "))
        if s and (r.get("B") or "").strip() == "Black alone":
            try:
                d[s] = (float(r["M"]), float(r["N"]))
            except (KeyError, ValueError):
                d[s] = None
    if not head or not years:
        raise Stop(f"voting table for {year} changed")
    return everyone(d, "voting")


def average(a, b):
    """Equal average of two elections. Both must be published. The margin treats the two surveys as separate samples."""
    return ((a[0] + b[0]) / 2, math.hypot(a[1], b[1]) / 2) if a and b else None


def voted(tables):
    y = sorted(tables)
    one, two = (voting_table(tables[t], t) for t in y)
    return int(y[1]), "; ".join(tables[t] for t in reversed(y)), {s: average(one[s], two[s]) for s in NAME}


def firms():
    y, u = newest(lambda y: f"https://www2.census.gov/programs-surveys/abs/data/{y}/AB{y % 100}00CSA01.zip", lambda b: b[:2] == b"PK")
    z = zipfile.ZipFile(io.BytesIO(get(u)))
    d = {s: None for s in NAME}
    with z.open([n for n in z.namelist() if n.endswith(".dat")][0]) as f:
        t = io.TextIOWrapper(f, encoding="utf-8", errors="replace")
        h = t.readline().lstrip("#").rstrip("\n").split("|")
        for line in t:
            if line.startswith("0400000US") and "|40|Black or African American|" in line:
                r = dict(zip(h, line.rstrip("\n").split("|")))
                if (r["NAICS2022"], r["SEX"], r["ETH_GROUP"], r["RACE_GROUP"], r["VET_GROUP"]) == ("00", "001", "001", "40", "001") and r["GEO_ID"][-2:] in FIPS:
                    ok = not r["FIRMPDEMP_F"] and float(r["FIRMPDEMP"]) > 0 and r["FIRMPDEMP_S"]
                    d[FIPS[r["GEO_ID"][-2:]]] = (float(r["FIRMPDEMP"]), 1.645 * float(r["FIRMPDEMP_S"]) / 100 * float(r["FIRMPDEMP"])) if ok else None
    if sum(v is not None for v in d.values()) < 35:
        raise Stop("business table: too few states")
    return y, u, d


# ---- scoring ----
def points(rule, v):
    return max(0.0, min(100.0, 100 * (v - rule["zero"]) / (rule["hundred"] - rule["zero"])))


def too_wide(R, i, margin):
    """Checked on the full figure, before any rounding. A margin exactly at the limit is scored."""
    return 100 * margin / abs(R["inputs"][i]["hundred"] - R["inputs"][i]["zero"]) > R["max_margin_in_points"]


def index(R, which, vals):
    """Average within each part, then across parts. None if any part has under half its inputs."""
    parts = {}
    for i, r in R["inputs"].items():
        if r["index"] == which:
            parts.setdefault(r["part"], []).append(points(r, vals[i]) if vals.get(i) is not None else None)
    m = []
    for p in parts.values():
        have = [x for x in p if x is not None]
        if len(have) < R["min_share_of_inputs_per_part"] * len(p):
            return None
        m.append(sum(have) / len(have))
    return sum(m) / len(m)


def together(a, b, w):
    return None if a is None or b is None else math.exp(w * math.log(max(a, 1)) + (1 - w) * math.log(max(b, 1)))


def globe(R):
    """Every country. National averages describe everyone there and are never called Black figures.
    The one Black-specific measure (Europe, 13 countries) is kept separate, and other countries show NOT AVAILABLE."""
    C = json.loads(get("https://api.worldbank.org/v2/country?format=json&per_page=400"))[1]
    carib = "ATG BHS BRB BLZ DMA GRD GUY HTI JAM KNA LCA VCT SUR TTO".split()
    keep = {c["id"]: (c["name"], c["iso2Code"], "Caribbean (CARICOM)" if c["id"] in carib else "Sub-Saharan Africa" if c["region"]["id"] == "SSF" else "Other")
            for c in C if c["region"]["id"] not in ("NA", "")}
    if len(keep) < 200:
        raise Stop("World Bank country list looks short")
    fra = {r["code"]: float(r["percent"]) for r in csv.DictReader(open(P("data", "fra_black_residents_2022.csv")))}
    out, places = [], {c: {"name": v[0], "code": c, "region": v[2], "measures": {}} for c, v in keep.items()}
    for k, r in R["inputs"].items():
        best = {}
        if r["who"] == "black":
            best = {c: (2022, v) for c, v in fra.items()}
        else:
            got = json.loads(get(f"https://api.worldbank.org/v2/country/all/indicator/{r['code']}?format=json&per_page=20000&date=2015:{THIS_YEAR}"))
            if len(got) < 2 or not got[1]:
                raise Stop(f"World Bank returned nothing for {r['code']}")
            for x in got[1]:
                c = x["countryiso3code"]
                if c in keep and x["value"] is not None and int(x["date"]) > best.get(c, (0, 0))[0]:
                    best[c] = int(x["date"]), x["value"]
        for c, (nm, iso, reg) in keep.items():
            yv, black = best.get(c), r["who"] == "black"
            ok = bool(yv) and THIS_YEAR - yv[0] <= R["oldest_year_used"]
            link = "https://fra.europa.eu/en/publication/2023/being-black-eu" if black else f"https://data.worldbank.org/indicator/{r['code']}?locations={iso}"
            note = "" if ok else "Latest figure is too old to use." if yv else "No survey of Black residents in this source." if black else "Not published."
            out.append([nm, c, reg, r["name"], f"{yv[1]:.1f}" if yv else NA, r["unit"], yv[0] if yv else "",
                        "People of African descent (survey)" if black else "Everyone in the country (national average, not a Black-only figure)", link, note, "proposed"])
            if ok:
                places[c]["measures"][k] = {"value": round(yv[1], 1), "year": yv[0], "points": round(points(r, yv[1]), 1), "margin": None}
    return out, list(places.values())


def main():
    for line in open(P("rules.sha256")):
        want, n = line.split()
        if hashlib.sha256(open(P(n), "rb").read()).hexdigest() != want:
            raise Stop(f"{n} changed without a new recorded fingerprint")
    R, RW = json.load(open(P("rules.json"))), json.load(open(P("rules_world.json")))
    y, A, pop = acs()
    rpp, H, L = prices(y), health(), infant(R)
    py, pu, PR = prison()
    vy, vu, V = voted(R["turnout_tables"])
    fy, fu, F = firms()
    today = datetime.date.today().isoformat()
    acsrow = lambda t: (f"{y - 4}-{y}", f"https://data.census.gov/table/ACSDT5Y{y}.{t}")
    SRC = {"income": acsrow("B19013B"), "poverty": acsrow("B17001B"), "employment": acsrow("C23002B"), "homeowners": acsrow("B25003B"), "bachelors": acsrow("C15002B"),
           "uninsured": acsrow("C27001B"), "life": ("2021-2023", CHR), "infant": (R["infant_deaths"]["years"], LINKED), "homicide": ("2017-2023", CHR),
           "prison": (f"December 31, {py}", pu), "voted": (f"November {" and ".join(sorted(R["turnout_tables"]))}, averaged", vu), "firms": (str(fy), fu)}
    POP = dict.fromkeys(R["inputs"], "Black alone")
    POP.update(income="Households headed by someone Black alone", homeowners="Households headed by someone Black alone", life="Black, not Hispanic", infant="Babies whose mother is Black alone, not Hispanic",
               homicide="Black, not Hispanic", prison="Black, not Hispanic", voted="Black alone citizens age 18 and over", firms="Firms majority-owned by Black people, per Black residents alone or with another race")
    B, W, inputs, used, flags, hi, w_all = {}, {}, [], {}, {}, {}, {}
    for s in NAME:
        adj = lambda t: None if t is None else (t[0] / rpp[s] * 100, t[1] / rpp[s] * 100)
        b = dict(A["B"][s], **H[s]["B"], infant=L[s]["B"] and L[s]["B"][:2]); b["income"] = adj(b["income"])
        w = dict(A["H"][s], life=H[s]["H"]["life"], infant=L[s]["H"] and L[s]["H"][:2]); w["income"] = adj(w["income"])
        b["voted"] = V[s]
        b["firms"] = F[s] and (1000 * F[s][0] / pop[s]["any"], 1000 * F[s][1] / pop[s]["any"])
        why, b["prison"], hi[s], flags[s] = {}, None, 0, ""
        if s in R["prison_not_comparable"]:
            why["prison"] = "This place has one combined jail and prison system, or no prison of its own, so its count is not comparable."
        else:
            q = PR[s]
            b["prison"] = (1e5 * q["black"] / pop[s]["nh"], 0)
            if 100 * q["unknown"] / q["total"] > R["prison_unknown_race_flag_percent"]:
                hi[s] = 1e5 * q["unknown"] / pop[s]["nh"]
                flags[s] = f"Race was not recorded for {q['unknown']:,} of {q['total']:,} people in prison, so the prison rate is a minimum and Index B is a maximum."
        used[s] = {}
        for i, r in R["inputs"].items():
            t, note = b.get(i), why.get(i, "")
            ok = t is not None
            if not ok and not note:
                note = "Not published for both elections." if i == "voted" else "Not published for this state."
            if ok and too_wide(R, i, t[1]):
                ok, note = False, "Published, but the margin of error is too wide to score."
            if t and i == "infant" and L[s]["B"][2] < R["infant_deaths"]["fewest_deaths_scored"]:
                ok, note = False, f"Published, but based on fewer than {R['infant_deaths']['fewest_deaths_scored']} deaths, which CDC marks as unreliable."
            if ok and i == "prison":
                note = flags[s]
            used[s][i] = t if ok else None
            f = (lambda x: f"{x:.0f}") if r["unit"] in ("dollars", "per 100,000") else (lambda x: f"{x:.1f}")
            inputs.append([NAME[s], s, f"Index {r['index']}", r["part"], r["name"], f(t[0]) if t else NA, "none published" if t and i == "prison" else f(t[1]) if t else NA, r["unit"], POP[i], *SRC[i],
                           f"{points(r, t[0]):.1f}" if ok else "NOT SCORED", note, today, "proposed"])
        w_all[s] = {i: v[0] for i, v in w.items() if v}
        W[s] = index(R, "A", {i: v for i, v in w_all[s].items() if used[s].get(i)})  # same measures as the Black score, so the gap compares like with like
        B[s] = {i: v[0] for i, v in used[s].items() if v}
    a, b = {s: index(R, "A", B[s]) for s in NAME}, {s: index(R, "B", B[s]) for s in NAME}
    # Same-measure score: only the Index A measures every place has, so all 51 can be compared fairly
    shared = [i for i, r in R["inputs"].items() if r["index"] == "A" and all(i in B[s] and i in w_all[s] for s in NAME)]
    RS = dict(R, inputs={i: R["inputs"][i] for i in shared})
    sb, sw = ({s: index(RS, "A", {i: d[s][i] for i in shared}) for s in NAME} for d in (B, w_all))
    srank = {s: 1 + sum(sb[t] > sb[s] for t in NAME) for s in NAME}
    both = [s for s in NAME if a[s] is not None and b[s] is not None]
    rng, sim = random.Random(R["seed"]), {s: {"A": [], "B": [], "C": [], "S": [], "Srank": [], "rank": {w: [] for w in R["weights_shown"]}} for s in NAME}
    for _ in range(R["simulations"]):
        ab = {}
        for s in NAME:
            d = {i: rng.gauss(v[0], v[1] / 1.645) for i, v in used[s].items() if v}
            if hi[s] and "prison" in d:
                d["prison"] += rng.random() * hi[s]
            ab[s] = index(R, "A", d), index(R, "B", d)
            sim[s]["S"].append(index(RS, "A", d))
            sim[s]["A"].append(ab[s][0]); sim[s]["B"].append(ab[s][1])
            sim[s]["C"].append(together(*ab[s], .5))
        for n, s in enumerate(sorted(NAME, key=lambda s: -sim[s]["S"][-1]), 1):
            sim[s]["Srank"].append(n)
        for w, x in R["weights_shown"].items():
            for n, s in enumerate(sorted(both, key=lambda s: -together(*ab[s], x)), 1):
                sim[s]["rank"][w].append(n)
    q = lambda L, p: sorted(L)[min(len(L) - 1, int(p * len(L)))]
    f1 = lambda x: NA if x is None else f"{x:.1f}"
    lohi = lambda L: [NA, NA] if L[0] is None else [f1(q(L, .05)), f1(q(L, .95))]
    out = []
    for s in sorted(NAME, key=lambda s: NAME[s]):
        S = sim[s]
        allr = sum((S["rank"][w] for w in R["weights_shown"]), []) if s in both else []
        out.append([NAME[s], s, f1(a[s]), *lohi(S["A"]), f1(b[s]), *lohi(S["B"]), *[f1(together(a[s], b[s], x)) for x in R["weights_shown"].values()], *lohi(S["C"]),
                    f"{min(q(S['rank'][w], .05) for w in S['rank'])} to {max(q(S['rank'][w], .95) for w in S['rank'])} of {len(both)}" if allr else NA,
                    f1(W[s]), f1(None if W[s] is None or a[s] is None else W[s] - a[s]), sum(v is not None for v in used[s].values()), len(R["inputs"]), f"{pop[s]['any']:.0f}", flags[s], today, "proposed",
                    f1(sb[s]), *lohi(S["S"]), srank[s], f"{q(S['Srank'], .05)} to {q(S['Srank'], .95)} of {len(NAME)}", f1(sw[s]), f1(sw[s] - sb[s]), "; ".join(shared)])
    G, world = globe(RW)
    us = [{"name": NAME[s], "code": s, "black_residents": round(pop[s]["any"]), "note": flags[s],
           "measures": {i: {"value": round(v[0], 1), "points": round(points(R["inputs"][i], v[0]), 1), "period": SRC[i][0],
                            "margin": round(100 * v[1] / abs(R["inputs"][i]["hundred"] - R["inputs"][i]["zero"]), 1)} for i, v in used[s].items() if v}} for s in NAME]
    rel = {"acs": y, "prison": py, "voted": vy, "firms": fy}
    old = json.load(open(P("data", "releases.json"))) if os.path.exists(P("data", "releases.json")) else {}
    if any(rel[k] < old.get(k, 0) for k in rel):
        raise Stop("a source went back to an older release")
    files = {"state_scores.csv": (["state", "code", "index_a_material", "a_low", "a_high", "index_b_safety_voice_ownership", "b_low", "b_high", "combined_50_50", "combined_70_30", "combined_30_70",
             "combined_low", "combined_high", "likely_rank_range_all_weights", "index_a_white_residents", "index_a_gap", "inputs_scored", "inputs_total", "black_residents_alone_or_with_another_race", "note", "retrieved", "status",
             "same_measures_score", "same_measures_low", "same_measures_high", "same_measures_order_of_51", "same_measures_likely_place", "same_measures_white_residents", "same_measures_gap", "same_measures_used"], out),
             "state_inputs.csv": (["state", "code", "index", "part", "measure", "value", "margin_of_error_90", "unit", "population", "period", "link", "points_0_to_100", "note", "retrieved", "status"], inputs),
             "world_measures.csv": (["country", "code", "region", "measure", "value", "unit", "year", "population", "link", "note", "status"], G)}
    for n, (h, rows) in files.items():
        with open(P(n + ".new"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(h); w.writerows(rows)
    lab = lambda X, who: {k: {"name": r["name"], "unit": r["unit"], "who": who or r["who"], "part": r.get("part", "")} for k, r in X["inputs"].items()}
    json.dump({"retrieved": today, "status": "proposed", "us": {"measures": lab(R, "black"), "places": us}, "world": {"measures": lab(RW, None), "places": world}},
              open(P("places.json"), "w"), separators=(",", ":"))
    for n in files:
        os.replace(P(n + ".new"), P(n))
    json.dump(rel, open(P("data", "releases.json"), "w"))
    print(rel, f"both indexes: {len(both)} of 51; A only or none: {sorted(set(NAME) - set(both))}")


if __name__ == "__main__":
    try:
        main()
    except Stop as e:
        sys.exit(f"STOPPED, nothing saved: {e}")
