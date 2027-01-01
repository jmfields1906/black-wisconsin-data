import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build


class ZeroMargin(unittest.TestCase):
    def test_a_zero_margin_is_not_reliable(self):
        for value in (1.0, .7857, 30000):
            self.assertEqual(build.grade(value, 0.0)["q"], "low")
        self.assertEqual(build.grade(.5, .01)["q"], "ok")

    def test_no_shown_figure_has_a_zero_margin(self):
        data = build.census()
        for g in data["places"]:
            for m, groups in g["m"].items():
                for k, v in groups.items():
                    if isinstance(v, dict) and v["q"] != "low":
                        self.assertNotEqual(v["m"], 0, f"{g['name']}, {m}, {k}")  # None is fine: loan counts are complete, not a survey

    def test_withheld_figures_carry_no_number(self):
        for g in build.census()["places"]:
            for groups in g["m"].values():
                for v in groups.values():
                    if isinstance(v, dict) and v["q"] == "low":
                        self.assertEqual((v["v"], v["m"]), (0, None))


if __name__ == "__main__":
    unittest.main()
