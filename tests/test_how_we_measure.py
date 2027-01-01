"""The plain-words page must agree with the two views, and must leave every score alone."""
import csv, json, os, re, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build

CITIES = os.path.join(build.QUALITY, "cities")


def text(*p):
    with open(os.path.join(*p), encoding="utf-8", newline="") as f:
        return f.read()


class HowWeMeasure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = build.quality()
        with tempfile.TemporaryDirectory() as d:
            build.write_how_we_measure(cls.q, d)
            cls.page = text(d, "how-we-measure", "index.html")

    def test_three_tabs_everywhere(self):
        tabs = lambda p: [(h, n.strip()) for h, n in re.findall(r'<a href="([^"]+)"[^>]*>([^<]+)<small>', re.search(r'<nav class="which".*?</nav>', p, re.S)[0])]
        for p, want in ((text(build.QUALITY, "template.html"), ["./", "cities/", "how-we-measure/"]), (text(CITIES, "index.html"), ["../", "./", "../how-we-measure/"]), (self.page, ["../", "../cities/", "./"])):
            self.assertEqual(tabs(p), list(zip(want, ("States", "Cities and metros", "How We Measure"))))
            self.assertEqual(re.search(r'<nav class="which".*?</nav>', p, re.S)[0].count("aria-current"), 1)

    def test_counts_match_the_views(self):
        rows = list(csv.DictReader(text(CITIES, "city_scores.csv").splitlines()))
        for c, name in (("city", "Cities and towns"), ("metro", "Metro areas"), ("micro", "Small-city areas")):
            g = [r for r in rows if r["cohort"] == c]
            self.assertIn(f'{name}</th><td>{len(g)}</td><td>{sum(r["ranked"] == "yes" for r in g)}</td>', self.page)

    def test_marks_are_the_scoring_marks(self):
        rules = json.loads(text(build.QUALITY, "rules.json"))["inputs"]
        cells = [[float(re.sub(r"[^\d.]", "", x)) for x in m] for m in re.findall(r'<tr><th scope="row">[^<]+</th><td>([^<]+)</td><td>([^<]+)</td></tr>', self.page.split("The 0 and 100 marks")[1].split("</table>")[0])]
        self.assertEqual(cells, [[r["zero"], r["hundred"]] for r in rules.values()])
        city = json.loads(text(CITIES, "city_method_correction_1.json"))["measures"]
        self.assertTrue(all((rules[k]["zero"], rules[k]["hundred"]) == (m["zero"], m["hundred"]) for k, m in city.items()))

    def test_the_made_up_example_adds_up(self):
        rules, v = json.loads(text(build.QUALITY, "rules.json"))["inputs"], build.MADE_UP
        p = {k: 100 * (x - rules[k]["zero"]) / (rules[k]["hundred"] - rules[k]["zero"]) for k, x in v.items()}
        self.assertEqual([round(x, 9) for x in p.values()], [40, 60, 50, 50, 40, 60])
        self.assertAlmostEqual(49400 / .95, v["income"])
        self.assertEqual(f"{((40 + 60 + 50) / 3 + (50 + 40) / 2 + 60) / 3:.1f}", "51.7")
        self.assertEqual(f"{sum(p.values()) / 6:.1f}", "50.0")
        for s in ("Not a real place", "Sampleville is made up", "155 ÷ 3 = 51.7", "would be 50.0"):
            self.assertIn(s, self.page)
        for f in ("state_scores.csv", "state_inputs.csv"):
            self.assertNotIn("Sampleville", text(build.QUALITY, f))
        self.assertNotIn("Sampleville", text(CITIES, "city_scores.csv"))

    def test_sensitivity_matches_the_saved_tests(self):
        m = json.loads(text(CITIES, "sensitivity_weights.json"))["lists"]["city"]
        self.assertIn(f'would move {m["equal"]["typical_move"]:g} spots. The biggest move would be {m["equal"]["largest_move"]}.', self.page)
        self.assertIn(f'the typical city would move {m["no_uninsured"]["typical_move"]:g} spots. The biggest move would be {m["no_uninsured"]["largest_move"]}.', self.page)

    def test_kenosha_and_beloit_are_left_out_for_size(self):
        self.assertIn('Smaller places aren\'t ranked. In Wisconsin, that leaves out the cities of Kenosha and Beloit. The <a href="../cities/#held">list of places not ranked</a> gives the reason for each one. We also leave out townships, Puerto Rico, and communities with no city government of their own.</p>', self.page)
        self.assertTrue(all(n in text(CITIES, "index.html") for n in ("Kenosha, Wisconsin", "Beloit, Wisconsin")))

    def test_says_what_it_must(self):
        for s in ("Health insurance counts for one third", "You can't compare a state's score or rank with a city's", "Missing is never zero", "No outside expert has reviewed the State method or the city method yet", "We also changed how we count voting and baby deaths", "If that plan changes", "6 of the 12 State measures", "About 1 in 10 goes past it", "errors in the price data", "the true ranges may be wider", "usually moved the least", "A score below 1 would count as 1", "No source we found", "saw city scores before the final rules were set",
                  "Health insurance won't be in them", "not a trend", 'href="../methodology/"', 'href="../cities/methodology/"', "replay/README.md", "cities/README.md"):
            self.assertIn(s, self.page)


class DrawsAreNotHeldInsideTheMargin(unittest.TestCase):
    def test_no_page_says_within_the_margin(self):
        for p in (text(build.QUALITY, "how_we_measure.html"), text(CITIES, "index.html"), text(CITIES, "methodology", "index.html"), text(build.QUALITY, "template.html"), text(build.QUALITY, "methodology.html")):
            self.assertIsNone(re.search(r"(within|inside) its margin", p))

    def test_one_draw_in_ten_falls_outside(self):
        import random
        for f in (os.path.join(build.QUALITY, "build_index.py"), os.path.join(CITIES, "city_scores_correction_1.py")):
            self.assertRegex(text(f), r"rng\.gauss\(.+ / 1\.645\)")
        rng = random.Random(20261231)
        self.assertAlmostEqual(sum(abs(rng.gauss(0, 1 / 1.645)) > 1 for _ in range(200000)) / 200000, .10, 2)


if __name__ == "__main__":
    unittest.main()
