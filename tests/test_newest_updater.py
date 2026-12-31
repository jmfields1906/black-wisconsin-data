"""Checks for the updater of the home page figures. Run: python -m unittest discover tests

checked_2025.csv holds the 21 figures that Pep, Alfred and Claude each checked against the Census files."""
import contextlib, csv, io, os, sys, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build, pull_current as pull, review, update, update_newest

FILES = [update_newest.PATH, os.path.join(build.HERE, "sources.csv")]


def checked():
    with open(os.path.join(HERE, "checked_2025.csv"), encoding="utf-8", newline="") as f:
        return list(csv.reader(f))[1:]


def census_files(state_any=0, county_alone=0, counties=72):
    """Small stand-ins for the five Census files. Everything adds up unless a number here moves a total off by that much."""
    names = ["Wisconsin"] + [f"State {i}" for i in range(50)]
    def state(any_):
        out = []
        for n in names:
            for sex in "012":
                for race in "123456":
                    v = (493180 + state_any if any_ else 401663) if n == "Wisconsin" and race == "2" else 1000
                    out.append({"NAME": n, "RACE": race, "ORIGIN": "0", "SEX": sex, "AGE": "30", "POPESTIMATE2025": str(v), "POPESTIMATE2020": str(v - 10)})
        return out
    metro = [{"SUMLEV": "310", "AGEGRP": "0", "YEAR": str(y), "CBSA": "33340", "TOT_POP": "1500000", "BA_MALE": "100", "BA_FEMALE": "100", "BAC_MALE": "150", "BAC_FEMALE": "150"} for y in (2, 7)]
    first = {"BA_MALE": str(401663 - 71 + county_alone), "BA_FEMALE": "0", "BAC_MALE": str(493180 - 71), "BAC_FEMALE": "0"}
    rest = {"BA_MALE": "1", "BA_FEMALE": "0", "BAC_MALE": "0", "BAC_FEMALE": "1"}
    county = [{"AGEGRP": "0", "YEAR": "7", "CTYNAME": f"County {i}", **(rest if i else first)} for i in range(counties)]
    return {"alldata6": state(False), "alldata5": state(True), "cbsa": metro, "cc-est": county, "sub-est": [{"SUMLEV": "162", "PLACE": "53000", "POPESTIMATE2025": "562407"}]}


def raw():
    out = []
    for p in FILES:
        with open(p, "rb") as f:
            out.append(f.read())
    return out


class Updater(unittest.TestCase):
    def setUp(self):
        self.start = raw()
        self.addCleanup(self.put_back)
        d = update_newest.load()  # start from other numbers, so a pass means that the updater wrote them
        d["year"], d["population"]["count"] = 2024, 1
        for m in d["measures"]:
            m["cells"] = [{"value": [1, 1]} for _ in d["places"]]
        update_newest.save(d)

    def put_back(self):
        for p, b in zip(FILES, self.start):
            with open(p, "wb") as f:
                f.write(b)

    def run_with(self, rows, year=2025):
        with mock.patch.object(pull, "acs", lambda span, today: (year, rows)), mock.patch.object(pull, "pep", lambda today: (year, rows)):
            return update_newest.one_year(), update_newest.estimates()

    def through_update(self, part, **fakes):
        """Runs update.py itself for one part, and gives its message."""
        said = io.StringIO()
        with mock.patch.multiple(pull, **fakes), mock.patch.object(sys, "argv", ["update.py", part]), mock.patch.object(build, "main", lambda: 0), contextlib.redirect_stdout(said):
            update.main()
        return said.getvalue()

    def test_all_21_checked_figures_come_through_with_their_margins(self):
        self.assertEqual(self.run_with(checked()), ("2025", "July 1, 2025"))
        page, want = build.newest(), {(r[10], r[2]): (float(r[3]), float(r[4])) for r in checked() if r[0].startswith("acs1")}
        got = {(r["table"], update_newest.PLACES[p[0]]): (c["v"], c["m"]) for r in page["rows"] for p, c in zip(page["places"], r["c"])}
        self.assertEqual(len(want), 20)
        self.assertEqual(got, want)
        self.assertEqual(page["pop"]["count"], 493180)
        self.assertEqual(page["pop"]["label"], "Black alone or in combination, July 1, 2025 Census Population Estimates")

    def test_any_missing_value_or_margin_keeps_every_old_number(self):
        before = raw()
        for i, r in enumerate(checked()):
            for col in (3, 4) if r[0].startswith("acs1") else (3,):
                rows = checked()
                rows[i][col] = "NOT AVAILABLE"
                fake = lambda *a: (2025, rows)
                said = self.through_update("oneyear" if col == 4 or r[0].startswith("acs1") else "estimates", acs=fake, pep=fake)
                self.assertIn("the old numbers were kept", said)
                self.assertEqual(raw(), before, r[0])
            rows = checked()
            del rows[i]
            fake = lambda *a: (2025, rows)
            self.assertIn("the old numbers were kept", self.through_update("oneyear" if r[0].startswith("acs1") else "estimates", acs=fake, pep=fake))
            self.assertEqual(raw(), before, r[0])

    def test_a_source_that_fails_keeps_the_old_numbers(self):
        before = raw()
        for error in (pull.Stop("could not read the file"), OSError("timed out"), KeyError("B19013B_E001")):
            def down(*a):
                raise error
            for part in ("oneyear", "estimates"):
                self.assertIn("the old numbers were kept", self.through_update(part, acs=down, pep=down))
        self.assertEqual(raw(), before)

    def estimates_from(self, **wrong):
        """Runs update.py with Pep's own code reading the stand-in files."""
        files = census_files(**wrong)
        return self.through_update("estimates", newest_pep=lambda: (2020, 2025), rows=lambda url: next(v for k, v in files.items() if k in url))

    def test_counties_that_add_up_give_the_headline_count(self):
        self.assertIn("Done. Newest data: July 1, 2025", self.estimates_from())
        self.assertEqual(update_newest.load()["population"]["count"], 493180)

    def test_counties_that_do_not_add_up_keep_the_last_verified_headline_count(self):
        self.put_back()
        kept = update_newest.load()["population"]
        for wrong, message in (({"state_any": -5000}, "do not add up to the state total for Black alone or with another race"), ({"state_any": 1}, "for Black alone or with another race"),
                               ({"county_alone": 1}, "do not add up to the state total for Black alone."), ({"counties": 71}, "has 71 Wisconsin counties, not 72")):
            said = self.estimates_from(**wrong)
            self.assertIn("the old numbers were kept", said)
            self.assertIn(message.rstrip("."), said)
            self.assertEqual(update_newest.load()["population"], kept)
            self.assertEqual(raw(), self.start)

    def test_an_older_release_is_refused(self):
        self.put_back()
        rows = [[c.replace("2025", "2024") for c in r] for r in checked()]
        fake = lambda *a: (2024, rows)
        for part in ("oneyear", "estimates"):
            self.assertIn("only older data was found", self.through_update(part, acs=fake, pep=fake))
        self.assertEqual(raw(), self.start)

    def test_unchecked_figures_never_reach_the_page_data(self):
        extra = checked() + [["acs1.home_work_black.wisconsin", "Workers who worked from home", "Wisconsin", "98765.4", "2.2", *checked()[1][5:]],
                             ["pep.voting_age.wisconsin", "Black population age 18 and over", "Wisconsin", "98765", *checked()[0][4:]]]
        self.run_with(extra)
        self.assertNotIn(b"98765", b"".join(raw()))

    def test_a_changed_number_is_listed_for_review_and_saved_by_the_monthly_job(self):
        self.run_with(checked())
        with open(FILES[0], encoding="utf-8") as f:
            old = f.read()
        rows = checked()
        next(r for r in rows if r[0] == "acs1.own_black.milwaukee_city")[3] = "31.9"
        self.run_with(rows)
        text = review.report(lambda n: old if n == "newest.json" else review.now(n), review.now, ["newest.json"])
        self.assertIn("Households that own their home, City of Milwaukee | figure, margin and year | 31.1% ±2.9 points, 2025 | 31.9% ±2.9 points, 2025 |", text)
        with open(os.path.join(build.HERE, ".github", "workflows", "refresh.yml"), encoding="utf-8") as f:
            self.assertIn(" newest.json ", next(l for l in f if "git add census.json" in l))
        self.assertIn(FILES[0], update.snapshot())

    def test_a_new_census_year_shows_every_old_figure_next_to_the_new_one(self):
        self.run_with(checked())
        old = {n: review.now(n) for n in ("newest.json", "sources.csv")}
        rows = [[c.replace("2025", "2026") for c in r] for r in checked()]
        for r in rows:  # made-up 2026 numbers. The margins of the rates stay the same, and must be shown all the same
            r[3] = str(int(r[3]) + 1000) if r[5] in ("dollars", "people") else f"{float(r[3]) + 1:.1f}"
        self.run_with(rows, 2026)
        text = review.report(lambda n: old.get(n) or review.now(n), review.now, ["newest.json", "sources.csv"])
        for r, new in zip(checked(), rows):
            if not r[0].startswith("acs1"):
                self.assertIn(f"| Population | count | {r[3]} | {new[3]} |", text)
                self.assertIn("July 1, 2025 Census Population Estimates | Black alone or in combination, July 1, 2026 Census Population Estimates |", text)
                continue
            show = lambda x, y: f"${int(x[3]):,} ±${int(x[4]):,}, {y}" if x[5] == "dollars" else f"{x[3]}% ±{x[4]} points, {y}"
            self.assertIn(f"| {show(r, 2025)} | {show(new, 2026)} |", text)
        self.assertEqual(text.count("| figure, margin and year |"), 20)
        self.assertIn(" 0 added, 0 removed.", text.split("Longer tables")[1])
        self.assertNotIn("### Removed", text)
        self.assertNotIn("### Added", text)


if __name__ == "__main__":
    unittest.main()
