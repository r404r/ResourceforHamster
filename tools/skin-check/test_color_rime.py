#!/usr/bin/env python3
"""Regression tests for color-only comparisons and assembly output protection."""
import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from check_color_rime import COLOR, SOURCE, nonvisual
from semantic_keys import compare, semantics

spec = importlib.util.spec_from_file_location('assemble', COLOR / 'assemble.py')
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.doc = {
            'keyboardLayout': [{'HStack': {'subviews': [{'Cell': 'qButton'}]}}],
            'keyboardStyle': {'insets': {'left': 0}},
            'qButton': {'action': {'character': 'q'}, 'notification': ['inputNotification'],
                        'size': {'width': '1/10'}},
            'inputNotification': {'notificationType': 'preeditChanged', 'swipeUpAction': {'character': "'"}},
            'horizontalCandidatesLayout': [{'HStack': {'subviews': [{'Cell': 'candidate'}]}}],
            'candidate': {'candidateStyle': 'candidateStyle'},
            'candidateStyle': {'textColor': '000000', 'preferredBackgroundColor': 'FFFFFF'},
        }

    def test_compare_ignores_candidate_colors_but_assertions_keep_them(self):
        changed = copy.deepcopy(self.doc)
        changed['candidateStyle']['textColor'] = '#FFFFFF'
        self.assertTrue(list(compare(semantics(self.doc), semantics(changed))))
        self.assertFalse(list(compare(semantics(self.doc, True), semantics(changed, True))))

    def test_actions_notifications_geometry_and_layout_still_differ(self):
        variants = []
        for name, field, value in [('qButton', 'action', {'symbol': 'q'}),
                                   ('qButton', 'size', {'width': '1/9'}),
                                   ('inputNotification', 'swipeUpAction', {'character': 'x'}),
                                   ('keyboardStyle', 'insets', {'left': 1})]:
            changed = copy.deepcopy(self.doc)
            changed[name][field] = value
            variants.append(changed)
        changed = copy.deepcopy(self.doc)
        changed['keyboardLayout'] = []
        variants.append(changed)
        for changed in variants:
            with self.subTest(changed=changed):
                self.assertTrue(list(compare(semantics(self.doc, True), semantics(changed, True))))
                self.assertTrue(list(compare(nonvisual(self.doc), nonvisual(changed))))

    def test_strict_check_catches_unused_action_node(self):
        changed = copy.deepcopy(self.doc)
        changed['unusedNotification'] = {'action': 'backspace'}
        self.assertTrue(list(compare(nonvisual(self.doc), nonvisual(changed))))


class AssemblyTests(unittest.TestCase):
    def test_reject_source_path(self):
        with self.assertRaises(ValueError):
            assembly.assemble(SOURCE.parent / 'color-rime')

    def test_reject_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'color-rime'
            out.mkdir()
            marker = out / 'keep.txt'
            marker.write_text('keep')
            with self.assertRaises(FileExistsError):
                assembly.assemble(out)
            self.assertEqual(marker.read_text(), 'keep')

    def test_package_namespace_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'color-rime'
            out.mkdir()
            (out / 'config.yaml').write_text('name: color-rime\n')
            archive = Path(tmp) / 'test.cskin'
            assembly.package(out, archive)
            with ZipFile(archive) as bundle:
                self.assertEqual(bundle.namelist(), ['color-rime/config.yaml'])
                self.assertIsNone(bundle.testzip())
            original = archive.read_bytes()
            with self.assertRaises(FileExistsError):
                assembly.package(out, archive)
            self.assertEqual(archive.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
