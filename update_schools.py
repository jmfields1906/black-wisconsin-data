"""Refresh the school numbers in figures.csv from the Department of Public Instruction's data files.

Run it once a year:  python update_schools.py     (or double-click "Update school numbers.bat")
The files are large, so it can take a few minutes. It replaces only the four school measures.
"""
import csv, html, io, os, re, sys, urllib.error, urllib.parse, urllib.request, zipfile
import build

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = "https://dpi.wi.gov/wisedash/public/download-files/year"
SRC = "Wisconsin Department of Public Instruction, WISEdash data files"
HEAD = ["area", "measure", "place", "year", "black", "black before", "before year", "everyone", "hispanic", "asian", "white", "black nationwide",
        "better", "unit", "caution", "note", "source", "link"]
GROUPS = ["Black", "All Students", "Hispanic", "Asian", "White"]
PUBLIC = "Public schools only. Counted by the county of the district office, so statewide online schools count where their district is based. "
# topic: file name, earlier year to compare with, title, unit, which way is better, note
INFO = {
    "read3": ("forward_certified", "2023-24", "Third graders who read at grade level", "%", "high", "Share meeting or above on the state reading test. Students without a score count as not meeting. "),
    "grad": ("hs_completion_certified", "2019-20", "Finished high school in four years", "%", "high", "Regular diplomas only. "),
    "absent": ("absenteeism_certified", "2018-19", "Students who are chronically absent", "%", "low", ""),
    "susp": ("discipline_actions_certified", None, "Out-of-school suspensions per 100 students", "", "low", "Counts suspensions, so one student can be counted more than once. "),
}
# This county reports 117 Black students and no chronic absence, which looks like a statewide online school, so it is left out.
SKIP = {"Burnett"}


def pct(pair):
    return build.up(100 * pair[0] / pair[1], 1) if pair and pair[1] >= 50 else ""


def row(key, place, year, students, hidden, vals, before="", before_year=""):
    """One line of figures.csv. vals follows GROUPS: Black, everyone, Hispanic, Asian, white."""
    _, _, title, unit, better, note = INFO[key]
    more = f"{hidden} district{'s' if hidden != 1 else ''} with too few Black students to report {'are' if hidden != 1 else 'is'} left out. " if hidden else ""
    b, everyone, hisp, asian, white = vals
    name = place if place == "Wisconsin" else place.replace("Saint ", "St. ") + " County"
    return ["education", title, name, year, b, before, before_year if before != "" else "", everyone, hisp, asian, white, "", better, unit, "yes" if students < 100 else "",
            (note + (PUBLIC if place != "Wisconsin" else "Public schools only. ") + more).strip(), SRC, PAGE]


def rows(key, now, year, old, old_year):
    out = []
    for place, g in sorted(now.items(), key=lambda kv: -kv[1].get("Black", [0, 0, 0])[1]):
        black = g.get("Black", [0, 0, 0])
        if black[1] >= 50 and place not in SKIP:
            out.append(row(key, place, year, black[1], black[2], [pct(g.get(x)) for x in GROUPS], pct((old.get(place) or {}).get("Black")), old_year))
    return out


def save(new):
    with open(os.path.join(HERE, "figures.csv"), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([HEAD] + new)


def count(x):
    return int(x) if x.isdigit() else None


def tally(key, lines):
    """Add up district rows by county. A district whose numbers are hidden for privacy is left out and counted."""
    head = next(csv.reader([next(lines)]))
    groups = {}
    for line in lines:
        if not ('"Race/Ethnicity"' in line or '"All Students"' in line) or not any(f'"{g}"' in line for g in GROUPS) or not ("[Statewide]" in line or "[Districtwide]" in line):
            continue
        r = dict(zip(head, next(csv.reader([line]))))
        if key == "grad" and r["TIMEFRAME"] != "4-Year rate" or key == "read3" and (r["TEST_SUBJECT"], r["GRADE_LEVEL"]) != ("Reading", "3"):
            continue
        groups.setdefault((r["DISTRICT_CODE"], r["GROUP_BY_VALUE"]), []).append(r)
    part, whole = {"grad": ("STUDENT_COUNT", "COHORT_COUNT"), "read3": ("STUDENT_COUNT", "GROUP_COUNT"),
                   "absent": ("ABSENCE_COUNT", "STUDENT_COUNT"), "susp": ("REMOVAL_COUNT", "TFS_ENROLLMENT_COUNT")}[key]
    want = {"grad": lambda r: r["COMPLETION_STATUS"] == "Completed - Regular High School Diploma",
            "read3": lambda r: r["TEST_RESULT"] in ("Meeting", "Advanced"), "absent": lambda r: True,
            "susp": lambda r: r["REMOVAL_TYPE_DESCRIPTION"] == "Out of School Suspension"}[key]
    out = {}
    for (_, race), rs in groups.items():
        place = "Wisconsin" if rs[0]["DISTRICT_NAME"] == "[Statewide]" else rs[0]["COUNTY"]
        t, i = out.setdefault(place, {}).setdefault(race, [0, 0, 0]), 0
        nums = [count(r[part]) if want(r) else 0 for r in rs]
        n = count(rs[0][whole])
        if n is None or None in nums or any(r[part] == "*" for r in rs):
            t[i + 2] += 1
        else:
            t[i] += sum(nums)
            t[i + 1] += n
    return out


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Black Wisconsin Data Project)"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def files(page, stem):
    """Every file on the page for a topic: {school year: link}."""
    found = {}
    for link, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S):
        m = re.fullmatch(stem + r"_(\d{4}-\d{2})\.zip", re.sub(r"<[^>]+>", "", text).strip())
        if m:
            found[m.group(1)] = urllib.parse.urljoin(PAGE, html.unescape(link))
    return found


def main():
    try:
        page = get(PAGE).decode("utf-8", "replace")
        new = []
        for key, (stem, old_year, title, *_) in INFO.items():
            have = files(page, stem)
            if not have:
                print(f"Stopped: no file was found for '{title}'. Nothing was changed.")
                return 1
            year, got = max(have), {}
            for y in [year] + ([old_year] if old_year in have else []):
                print(f"{title}: reading {y}...")
                with zipfile.ZipFile(io.BytesIO(get(have[y]))) as z:
                    name = next(n for n in z.namelist() if n.endswith(".csv") and "layout" not in n and (key != "read3" or "ELA" in n))
                    with z.open(name) as f:
                        got[y] = tally(key, io.TextIOWrapper(f, "utf-8", errors="replace", newline=""))
            got = rows(key, got[year], year, got.get(old_year, {}), old_year)
            if not any(r[2] == "Wisconsin" for r in got):
                print(f"Stopped: the file for '{title}' has a new layout. Nothing was changed.")
                return 1
            new += got
    except (urllib.error.URLError, OSError, zipfile.BadZipFile, StopIteration, KeyError) as e:
        print(f"Stopped: the school files could not be read ({e}). Nothing was changed.")
        return 1
    titles = {v[2] for v in INFO.values()}
    import build
    kept = [[r.get(h, "") for h in HEAD] for r in build.sheet("figures.csv") if r["measure"] not in titles]
    save(new + kept)
    print("Done. Now double-click \"Build the page.bat\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
