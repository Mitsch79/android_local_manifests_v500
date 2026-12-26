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
        self.assertEqual(len(projects), 13)
        self.assertEqual(projects['frameworks/native'], 'android_frameworks_native')
        self.assertNotIn('external/drm_hwcomposer', projects)
        self.assertNotIn('clone-depth', self.native.attrib)
        stock = ET.parse(HERE.parent / 'platform/lineage-21.0.xml').getroot()
        removed = [r.get('name') for r in self.doc.findall('remove-project')]
        for name in removed:
            old, = stock.findall(f"./project[@name='{name}']")
            self.assertIn(old.get('path', name), projects)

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


if __name__ == '__main__':
    unittest.main()
