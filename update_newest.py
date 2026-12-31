"""Refreshes the newest figures on the home page (newest.json) with Pep's pull_current.py.

Only the figures listed here reach the site. pull_current.py can work out many more, and none of those is saved or
shown until a person has checked it and it is added here. update.py runs both parts, and puts the old numbers back if one stops.
"""
import csv, json, os
import build
import pull_current as pull

PATH = os.path.join(build.HERE, "newest.json")
# Pep's id for each measure on the home page, by the Census table it comes from
IDS = {"B19013B": "income_black", "B25003B": "own_black", "C15002B": "bachelors_black", "B17010B": "family_poverty_black", "B11001B": "married_black"}
PLACES = {"Wisconsin": "Wisconsin", "Milwaukee metro area": "Milwaukee metro area", "Milwaukee County": "Milwaukee County", "City of Milwaukee": "Milwaukee city"}


def load():
    with open(PATH, encoding="utf-8") as f:
        return json.load(f)


def save(d):
    with open(PATH + ".new", "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=1)
        f.write("\n")
    os.replace(PATH + ".new", PATH)


def data_link(part, url):
    """Points the Sources page at the release that was used."""
    path = os.path.join(build.HERE, "sources.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        d = csv.DictReader(f)
        head, rows = d.fieldnames, list(d)
    for r in rows:
        if r["updater"] == part:
            r["data link"] = url
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, head)
        w.writeheader()
        w.writerows(rows)


def one(rows, id_):
    """The one row with this id, as a dictionary."""
    hit = [r for r in rows if r[0] == id_]
    if len(hit) != 1:
        raise build.Problem(f"{id_} was found {len(hit)} times, not once")
    return dict(zip(pull.COLS, hit[0]))


def number(r, column, whole):
    try:
        n = float(r[column])
    except ValueError:
        raise build.Problem(f"{r['id']} has no {column.replace('_', ' ')} in the {r['release']} release")
    if n <= 0:
        raise build.Problem(f"{r['id']} has a {column.replace('_', ' ')} of {r[column]}")
    return int(n) if whole else n


def one_year():
    """The five one-year survey rates for Wisconsin and the Milwaukee area. All 20 must be there, or none is used."""
    d, spec = load(), pull.SPEC
    pull.SPEC = [s for s in spec if s[0] in IDS.values()]  # leave the other tables alone
    try:
        year, rows = pull.acs(1, "")
    finally:
        pull.SPEC = spec
    if year < d["year"]:
        raise build.Problem(f"only older data was found ({year}), and the site already has {d['year']}")
    for m in d["measures"]:
        cells = []
        for p in d["places"]:
            r = one(rows, f"acs1.{IDS[m['table']]}.{pull.slug(PLACES[p['name']])}")
            if (r["table"], r["period"], r["unit"]) != (m["table"], str(year), "dollars" if m["unit"] == "$" else "percent"):
                raise build.Problem(f"{r['id']} came from another table, year or unit")
            v, e = (number(r, c, m["unit"] == "$") for c in ("value", "margin_of_error"))
            if m["unit"] == "%" and v >= 100:
                raise build.Problem(f"{r['id']} is {v} percent")
            cells.append({"value": [v, e]})
        m["cells"] = cells
    d["year"] = year
    save(d)
    data_link("oneyear", f"{pull.ACS}/{year}/table-based-SF/data/1YRData/")
    return str(year)


def estimates():
    """The count of Black residents, alone or in combination, from the Population Estimates Program."""
    d = load()
    year, rows = pull.pep("")
    r = one(rows, "pep.black_any.wisconsin")
    if (r["period"], r["population"]) != (f"July 1, {year}", "Black alone or with another race"):
        raise build.Problem("the population estimate is for another date or group")
    d["population"] = {"count": number(r, "value", True), "label": f"Black alone or in combination, {r['period']} Census Population Estimates", "link": r["link"]}
    save(d)
    data_link("estimates", r["link"])
    return r["period"]
