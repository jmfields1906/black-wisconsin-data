"""Uses a real browser to check that the Explorer's results follow the visitor's answers. Needs playwright; skipped without it."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "playwright not installed")
class Page(unittest.TestCase):
    def test_results_follow_the_answers(self):
        build.write_quality()
        q, errors = build.quality(), []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 390, "height": 780})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto("file://" + os.path.join(build.QUALITY, "site", "index.html"))
            first = lambda: page.locator("#results .fit h3").first.inner_text()

            def pick(k, n):
                box = page.locator(f'input[name={k}][value="{n}"]')
                box.evaluate("e => e.closest('label').scrollIntoView({block: 'center'})")
                box.check(force=True)
            self.assertFalse(page.locator("#now").is_visible())
            fixed, seen = page.locator("#tables").inner_text(), set()
            for k in [m["k"] for m in q["measures"]]:  # one measure alone: the best place on it must come first
                page.locator("#clear").click()
                pick(k, 3)
                best = max(x["m"][k][2] for x in q["places"] if x["m"][k][2] is not None)
                self.assertIn(first(), [x["name"] for x in q["places"] if x["m"][k][2] == best], k)
                self.assertIn(first(), page.locator("#nowtext").inner_text())
                seen.add(first())
            self.assertGreater(len(seen), 4)
            page.locator("#clear").click()
            pick("income", 3)
            one = first()
            page.locator("#clear").click()
            pick("homeowners", 3)
            self.assertNotEqual(one, first())
            order = lambda: page.locator("#results .fit", has_text="Fit:").locator("h3").all_text_contents()  # ranked places only
            for n in (1, 3):  # the same importance for everything gives the same order, and the page says so
                for m in q["measures"]:
                    pick(m["k"], n)
                seen = (order(), seen)[0] if n == 1 else seen
            self.assertEqual(seen, order())
            self.assertEqual(len(seen), sum(all(v[2] is not None for v in x["m"].values()) for x in q["places"]))
            self.assertIn("does not change the order", page.locator("#results").inner_text())
            self.assertIn("Seeing the same states?", page.locator("#results").inner_text())
            self.assertEqual(fixed, page.locator("#tables").inner_text())  # the fixed table never moves
            page.locator("#now a").click()
            page.wait_for_timeout(200)
            self.assertLess(abs(page.locator("#results").bounding_box()["y"]), 60)
            self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
            browser.close()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
