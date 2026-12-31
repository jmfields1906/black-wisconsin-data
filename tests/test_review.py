"""Checks for the refresh report. Run from the repository folder: python -m unittest discover tests"""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import kit_extra, review


def childcare(change):
    """Reads files as they are now, except the childcare table, which goes through change(rows)."""
    def read(name):
        text = review.now(name)
        if name != "lists.json":
            return text
        d = json.loads(text)
        change(next(t for t in d["sections"]["childcare"] if t["title"] == "Licensed childcare by county")["rows"])
        return json.dumps(d)
    return read


class Report(unittest.TestCase):
    def test_childcare_changes_while_main_figures_do_not(self):
        def change(rows):
            rows[0][1], rows[0][2] = "9,998", "999,998"
            rows[1][1], rows[1][2] = "9,999", "999,999"
        old = {r[0]: r for r in json.loads(review.now("lists.json"))["sections"]["childcare"][0]["rows"]}
        text = review.report(review.now, childcare(change), ["lists.json"])
        self.assertIn("**Main figures:** 0 changed, 0 added, 0 removed.", text)
        self.assertIn("Sources page:** 4 changed, 0 added, 0 removed.", text)
        for place, column, i, new in (("Wisconsin", "Programs", 1, "9,998"), ("Wisconsin", "Spaces for children", 2, "999,998"),
                                      ("Milwaukee County", "Programs", 1, "9,999"), ("Milwaukee County", "Spaces for children", 2, "999,999")):
            self.assertIn(f"| Licensed childcare by county (childcare) | {place} | {column} | {old[place][i]} | {new} |", text)
        self.assertNotIn("Changed in the main figures", text)

    def test_removed_row_comes_first(self):
        text = review.report(review.now, childcare(lambda rows: rows.pop(1)), ["lists.json"])
        self.assertIn("Sources page:** 0 changed, 0 added, 1 removed.", text)
        self.assertIn("### Removed: check these first\n- Licensed childcare by county (childcare), Milwaukee County", text)

    def test_margin_in_a_note_is_shown(self):
        old = review.now("figures.csv")
        new = lambda name: old.replace("Margin of error: ±1.9 points", "Margin of error: ±2.9 points", 1) if name == "figures.csv" else review.now(name)
        text = review.report(review.now, new, ["figures.csv"])
        self.assertIn("**Main figures:** 1 changed, 0 added, 0 removed.", text)
        self.assertIn("±1.9 points", text)
        self.assertIn("±2.9 points", text)

    def test_nothing_changed(self):
        text = review.report(review.now, review.now, [])
        self.assertIn("**Main figures:** 0 changed, 0 added, 0 removed.", text)
        self.assertIn("Sources page:** 0 changed, 0 added, 0 removed.", text)
        self.assertNotIn("###", text)


class SourceDate(unittest.TestCase):
    def test_directory_date_shows_month_and_year(self):
        for day, shown in (("12/30/26", "December 2026"), ("12/31/26", "December 2026"), ("1/4/27", "January 2027"), ("01/05/2027", "January 2027"), ("NOT AVAILABLE", "NOT AVAILABLE")):
            self.assertEqual(kit_extra.month(day), shown)


if __name__ == "__main__":
    unittest.main()
