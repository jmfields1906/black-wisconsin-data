"""The cities and metros page must be exactly the reviewed release, and must stay separate from the State page."""
import csv, hashlib, json, os, re, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build

HERE = os.path.join(build.QUALITY, "cities")


def read(*p):
    with open(os.path.join(*p), "rb") as f:
        return f.read()


class Cities(unittest.TestCase):
    def setUp(self):
        self.page = read(HERE, "index.html").decode("utf-8")
        self.data = re.search(r'<script type="application/json" id="data">(.*?)</script>', self.page, re.S)[1]
        self.rows = {r["geoid"]: r for r in csv.DictReader(read(HERE, "city_scores.csv").decode("utf-8").splitlines())}

    def test_page_matches_the_download(self):
        rows = json.loads(self.data)["rows"]
        self.assertEqual(len(rows), 750)
        self.assertEqual({r[2] for r in rows}, {g for g, r in self.rows.items() if r["ranked"] == "yes"})
        cols = ("rank", "places_sharing_rank", "six_measure_score", "score_low", "score_high", "rank_low", "rank_high", "places_ranked", "black_alone")
        for r in rows:
            self.assertEqual([str(x) for x in r[3:12]], [self.rows[r[2]][c] for c in cols])

    def test_unranked_places_carry_no_figures(self):
        out = [r for r in self.rows.values() if r["ranked"] != "yes"]
        self.assertEqual(len(out), 31)
        for r in out:
            self.assertTrue(r["reason_not_ranked"])
            self.assertEqual({r["six_measure_score"], r["rank"], r["income"], r["poverty"], r["uninsured"]}, {"NOT AVAILABLE"})

    def test_printed_fingerprints(self):
        for k, b in (("data", self.data.encode("utf-8")), ("public", read(HERE, "city_scores.csv"))):
            self.assertIn(f'id="sha-{k}">{hashlib.sha256(b).hexdigest()}<', self.page)

    def test_site_gets_the_exact_release_and_a_changed_file_stops_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            build.write_cities(d)
            for n in ("index.html", "city_scores.csv", "methodology/index.html"):
                self.assertEqual(read(d, "cities", n), read(HERE, n))
            for base in ("", "methodology"):      # every link to a file on this site must work
                for link in re.findall(r'href="((?:\.\./)*(?:cutoff/)[^"#]+)"', read(d, "cities", base, "index.html").decode("utf-8")):
                    self.assertTrue(os.path.isfile(os.path.join(d, "cities", base, link)), link)
            keep, build.QUALITY = build.QUALITY, d
            try:
                os.replace(os.path.join(d, "cities", "index.html"), os.path.join(d, "cities", "x"))
                for n, b in (("index.html", b"changed"), ("release.sha256", read(HERE, "release.sha256"))):
                    with open(os.path.join(d, "cities", n), "wb") as f:
                        f.write(b)
                with self.assertRaises(build.Problem):
                    build.write_cities(os.path.join(d, "out"))
            finally:
                build.QUALITY = keep

    def test_states_and_cities_are_labeled_apart(self):
        state = read(build.QUALITY, "template.html").decode("utf-8")
        self.assertIn('<a href="./" class="on" aria-current="page">States', state)
        self.assertIn('<a href="cities/">Cities and metros', state)
        self.assertIn('<a href="../">States', self.page)
        self.assertIn('<a href="./" class="on" aria-current="page">Cities and metros', self.page)
        self.assertIn("These are not the State rankings", self.page)

    def test_every_file_the_page_links_to_is_here(self):
        for n in re.findall(r"blob/main/quality-of-life/cities/([^\"]+)", self.page):
            self.assertTrue(os.path.exists(os.path.join(HERE, n)), n)

    def test_manifest_matches_every_file(self):
        m = json.loads(read(HERE, "release_manifest.json"))
        for f, x in {**m["published_files"], **m["supporting_files"]}.items():
            b = read(HERE, f)
            self.assertEqual((hashlib.sha256(b).hexdigest(), len(b)), (x["sha256"], x["bytes"]), f)
        self.assertEqual(m["data_inside_index_html"]["sha256"], hashlib.sha256(self.data.encode("utf-8")).hexdigest())
        self.assertEqual(m["sources"], json.loads(read(HERE, "city_manifest_correction_1.json"))["sources"])

    def test_weight_tests_on_the_page_match_the_saved_tests(self):
        x = json.loads(read(HERE, "sensitivity_weights.json"))
        on = json.loads(re.search(r'<script type="application/json" id="weights">(.*?)</script>', self.page, re.S)[1])
        self.assertEqual(on["places"], x["places"])
        self.assertEqual(len(x["places"]), 750)
        for c in x["lists"]:
            for t in ("equal", "no_uninsured"):
                for k in ("typical_move", "largest_move"):
                    self.assertEqual(on["lists"][c][t][k], x["lists"][c][t][k])

    def test_jobs_margin_limit_rebuilds_from_the_published_files(self):
        import subprocess
        names = ("reproduce_cutoff.py", "cells.csv", "employment-margin-test.csv")
        page = read(HERE, "methodology", "index.html").decode("utf-8")
        with tempfile.TemporaryDirectory() as d:
            for n in names:
                self.assertIn(f'href="../cutoff/{n}"', page)
                with open(os.path.join(d, n), "wb") as f:
                    f.write(read(HERE, "cutoff", n))
            r = subprocess.run([sys.executable, os.path.join(d, names[0])], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_wording(self):
        self.assertIn("residents are not on this page.", self.page)
        self.assertNotIn("preview", self.page)
        for n in ("template.html", "methodology.html", "cities/index.html"):
            p = read(build.QUALITY, n).decode("utf-8")
            self.assertIn("Close scores may not be real differences", p)
            self.assertNotIn("Close scores are not real differences", p)

    def test_method_page_says_what_is_missing(self):
        p = read(HERE, "methodology", "index.html").decode("utf-8")
        for s in ("Decision CM-1", "January 1, 2027", "trial scores were seen first", "685 of the 750", "from 80.3 to 80.4", "from 2.2 to 2.1 points", "did not run or see any city or metro score", "Correction 1 came after the scores", "gives 31.78", "no longer used", "1,009 have 10,000 or more", "By its own account", "at 1:47 PM", "Future analysis, not part of this release", "Not in place yet", "No outside expert has reviewed this method", "Repeatable is not the same as valid",
                  "Households with a householder who is Black or African American alone", "Black or African American alone population for whom poverty status is determined", "Black or African American alone population 16 years and over",
                  "Occupied housing units with a householder who is Black or African American alone", "Black or African American alone population 25 years and over", "Black or African American alone civilian noninstitutionalized population"):
            self.assertIn(s, p)


if __name__ == "__main__":
    unittest.main()
