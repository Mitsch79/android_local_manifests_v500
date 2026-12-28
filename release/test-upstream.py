#!/usr/bin/env python3
"""Offline tests with local commits and temporary Android-shaped worktrees."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_upstream", HERE / "check-upstream.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)
ENV = dict(audit.ENV, GIT_AUTHOR_NAME="Example", GIT_AUTHOR_EMAIL="test@example.invalid",
           GIT_COMMITTER_NAME="Example", GIT_COMMITTER_EMAIL="test@example.invalid")


def git(path, *args, data=""):
    return subprocess.check_output(["git", "-C", str(path), *args], input=data, text=True, env=ENV).strip()


class Audit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.top = Path(folder.name)
        self.rows = audit.load_forks(True)
        self.row = next(r for r in self.rows if r["path"] == "frameworks/native")
        self.repo = self.top / self.row["path"]
        self.repo.mkdir(parents=True)
        git(self.repo, "init", "-q", "--template=")
        git(self.repo, "config", "remote.origin.url", "https://github.com/Mitsch79/" + self.row["fork"])
        self.tree = git(self.repo, "mktree")
        self.old = self.commit("Old release")
        self.base = self.commit("Recorded stock release", self.old)
        self.fork = self.commit("Platform change", self.base)
        self.new = self.commit("Stock update", self.base)
        self.merged = self.commit("Merge stock update", self.fork, self.new)
        self.later = self.commit("Further device change", self.merged)
        self.row["base"] = self.base
        self.set_head(self.fork)

    def commit(self, title, *parents):
        flags = [x for parent in parents for x in ("-p", parent)]
        return git(self.repo, "commit-tree", self.tree, *flags, "-m", title)

    def set_head(self, oid):
        git(self.repo, "update-ref", "HEAD", oid)

    def compare(self, target=None, *, source=None, remote="github", fetch=".."):
        project = (source or self.row["name"], remote, target or self.base)
        return audit.compare(self.row, {self.row["path"]: project}, {remote: fetch}, self.top)

    def test_graph(self):
        self.assertEqual(self.compare()["status"], "integrated")
        self.assertEqual(self.compare(self.new)["status"], "update-available")
        self.set_head(self.later)
        self.assertEqual(self.compare(self.new)["status"], "integrated")
        self.assertEqual(self.compare(self.old)["status"], "older-target")
        self.assertEqual(self.compare(self.commit("Separate upstream"))["status"], "upstream-diverged")
        self.set_head(self.commit("Separate fork"))
        self.assertEqual(self.compare()["status"], "fork-diverged")

    def test_incomplete_history(self):
        self.assertEqual(self.compare("0" * 40)["status"], "missing-object")
        self.assertEqual(self.compare(self.tree)["status"], "invalid-object")
        self.assertEqual(self.compare("lineage-21.0")["status"], "unresolved-target")
        shallow = self.repo / ".git/shallow"
        shallow.write_text(self.fork + "\n", encoding="ascii")
        self.assertEqual(self.compare()["status"], "shallow-history")
        self.assertTrue(self.compare()["shallow"])
        shallow.write_text(self.base + "\n", encoding="ascii")
        self.assertEqual(self.compare()["status"], "integrated")
        git(self.repo, "config", "remote.origin.promisor", "true")
        self.assertEqual(self.compare()["status"], "partial-clone")

    def test_project_identity(self):
        self.assertEqual(self.compare(source="other/project")["status"], "source-mismatch")
        self.assertEqual(self.compare(remote="mirror")["status"], "source-mismatch")
        self.assertEqual(self.compare(fetch="https://example.invalid")["status"], "source-mismatch")
        self.assertEqual(audit.compare(self.row, {}, {}, self.top)["status"], "missing-upstream")
        git(self.repo, "config", "remote.origin.url", "https://github.com/other/" + self.row["fork"])
        self.assertEqual(self.compare()["status"], "wrong-fork")
        git(self.repo, "config", "remote.origin.url", "git@github.com:Mitsch79/" + self.row["fork"] + ".git")
        self.assertEqual(self.compare()["status"], "integrated")
        self.repo.rename(self.repo.with_name("moved"))
        self.assertEqual(self.compare()["status"], "missing-project")

    def test_cli_and_read_only(self):
        script = self.top / "check-upstream.py"
        shutil.copyfile(HERE / script.name, script)
        manifest = self.top / "stock.xml"
        doc = ET.Element("manifest")
        ET.SubElement(doc, "remote", name="github", fetch="..")
        ET.SubElement(doc, "remote", name="aosp", fetch="https://android.googlesource.com/")
        ET.SubElement(doc, "default", remote="github")
        for r in self.rows:
            r["base"] = self.base
            p = ET.SubElement(doc, "project", path=r["path"], name=r["name"], revision=self.base)
            if r["remote"] == "aosp":
                p.set("remote", "aosp")
            if r["path"] == self.row["path"]:
                p.set("revision", self.new)
            else:
                worktree = self.top / r["path"]
                shutil.copytree(self.repo, worktree)
                git(worktree, "config", "remote.origin.url", "https://github.com/Mitsch79/" + r["fork"])
        (self.top / "upstream.json").write_text(json.dumps(self.rows), encoding="utf-8")

        def run(code, *flags):
            ET.ElementTree(doc).write(manifest, encoding="utf-8")
            cmd = [sys.executable, "-B", str(script), "--manifest", str(manifest),
                   "--android-top", str(self.top), "--json", *flags]
            result = subprocess.run(cmd, text=True, capture_output=True, env=ENV)
            self.assertEqual(result.returncode, code, result.stderr + result.stdout)
            return json.loads(result.stdout)

        regular = run(1)
        self.assertEqual(len(regular), 11)
        av, = (r for r in regular if r["path"] == "frameworks/av")
        self.assertEqual(av["name"], "LineageOS/android_frameworks_av")
        self.assertEqual(av["status"], "integrated")
        self.set_head(self.later)
        (self.repo / "local-work").write_text("unchanged", encoding="utf-8")

        def contents():
            return {p: p.read_bytes() for p in self.repo.rglob("*") if p.is_file()}

        before = contents()
        self.assertEqual(len(run(0, "--include-hwc")), 12)
        self.assertEqual(contents(), before)
        doc.remove(doc.find("project[@path='external/drm_hwcomposer']"))
        self.assertEqual(len(run(0)), 11)
        self.assertIn("missing-upstream", {r["status"] for r in run(2, "--include-hwc")})
        doc.append(doc.find("project"))
        self.assertIn("error", run(2))


if __name__ == "__main__":
    unittest.main()
