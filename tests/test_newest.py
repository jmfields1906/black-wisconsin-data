"""Checks for the one-year figures on the home page. Run: python -m unittest discover tests"""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build, review


class Newest(unittest.TestCase):
    def setUp(self):
        self.n = build.newest()
        self.places = [p[0] for p in self.n["places"]]
        self.rows = {r["t"]: r for r in self.n["rows"]}

    def test_label_names_the_group_and_the_date(self):
        self.assertRegex(self.n["pop"]["label"], r"^Black alone or in combination, July 1, 20\d\d Census Population Estimates$")

    def test_city_county_and_metro_are_separate_and_every_figure_has_a_margin(self):
        self.assertEqual(self.places, ["Wisconsin", "Milwaukee metro area", "Milwaukee County", "City of Milwaukee"])
        for r in self.n["rows"]:
            self.assertEqual(len(r["c"]), 4)
            self.assertTrue(all(c["m"] > 0 for c in r["c"]), r["t"])
            self.assertIn(f"ACSDT1Y{self.n['year']}", r["u"])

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
        new = lambda n: review.now(n).replace(str(self.n["pop"]["count"]), "1") if n == "newest.json" else review.now(n)
        self.assertIn(f"| Newest figures on the home page | Population | count | {self.n['pop']['count']} | 1 |", review.report(review.now, new, ["newest.json"]))


if __name__ == "__main__":
    unittest.main()
