"""Census table B15003 changed its line numbers in 2025. Run: python -m unittest discover tests"""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import update

UP_TO_2024 = "Total:;No schooling completed;Nursery school;Kindergarten;1st grade;2nd grade;3rd grade;4th grade;5th grade;6th grade;7th grade;8th grade;9th grade;10th grade;11th grade;12th grade, no diploma;Regular high school diploma;GED or alternative credential;Some college, less than 1 year;Some college, 1 or more years, no degree;Associate's degree;Bachelor's degree;Master's degree;Professional school degree;Doctorate degree"
FROM_2025 = "Total:;Less than grade 1;1st grade;2nd grade;3rd grade;4th grade;5th grade;6th grade;7th grade;8th grade;9th grade;10th grade;11th grade;12th grade, no diploma;Regular high school diploma;GED or alternative credential;Some college, less than 1 year;Some college, 1 or more years, no degree;Associate's degree;Bachelor's degree;Master's degree;Professional school degree;Doctorate degree"


def labels(text):
    return {"B15003": {i: x.rstrip(":") for i, x in enumerate(text.split(";"), 1)}}


class Schooling(unittest.TestCase):
    def test_both_layouts(self):
        self.assertEqual(update.schooling(labels(UP_TO_2024)), {"no diploma": list(range(2, 17)), "degree": [22, 23, 24, 25]})
        self.assertEqual(update.schooling(labels(FROM_2025)), {"no diploma": list(range(2, 15)), "degree": [20, 21, 22, 23]})

    def test_any_other_layout_stops_the_update(self):
        for bad in (FROM_2025.replace("Bachelor's degree;", ""), FROM_2025.replace("12th grade, no diploma;", ""), FROM_2025 + ";Another degree", ""):
            with self.assertRaises(update.Stop):
                update.schooling(labels(bad))

    def test_a_missing_middle_category_stops_the_update(self):
        for text in (UP_TO_2024, FROM_2025):
            names = text.split(";")
            for i in range(1, names.index("Regular high school diploma")):
                gone = names[:i] + names[i + 1:]                       # the category is dropped and the rest move up
                blank = names[:i] + [""] + names[i + 1:]               # the line is there without a label
                moved = names[:i] + [names[i + 1], names[i]] + names[i + 2:]
                for bad in (gone, blank, moved):
                    with self.subTest(category=names[i]), self.assertRaises(update.Stop):
                        update.schooling(labels(";".join(bad)))


if __name__ == "__main__":
    unittest.main()
