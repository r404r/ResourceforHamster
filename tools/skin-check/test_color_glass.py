#!/usr/bin/env python3
"""Reject semantic, transparency, image, state and ZIP regressions."""
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import _jsonnet
from PIL import Image

from check_color_glass import GLASS, assembly, check_atlas, check_document, worst_contrast


class GlassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = {
            'backgrounds': ['face'], 'foregrounds': ['label'], 'canvas': ['keyboardBackgroundStyle'],
            'ink': [], 'directColors': {}, 'sharedNotifications': [],
            'keys': {'qButton': {'m': 0, 'backgrounds': ['face'], 'allBackgrounds': ['face'], 'notifications': ['input']}},
        }
        cls.source = {
            'keyboardLayout': [{'Cell': 'qButton'}], 'keyboardStyle': {'insets': {'left': 0}},
            'qButton': {'backgroundStyle': 'face', 'foregroundStyle': ['label'], 'action': {'character': 'q'},
                        'size': {'width': {'percentage': 10}}, 'notification': ['input']},
            'input': {'notificationType': 'preeditChanged', 'backgroundStyle': 'face', 'action': {'character': 'Q'}},
            'face': {'buttonStyleType': 'geometry', 'cornerRadius': 6, 'normalColor': '#111111'},
            'label': {'buttonStyleType': 'text', 'text': 'Q', 'normalColor': '#FFFFFF', 'highlightColor': '#FFFFFF'},
            'keyboardBackgroundStyle': {'buttonStyleType': 'geometry', 'normalColor': '#191E28'},
        }
        cls.rendered = {}
        for profile in assembly.caps.PROFILES:
            inputs = {
                'wanxiang-overlay.libsonnet': '{config: {}, apply(prefix, theme, orientation, base):: base}',
                'color-rime-overlay.libsonnet': (assembly.COLOR / 'overlay.libsonnet').read_text(),
                'overlay.libsonnet': (GLASS / 'overlay.libsonnet').read_text(),
                'color-palette.json': json.dumps(assembly.caps.palette(profile)),
                'color-targets.json': json.dumps({'fixture_portrait': cls.target}),
                'color-variant.json': '"p2"', 'glass-name.json': '"color-glass"',
            }

            def imports(directory, relative):
                return relative, inputs[Path(relative).name].encode()

            cls.rendered[profile] = json.loads(_jsonnet.evaluate_snippet('fixture',
                "(import 'overlay.libsonnet').apply('fixture', 'dark', 'portrait', " + json.dumps(cls.source) + ')', import_callback=imports))

    def check(self, doc, profile='tinted'):
        return check_document(self.source, doc, self.target, assembly.caps.palette(profile)['dark'])

    def test_profiles_preserve_semantics_and_notifications(self):
        for profile, doc in self.rendered.items():
            self.assertEqual(self.check(doc, profile)[0], 2)

    def test_reject_actions_conditions_geometry_unused_nodes(self):
        changes = [('qButton', 'action', 'enter'), ('qButton', 'size', {'width': 99}),
                   ('input', 'notificationType', 'keyboardAction'), ('keyboardStyle', 'insets', {'left': 1}),
                   ('colorRime_qButton_face', 'cornerRadius', 99), ('label', 'text', 'X')]
        for name, field, value in changes:
            doc = copy.deepcopy(self.rendered['tinted'])
            doc[name][field] = value
            with self.subTest(name=name, field=field), self.assertRaises(AssertionError):
                self.check(doc)
        doc = self.rendered['tinted'] | {'unused': {'action': 'enter'}}
        with self.assertRaises(AssertionError):
            self.check(doc)

    def test_reject_missing_press_and_wrong_image_and_notification(self):
        for mutation in ('press', 'file', 'notification'):
            doc = copy.deepcopy(self.rendered['tinted'])
            face = doc['colorRime_qButton_face']
            if mutation == 'press':
                face['highlightImage'] = face['normalImage']
            elif mutation == 'file':
                face['normalImage']['file'] = 'missing'
            else:
                doc['input']['backgroundStyle'] = 'face'
                doc['face']['buttonStyleType'] = 'geometry'
            with self.subTest(mutation=mutation), self.assertRaises(AssertionError):
                self.check(doc)

    def test_worst_backdrop_composites_alpha(self):
        self.assertEqual(worst_contrast('#FFFFFF', (0, 0, 0, 0)), 1)
        self.assertLess(worst_contrast('#FFFFFF', (0, 0, 0, 20)), 3)
        self.assertGreater(worst_contrast('#FFFFFF', (0, 0, 0, 230)), 3)
        self.assertEqual(worst_contrast('#777777', (0, 0, 0, 0)), 1)


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.skin = assembly.assemble(cls.root / 'color-glass-tinted', 'test', 'tinted')
        cls.archive = cls.root / 'good.cskin'
        # The package contract only requires a valid PNG preview; a full preview
        # using the actual layout is exercised by the build checker.
        def preview(skin):
            Image.new('RGB', (12, 12)).save(skin / 'demo.png')
        assembly.color.package(cls.skin, cls.archive, preview_fn=preview, validate_fn=assembly.validate_package)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_real_atlas_both_profiles_and_themes(self):
        for profile in assembly.caps.PROFILES:
            out = self.root / ('generated-' + profile)
            assembly.caps.generate(out, profile)
            for theme in ('light', 'dark'):
                self.assertGreaterEqual(check_atlas(out, theme, profile), 3)
                png, desc = assembly.caps.atlas_bytes(profile, theme)
                self.assertEqual((out / theme / 'resources/color-glass-caps.png').read_bytes(), png)
                self.assertEqual((out / theme / 'resources/color-glass-caps.yaml').read_bytes(), desc)

    def test_reject_transparent_bad_pixel_press_and_descriptor(self):
        for mutation in ('alpha', 'white', 'press', 'descriptor'):
            out = self.root / mutation
            assembly.caps.generate(out)
            png = out / 'dark/resources/color-glass-caps.png'
            if mutation == 'descriptor':
                (out / 'dark/resources/color-glass-caps.yaml').write_text('{}')
            else:
                with Image.open(png) as source:
                    image = source.copy()
                if mutation == 'press':
                    image.paste(image.crop((0, 0, 64, 64)), (0, 64))
                else:
                    image.putpixel((32, 32), (0, 0, 0, 1) if mutation == 'alpha' else (255, 255, 255, 255))
                image.save(png)
            with self.subTest(mutation=mutation), self.assertRaises(AssertionError):
                check_atlas(out, 'dark', 'tinted')

    def test_reject_archive_missing_names_traversal_extra_and_tampering(self):
        with ZipFile(self.archive) as source:
            for mutation in ('directory', 'root', 'image', 'name', 'profile', 'palette', 'overlay', 'source', 'duplicate', 'traversal', 'extra'):
                buffer = io.BytesIO()
                with ZipFile(buffer, 'w') as broken:
                    for info in source.infolist():
                        name = info.filename
                        if ((mutation == 'directory' and name.endswith('/jsonnet/')) or
                            (mutation == 'root' and name == 'color-glass-tinted/') or
                            (mutation == 'image' and name.endswith('light/resources/color-glass-caps.png'))):
                            continue
                        data = source.read(info)
                        if ((mutation == 'name' and name.endswith('glass-name.json')) or
                            (mutation == 'profile' and name.endswith('glass-profile.json'))):
                            data = b'"wrong"'
                        if mutation in {'palette', 'overlay', 'source'} and name.endswith({
                            'palette': 'color-palette.json', 'overlay': 'overlay.libsonnet', 'source': 'jsonnet/main.jsonnet'}[mutation]):
                            data += b'changed'
                        broken.writestr(copy.copy(info), data)
                    if mutation in {'duplicate', 'traversal', 'extra'}:
                        broken.writestr({'duplicate': 'color-glass-tinted/config.yaml',
                                         'traversal': 'color-glass-tinted/../escape',
                                         'extra': 'color-glass-tinted/unexpected.txt'}[mutation], b'x')
                buffer.seek(0)
                with self.subTest(mutation=mutation), self.assertRaises((AssertionError, ValueError, KeyError)):
                    assembly.validate_package(buffer)

    def test_reject_overwrite_profile_and_repository_output(self):
        with self.assertRaises(FileExistsError):
            assembly.assemble(self.skin)
        for output, profile in [(self.root / 'color-glass-neutral', 'tinted'),
                                (self.root / 'color-glass', 'unknown'), (GLASS, 'tinted')]:
            with self.subTest(output=output.name), self.assertRaises(ValueError):
                assembly.assemble(output, profile=profile)


if __name__ == '__main__':
    unittest.main()
