"""Verify formalization cannot alter the approved keyboard payload."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from check_gloss_payload import compare, compare_dark, compare_preview


class FormalPayloadTests(unittest.TestCase):
    def test_light_revision_keeps_entire_dark_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = [Path(tmp) / n for n in ['before.cskin', 'after.cskin']]
            self.bundle(before, 'color-gloss')
            self.bundle(after, 'color-gloss', {'light/keyboard.yaml': b'white ink',
                                             'version.txt': b'v-final2'})
            self.assertEqual(compare_dark(before, after)['identical_dark_files'], 2)
            for changes in [{'dark/keyboard.yaml': b'changed'},
                            {'dark/resources/caps.png': b'changed'},
                            {'dark/resources/extra.png': b'new'}]:
                self.bundle(after, 'color-gloss', changes)
                with self.subTest(changes=changes), self.assertRaises(AssertionError):
                    compare_dark(before, after)

    def bundle(self, path, root, changes=None):
        payload = {'config.yaml': ('name: ' + root + '\n').encode(),
                   'version.txt': b'trial', 'README.md': b'instructions', 'demo.png': b'old preview',
                   'dark/keyboard.yaml': b'action: enter\n',
                   'light/keyboard.yaml': b'action: enter\n',
                   'dark/resources/caps.png': b'approved-image'}
        payload.update(changes or {})
        with ZipFile(path, 'w') as z:
            z.writestr(root + '/', b'')
            for name, data in payload.items():
                z.writestr(root + '/' + name, data)

    def test_only_name_version_and_readme_may_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = [Path(tmp) / n for n in ['before.cskin', 'after.cskin']]
            self.bundle(before, 'color-gloss-a')
            self.bundle(after, 'color-gloss', {'version.txt': b'v-final', 'README.md': b'clean old skins first',
                                             'demo.png': b'device screenshot'})
            result = compare(before, after)
            self.assertEqual(result['byte_differences'], 0)
            self.assertEqual(result['identical_dark_files'], 2)

    def test_rejects_keyboard_resource_and_extra_config_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = [Path(tmp) / n for n in ['before.cskin', 'after.cskin']]
            self.bundle(before, 'color-gloss-a')
            for changes in [
                {'dark/keyboard.yaml': b'action: space\n'},
                {'light/keyboard.yaml': b'action: space\n'},
                {'dark/resources/caps.png': b'different-image'},
                {'config.yaml': b'name: color-gloss\nextra: true\n'},
            ]:
                self.bundle(after, 'color-gloss', changes)
                with self.subTest(changes=changes), self.assertRaises(AssertionError):
                    compare(before, after)

    def test_preview_revision_allows_only_demo_version_and_readme(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = [Path(tmp) / n for n in ['before.cskin', 'after.cskin']]
            self.bundle(before, 'color-gloss')
            changes = {'demo.png': b'device screenshot', 'version.txt': b'v-final4',
                       'README.md': b'left dark, right light'}
            self.bundle(after, 'color-gloss', changes)
            result = compare_preview(before, after)
            self.assertEqual(result['changed_files'], sorted(changes))
            for name in ('config.yaml', 'dark/keyboard.yaml', 'light/keyboard.yaml',
                         'dark/resources/caps.png', 'extra.png'):
                data = b'name: color-gloss\nextra: true\n' if name == 'config.yaml' else b'changed'
                self.bundle(after, 'color-gloss', changes | {name: data})
                with self.subTest(name=name), self.assertRaises(AssertionError):
                    compare_preview(before, after)

    def test_preview_revision_rejects_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = [Path(tmp) / n for n in ['before.cskin', 'after.cskin']]
            self.bundle(before, 'color-gloss')
            with ZipFile(before) as src, ZipFile(after, 'w') as dest:
                for info in src.infolist():
                    if not info.filename.endswith('demo.png'):
                        dest.writestr(info, src.read(info))
            with self.assertRaisesRegex(AssertionError, 'file set changed'):
                compare_preview(before, after)
