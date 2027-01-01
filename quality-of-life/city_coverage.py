"""Coverage test only: which U.S. cities and metro areas have usable figures for the six shared measures. Prints no scores."""
import csv, io, json, math, re, sys, zipfile, collections
import build_index as b
R = json.load(open("rules.json"))["inputs"]; Y = 2024
base = f"{b.ACS}/{Y}/table-based-SF"
import urllib.request
def full(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=b.UA), timeout=300) as r: return r.read()
        except OSError as e: err = e
    raise SystemExit(f"{u} {err}")
lab, path = {}, []
T = ["B19013", "B25003", "B17001", "C23002", "C15002", "C27001"]
for r in csv.reader(io.StringIO(full(f"{base}/documentation/ACS{Y}5YR_Table_Shells.txt").decode("utf-8", "replace")), delimiter="|", quoting=csv.QUOTE_NONE):
    if len(r) > 4 and r[0] in [t + g for t in T for g in "BH"] and re.fullmatch(r[0] + r"_\d+", r[3]):
        d = int(float(r[2])); path = path[:d] + [r[4].strip().lower().replace("\u2019", "'")]; lab.setdefault(r[0], {})[r[3][-3:]] = " > ".join(path)
geo = {}
g = full(f"{base}/documentation/Geos{Y}5YR.txt").decode("utf-8", "replace").splitlines()
gh = g[0].split("|"); gi, ni = gh.index("GEO_ID"), gh.index("NAME")
for l in g[1:]:
    x = l.split("|")
    if re.match(r"(1600000US|310\w*US)", x[gi]): geo[x[gi]] = x[ni]
def load(t):
    L = full(f"{base}/data/5YRData/acsdt5y{Y}-{t.lower()}.dat").decode("utf-8", "replace").splitlines(); h = L[0].split("|")
    return {x.split("|", 1)[0]: dict(zip(h, x.split("|"))) for x in L[1:] if x.startswith(("1600000US", "310"))}
pop = {k: float(v["B02009_E001"] or 0) for k, v in load("B02009").items()}
keep = {k for k, v in pop.items() if v >= 1000 and k in geo}
print("KEPT", len(keep), "places with 1,000 or more Black residents")
spec = {"income": ("B19013", r"median household income", 1, None, 0), "poverty": ("B17001", r"^total: > income in the past 12 months below poverty level:$", 1, r"^total:$", 1),
        "employment": ("C23002", r"16 to 64 years: > in labor force: > (in armed forces|civilian: > employed)$", 4, r"16 to 64 years:$", 2), "homeowners": ("B25003", r"> owner occupied$", 1, r"^total:$", 1),
        "bachelors": ("C15002", r"> bachelor's degree or higher$", 2, r"^total:$", 1), "uninsured": ("C27001", r"> no health insurance coverage$", 3, r"^total:$", 1)}
ok = {k: {} for k in keep}; white = {k: 0 for k in keep}
for m, (t, top, n, bot, nb) in spec.items():
    for g_ in "BH":
        D = load(t + g_)
        def cells(k, rx, want):
            ks = [c for c, l in lab[t + g_].items() if re.search(rx, l)]
            assert len(ks) == want, (t, rx, ks)
            o = [(float(D[k][f"{t}{g_}_E{c}"] or -1), float(D[k][f"{t}{g_}_M{c}"] or -1)) for c in ks] if k in D else [(-1, -1)]
            return None if any(e < 0 or q < 0 for e, q in o) else (sum(e for e, _ in o), math.sqrt(sum(q * q for _, q in o)))
        for k in keep:
            a = cells(k, top, n)
            if a and bot:
                z = cells(k, bot, nb)
                if z and z[0]:
                    p = a[0] / z[0]; q = a[1] ** 2 - p * p * z[1] ** 2; q = q if q >= 0 else a[1] ** 2 + p * p * z[1] ** 2; a = (100 * p, 100 * math.sqrt(q) / z[0])
                else: a = None
            pts = 100 * a[1] / abs(R[m]["hundred"] - R[m]["zero"]) if a else None
            if g_ == "B": ok[k][m] = pts
            else: white[k] += pts is not None and pts <= 25
try:
    z = zipfile.ZipFile(io.BytesIO(full("https://apps.bea.gov/regional/zip/MARPP.zip"))); n = [x for x in z.namelist() if "MARPP_MSA" in x or x.endswith(".csv")]
    print("BEA", n); h = z.read(n[0]).decode("latin-1").splitlines(); print("BEAHEAD", h[0][:200], h[0][-40:]); print("BEAROWS", sum('"1"' in x or ",1," in x for x in h), [x[:120] for x in h if "Milwaukee" in x][:2])
except SystemExit as e: print("BEA none", e)
out = [[k, geo[k], int(pop[k]), {m: None if v is None else round(v, 1) for m, v in ok[k].items()}, white[k]] for k in sorted(keep, key=lambda k: -pop[k])]
import gzip, base64
e = base64.b64encode(gzip.compress(json.dumps(out, separators=(",", ":")).encode())).decode()
for i in range(0, len(e), 1000): print("PACK:" + e[i:i + 1000])
