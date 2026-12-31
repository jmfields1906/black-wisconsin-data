"""Turn the ClinicalTrials.gov directory (refresh_trials.py, from Alfred) into the small file the page uses."""
import datetime, json, os
import build, refresh_trials


def pack(rows, checked):
    cities, studies = sorted({r["city"] for r in rows}), {}
    for r in rows:
        s = studies.setdefault(r["nct_id"], [r["nct_id"], r["title"], r["conditions"][:6], [], r["last_updated"]])
        site = [r["facility"], cities.index(r["city"])]
        if site not in s[3]:
            s[3].append(site)
    out = {"checked": checked, "cities": cities, "studies": sorted(studies.values(), key=lambda s: s[4] or "", reverse=True)}
    path = os.path.join(build.HERE, "trials.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)
    return len(studies)


def update():
    rows = refresh_trials.directory(refresh_trials.fetch_pages())
    if len({r["nct_id"] for r in rows}) < 100:
        raise build.Problem("ClinicalTrials.gov returned too few studies")
    today = datetime.date.today()
    pack(rows, today.isoformat())
    return today.strftime("%B %Y")
