#!/usr/bin/env python3
"""Exercise the hosted comparison logic without accessing the network."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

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

    def test_release_inventory(self):
        rows = json.loads((github.HERE / "upstream.json").read_text(encoding="utf-8"))
        self.row, = (r for r in rows if r["path"] == "frameworks/av")
        self.assertEqual(self.row["fork"], "android_frameworks_av")
        self.assertEqual(github.preview(self.row, self.read)["missing"], 1)
        with patch.object(github, "preview", return_value={"missing": 0}) as preview, \
                patch("sys.argv", ["check-github.py", "--json"]), patch("builtins.print"):
            self.assertEqual(github.main(), 0)
        calls = [call.args[0]["path"] for call in preview.call_args_list]
        self.assertEqual(len(calls), 10)
        self.assertIn("frameworks/av", calls)
        self.assertNotIn("external/drm_hwcomposer", calls)
        self.assertNotIn("external/v4l2_codec2", calls)


if __name__ == '__main__':
    unittest.main()
