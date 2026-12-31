"""Checks for the licensed childcare count. Run from the repository folder: python -m unittest discover tests"""
import importlib.util, os, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("refresh_data", os.path.join(HERE, "kit", "refresh_data.py"))
kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit)

HEAD = ["Application Type", "County", "Facility Number", "Capacity", "From Age", "Star Level"]
ROWS = [["LICENSED GROUP", "40. MILWAUKEE", "1", "78", "0 Year(s)", ""],
        ["LICENSED FAMILY", "13. DANE", "2", "8", "0 Year(s)", "5 Star"],
        ["LICENSED FAMILY", "13. DANE", "2", "8", "0 Year(s)", "5 Star"],      # listed twice
        ["OUT OF STATE PROGRAM", "NO COUNTY", "3", "100", "0 Year(s)", ""],
        ["OUT OF STATE PROGRAM", "NO COUNTY", "4", "50", "2 Year(s)", ""]]


class ChildCare(unittest.TestCase):
    def test_other_states_stay_out_of_the_wisconsin_total(self):
        t = kit.tally(HEAD, ROWS)
        self.assertEqual(t["Wisconsin", "All licensed care"], [2, 86, 2, 1, 1])
        self.assertEqual(t["Outside Wisconsin", "Out of state program"], [2, 150, 1, 0, 0])
        self.assertNotIn(("Wisconsin", "Out of state program"), t)
        self.assertFalse([k for k in t if k[0] == "No County"])

    def test_counties_add_up_to_wisconsin(self):
        t = kit.tally(HEAD, ROWS)
        counties = [v for (place, kind), v in t.items() if kind == "All licensed care" and place != "Wisconsin"]
        self.assertEqual([sum(x) for x in zip(*counties)], t["Wisconsin", "All licensed care"])

    def test_wisconsin_program_without_a_county_still_counts(self):
        t = kit.tally(HEAD, ROWS + [["LICENSED CAMP", "", "5", "10", "5 Year(s)", ""]])
        self.assertEqual(t["Wisconsin", "All licensed care"][:2], [3, 96])
        self.assertFalse([k for k in t if k[0] in ("", "No County")])


if __name__ == "__main__":
    unittest.main()
