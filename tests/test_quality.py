"""Checks for the Black Quality of Life Explorer. Run: python -m unittest discover tests"""
import contextlib, csv, hashlib, io, json, os, re, shutil, subprocess, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build, review, update


class Explorer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build.write_quality()
        cls.q = build.quality()
        cls.page = open(os.path.join(build.QUALITY, "site", "index.html"), encoding="utf-8").read()

    def test_peps_own_tests(self):
        self.assertEqual(subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", "test_all"], cwd=build.QUALITY, capture_output=True).returncode, 0)

    def test_every_figure_has_its_years_group_and_source(self):
        self.assertEqual((len(self.q["places"]), len(self.q["measures"])), (51, 12))
        for m in self.q["measures"]:
            self.assertTrue(m["who"] and m["when"] and m["src"] and m["u"].startswith("https://"), m["k"])
            self.assertIn("Black", m["who"])
        for p in self.q["places"]:
            for k, (value, margin, points, note, _) in p["m"].items():
                self.assertTrue(points is not None or note, (p["code"], k))  # anything not scored says why

    def test_methodology_page(self):
        page = open(os.path.join(build.QUALITY, "site", "methodology", "index.html"), encoding="utf-8").read()
        self.assertEqual(re.findall(r"/\*[A-Z]+\*/", page), [])  # every blank is filled
        for m in self.q["measures"]:
            self.assertIn(build.html.escape(m["name"]), page)
            for u in m["u"].split("; "):
                self.assertIn(build.html.escape(u), page)
        self.assertEqual(set(build.HOW), {m["k"] for m in self.q["measures"]})
        worked, published = re.search(r"= ([\d.]+)\. The published score is ([\d.]+)", page).groups()
        self.assertAlmostEqual(float(worked), float(published), delta=.11)
        self.assertIn("AI tools assisted with the analysis, software, and documentation.", page)
        self.assertIn('href="methodology/"', self.page)

    def test_saved_release_is_described_correctly(self):
        saved = json.load(open(os.path.join(build.QUALITY, "replay", build.RELEASE), encoding="utf-8"))
        now = all(hashlib.sha256(open(os.path.join(build.QUALITY, n), "rb").read()).hexdigest() == h for n, h in saved["expected"].items())
        page = open(os.path.join(build.QUALITY, "site", "methodology", "index.html"), encoding="utf-8").read()
        self.assertEqual(f"are the {saved['name']} release" in page, now)
        self.assertEqual(saved["build_date"], "2026-12-31")
        for text in ("33 combined scores and 51 material scores", "30 and 43", "÷ 100 ×", "normal curve", "2024 price level"):
            self.assertIn(text, page)

    def test_turnout_averages_two_elections(self):
        sys.path.insert(0, build.QUALITY)
        import build_index as b
        rules = json.load(open(os.path.join(build.QUALITY, "rules.json"), encoding="utf-8"))
        rate, margin = b.average((43.5, 12.0), (48.0, 15.5))  # Wisconsin, November 2020 and 2024
        self.assertAlmostEqual(rate, 45.75)
        self.assertAlmostEqual(margin, 9.8011, places=4)
        self.assertFalse(b.too_wide(rules, "voted", margin))
        self.assertIsNone(b.average(None, (48.8, 23.0)))  # both elections are needed
        self.assertIsNone(b.average((48.8, 23.0), None))
        self.assertFalse(b.too_wide(rules, "voted", b.average((50, 15), (50, 20))[1]))  # exactly 12.5
        self.assertTrue(b.too_wide(rules, "voted", b.average((50, 15), (50, 20.001))[1]))
        places = {p["code"]: p for p in self.q["places"]}
        self.assertEqual(places["WI"]["c"][0], 29.4)
        self.assertIsNotNone(places["IA"]["m"]["voted"][2])  # Iowa clears turnout but has no firms figure
        self.assertEqual((places["IA"]["n"], places["IA"]["m"]["firms"][2]), (11, None))
        self.assertEqual({c for c in ("CO", "OR") if places[c]["m"]["voted"][2] is not None}, set())
        self.assertEqual(sum(p["n"] == 12 for p in places.values()), 30)
        self.assertIn("Likely too high", self.page)
        self.assertIn("assumes the two surveys are unrelated", self.page)

    def test_infant_deaths_come_from_cdc_linked_records(self):
        rules = json.load(open(os.path.join(build.QUALITY, "rules.json"), encoding="utf-8"))["infant_deaths"]
        raw = open(os.path.join(build.QUALITY, "data", rules["file"]), "rb").read()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), rules["sha256"])
        places = {p["code"]: p["m"]["infant"] for p in self.q["places"]}
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
            value, margin, points, note, _ = places[r["code"]]
            if r["black_deaths"] == "NOT AVAILABLE":
                self.assertIsNone(value)
                continue
            self.assertGreaterEqual(int(r["black_deaths"]), 10)  # CDC does not allow smaller counts to be published
            self.assertAlmostEqual(value, 1000 * int(r["black_deaths"]) / int(r["black_births"]), delta=.051)
            self.assertEqual(points is not None, r["black_status"] == "Scored", r["code"])
        self.assertIn("20 deaths", places["AK"][3])
        self.assertEqual(sum(v[2] is not None for v in places.values()), 44)

    def test_world_averages_are_not_on_the_page(self):
        world = json.load(open(os.path.join(build.QUALITY, "places.json"), encoding="utf-8"))["world"]
        for m in world["measures"].values():
            if m["who"] != "black":
                self.assertNotIn(m["name"] + '"', self.page.replace("Life expectancy at birth", "").replace("Infant deaths per 1,000 births", ""))
        self.assertNotIn("Ghana", self.page)
        self.assertNotIn("worldbank", self.page.lower())
        self.assertEqual(len(self.q["eu"]), 13)
        self.assertIn("13 EU countries only, 2022", self.page)

    def test_scores_from_fewer_measures_are_never_shown(self):
        with open(os.path.join(build.QUALITY, "site", "state_scores.csv"), encoding="utf-8-sig", newline="") as f:
            rows = {r["code"]: r for r in csv.DictReader(f)}
        self.assertNotIn("likely_rank_range_all_weights", rows["WI"])
        for p in self.q["places"]:
            scored = {k for k, v in p["m"].items() if v[2] is not None}
            eight = {m["k"] for m in self.q["measures"] if m["index"] == "A"}
            self.assertEqual(rows[p["code"]]["combined_50_50"] == "NOT AVAILABLE", len(scored) < 12, p["code"])
            self.assertEqual(rows[p["code"]]["index_a_material"] == "NOT AVAILABLE", not eight <= scored, p["code"])
        self.assertEqual(rows["HI"]["index_a_material"], "NOT AVAILABLE")

    def test_shared_score_covers_every_place(self):
        self.assertEqual(self.q["shared"], "income, poverty, jobs, homeownership, bachelor's degrees, health insurance")
        for p in self.q["places"]:
            self.assertAlmostEqual(p["sw"] - p["s"], p["sg"], delta=.11)
            self.assertTrue(p["sr"][0] <= p["s"] <= p["sr"][1])
        order = sorted(self.q["places"], key=lambda p: -p["s"])
        place = 1 + [p["code"] for p in order].index("WI")
        self.assertTrue(1 <= self.q["wiPlace"][0] <= place <= self.q["wiPlace"][1] <= 51)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_places_are_compared_only_on_everything_chosen(self):
        js = """const {choose}=require('./chooser.js'),a=require('assert'),P=require('./places.json').us.places;let apart=0;
const K=Object.keys(require('./rules.json').inputs);for(const k of K)for(const j of K)if(j!==k)for(const w of [1,2,3]){const r=choose(P,{[k]:3,[j]:w}),lacks=new Set(P.filter(p=>!p.measures[k]||!p.measures[j]).map(p=>p.code));
a.ok([...r.results,...r.topGroup].every(x=>!lacks.has(x.code)));a.equal(r.incomplete.length,lacks.size);a.equal(r.results.length+lacks.size,51);apart+=lacks.size;}a.ok(apart>0);"""
        subprocess.run(["node", "-e", js], cwd=build.QUALITY, check=True)

    def test_a_failed_source_keeps_every_old_file(self):
        before, said = update.snapshot(), io.StringIO()

        def breaks(*a, cwd=None, **k):
            with open(os.path.join(cwd, "state_scores.csv"), "w") as f:
                f.write("half a file")
            open(os.path.join(cwd, "state_inputs.csv.new"), "w").close()
            return 1
        with mock.patch.object(update.subprocess, "call", breaks), mock.patch.object(sys, "argv", ["update.py", "quality"]), contextlib.redirect_stdout(said):
            update.main()
        self.assertIn("the old numbers were kept", said.getvalue())
        self.assertEqual(update.snapshot(), before)

    def test_a_changed_score_is_listed_for_review(self):
        name = "quality-of-life/state_scores.csv"
        new = lambda n: review.now(n).replace("Wisconsin,WI,", "Wisconsin,WI,9", 1) if n == name else review.now(n)
        text = review.report(review.now, new, [name])
        self.assertRegex(text, r"\| Quality of Life Explorer, scores \| Wisconsin \| material \| ([\d.]+) \(.*\| 9\1 ")
        self.assertIn(" 1 changed, 0 added, 0 removed.", text.split("Longer tables")[1])


if __name__ == "__main__":
    unittest.main()
