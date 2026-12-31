#!/usr/bin/env python3
"""Regression tests for color-only comparisons and assembly output protection."""
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import _jsonnet

from check_color_rime import COLOR, SOURCE, check_notification_colors, nonvisual, notification_owners
from semantic_keys import compare, semantics
from color_contrast import check_contrast, contrast, minimum_contrast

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


class NotificationTests(unittest.TestCase):
    def setUp(self):
        self.palettes = json.loads((COLOR / 'palette.json').read_text())
        self.targets = {
            'keys': {key: {'m': index, 'backgrounds': ['sharedBackground']}
                     for key, index in [('leftButton', 2), ('rightButton', 7)]},
            'backgrounds': [], 'foregrounds': [], 'canvas': [], 'ink': [], 'directColors': {},
        }
        self.doc = {
            key: {'backgroundStyle': 'sharedBackground', 'action': {'character': key},
                  'notification': ['sharedPreedit', 'sharedKeyboardAction', 'plainNotification']}
            for key in self.targets['keys']
        } | {
            'sharedBackground': {'buttonStyleType': 'geometry', 'cornerRadius': 8,
                                 'normalColor': self.palettes['dark']['keys'][4]['normal']},
            'sharedPreedit': {'notificationType': 'preeditChanged', 'backgroundStyle': 'sharedBackground',
                              'action': {'character': 'x'}},
            'sharedKeyboardAction': {'notificationType': 'keyboardAction', 'backgroundStyle': [
                {'conditionKey': '$test', 'conditionValue': 'true', 'styleName': 'sharedBackground'}]},
            'plainNotification': {'notificationType': 'preeditChanged', 'swipeUpAction': {'character': 'y'}},
        }
        self.doc['leftButton']['notification'].insert(1, 'uniqueKeyboardAction')
        self.doc['uniqueKeyboardAction'] = {'notificationType': 'keyboardAction',
                                            'backgroundStyle': 'sharedBackground', 'action': 'enter'}
        self.targets['keys']['leftButton'].update(
            notifications=['sharedPreedit', 'uniqueKeyboardAction', 'sharedKeyboardAction'], allBackgrounds=['sharedBackground'])
        self.targets['keys']['rightButton'].update(
            notifications=['sharedPreedit', 'sharedKeyboardAction'], allBackgrounds=['sharedBackground'])
        self.targets['sharedNotifications'] = ['sharedPreedit', 'sharedKeyboardAction']
        files = {
            'overlay.libsonnet': (COLOR / 'overlay.libsonnet').read_text(),
            'wanxiang-overlay.libsonnet': '{config: {}, apply(prefix, theme, orientation, base):: base}',
            'color-palette.json': json.dumps(self.palettes),
            'color-targets.json': json.dumps({'fixture_portrait': self.targets}),
            'color-variant.json': json.dumps('p2'),
        }

        self.files = files
        self.rendered = self.render_variant('p2')

    def render_variant(self, variant):
        files = self.files | {'color-variant.json': json.dumps(variant)}

        def imports(directory, relative):
            name = Path(relative).name
            return name, files[name].encode()

        return json.loads(_jsonnet.evaluate_snippet(
            'notification-test', "local o = import 'overlay.libsonnet'; "
            "o.apply('fixture', 'dark', 'portrait', " + json.dumps(self.doc) + ')',
            import_callback=imports))

    def test_p0_only_passes_through_original_overlay(self):
        self.assertEqual(self.render_variant('p0'), self.doc)

    def test_p1_uses_scalars_and_preserves_original_geometry(self):
        rendered = self.render_variant('p1')
        for key, target in self.targets['keys'].items():
            name = rendered[key]['backgroundStyle']
            face = rendered[name]
            self.assertEqual(face['normalColor'], self.palettes['dark']['keys'][target['m']]['normal'][0])
            self.assertEqual(face['highlightColor'], self.palettes['dark']['keys'][target['m']]['highlight'][0])
            self.assertEqual(set(face), set(self.doc['sharedBackground']) | {'highlightColor'})
            self.assertEqual(face['cornerRadius'], 8)

    def check_key(self, rendered, key='leftButton'):
        return check_notification_colors(self.doc, rendered, key, self.targets['keys'][key], self.palettes['dark'],
                                         notification_owners(self.doc, self.targets['keys']))

    def test_shared_notifications_keep_each_key_palette(self):
        for key in self.targets['keys']:
            with self.subTest(key=key):
                count, branches = self.check_key(self.rendered, key)
                self.assertGreater(count, 0)
                self.assertEqual(branches, 3 if key == 'leftButton' else 2)
                self.assertEqual(self.rendered[key]['notification'][-1], 'plainNotification')
        self.assertNotEqual(self.rendered['leftButton']['notification'][0], self.rendered['rightButton']['notification'][0])

    def test_single_owner_notification_keeps_name_and_behavior(self):
        self.assertEqual(self.rendered['leftButton']['notification'][1], 'uniqueKeyboardAction')
        self.assertEqual(self.rendered['uniqueKeyboardAction']['action'], 'enter')
        self.assertEqual(self.rendered['uniqueKeyboardAction']['backgroundStyle'], 'colorRime_leftButton_sharedBackground')

    def test_restoring_shared_notification_background_fails(self):
        clone = self.rendered['leftButton']['notification'][0]
        changed = copy.deepcopy(self.rendered)
        changed[clone]['backgroundStyle'] = 'sharedBackground'
        with self.assertRaisesRegex(AssertionError, 'restored a shared background'):
            self.check_key(changed)
        changed = copy.deepcopy(self.rendered)
        reference = changed[clone]['backgroundStyle']
        changed[reference]['normalColor'] = self.doc['sharedBackground']['normalColor']
        with self.assertRaisesRegex(AssertionError, 'normalColor differs'):
            self.check_key(changed)

    def test_cloned_notification_must_keep_action_and_conditions(self):
        clone = self.rendered['leftButton']['notification'][0]
        for field, value in [('action', {'character': 'wrong'}), ('notificationType', 'keyboardAction')]:
            with self.subTest(field=field):
                changed = copy.deepcopy(self.rendered)
                changed[clone][field] = value
                with self.assertRaisesRegex(AssertionError, 'behavior changed'):
                    self.check_key(changed)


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
            assembly.assemble(out)
            archive = Path(tmp) / 'test.cskin'
            assembly.package(out, archive)
            with ZipFile(archive) as bundle:
                self.assertIn('color-rime/demo.png', bundle.namelist())
                self.assertTrue(all(n.startswith('color-rime/') for n in bundle.namelist()))
                self.assertIsNone(bundle.testzip())
            original = archive.read_bytes()
            with self.assertRaises(FileExistsError):
                assembly.package(out, archive)
            self.assertEqual(archive.read_bytes(), original)

    def test_reject_missing_or_misordered_directory_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = assembly.assemble(Path(tmp) / 'color-rime')
            archive = Path(tmp) / 'good.cskin'
            assembly.package(out, archive)
            with ZipFile(archive) as source:
                self.assertEqual(source.namelist()[0], 'color-rime/')
                self.assertIn('color-rime/jsonnet/', source.namelist())
                variants = {
                    'no-directories': [n for n in source.namelist() if not n.endswith('/')],
                    'missing-parent': [n for n in source.namelist() if n != 'color-rime/jsonnet/'],
                    'root-last': source.namelist()[1:] + ['color-rime/'],
                }
                for name, names in variants.items():
                    broken = Path(tmp) / (name + '.cskin')
                    with ZipFile(broken, 'w') as target:
                        for member in names:
                            target.writestr(member, source.read(member))
                    with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'directory'):
                        assembly.validate_package(broken)

    def test_reject_missing_required_package_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = assembly.assemble(Path(tmp) / 'color-rime')
            archive = Path(tmp) / 'good.cskin'
            assembly.package(out, archive)
            for missing in ['demo.png', 'jsonnet/wanxiang-overlay.libsonnet', 'dark/resources/hint.png']:
                broken = Path(tmp) / (Path(missing).name + '.cskin')
                with ZipFile(archive) as source, ZipFile(broken, 'w') as target:
                    for name in source.namelist():
                        if name != 'color-rime/' + missing:
                            target.writestr(name, source.read(name))
                with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, 'missing required files'):
                    assembly.validate_package(broken)


class ContrastTests(unittest.TestCase):
    def setUp(self):
        self.doc = {
            'keyboardBackgroundStyle': {'normalColor': '#EEF0F6'},
            'keyboardLayout': [{'Cell': 'key'}],
            'key': {'backgroundStyle': [{'styleName': 'face'}], 'foregroundStyle': ['label'],
                    'notification': ['notification']},
            'face': {'normalColor': ['#2B66C6EE', '#4D7ABDF2'],
                     'highlightColor': '#224488'},
            'label': {'normalColor': '#FFFFFF', 'highlightColor': '#FFFFFF'},
            'notification': {'backgroundStyle': 'pressedFace'},
            'pressedFace': {'normalColor': '#224488', 'highlightColor': '#224488'},
            'toolbarLayout': [{'Cell': 'toolbar'}],
            'toolbar': {'backgroundStyle': 'bar', 'foregroundStyle': 'icon'},
            'bar': {'normalColor': '#EEF0F6', 'highlightColor': '#EEF0F6'},
            'icon': {'buttonStyleType': 'assetImage', 'normalColor': '#333340', 'highlightColor': '#333340'},
        }
        candidate = {'textColor': '#000000', 'commentColor': '#000000', 'indexColor': '#000000',
                     'preferredTextColor': '#FFFFFF', 'preferredCommentColor': '#FFFFFF',
                     'preferredIndexColor': '#FFFFFF', 'preferredBackgroundColor': '#6F43C5EE',
                     'highlightBackgroundColor': '#8762C6'}
        self.doc.update({name: candidate.copy() for name in ('horizontalCandidateStyle', 'verticalCandidateStyle')})
        self.targets = {'directColors': {'icon': ['normalColor', 'highlightColor']}}

    def test_known_ratios_alpha_and_gradient_interior(self):
        self.assertAlmostEqual(contrast('#000000', '#FFFFFF', '#FFFFFF'), 21)
        self.assertAlmostEqual(contrast('#FFFFFF', '#FFFFFF', '#FFFFFF'), 1)
        self.assertLess(contrast('#00000080', '#FFFFFF', '#FFFFFF'), 5)
        self.assertLess(minimum_contrast('#777777', ['#000000', '#FFFFFF'], '#FFFFFF'), 1.02)
        result = check_contrast(self.doc, self.targets)
        self.assertEqual(result['candidate']['count'], 24)
        self.assertGreaterEqual(result['key']['minimum'], 3)

    def test_reject_candidate_text_comment_index_in_selected_and_pressed_states(self):
        for name in ('horizontalCandidateStyle', 'verticalCandidateStyle'):
            for field in ('preferredTextColor', 'preferredCommentColor', 'preferredIndexColor',
                          'textColor', 'commentColor', 'indexColor'):
                changed = copy.deepcopy(self.doc)
                changed[name][field] = '#333340'
                with self.subTest(name=name, field=field), self.assertRaisesRegex(AssertionError, 'contrast'):
                    check_contrast(changed, self.targets)

    def test_reject_canvas_foreground_and_low_contrast_toolbar_icon(self):
        for color in ('#EEF0F6', '#CCCCCC'):
            changed = copy.deepcopy(self.doc)
            changed['icon']['normalColor'] = color
            with self.subTest(color=color), self.assertRaises(AssertionError):
                check_contrast(changed, self.targets)

    def test_reject_bright_gradient_and_notification_background(self):
        for name, field, value in [('face', 'normalColor', ['#1696BCEE', '#4FD2F6F2']),
                                   ('face', 'highlightColor', '#68D8F7F8'),
                                   ('pressedFace', 'normalColor', '#FFFFFF')]:
            changed = copy.deepcopy(self.doc)
            changed[name][field] = value
            with self.subTest(name=name, field=field), self.assertRaisesRegex(AssertionError, 'contrast'):
                check_contrast(changed, self.targets)


if __name__ == '__main__':
    unittest.main()
