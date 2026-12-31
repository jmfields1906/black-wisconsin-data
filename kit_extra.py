"""More figures and tables from Pep's kit: family, work, health, childcare, trials, churches. Run by kit_merge.py.

figures.csv gets the main figures. lists.json gets the longer tables, by page section."""
import collections, json, os
import build
from kit_merge import read, swap

W = "Wisconsin"
PUMS = {"t": "Census Bureau, survey person records", "u": "https://www.census.gov/programs-surveys/acs/microdata.html"}
OF_GROUP = "share of the group's workers (%)"


def num(x):
    return float(str(x).replace(",", ""))


def star(text, r):
    return text + (" *" if r["reliability"] == "use with care" else "")


def count(x):
    return f"{round(num(x)):,}"


def run():
    fig, lists, years = [], collections.defaultdict(list), {}

    def add(area, measure, year, black, note, source, link, place=W, **more):
        fig.append(dict(area=area, measure=measure, place=place, year=year, black=black, note=note, source=source, link=link, **{k.replace("_", " "): v for k, v in more.items()}))

    def table(section, title, heads, rows, note, *sources):
        if rows:
            lists[section].append({"title": title, "heads": heads, "rows": rows, "note": note, "sources": list(sources)})
    ok = lambda r: r["reliability"] != "not reliable"
    top = [g["name"] for g in build.census()["places"][1:16]]
    big = {g["name"] for g in build.census()["places"] if g["black"] >= 1000}

    # Job levels at large employers
    J = [r for r in read("job_levels_large_employers.csv") if r["industry"] == "All industries"]
    eeo = {"t": "Equal Employment Opportunity Commission, EEO-1", "u": "https://www.eeoc.gov/data/job-patterns-minorities-and-women-private-industry-eeo-1-0"}
    share = {(r["place"], r["job level"]): r for r in J if r["place type"] in ("State", "County")}
    pct = lambda p, l: f"{num(share[p, l]['black share of job level (%)']):.1f}%" if (p, l) in share and share[p, l]["black share of job level (%)"].replace(".", "").isdigit() else "-"
    levels = [r["job level"] for r in J if r["place"] == W]
    years["joblevels"] = J[0]["year"]
    who = "Private employers with 100 or more workers and some federal contractors. Black residents who are not Hispanic."
    table("jobs", "Black share of each job level at large employers", ["Job level", "Black workers", W, "Milwaukee County", "Dane County"],
          [[l, count(share[W, l]["black workers"]), pct(W, l), pct("Milwaukee", l), pct("Dane", l)] for l in levels], f"{years['joblevels']}. {who} A dash means not published.", eeo)
    e = share[W, "Executives and senior managers"]
    add("jobs", "Black share of executives and senior managers at large employers", e["year"], num(e["black share of job level (%)"]),
        f"{count(e['black workers'])} of {count(e['all workers'])} jobs. Black workers hold {pct(W, 'All jobs')} of all jobs at these employers. {who}", eeo["t"], eeo["u"], better="high", unit="%")

    # Pay and diaspora work
    K = read("jobs_and_careers.csv")
    years["work"] = K[0]["years"]
    pay = sorted((r for r in K if r["topic"].startswith("Median pay") and r["group"] == "All Black residents" and ok(r)), key=lambda r: -num(r["value"]))
    table("jobs", "Typical yearly pay for Black workers, by field", ["Field", "Middle pay", "Margin of error"], [[r["occupation"], star("$" + count(r["value"]), r), "±$" + count(r["margin of error (90%)"])] for r in pay],
          f"{years['work']}. Full-time, year-round workers.", PUMS)
    rows = []
    for r in K:
        if r["group"] == "Black, born in Africa" and ok(r):
            if r["topic"] == "Occupation group":
                rows.append([f"Workers in {r['occupation'].lower()} jobs", star(count(r["value"]), r), f"{num(r[OF_GROUP]):.0f}%"])
            elif r["topic"].startswith("Median pay"):
                rows.append(["Middle yearly pay, full-time workers", star("$" + count(r["value"]), r), "-"])
    table("diaspora", "Work among Black residents born in Africa", ["Measure", "Number", "Share of workers"], rows, f"{years['work']}. Too few people born in the Caribbean were surveyed to show the same table.", PUMS)

    # Families
    F = [r for r in read("families_and_couples.csv") if r["place"] == W and r["group"] == "All Black residents" and ok(r)]
    years["parents"] = F[0]["years"]
    rows = [[{"Married couple": "Married couple", "Unmarried couple living together": "Unmarried couple", "Single mother": "Single mother, no partner at home", "Single father": "Single father, no partner at home"}[r["household or parent"]],
             star(count(r["number"]), r), f"{num(r['share (%)']):.1f}%"] for r in F if r["topic"].startswith("Households with children")]
    table("families", "Black homes with children, by who leads them", ["Led by", "Homes", "Share"], rows, f"{years['parents']}. Counts people raising their own children under 18. Differs from the figures above, which also count relatives' children and do not separate unmarried couples.", PUMS)
    rows = [[f"{r['household or parent']}s {'who are working' if 'working' in r['topic'] else 'below the poverty line'}", star(f"{num(r['share (%)']):.1f}%", r)] for r in F if r["topic"].startswith("Single")]
    table("families", "Black single parents", ["Measure", "Share"], rows, f"{years['parents']}. No spouse or partner at home. Too few single fathers were surveyed to give reliable rates for them.", PUMS)

    # Childcare
    C = read("child_care.csv")
    years["childcare"] = C[0]["years"]
    want = {"Children 3 and 4 enrolled in school or preschool": ("Children ages 3 and 4 in school or preschool", "high"), "Children under 6 whose parents at home all work or are looking for work": ("Children under 6 whose parents at home all work or are looking for work", ""),
            "Share of preschool and kindergarten teachers who are Black": ("Black share of preschool and kindergarten teachers", "high")}
    kids = next(r for r in C if r["measure"] == "Children under 5")
    for r in C:
        if r["measure"] in want and ok(r):
            t, better = want[r["measure"]]
            extra = f" Wisconsin has about {count(kids['black'])} Black children under 5." if "3 and 4" in t else ""
            add("childcare", t, r["years"], num(r["black"]), f"Margin of error: ±{r['margin of error (90%)']} points.{extra}", PUMS["t"], PUMS["u"], unit="%", better=better, caution="yes" if r["reliability"] != "ok" else "")
    S = {r["place"]: r for r in read("child_care_supply.csv") if r["type of care"] == "All licensed care"}
    P = {(r["place"], r["type of care"][:5]): r for r in read("child_care_prices.csv") if r["age of child"] == "Under 2"}
    cost = lambda c, k: "$" + count(P[c, k]["middle price, weekly ($)"]) if (c, k) in P and P[c, k]["middle price, weekly ($)"].replace(".", "").isdigit() else "-"
    day = S[W]["directory date"]
    years["supply"] = "December 2026" if day == "12/30/26" else day
    rows = [[W, count(S[W]["programs"]), count(S[W]["licensed capacity"]), "-", "-"]] + [[c, count(S[k]["programs"]), count(S[k]["licensed capacity"]), cost(k, "Group"), cost(k, "Famil")] for c in top for k in [c.replace(" County", "")] if k in S]
    table("childcare", "Licensed childcare by county", ["All families", "Programs", "Spaces for children", "Weekly price, center", "Weekly price, family home"], rows,
          "The 15 counties with the most Black residents. Prices are the middle price for a child under 2 in December 2025. A dash means no price is listed.",
          {"t": "Department of Children and Families, licensed directory", "u": "https://dcf.wisconsin.gov/cclicensing/lcc-directories"}, {"t": "2026 price survey", "u": "https://dcf.wisconsin.gov/publication/5985"})

    # Mothers and babies
    B = [r for r in read("births_and_infant_deaths.csv") if r["place"] == W]
    y = max(r["years"] for r in B if len(r["years"]) == 4)
    years["births"] = y
    b = {(r["detail"], r["unit"], r["years"]): r for r in B}
    dhs = ("Wisconsin Department of Health Services, birth tables", "https://www.dhs.wisconsin.gov/stats/births/index.htm")
    early = [num(b[f"Prematurity: {w} weeks", "% of births", y]["black"]) for w in ("17-31", "32-35", "36")]
    add("babies", "Babies born at a low weight", y, num(b["Babies under 5.5 pounds", "%", y]["black"]), "Under 5.5 pounds.", *dhs, better="low", unit="%")
    add("babies", "Babies born too early", y, round(sum(early), 1), "Before 37 weeks of pregnancy.", *dhs, better="low", unit="%")
    add("babies", "Mothers who started prenatal care in the first three months", y, num(b["Trimester Prenatal Care Began: 1st trimester", "% of births", y]["black"]), f"Black mothers had {count(b['All births', 'births', y]['black'])} births that year.", *dhs, better="high", unit="%")
    dead = b["Babies who died before age 1", "deaths", y]

    # Diseases
    N = read("cancer.csv")
    c = {(r["new cases or deaths"], r["cancer"], r["place"]): r for r in N}
    names = [r["cancer"] for r in N if r["place"] == W and r["new cases or deaths"] == "New cases"]
    g = lambda *k: f"{num(c[k]['black, not hispanic']):.1f}" if k in c else "-"
    years["cancer"] = c["New cases", "All cancers", W]["years"]
    table("diseases", "Cancer among Black residents, by type", ["Cancer", "New cases", "New cases nationwide", "Deaths"], [[n, g("New cases", n, W), g("New cases", n, "United States"), g("Deaths", n, W)] for n in sorted(names, key=lambda n: -num(c["New cases", n, W]["black, not hispanic"]))],
          f"Yearly rates per 100,000 people, adjusted for age. Cancers of one sex are per 100,000 women or men. New cases are for {years['cancer']} and deaths for {c['Deaths', 'All cancers', W]['years']}. Nationwide means Black residents nationwide.",
          {"t": "National Cancer Institute, State Cancer Profiles", "u": "https://statecancerprofiles.cancer.gov/quick-profiles/index.php?statename=wisconsin"})
    for r in read("deaths.csv"):
        if r["cause"] == "Heart disease, adults 35 and older" and (r["place"] == W or r["place"] in big):
            years["deaths"] = r["years"]
            add("diseases", "Heart disease deaths per 100,000 adults ages 35 and older", r["years"], num(r["black"]), "Yearly rate, adjusted for age. The CDC smooths county rates using nearby counties." if r["place"] != W else "Yearly rate, adjusted for age.", "CDC, heart disease deaths by county", r["link"], place=r["place"], better="low", black_nationwide=r["black nationwide"])
    A = {r["year"]: r for r in read("asthma_lung_lead.csv") if r["condition"] == "Asthma" and r["measure"] == "Emergency Department Visits"}
    y = max(A)
    first = str(int(y) - 6)
    years["tracking"] = y
    add("diseases", "Asthma emergency visits per 10,000 people a year", y, num(A[y]["black"]), "Adjusted for age. A separate state report lists 132.5 for 2021 to 2023.", "Wisconsin Department of Health Services, health tracking", A[y]["link"], better="low",
        **({"black_before": num(A[first]["black"]), "before_year": first} if first in A else {}))

    # Clinical trials
    T = [r for r in read("clinical_trials_race.csv") if r["all sites in Wisconsin"] == "Yes"]
    area = collections.defaultdict(lambda: [0, 0, 0])
    for r in T:
        a = area[r["health area"]]
        a[0], a[1], a[2] = a[0] + 1, a[1] + int(r["black participants, all sites"]), a[2] + int(r["participants, all sites"])
    ct, api = "ClinicalTrials.gov, posted results", "https://clinicaltrials.gov/data-api/api"
    years["trialrace"] = "through " + T[0]["last successful update"][:4]

    def trial(title, keep, note):
        v = [x for k, x in area.items() if keep(k)]
        n, bl, al = (sum(x[i] for x in v) for i in range(3))
        add("trials", title, years["trialrace"], round(100 * bl / al, 1), f"{bl:,} of {al:,} people in {n} finished studies held only in Wisconsin. {note}", ct, api, better="high", unit="%")
    trial("Black share of people in Wisconsin-only studies", lambda k: k != "Substance use", "Leaves out substance use studies, because a few very large ones would drown out the rest. With them, the share is " + f"{100 * sum(x[1] for x in area.values()) / sum(x[2] for x in area.values()):.1f} percent.")
    trial("Black share of people in Wisconsin-only cancer studies", lambda k: "ancer" in k, "One person can be in more than one study.")
    table("trials", "Who joined studies held only in Wisconsin", ["Health area", "Studies", "People", "Black share"], [[k, str(v[0]), f"{v[2]:,}", f"{100 * v[1] / v[2]:.1f}%"] for k, v in sorted(area.items(), key=lambda x: -x[1][2]) if v[2] >= 100],
          "Finished studies that posted race. Areas with fewer than 100 people are left out. Many large studies with sites in several states are not included, because they do not report race for Wisconsin alone.", {"t": ct, "u": api})

    # Homelessness
    H = [r for r in read("homelessness.csv") if r["place"] == W and r["where"] == "All"]
    H = sorted(H, key=lambda r: r["january of"], reverse=True)[:10]
    years["homeless"] = "January " + H[0]["january of"]
    table("homelessness", "Black residents counted on one January night, by year", ["Year", "Black residents", "Everyone", "Black share"], [[r["january of"], count(r["black people counted"]), count(r["everyone counted"]), f"{num(r['black share (%)']):.1f}%"] for r in H],
          f"This table includes Black Hispanic residents. The figure above does not, so it is {H[0]['also hispanic']} lower.", {"t": "HUD, yearly homeless counts", "u": H[0]["link"]})

    # Diaspora arrival
    rows = [[r["answer"], star(count(r["people"]), r), f"{num(r['share of group (%)']):.1f}%"] for r in read("citizenship_ancestry_language.csv") if r["topic"].startswith("Year came") and r["group"] == "All Black residents" and ok(r)]
    years["nationality"] = F[0]["years"]
    order = ["Before 1990", "1990 to 1999", "2000 to 2009", "2010 to 2019"]
    rows.sort(key=lambda r: order.index(r[0]) if r[0] in order else 9)
    table("diaspora", "When Black residents born abroad came to the U.S.", ["Came", "People", "Share"], rows, f"{years['nationality']}.", PUMS)

    # Faith
    Q = [r for r in read("churches_and_faiths.csv") if r["kind"].startswith("Historically Black")]
    years["churches"] = Q[0]["year"]
    mke = {r["faith group"]: r for r in Q if r["place"].startswith("Milwaukee")}
    n = lambda x: count(x) if str(x).replace(".", "").isdigit() else "-"
    table("faith", "Historically Black denominations in Wisconsin", ["Denomination", "Churches", "Members and attendees", "Churches in Milwaukee County"],
          [[r["faith group"], n(r["congregations"]), n(r["members and regular attenders"]), n(mke[r["faith group"]]["congregations"]) if r["faith group"] in mke else "-"] for r in sorted((r for r in Q if r["place"] == W), key=lambda r: -int(r["congregations"]))],
          f"{years['churches']}. People of any race who belong or attend. Many independent churches are not counted.", {"t": "2020 U.S. Religion Census", "u": Q[0]["link"]})

    # Sexual orientation
    O = [r for r in read("adult_sexual_orientation.csv") if r["group"].startswith("Black") and ok(r) and not r["answer"].startswith("Straight")]
    years["orientation"] = O[0]["years"]
    table("lgbtq", "Sexual orientation of Black adults in Wisconsin", ["Identify as", "Estimate", "Likely range"], [[r["answer"], star(f"{num(r['share of adults who answered (%)']):.1f}%", r), f"{r['low (95%)']}% to {r['high (95%)']}%"] for r in O],
          f"{years['orientation']}. Our own analysis of {count(O[0]['people who answered'])} Black adults, not Hispanic, who answered the question. The CDC did not publish these figures.", {"t": "CDC, Behavioral Risk Factor Surveillance System", "u": O[0]["link"]})

    # Figures typed in from reports
    R = {r["measure"]: r for r in read("published_health_family_figures.csv") if r["place"] != "United States"}

    def typed(section, title, picks, note):
        rows = [[t, (count(R[m]["black"]) if num(R[m]["black"]) >= 1000 else R[m]["black"].removesuffix(".0") if hasattr(str, "removesuffix") else R[m]["black"]) + u, R[m]["years"], {"t": R[m]["source"], "u": R[m]["link"]}] for m, t, u in picks if m in R]
        table(section, title, ["Measure", "Black residents", "When", "Source"], rows, note)
    typed("babies", "Mothers' health", [("Deaths tied to pregnancy", "Deaths tied to pregnancy, per 100,000 births", "")], "Women who died during pregnancy or within a year of it.")
    typed("health", "More on children's health and care", [("Children identified with autism, age 8", "Children age 8 identified with autism, per 1,000 (eight southeast counties)", ""), ("Fully up to date on early childhood shots, age 2", "Children fully up to date on shots at age 2", "%"),
          ("Saw a dentist in the past year", "Adults who saw a dentist in the past year", "%"), ("Black patients at community health centers", "Patients at community health centers", "")], "Copied from published reports and updated by hand.")
    typed("families", "Children and the child welfare system", [("Black children in out-of-home care", "Black children in foster or other out-of-home care", ""), ("Black children who entered care", "Black children who entered care", ""), ("Black children who left care", "Black children who left care", "")],
          "Black children are 37 percent of children in care." if "37%" in R["Black children in out-of-home care"]["note"] else "")

    titles = {f["measure"] for f in fig}
    old = os.path.join(build.HERE, "lists.json")
    if os.path.exists(old):
        with open(old, encoding="utf-8") as f:
            titles |= set(json.load(f)["titles"])
    swap("figures.csv", lambda r: r["measure"] in titles and not (r["measure"] == "Babies born at a low weight" and r["place"] != W), fig)
    with open(old, "w", encoding="utf-8") as f:
        json.dump({"titles": sorted({x["measure"] for x in fig}), "infantDeaths": [int(num(dead["black"])), dead["years"]], "sections": lists}, f, ensure_ascii=False, indent=1)
    return years
