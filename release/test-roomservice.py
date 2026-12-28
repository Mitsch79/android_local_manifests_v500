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
            bad.find("./project[@path='frameworks/av']").set(attr, "v500-webview-live108")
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

    def test_resolved_collision(self):
        for node in self.doc.findall('remove-project'):
            self.doc.remove(node)
        ET.SubElement(self.doc, 'project', path='external/drm_hwcomposer',
                      remote='aosp', name='platform/external/drm_hwcomposer')
        check.check(self.doc, resolved=True)
        ET.SubElement(self.doc, 'project', path='frameworks/native',
                      remote='github', name='LineageOS/android_frameworks_native')
        with self.assertRaises(ValueError):
            check.check(self.doc, resolved=True)

    def test_regular_and_experimental_platform(self):
        extra = ET.parse(check.H92).getroot()
        combined = check.with_hwc(self.doc, extra)
        regular = check.check(self.doc)
        experiment = check.check(combined, include_hwc=True)
        self.assertEqual(experiment, {**regular, check.HWC: "android_external_drm_hwcomposer"})
        with self.assertRaises(ValueError):
            check.check(combined)
        with self.assertRaises(ValueError):
            check.check(self.doc, include_hwc=True)
        stock = ET.parse(HERE.parent / "platform/lineage-21.0.xml").getroot()
        original = {p.get("path", p.get("name")): p.attrib for p in stock.findall("project")}
        for manifest, include_hwc, expected in ((self.doc, False, regular), (combined, True, experiment)):
            resolved = copy.deepcopy(stock)
            for entry in manifest:
                if entry.tag == "remove-project":
                    old, = resolved.findall("./project[@name='%s']" % entry.get("name"))
                    resolved.remove(old)
                else:
                    resolved.append(entry)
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
            self.assertEqual(check.check(resolved, resolved=True, include_hwc=include_hwc), expected)
            with self.assertRaises(ValueError):
                check.check(resolved, resolved=True, include_hwc=not include_hwc)

    def test_reject_unsafe_composer_overrides(self):
        for attr, value in (("path", "frameworks/av"), ("revision", "v500-rgb-live104"),
                            ("remote", "github"), ("groups", "pdk")):
            extra = ET.parse(check.H92).getroot()
            extra.find("project").set(attr, value)
            with self.assertRaises(ValueError):
                check.with_hwc(self.doc, extra)
        extra = ET.parse(check.H92).getroot()
        extra.append(self.native)
        with self.assertRaises(ValueError):
            check.with_hwc(self.doc, extra)


if __name__ == '__main__':
    unittest.main()
