#!/usr/bin/env python3
"""Exercise the hosted comparison logic without accessing the network."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('github', Path(__file__).with_name('check-github.py'))
github = importlib.util.module_from_spec(spec)
spec.loader.exec_module(github)


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.row = dict(path="frameworks/native", fork="android_frameworks_native",
                        name="LineageOS/android_frameworks_native")
        self.branch = dict(base_commit={"sha": "a"*40}, merge_base_commit={"sha": "b"*40},
                           ahead_by=1, behind_by=2, files=[{"filename": "new", "previous_filename": "old"}])
        self.own = dict(files=[{"filename": "old"}])

    def read(self, repo, sides):
        self.assertEqual(repo, self.row["fork"])
        if sides == "lineage-21.0...LineageOS:lineage-21.0":
            return self.branch
        self.assertEqual(sides, "b"*40 + "..." + "a"*40)
        return self.own

    def test_comparison(self):
        self.assertEqual(github.preview(self.row, self.read)["shared_paths"], ["old"])
        self.own["files"] = [{"filename": "different"}]
        self.assertEqual(github.preview(self.row, self.read)["shared_paths"], [])
        self.own["files"] *= 300
        self.assertIsNone(github.preview(self.row, self.read)["shared_paths"])
        self.branch["ahead_by"] = 0
        self.assertNotIn("shared_paths", github.preview(self.row, self.read))

    def test_wrong_project_and_missing_data(self):
        with self.assertRaises(ValueError):
            github.preview(dict(self.row, name="other/repo"), self.read)
        self.branch["base_commit"]["sha"] = "not-a-commit"
        with self.assertRaises(ValueError):
            github.preview(self.row, self.read)


if __name__ == '__main__':
    unittest.main()
