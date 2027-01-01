"""Mutate real emitted configurations and archives to exercise safety checks."""
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import _jsonnet
import yaml

import check_color_liquid as check


class LiquidChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='liquid-tests-')
        cls.output = Path(cls.temp.name)
        cls.skin = check.assembly.assemble(cls.output / 'source/color-liquid-a', 'test', 'a')
        cls.old = cls.document(check.SOURCE / 'jsonnet')
        cls.new = cls.document(cls.skin / 'jsonnet')
        cls.target = json.loads((check.SOURCE.parent / 'color-rime/targets.json').read_text())['pinyin_26_portrait']
        cls.archive = cls.output / 'source.cskin'
        check.assembly.color.package(cls.skin, cls.archive, preview_fn=check.assembly.preview, validate_fn=check.assembly.validate_package)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    @staticmethod
    def document(path):
        return yaml.safe_load(json.loads(_jsonnet.evaluate_snippet(str(path / 'test.jsonnet'),
            '(import "main.jsonnet")["light/pinyin_26_portrait.yaml"]', jpathdir=[str(path)])))

    def test_actual_document_passes(self):
        self.assertGreater(check.check_document(self.old, self.new, self.target), 0)
        check.check_contrast(self.new, self.target, self.skin, 'light')

    def reject_document(self, mutate):
        doc = copy.deepcopy(self.new)
        mutate(doc)
        with self.assertRaises((AssertionError, KeyError)):
            check.check_document(self.old, doc, self.target)

    def test_action_change_rejected(self):
        self.reject_document(lambda d: d['qButton'].update(action={'character': 'x'}))

    def test_touch_width_change_rejected(self):
        self.reject_document(lambda d: d['qButton'].update(size={'width': {'percentage': .2}}))

    def test_split_geometry_change_rejected(self):
        self.reject_document(lambda d: d['qButton']['split']['size']['width'].update(percentage=.2))

    def test_stack_geometry_change_rejected(self):
        self.reject_document(lambda d: d['keyboardStyle'].update(insets={'left': 4}))

    def test_notification_action_change_rejected(self):
        ref = self.new['qButton']['notification'][0]
        self.reject_document(lambda d: d[ref].update(action={'character': 'x'}))

    def test_wrong_pressed_image_rejected(self):
        ref = check.background_styles(self.new['qButton']['backgroundStyle'])[0]
        self.reject_document(lambda d: d[ref]['highlightImage'].update(image='b0_normal'))

    def test_missing_background_image_rejected(self):
        self.reject_document(lambda d: d['keyboardBackgroundStyle'].pop('normalImage'))

    def test_translucent_candidate_ink_rejected(self):
        doc = copy.deepcopy(self.new)
        doc['horizontalCandidateStyle']['textColor'] = '#10182010'
        with self.assertRaisesRegex(AssertionError, 'composited contrast'):
            check.check_contrast(doc, self.target, self.skin, 'light')

    def test_key_color_change_rejected_by_composite(self):
        doc = copy.deepcopy(self.new)
        ref = check.style_names(doc['qButton']['foregroundStyle'])[0]
        doc[ref]['normalColor'] = '#D8DFE6'
        with self.assertRaisesRegex(AssertionError, 'composited contrast'):
            check.check_contrast(doc, self.target, self.skin, 'light')

    def test_transparent_surface_over_unknown_background_fails(self):
        self.assertEqual(check.contrast_bounds('#FFFFFFF5', (0, 0, 0), (1, 1, 1)), 1)

    def test_opaque_low_contrast_fails(self):
        self.assertLess(check.contrast_bounds('#FFFFFF', (.8, .8, .8), (.8, .8, .8)), 3)

    def test_conservative_box_bound(self):
        from color_contrast import contrast
        low, high = (.1, .15, .2), (.2, .3, .4)
        bound = check.contrast_bounds('#FFFFFFF5', low, high)
        for rgb in (low, high, (.15, .225, .3)):
            actual = '#' + ''.join(f'{round(c * 255):02X}' for c in rgb)
            self.assertLessEqual(bound, contrast('#FFFFFFF5', actual, '#000000') + .01)

    def archive_mutation(self, mutate):
        with ZipFile(self.archive) as source:
            entries = [(entry, source.read(entry)) for entry in source.infolist()]
        entries = mutate(entries)
        memory = io.BytesIO()
        with ZipFile(memory, 'w') as bundle:
            for entry, data in entries:
                bundle.writestr(entry, data)
        memory.seek(0)
        with self.assertRaises((AssertionError, ValueError, KeyError)):
            check.assembly.validate_package(memory)

    def test_missing_directory_rejected(self):
        self.archive_mutation(lambda entries: entries[1:])

    def test_mismatched_display_name_rejected(self):
        def mutate(entries):
            return [(info, data.replace(b'name: color-liquid-a', b'name: color-liquid-c') if info.filename.endswith('/config.yaml') else data) for info, data in entries]
        self.archive_mutation(mutate)

    def test_mutated_asset_rejected(self):
        def mutate(entries):
            return [(info, data + b'changed' if info.filename.endswith('color-liquid-caps.png') else data) for info, data in entries]
        self.archive_mutation(mutate)

    def test_missing_copyright_rejected(self):
        self.archive_mutation(lambda entries: [(i, d) for i, d in entries if not i.filename.endswith('THIRD-PARTY-NOTICES.txt')])

    def test_source_import_change_rejected(self):
        def mutate(entries):
            return [(info, data + b'\nimport "missing.jsonnet"' if info.filename.endswith('jsonnet/main.jsonnet') else data) for info, data in entries]
        self.archive_mutation(mutate)

    def test_profile_mismatch_rejected(self):
        self.archive_mutation(lambda entries: [(i, b'"c"' if i.filename.endswith('liquid-profile.json') else d) for i, d in entries])

    def test_assets_deterministic(self):
        caps = check.assembly.caps
        first = caps.atlas_bytes('a', 'light')
        caps.atlas_bytes.cache_clear()
        self.assertEqual(first, caps.atlas_bytes('a', 'light'))
        first = caps.background_bytes('c', 'dark')
        caps.background_bytes.cache_clear()
        self.assertEqual(first, caps.background_bytes('c', 'dark'))

    def test_in_repo_output_rejected(self):
        with self.assertRaises(ValueError):
            check.assembly.assemble(check.REPO / 'color-liquid', profile='a')

    def test_collision_rejected(self):
        with self.assertRaises(FileExistsError):
            check.assembly.assemble(self.skin, profile='a')

    def test_invalid_profile_rejected(self):
        with self.assertRaises(ValueError):
            check.assembly.assemble(self.output / 'invalid/color-liquid', profile='b')

    def test_legacy_release_name_rejected(self):
        with self.assertRaisesRegex(ValueError, 'output name'):
            check.assembly.assemble(self.output / 'legacy/color-liquid', profile='a')

    def test_wrong_profile_name_rejected(self):
        with self.assertRaisesRegex(ValueError, 'output name'):
            check.assembly.assemble(self.output / 'mismatch/color-liquid-c', profile='a')

    def test_unused_inherited_files_absent(self):
        with ZipFile(self.archive) as bundle:
            self.assertFalse(any(n.endswith(('color-rime-overlay.libsonnet', 'COLOR-RIME-README.md'))
                                 for n in bundle.namelist()))


if __name__ == '__main__':
    unittest.main()
