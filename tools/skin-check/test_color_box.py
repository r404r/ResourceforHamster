#!/usr/bin/env python3
"""Negative cases for state coverage, action isolation, images and packages."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import _jsonnet
from PIL import Image

from check_color_box import BOX, COLOR, assembly, check_atlas, check_document


class DepthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.palettes = json.loads((COLOR / 'palette.json').read_text())
        cls.target = {
            'backgrounds': ['face'], 'foregrounds': ['label'], 'canvas': ['keyboardBackgroundStyle'],
            'ink': [], 'directColors': {}, 'sharedNotifications': [],
            'keys': {'qButton': {'m': 0, 'backgrounds': ['face'], 'allBackgrounds': ['face'], 'notifications': ['input']}},
        }
        cls.source = {
            'keyboardLayout': [{'Cell': 'qButton'}],
            'keyboardStyle': {'insets': {'left': 0}},
            'qButton': {'backgroundStyle': 'face', 'foregroundStyle': ['label'], 'action': {'character': 'q'},
                        'size': {'width': {'percentage': 10}}, 'notification': ['input']},
            'input': {'notificationType': 'preeditChanged', 'backgroundStyle': 'face', 'action': {'character': 'Q'}},
            'face': {'buttonStyleType': 'geometry', 'cornerRadius': 6, 'normalColor': '#111111'},
            'label': {'buttonStyleType': 'text', 'text': 'Q', 'normalColor': '#FFFFFF', 'highlightColor': '#FFFFFF'},
            'keyboardBackgroundStyle': {'buttonStyleType': 'geometry', 'normalColor': '#18191D'},
        }
        files = {
            'wanxiang-overlay.libsonnet': '{config: {}, apply(prefix, theme, orientation, base):: base}',
            'color-rime-overlay.libsonnet': (COLOR / 'overlay.libsonnet').read_text(),
            'color-palette.json': json.dumps(cls.palettes), 'color-targets.json': json.dumps({'fixture_portrait': cls.target}),
            'color-variant.json': '"p2"', 'box-name.json': '"color-box"',
            'overlay.libsonnet': (BOX / 'overlay.libsonnet').read_text(),
        }

        def render(overlay, profile='B'):
            inputs = files | {'box-profile.json': json.dumps(profile)}

            def imports(directory, relative):
                name = Path(relative).name
                return name, inputs[name].encode()

            return json.loads(_jsonnet.evaluate_snippet('fixture', "(import '" + overlay + "').apply('fixture', 'dark', 'portrait', "
                                                       + json.dumps(cls.source) + ')', import_callback=imports))

        cls.colored = render('color-rime-overlay.libsonnet')
        cls.rendered = {profile: render('overlay.libsonnet', profile) for profile in ('A', 'B')}

    def check(self, doc, profile='B'):
        return check_document(self.source, self.colored, doc, self.target, self.palettes['dark'], profile, 'dark')

    def test_both_profiles_preserve_actions_and_notification_branches(self):
        for profile in ('A', 'B'):
            branches, contrast = self.check(self.rendered[profile], profile)
            self.assertEqual(branches, 2)
            self.assertGreaterEqual(contrast['key']['minimum'], 3)

    def test_reject_absent_press_feedback(self):
        for profile in ('A', 'B'):
            doc = copy.deepcopy(self.rendered[profile])
            face = doc['colorRime_qButton_face']
            face['highlightColor' if profile == 'A' else 'highlightImage'] = face['normalColor' if profile == 'A' else 'normalImage']
            with self.subTest(profile=profile), self.assertRaises(AssertionError):
                self.check(doc, profile)

    def test_reject_wrong_color_and_wrong_image_file(self):
        for value in ({'file': 'color-box-caps', 'image': 'm7_normal'}, {'file': 'missing', 'image': 'm0_normal'}):
            doc = copy.deepcopy(self.rendered['B'])
            doc['colorRime_qButton_face']['normalImage'] = value
            with self.subTest(value=value), self.assertRaises(AssertionError):
                self.check(doc)

    def test_reject_notification_reverting_to_palette_background(self):
        doc = copy.deepcopy(self.rendered['B'])
        doc['colorRime_qButton_face'] = self.colored['colorRime_qButton_face']
        with self.assertRaises(AssertionError):
            self.check(doc)

    def test_reject_action_condition_layout_and_geometry_changes(self):
        mutations = [('qButton', 'action', {'character': 'x'}), ('input', 'notificationType', 'keyboardAction'),
                     ('qButton', 'size', {'width': {'percentage': 11}}), ('keyboardStyle', 'insets', {'left': 1}),
                     ('colorRime_qButton_face', 'cornerRadius', 99), ('label', 'text', 'X')]
        for name, field, value in mutations:
            doc = copy.deepcopy(self.rendered['B'])
            doc[name][field] = value
            with self.subTest(name=name, field=field), self.assertRaises(AssertionError):
                self.check(doc)

    def test_reject_unused_node_change(self):
        doc = copy.deepcopy(self.rendered['B'])
        doc['unused'] = {'action': 'enter'}
        with self.assertRaises(AssertionError):
            self.check(doc)


class ImageAndPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.skin = assembly.assemble(cls.root / 'color-box-B', 'test-B', 'B')
        cls.archive = cls.root / 'good.cskin'
        assembly.color.package(cls.skin, cls.archive, preview_fn=assembly.preview, validate_fn=assembly.validate_package)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_original_images_reproducible_and_contrast_passes(self):
        output = self.root / 'regenerated'
        assembly.generate(output)
        for theme in ('dark', 'light'):
            self.assertGreaterEqual(check_atlas(self.skin, theme), 3)
            for suffix in ('png', 'yaml'):
                rel = f'{theme}/resources/color-box-caps.{suffix}'
                self.assertEqual((self.skin / rel).read_bytes(), (output / rel).read_bytes())

    def test_reject_bright_pixels_identical_press_and_bad_descriptor(self):
        for variant in ('bright', 'press', 'descriptor'):
            output = self.root / variant
            assembly.generate(output)
            png = output / 'light/resources/color-box-caps.png'
            if variant == 'descriptor':
                (output / 'light/resources/color-box-caps.yaml').write_text('{}')
            else:
                with Image.open(png) as source:
                    image = source.copy()
                if variant == 'bright':
                    image.putpixel((32, 32), (255, 255, 255, 255))
                else:
                    image.paste(image.crop((0, 0, 64, 64)), (0, 64))
                image.save(png)
            with self.subTest(variant=variant), self.assertRaises(AssertionError):
                check_atlas(output, 'light')

    def test_reject_missing_resources_name_and_directory_entries(self):
        with ZipFile(self.archive) as original:
            variants = {
                'image': lambda n: not n.endswith('light/resources/color-box-caps.png'),
                'overlay': lambda n: not n.endswith('jsonnet/color-rime-overlay.libsonnet'),
                'directory': lambda n: n != 'color-box-B/jsonnet/',
                'root': lambda n: n != 'color-box-B/',
            }
            for variant, keep in variants.items():
                target = self.root / (variant + '.cskin')
                with ZipFile(target, 'w') as broken:
                    for name in original.namelist():
                        if keep(name):
                            broken.writestr(name, original.read(name))
                with self.subTest(variant=variant), self.assertRaises((AssertionError, KeyError)):
                    assembly.validate_package(target)
            target = self.root / 'wrong-name.cskin'
            with ZipFile(target, 'w') as broken:
                for name in original.namelist():
                    value = b'"wrong"' if name.endswith('box-name.json') else original.read(name)
                    broken.writestr(name, value)
            with self.assertRaisesRegex(AssertionError, 'runtime name'):
                assembly.validate_package(target)

    def test_reject_overwrite_and_profile_mismatch(self):
        marker = self.skin / 'keep.txt'
        marker.write_text('keep')
        with self.assertRaises(FileExistsError):
            assembly.assemble(self.skin, profile='B')
        self.assertEqual(marker.read_text(), 'keep')
        for name, profile in [('color-box-A', 'B'), ('unrelated', 'A')]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                assembly.assemble(self.root / name, profile=profile)
        with self.assertRaises(ValueError):
            assembly.assemble(BOX.parent / 'color-box')


if __name__ == '__main__':
    unittest.main()
