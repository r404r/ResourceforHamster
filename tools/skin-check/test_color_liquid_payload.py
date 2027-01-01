"""Protect the approved appearance while allowing only the formal rename."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from check_liquid_payload import compare


class PayloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.before = self.root / 'before.cskin'
        self.after = self.root / 'after.cskin'
        self.payload = {'config.yaml': b'name: color-liquid-a\nauthor: original\n',
                        'version.txt': b'v-final', 'README.md': b'original instructions',
                        'light/pinyin_26_portrait.yaml': b'qButton: {action: q}\n',
                        'dark/resources/field.png': b'approved pixels', 'demo.png': b'approved preview'}
        self.write(self.before, 'color-liquid-a', self.payload)
        self.formal = self.payload | {'config.yaml': b'name: color-liquid\nauthor: original\n',
                                     'version.txt': b'v-single', 'README.md': b'new instructions'}

    @staticmethod
    def write(path, name, payload):
        with ZipFile(path, 'w') as bundle:
            bundle.writestr(name + '/', b'')
            for rel, data in payload.items():
                bundle.writestr(name + '/' + rel, data)

    def compare(self, payload):
        self.write(self.after, 'color-liquid', payload)
        return compare(self.before, self.after)

    def test_rename_version_and_instructions_allowed(self):
        result = self.compare(self.formal)
        self.assertEqual(result['changed_files'], ['README.md', 'config.yaml', 'version.txt'])
        self.assertEqual(result['identical_payload_files'], 3)

    def test_config_other_change_rejected(self):
        with self.assertRaisesRegex(AssertionError, 'config changed beyond name'):
            self.compare(self.formal | {'config.yaml': b'name: color-liquid\nauthor: changed\n'})

    def test_renderer_quoted_name_allowed(self):
        self.write(self.before, 'color-liquid-a', self.payload | {
            'config.yaml': b'author: "original"\nname: "color-liquid-a"\n'})
        self.compare(self.formal | {'config.yaml': b'author: "original"\nname: "color-liquid"\n'})

    def test_config_reserialization_rejected(self):
        with self.assertRaisesRegex(AssertionError, 'config changed beyond name'):
            self.compare(self.formal | {'config.yaml': b'author: original\nname: color-liquid\n'})

    def test_yaml_image_and_demo_change_rejected(self):
        for name in ('light/pinyin_26_portrait.yaml', 'dark/resources/field.png', 'demo.png'):
            with self.subTest(name=name), self.assertRaisesRegex(AssertionError, 'payload changed'):
                self.compare(self.formal | {name: b'changed'})

    def test_added_file_rejected(self):
        with self.assertRaisesRegex(AssertionError, 'payload changed'):
            self.compare(self.formal | {'extra.png': b'extra'})

    def test_removed_file_rejected(self):
        with self.assertRaisesRegex(AssertionError, 'payload changed'):
            self.compare({k: v for k, v in self.formal.items() if k != 'demo.png'})

    def test_wrong_root_rejected(self):
        self.write(self.after, 'incorrect', self.formal)
        with self.assertRaisesRegex(AssertionError, 'invalid root'):
            compare(self.before, self.after)


if __name__ == '__main__':
    unittest.main()
