#!/usr/bin/env python3
"""Reject damaged source-free packages without relying on an expensive render."""
import io
import unittest
from zipfile import ZipFile

from PIL import Image

from prerender import keyboard_files, validate_package


class PrerenderedTests(unittest.TestCase):
    def setUp(self):
        png = io.BytesIO()
        Image.new('RGB', (2, 2)).save(png, format='PNG')
        self.files = {
            'config.yaml': b'name: color-rime\npinyin:\n  phone:\n    portrait: pinyin\n',
            'dark/pinyin.yaml': b'keyboardLayout: []\n',
            'light/pinyin.yaml': b'keyboardLayout: []\n',
            'dark/resources/key.png': png.getvalue(),
            'light/resources/key.png': png.getvalue(),
            'demo.png': png.getvalue(), 'README.md': b'usage\n',
        }
        self.directories = ['color-rime/', 'color-rime/dark/', 'color-rime/light/',
                            'color-rime/dark/resources/', 'color-rime/light/resources/']

    def archive(self, files=None, directories=None, extra=None):
        memory = io.BytesIO()
        with ZipFile(memory, 'w') as bundle:
            for name in self.directories if directories is None else directories:
                bundle.writestr(name, b'')
            for name, data in (self.files if files is None else files).items():
                bundle.writestr('color-rime/' + name, data)
            if extra:
                bundle.writestr(*extra)
        memory.seek(0)
        return memory

    def test_valid_archive(self):
        self.assertEqual(validate_package(self.archive(), self.files, 'color-rime'), 7)

    def test_missing_either_theme_is_rejected(self):
        for theme in ('dark', 'light'):
            files = self.files.copy()
            del files[theme + '/pinyin.yaml']
            with self.subTest(theme=theme), self.assertRaisesRegex(ValueError, 'missing keyboard'):
                validate_package(self.archive(files), files, 'color-rime')

    def test_config_reference_without_files_is_rejected(self):
        files = self.files | {'config.yaml': self.files['config.yaml'].replace(b'pinyin\n', b'other\n')}
        with self.assertRaisesRegex(ValueError, 'missing keyboard'):
            validate_package(self.archive(files), files, 'color-rime')

    def test_source_is_rejected_even_when_manifest_includes_it(self):
        for name in ('jsonnet/main.jsonnet', 'main.jsonnet', 'overlay.libsonnet'):
            files = self.files | {name: b'{}'}
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_package(self.archive(files), files, 'color-rime')
        with self.assertRaises(ValueError):
            validate_package(self.archive(directories=self.directories + ['color-rime/jsonnet/']), self.files, 'color-rime')

    def test_byte_change_is_rejected(self):
        for name in ('config.yaml', 'light/pinyin.yaml', 'dark/resources/key.png', 'README.md'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'bytes differ'):
                validate_package(self.archive(self.files | {name: self.files[name] + b'\n'}), self.files, 'color-rime')

    def test_missing_or_extra_file_is_rejected(self):
        missing = self.files.copy()
        del missing['dark/resources/key.png']
        for files in (missing, self.files | {'unexpected.yaml': b'{}'}):
            with self.assertRaises(ValueError):
                validate_package(self.archive(files), self.files, 'color-rime')

    def test_directory_entries_and_first_entry_are_required(self):
        for directories in ([], self.directories[1:], self.directories[:-1],
                            self.directories[1:] + self.directories[:1]):
            with self.assertRaises(ValueError):
                validate_package(self.archive(directories=directories), self.files, 'color-rime')

    def test_namespace_and_duplicates_are_rejected(self):
        for name in ('other/file', 'color-rime/../file', '/color-rime/file',
                     'color-rime//file', 'color-rime/./file', 'color-rime\\file',
                     'color-rime/README.md'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_package(self.archive(extra=(name, b'bad')), self.files, 'color-rime')

    def test_invalid_preview_and_yaml_are_rejected(self):
        for name, value in [('demo.png', b'bad'), ('light/pinyin.yaml', b'[]'), ('config.yaml', b'[]')]:
            files = self.files | {name: value}
            with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                validate_package(self.archive(files), files, 'color-rime')

    def test_keyboard_references_include_custom_keyboard_and_pad(self):
        self.assertEqual(keyboard_files({'name': 'test', 'custom': {'pad': {'floating': 'extra'}}}),
                         {'dark/extra.yaml', 'light/extra.yaml'})
        for value in ('../bad', '/bad', 'bad\\file', '', '.', '..', ['bad']):
            with self.subTest(value=value), self.assertRaises(ValueError):
                keyboard_files({'pinyin': {'phone': {'portrait': value}}})


if __name__ == '__main__':
    unittest.main()
