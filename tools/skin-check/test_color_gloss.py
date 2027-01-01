"""Regression checks for preserved interaction, opaque optics and release isolation."""
import copy
import subprocess
import unittest
from pathlib import Path

import yaml

from check_color_gloss import assembly, check_document, check_slice_alpha, contrast_bounds, composite_bounds

REPO = Path(__file__).resolve().parents[2]


class GlossTests(unittest.TestCase):
    def test_all_corners_preserved_at_narrow_and_wide_sizes(self):
        c = assembly.caps
        left, right, top, bottom = [c.INSETS[k] for k in ('left', 'right', 'top', 'bottom')]
        for profile in c.PROFILES:
            for pressed in (False, True):
                tile = c.keycap(profile, 9, pressed)
                check_slice_alpha(tile, c.INSETS)
                for width, height in ((30, 40), (34, 48), (220, 48)):
                    resized = assembly.nine_slice(tile, c.INSETS, (width, height))
                    for a, b in [((0, 0, left, top), (0, 0, left, top)),
                                 ((64-right, 0, 64, top), (width-right, 0, width, top)),
                                 ((0, 64-bottom, left, 64), (0, height-bottom, left, height)),
                                 ((64-right, 64-bottom, 64, 64), (width-right, height-bottom, width, height))]:
                        with self.subTest(profile=profile, pressed=pressed, size=(width, height), corner=a):
                            self.assertEqual(tile.crop(a).tobytes(), resized.crop(b).tobytes())

    def test_curved_stretch_band_and_original_insets_rejected(self):
        c = assembly.caps
        cap = c.keycap('c', 9, False)
        for bad in ({'top': 22, 'bottom': 12, 'left': 18, 'right': 8},
                    c.INSETS | {'bottom': 1}):
            with self.subTest(insets=bad), self.assertRaisesRegex(AssertionError, 'curved alpha'):
                check_slice_alpha(cap, bad)
        bad = cap.copy()
        bad.putpixel((32, 20), (0, 0, 0, 254))
        with self.assertRaisesRegex(AssertionError, 'curved alpha'):
            check_slice_alpha(bad, c.INSETS)

    def test_opaque_center_and_pressed_state(self):
        for profile in assembly.caps.PROFILES:
            for band in range(10):
                cap = assembly.caps.keycap(profile, band, False)
                down = assembly.caps.keycap(profile, band, True)
                self.assertEqual(cap.getpixel((32, 32))[3], 255)
                self.assertEqual(down.getpixel((32, 32))[3], 255)
                self.assertNotEqual(cap.tobytes(), down.tobytes())
                self.assertLess(sum(down.getpixel((32, 32))[:3]), sum(cap.getpixel((32, 32))[:3]))

    def test_wide_reflection_protected_without_stretch(self):
        c = assembly.caps
        l, t = c.INSETS['left'], c.INSETS['top']
        for profile in c.PROFILES:
            cap = c.keycap(profile, 0, False)
            for width in (34, 80, 220):
                wide = assembly.nine_slice(cap, c.INSETS, (width, 44))
                self.assertEqual(cap.crop((0, 0, l, t)).tobytes(), wide.crop((0, 0, l, t)).tobytes())
        cx, cy = c.DESIGN['lighting']['reflection_center']
        r = c.DESIGN['lighting']['reflection_radius']
        self.assertLess(cx + r, l)
        self.assertLess(cy + r + c.DESIGN['shape']['pressed_shift'], t)
        self.assertAlmostEqual(c.reflection(cx + r / 2, cy), c.reflection(cx, cy + r / 2))

    def test_compact_reflection_cannot_enter_stretch_strip(self):
        c = assembly.caps
        for pressed in (False, True):
            for x in range(64):
                for y in range(64):
                    if x >= c.INSETS['left'] or y >= c.INSETS['top']:
                        self.assertEqual(c.reflection(x, y, pressed), 0)

    def test_profiles_share_dark_appearance(self):
        for p in assembly.caps.PROFILES:
            self.assertEqual(assembly.caps.palette(p)['light'], assembly.caps.palette(p)['dark'])
        self.assertEqual(assembly.caps.band('spaceButton', 0), 9)
        self.assertEqual(assembly.caps.band('shiftButton', 4), 8)
        self.assertEqual(assembly.caps.band('qButton', 3), 3)

    def test_composited_contrast_rejects_bright_surface(self):
        low, high = composite_bounds((250, 250, 250, 255), (.01,) * 3, (.1,) * 3)
        self.assertLess(contrast_bounds('#FFFFFF', low, high), 3)
        low, high = composite_bounds((255, 255, 255, 0), (.02,) * 3, (.02,) * 3)
        self.assertGreater(contrast_bounds('#FFFFFF', low, high), 4.5)

    def test_checker_rejects_interaction_geometry_and_font_changes(self):
        face = {'buttonStyleType': 'geometry', 'insets': {'left': 2.5}}
        old = {'keyboardLayout': [{'HStack': {'subviews': [{'Cell': 'qButton'}]}}],
               'qButton': {'action': {'character': 'q'}, 'backgroundStyle': 'face',
                           'size': {'width': .1}, 'animation': ['press'], 'notification': ['notice']},
               'notice': {'conditionKey': '$hasPreedit', 'backgroundStyle': 'face'},
               'face': face, 'label': {'fontWeight': 'regular', 'center': {'x': .5}},
               'keyboardBackgroundStyle': {'buttonStyleType': 'geometry'}}
        target = {'keys': {'qButton': {'m': 0, 'allBackgrounds': ['face']}},
                  'backgrounds': ['face'], 'canvas': ['keyboardBackgroundStyle']}
        new = copy.deepcopy(old)
        def material(band):
            return face | {'buttonStyleType': 'fileImage', 'contentMode': 'scaleToFill',
                           'normalImage': {'file': 'color-gloss-caps', 'image': f'b{band}_normal'},
                           'highlightImage': {'file': 'color-gloss-caps', 'image': f'b{band}_pressed'}}
        new['face'] = material(8)
        new['colorRime_qButton_face'] = material(0)
        new['qButton']['backgroundStyle'] = new['notice']['backgroundStyle'] = 'colorRime_qButton_face'
        new['keyboardBackgroundStyle'] = {'buttonStyleType': 'fileImage',
                                         'normalImage': {'file': 'color-gloss-field', 'image': 'field'}}
        check_document(old, new, target)
        changes = [('qButton', 'action', 'space'), ('qButton', 'size', {'width': .2}),
                   ('qButton', 'animation', []), ('notice', 'conditionKey', '$wrong'),
                   ('notice', 'backgroundStyle', 'face'), ('label', 'fontWeight', 'bold'),
                   ('label', 'center', {'x': .9})]
        for node, field, value in changes:
            bad = copy.deepcopy(new)
            bad[node][field] = value
            with self.subTest(node=node, field=field), self.assertRaises(AssertionError):
                check_document(old, bad, target)

    def test_release_adds_step_without_altering_existing_steps(self):
        def steps(s):
            return yaml.safe_load(s)['jobs']['build-and-release']['steps']
        old = steps(subprocess.check_output(['git', 'show', 'origin/main:.github/workflows/cskin_release.yml'], cwd=REPO))
        new = steps((REPO / '.github/workflows/cskin_release.yml').read_text())
        for step in old:
            current = next(s for s in new if s['name'] == step['name'])
            if step.get('id') != 'all_files':
                self.assertEqual(step, current)
        added = [s for s in new if s['name'] not in {s['name'] for s in old}]
        self.assertEqual([s['id'] for s in added], ['color_gloss_dir'])
        script = added[0]['run']
        self.assertIn('--mode prerendered', script)
        self.assertIn('--mode source', script)
        self.assertIn('check_color_gloss.py', script)


if __name__ == '__main__':
    unittest.main()
