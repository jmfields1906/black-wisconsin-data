"""Families, job types, professions, citizenship and languages for Black Wisconsin. Run by update.py.

families()     Census tables B17010B and C24010B, for the state and counties
professions()  Census person records (PUMS), statewide. A 40 MB download.
"""
import csv, io, json, math, os, tempfile, zipfile
import build, kit_merge

WITH_KIDS = [4, 11, 17, 24, 31, 37]
# title: section, table, lines, share of, direction, who is counted
FAMILY = {
    "Families led by a woman, no spouse present": ("families", "B17010B", [17, 37], WITH_KIDS, "Black families with related children under 18. The adult may live with an unmarried partner, or be a relative such as a grandmother."),
    "Families led by a married couple": ("families", "B17010B", [4, 24], WITH_KIDS, "Black families with related children under 18."),
    "Families led by a man, no spouse present": ("families", "B17010B", [11, 31], WITH_KIDS, "Black families with related children under 18. The adult may live with an unmarried partner, or be a relative such as a grandfather."),
    "Poverty rate, families led by a woman with no spouse present": ("families", "B17010B", [17], [17, 37], "Black families with related children under 18. The adult may live with an unmarried partner, or be a relative such as a grandmother."),
    "Poverty rate, families led by a man with no spouse present": ("families", "B17010B", [11], [11, 31], "Black families with related children under 18. The adult may live with an unmarried partner, or be a relative such as a grandfather."),
    "Workers in service jobs": ("jobs", "C24010B", [4, 10], [1], "Health aides, food service, security, cleaning and personal care. A type of work, not a measure of seniority."),
    "Workers in production, transportation and moving jobs": ("jobs", "C24010B", [7, 13], [1], "Factory, warehouse, driving and similar work. A type of work, not a measure of seniority."),
    "Workers in sales and office jobs": ("jobs", "C24010B", [5, 11], [1], "Stores, customer service and office support. A type of work, not a measure of seniority."),
    "Workers in construction and repair jobs": ("jobs", "C24010B", [6, 12], [1], "Building, farming, installation and repair. A type of work, not a measure of seniority."),
}
LABELS = {"B17010B": {4: "with related children", 11: "with related children", 17: "with related children", 24: "with related children", 31: "with related children", 37: "with related children"},
          "C24010B": {4: "service", 10: "service", 5: "sales and office", 11: "sales and office", 6: "natural resources", 12: "natural resources", 7: "production", 13: "production"}}


def save_families(rows, year):
    """rows: title -> place name (or 'us', 'before') -> [percent, margin, count, reliability]"""
    new = []
    ids = {g["name"]: "0400000US55" if g["id"] == "state" else "0500000US55" + g["id"] for g in build.census()["places"]}
    for title, r in rows.items():
        area, t, _, _, who = FAMILY[title]
        for place, x in r.items():
            if place in ("us", "before"):
                continue
            state = place == "Wisconsin"
            new.append({"area": area, "measure": title, "place": place, "year": f"{year - 4}-{year}", "black": x[0], "black before": r["before"][0] if state and r.get("before") else "",
                        "before year": f"{year - 9}-{year - 5}" if state and r.get("before") else "", "black nationwide": r["us"][0], "better": "low" if "poverty" in title.lower() else "", "unit": "%",
                        "caution": "yes" if x[3] == "care" else "", "note": f"{who} About {x[2]:,} {'families' if area == 'families' else 'workers'}. Margin of error: ±{x[1]} points.",
                        "source": "Census Bureau, table " + t, "link": f"https://data.census.gov/table/ACSDT5Y{year}.{t}?g={ids[place]}"})
    kit_merge.swap("figures.csv", lambda r: r["measure"] in FAMILY, new)


def families():
    import update as u
    year, _ = u.newest()
    labels = u.shells(year)
    now, old = {}, {}
    for t, want in LABELS.items():
        if any(not labels.get(t, {}).get(i, "").lower().startswith(w) for i, w in want.items()):
            raise build.Problem(f"the layout of Census table {t} changed")
        now[t], old[t] = u.table(year, t), u.table(year - 5, t) or {}
        if not now[t]:
            raise build.Problem(f"Census table {t} is missing for {year}")
    rows = {}
    for title, (_, t, part, whole, _) in FAMILY.items():
        def one(row):
            f = u.figure(row, part, whole, 9)  # near full precision, so the percent below is the only real rounding
            return [build.up(100 * f["v"], 1), build.up(100 * f["m"], 1), round(u.total(row, part)[0]), f["q"]] if f else None
        r = {"us": one(now[t]["us"]), "before": one(old[t]["55"]) if old[t] else None}
        for g in build.census()["places"]:
            x = one(now[t].get("55" if g["id"] == "state" else "55" + g["id"]))
            if x and x[3] != "low" and (g["id"] == "state" or g["black"] >= 250):
                r[g["name"]] = x
        rows[title] = r
    save_families(rows, year)
    return f"{year - 4}-{year}"


def tidy(s):
    s = s.split("-", 1)[-1].replace(" And ", " and ").replace(" Of ", " of ").replace(", Hand", "").replace("/Sales Workers", "")
    return s.replace(", Including Equipment Operators and Tenders", "").replace("Driver and Truck Drivers", "Truck and delivery drivers")


def save_people(year, occ, cow, cit, kids, lan, link):
    """Each list holds [label, people, margin of error, caution, ...]."""
    with open(os.path.join(build.HERE, "people.json"), "w", encoding="utf-8") as f:
        json.dump({"period": f"{year - 4}-{year}", "link": "https://www.census.gov/programs-surveys/acs/microdata.html", "file": link,
                   "occ": occ, "cow": cow, "cit": cit, "kids": kids, "lan": lan}, f, indent=1)


def tables(A, lab):
    """Turn weighted counts into the lists the page shows. A: key -> [people, margin, people surveyed]"""
    def ok(k, *more):
        v = [A[x] for x in (k,) + more if x in A]
        n, m, s = sum(x[0] for x in v), math.sqrt(sum(x[1] ** 2 for x in v)), sum(x[2] for x in v)
        e = m / 1.645 / n if n else 9
        return None if s < 30 or e > .30 else [n, round(m), e > .15]
    pick = lambda pairs: [[t] + ok(*k) for t, k in pairs if ok(*k)]
    occ = sorted(([tidy(lab["OCCP"][k[4:]])] + ok(k) + [round(100 * A[k][0] / A["allocc|" + k[4:]][0], 1)] for k in A if k.startswith("occ|") and ok(k)), key=lambda x: -x[1])
    cow = pick([("Private companies", ["cow|1"]), ("Nonprofits", ["cow|2"]), ("Local government, including schools", ["cow|3"]), ("State government", ["cow|4"]), ("Federal government", ["cow|5"]), ("Self-employed", ["cow|6", "cow|7"])])
    cit = []
    for r, t in (("All", "All Black residents born abroad"), ("Africa", "Born in Africa"), ("Caribbean", "Born in the Caribbean")):
        a, b = ok(f"cit|{r}|4"), ok(f"cit|{r}|5")
        if a:
            cit.append([t, a, b])
    kids = pick([("Two parents", ["esp|1", "esp|2", "esp|3", "esp|4"]), ("Mother only", ["esp|7", "esp|8"]), ("Father only", ["esp|5", "esp|6"]), ("Grandparents, other relatives, foster care or other", ["esp|none"]),
                 ("Have at least one parent born abroad", ["nop|2", "nop|3", "nop|4", "nop|6", "nop|8"])])
    lan = sorted(([lab["LANP"][k[4:]]] + ok(k) for k in A if k.startswith("lan|") and ok(k)), key=lambda x: -x[1])
    return occ, cow, cit, kids, lan


def professions():
    import datetime
    import update as u
    this = datetime.date.today().year
    base = "https://www2.census.gov/programs-surveys/acs/"
    for year in range(this - 1, this - 5, -1):
        link = f"{base}data/pums/{year}/5-Year/csv_pwi.zip"
        r = u.get(link)
        d = r and u.get(f"{base}tech_docs/pums/data_dict/PUMS_Data_Dictionary_{year - 4}-{year}.csv")
        if d:
            break
    else:
        raise build.Problem("no recent Census person file was found")
    lab = {}
    for c in csv.reader(io.TextIOWrapper(d, "utf-8", errors="replace")):
        if len(c) > 6 and c[0] == "VAL" and c[1] in ("OCCP", "LANP"):
            lab.setdefault(c[1], {})[c[4]] = c[6].strip()
    with tempfile.TemporaryFile() as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
        z = zipfile.ZipFile(f)
        rows = csv.reader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.lower().endswith(".csv"))), "utf-8"))
        h = {c: i for i, c in enumerate(next(rows))}
        W, T = [h["PWGTP"]] + [h[f"PWGTP{i}"] for i in range(1, 81)], {}
        for p in rows:
            g = lambda k: p[h[k]]
            job, black = g("ESR") in ("1", "2", "4", "5"), g("RACBLK") == "1"
            if not job and not black:
                continue
            w, keys = [int(p[i]) for i in W], []
            if job:
                keys.append("allocc|" + g("OCCP"))
            if black:
                b, age = int(g("POBP")), int(g("AGEP"))
                if job:
                    keys += ["occ|" + g("OCCP"), "cow|" + g("COW")]
                if g("NATIVITY") == "2":
                    keys += [f"cit|{x}|{g('CIT')}" for x in ("All", "Africa" if 400 <= b <= 469 else "Caribbean" if 321 <= b <= 344 else "Other")]
                if age < 18:
                    keys += ["esp|" + (g("ESP") or "none"), "nop|" + (g("NOP") or "none")]
                if age >= 5 and g("LANX") == "1":
                    keys.append("lan|" + g("LANP"))
            for k in keys:
                t = T.setdefault(k, [0] * 82)
                for i, x in enumerate(w):
                    t[i] += x
                t[81] += 1
    A = {k: [t[0], round(1.645 * math.sqrt(4 / 80 * sum((x - t[0]) ** 2 for x in t[1:81]))), t[81]] for k, t in T.items()}
    out = tables(A, lab)
    if len(out[0]) < 10 or not out[3]:
        raise build.Problem("the Census person file did not read as expected")
    save_people(year, *out, link)
    return f"{year - 4}-{year}"
