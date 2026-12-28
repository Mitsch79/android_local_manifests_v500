#!/usr/bin/env python3
"""Exercise the roomservice checks on the actual manifest and invalid variants."""
import copy
import importlib.util
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('roomservice', HERE / 'check-roomservice.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.doc = ET.parse(HERE.parent / 'roomservice.xml').getroot()
        self.native = self.doc.find("./project[@path='frameworks/native']")
        self.assertIsNotNone(self.native)

    def test_release(self):
        projects = check.check(self.doc)
        self.assertEqual(len(projects), 14)
        self.assertEqual(projects['frameworks/av'], 'android_frameworks_av')
        self.assertEqual(projects['frameworks/native'], 'android_frameworks_native')
        self.assertNotIn('external/drm_hwcomposer', projects)
        self.assertNotIn('clone-depth', self.native.attrib)
        stock = ET.parse(HERE.parent / 'platform/lineage-21.0.xml').getroot()
        removed = [r.get('name') for r in self.doc.findall('remove-project')]
        for name in removed:
            old, = stock.findall(f"./project[@name='{name}']")
            self.assertIn(old.get('path', name), projects)

    def test_media_release_branch(self):
        project, = self.doc.findall("./project[@path='frameworks/av']")
        self.assertEqual(project.get("groups"), "pdk")
        self.assertNotIn("clone-depth", project.attrib)
        for attr in ("revision", "dest-branch"):
            self.assertEqual(project.get(attr), "lineage-21.0")
            bad = copy.deepcopy(self.doc)
            bad.find("./project[@path='frameworks/av']").set(attr, "other-branch")
            with self.assertRaises(ValueError):
                check.check(bad)

    def test_no_downgrade_or_local_checkout(self):
        for attr, value in (('revision', 'lineage-20.0'), ('dest-branch', 'main'),
                            ('remote', 'local'), ('path', 'frameworks/base'),
                            ('name', 'another_native')):
            with self.subTest(attr=attr):
                bad = copy.deepcopy(self.doc)
                bad.find("./project[@path='frameworks/native']").set(attr, value)
                with self.assertRaises(ValueError):
                    check.check(bad)

    def test_duplicate_or_missing(self):
        for tag in ('remote', 'project', 'remove-project'):
            for duplicate in (True, False):
                with self.subTest(tag=tag, duplicate=duplicate):
                    bad = copy.deepcopy(self.doc)
                    item = bad.find(tag)
                    if duplicate:
                        bad.append(copy.deepcopy(item))
                    else:
                        bad.remove(item)
                    with self.assertRaises(ValueError):
                        check.check(bad)

    def resolve(self):
        stock = ET.parse(HERE.parent / "platform/lineage-21.0.xml").getroot()
        resolved = copy.deepcopy(stock)
        for entry in self.doc:
            if entry.tag == "remove-project":
                old, = resolved.findall("./project[@name='%s']" % entry.get("name"))
                resolved.remove(old)
            else:
                resolved.append(entry)
        return stock, resolved

    def test_resolved_collision(self):
        _, resolved = self.resolve()
        ET.SubElement(resolved, 'project', path='frameworks/native',
                      remote='github', name='LineageOS/android_frameworks_native')
        with self.assertRaises(ValueError):
            check.check(resolved, resolved=True)

    def test_release_platform(self):
        expected = check.check(self.doc)
        stock, resolved = self.resolve()
        original = {p.get("path", p.get("name")): p.attrib for p in stock.findall("project")}
        projects = resolved.findall("project")
        actual = {p.get("path", p.get("name")): p.attrib for p in projects}
        self.assertEqual(len(actual), len(projects))
        self.assertEqual(set(actual), set(original) | set(expected))
        for path, attrs in original.items():
            if path in expected:
                self.assertEqual(actual[path]["name"], expected[path])
                self.assertEqual(actual[path].get("groups"), attrs.get("groups"))
            else:
                self.assertEqual(actual[path], attrs)
        self.assertEqual(check.check(resolved, resolved=True), expected)
        # A regular repo manifest can inherit the tag from its remote.
        composer = resolved.find("./project[@path='external/drm_hwcomposer']")
        del composer.attrib["revision"]
        self.assertEqual(check.check(resolved, resolved=True), expected)

    def test_reject_composer_overrides(self):
        _, resolved = self.resolve()
        for attr, value in (("path", "external/other"), ("revision", "other-branch"),
                            ("remote", "github"), ("name", "other/composer")):
            with self.subTest(attr=attr):
                bad = copy.deepcopy(resolved)
                bad.find("./project[@path='external/drm_hwcomposer']").set(attr, value)
                with self.assertRaises(ValueError):
                    check.check(bad, resolved=True)
        for action in ("drop", "duplicate", "redirect"):
            with self.subTest(action=action):
                bad = copy.deepcopy(resolved)
                composer = bad.find("./project[@path='external/drm_hwcomposer']")
                if action == "drop":
                    bad.remove(composer)
                elif action == "duplicate":
                    bad.append(copy.deepcopy(composer))
                else:
                    bad.find("./remote[@name='aosp']").set("fetch", "https://example.invalid")
                with self.assertRaises(ValueError):
                    check.check(bad, resolved=True)
        ET.SubElement(self.doc, "remove-project", name="platform/external/drm_hwcomposer")
        ET.SubElement(self.doc, "project", path="external/drm_hwcomposer", remote="v500-github",
                      name="other_composer", revision="lineage-21.0")
        with self.assertRaises(ValueError):
            check.check(self.doc)


if __name__ == '__main__':
    unittest.main()
