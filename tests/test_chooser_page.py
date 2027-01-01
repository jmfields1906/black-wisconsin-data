"""Uses a real browser to check that the Explorer's results follow the visitor's answers. Needs playwright; skipped without it.
The places are made up and never change, so new data cannot break these checks."""
import copy, json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

# points on three measures. None means no usable figure. Wisconsin must be there because the page always shows it.
SAMPLE = {"Alpha": ("AA", 90, 20, 50), "Beta": ("BB", 20, 90, 50), "Gamma": ("CC", 89, 10, None), "Wisconsin": ("WI", 40, 40, 40)}
KEYS = ("income", "homeowners", "voted")


def sample_page():
    """The built page with made-up places in place of the real ones."""
    build.write_quality()
    html = open(os.path.join(build.QUALITY, "site", "index.html"), encoding="utf-8").read()
    q, places = build.quality(), []
    for name, (code, *points) in SAMPLE.items():
        p = copy.deepcopy(q["places"][0])
        p.update(name=name, code=code, note="")
        for k in p["m"]:
            p["m"][k] = [50, 1, 50, "", 2]
        for k, n in zip(KEYS, points):
            p["m"][k] = [50, 1, n, "" if n is not None else "No figure.", 2 if n is not None else None]
        places.append(p)
    q["places"] = places
    a, rest = html.split("const Q=", 1)
    return a + "const Q=" + json.dumps(q).replace("</", "<\\/") + rest[rest.index(";\n"):]


@unittest.skipUnless(sync_playwright, "playwright not installed")
class Chooser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser, cls.html = cls.play.chromium.launch(), sample_page()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def setUp(self):
        self.errors = []
        self.page = self.browser.new_page(viewport={"width": 390, "height": 780})  # a phone
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.set_content(self.html)

    def tearDown(self):
        self.page.close()
        self.assertEqual(self.errors, [])

    def pick(self, **answers):
        for k, n in answers.items():
            box = self.page.locator(f'input[name={k}][value="{n}"]')
            box.evaluate("e => e.closest('label').scrollIntoView({block: 'center'})")
            box.check(force=True)

    def ranked(self):
        return self.page.locator("#results .fit", has_text="Fit:").locator("h3").all_text_contents()

    def text(self, where):
        return self.page.locator(where).inner_text()

    def test_switching_priorities_changes_the_first_result(self):
        fixed = self.text("#tables")
        self.pick(voted=3)
        self.pick(voted=0, income=3, homeowners=1)
        self.assertEqual(self.ranked()[0], "Alpha")
        self.pick(income=1, homeowners=3)
        self.assertEqual(self.ranked()[0], "Beta")
        self.assertEqual(self.text("#tables"), fixed)  # the fixed table never moves
        self.assertIn("These do not change with your answers.", self.text("#states"))

    def test_raising_every_answer_equally_changes_nothing(self):
        self.pick(income=1, homeowners=1)
        before = self.ranked()
        self.pick(income=3, homeowners=3)
        self.assertEqual(self.ranked(), before)
        self.assertIn("Giving everything the same answer does not change the order.", self.text("#results"))

    def test_ties_are_shown_together_at_the_top(self):
        self.pick(income=3)
        top = self.page.locator("#results h3.sub").first
        self.assertIn("too close to separate", top.inner_text())
        self.assertEqual(self.ranked()[:2], ["Alpha", "Gamma"])
        self.assertIn("Too close to separate: Alpha, Gamma", self.text("#nowtext"))

    def test_shares_and_coverage(self):
        self.pick(income=3, homeowners=1, voted=1)
        self.assertRegex(self.text("#results .chose"), r"income.* 60%[\s\S]* 20%[\s\S]* 20%")
        self.assertIn("3 of 4 places", self.text("#results"))  # Gamma has no voting figure
        self.assertNotIn("Gamma", self.ranked())

    def test_the_button_reaches_the_results_on_a_phone(self):
        self.assertFalse(self.page.locator("#now").is_visible())
        self.pick(income=3)
        button = self.page.locator("#now a")
        self.page.evaluate("scrollTo(0, 300)")
        self.assertLessEqual(button.bounding_box()["y"] + button.bounding_box()["height"], 780)  # on screen while answering
        button.click()
        self.page.wait_for_timeout(300)
        self.assertLess(abs(self.page.locator("#results").bounding_box()["y"]), 60)
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))


if __name__ == "__main__":
    unittest.main()
