"""A slow or blocked source must never put older data on the site. Run: python -m unittest discover tests"""
import csv, importlib.util, os, subprocess, sys, tempfile, unittest, urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import update

spec = importlib.util.spec_from_file_location("refresh_data", os.path.join(HERE, "kit", "refresh_data.py"))
kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit)
error = lambda code: urllib.error.HTTPError("https://example.org", code, "", None, None)


class SlowSite(unittest.TestCase):
    def test_timeout_does_not_count_as_no_file(self):
        with mock.patch.object(kit, "get", side_effect=TimeoutError("slow")), self.assertRaises(TimeoutError):
            kit.newest(str)

    def test_file_not_there_yet_moves_to_the_year_before(self):
        with mock.patch.object(kit, "get", side_effect=[error(404), b""]):
            self.assertEqual(kit.newest(str), kit.TODAY.year - 1)


class OlderYears(unittest.TestCase):
    def save(self, years):
        kit.save("mixed.csv", ["place", "years", "source"], [["Wisconsin", years, "Table B17010B"], ["Wisconsin", "2020-2024", "Person records"]])

    def test_one_source_going_back_is_stopped_and_the_file_is_kept(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(kit, "OUT", d), mock.patch.object(kit, "stamp", lambda name, head, rows: (head, rows)):
            self.save("2020-2024")
            before = open(os.path.join(d, "mixed.csv"), "rb").read()
            with self.assertRaisesRegex(RuntimeError, "2023 instead of 2024, for Table B17010B"):
                self.save("2019-2023")
            self.assertEqual(open(os.path.join(d, "mixed.csv"), "rb").read(), before)
            self.save("2021-2025")

    def test_main_updater_refuses_older_data(self):
        with self.assertRaisesRegex(update.Stop, "only older data"):
            update.no_older("census", "2010-2014")
        update.no_older("census", "2098-2099")


if __name__ == "__main__":
    unittest.main()
