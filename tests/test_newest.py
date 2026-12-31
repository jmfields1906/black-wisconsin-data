"""Checks for the one-year figures on the home page. Run: python -m unittest discover tests"""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build, review


class Newest(unittest.TestCase):
    def setUp(self):
        self.n = build.newest()
        self.places = [p[0] for p in self.n["places"]]
        self.rows = {r["t"]: r for r in self.n["rows"]}

    def test_wisconsin_matches_the_reviewed_figures(self):
        want = {"Median household income": (44802, 3243), "Adults 25 and older with a bachelor's degree or higher": (20.7, 2.0),
                "Families below the poverty line": (24.5, 4.5), "Households led by a married couple": (19.4, 2.2), "Households that own their home": (32.1, 2.6)}
        self.assertEqual({t: (r["c"][0]["v"], r["c"][0]["m"]) for t, r in self.rows.items()}, want)
        self.assertEqual(self.n["pop"]["count"], 493180)
        self.assertEqual(self.n["pop"]["label"], "Black alone or in combination, July 1, 2025 Census Population Estimates")

    def test_city_county_and_metro_are_separate_and_every_figure_has_a_margin(self):
        self.assertEqual(self.places, ["Wisconsin", "Milwaukee metro area", "Milwaukee County", "City of Milwaukee"])
        for r in self.n["rows"]:
            self.assertEqual(len(r["c"]), 4)
            self.assertTrue(all(c["m"] > 0 for c in r["c"]), r["t"])
            self.assertIn("ACSDT1Y2025", r["u"])

    def test_smaller_places_fit_inside_larger_ones(self):
        with open(os.path.join(build.HERE, "newest.json"), encoding="utf-8") as f:
            d = json.load(f)
        for m in d["measures"]:
            if "of" in m["cells"][0]:
                counts = [c["of"][0] for c in m["cells"]]
                self.assertEqual(counts, sorted(counts, reverse=True), m["title"])

    def test_sources_are_listed_apart_from_the_main_list(self):
        self.assertEqual(len(self.n["sources"]), 2)
        with open(os.path.join(build.HERE, "template.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("[...D.sources,...NEW.sources]", page)

    def test_topic_boxes_say_which_years_they_cover(self):
        with open(os.path.join(build.HERE, "template.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("Census survey rates in these boxes cover ${D.meta.period.replace('-','–')}. Newer one-year figures are below.", page)

    def test_report_shows_a_change(self):
        new = lambda n: review.now(n).replace("493180", "493181") if n == "newest.json" else review.now(n)
        self.assertIn("| Newest figures on the home page | Population | count | 493180 | 493181 |", review.report(review.now, new, ["newest.json"]))


if __name__ == "__main__":
    unittest.main()
