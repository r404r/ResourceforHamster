"""Reject valid but substituted preview images in either package mode."""
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image
from check_color_gloss import assembly


class PreviewTests(unittest.TestCase):
    def test_committed_screenshot_matches_accepted_attachment(self):
        data = (assembly.HERE / 'demo.png').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         '34efb77860970ecc1aeb70377e8445718f41c75c3899d2a0005880974fbc3787')
        with Image.open(io.BytesIO(data)) as image:
            self.assertEqual(image.size, (1320, 870))
            image.verify()

    def test_copy_preserves_all_bytes_and_replaces_local_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / 'demo.png').write_bytes(b'local rendered preview')
            assembly.copy_demo(output)
            self.assertEqual((output / 'demo.png').read_bytes(),
                             (assembly.HERE / 'demo.png').read_bytes())

    def bundle(self, archive, data):
        with ZipFile(archive, 'w') as bundle:
            bundle.writestr('color-gloss/', b'')
            bundle.writestr('color-gloss/config.yaml', b'name: color-gloss\n')
            bundle.writestr('color-gloss/demo.png', data)

    def test_source_validator_rejects_substituted_valid_png(self):
        image = io.BytesIO()
        Image.new('RGB', (1320, 870)).save(image, format='PNG')
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'source.cskin'
            self.bundle(archive, image.getvalue())
            with self.assertRaisesRegex(AssertionError, 'demo.png differs'):
                assembly.validate_package(archive)

    def test_package_checks_demo_after_source_and_prerendered_packaging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for mode in ('source', 'prerendered'):
                archive = root / (mode + '.cskin')
                for data in ((assembly.HERE / 'demo.png').read_bytes(), b'changed'):
                    def package_fixture(output, target, **kwargs):
                        self.bundle(target, data)

                    with self.subTest(mode=mode, accepted=data != b'changed'), patch.object(
                        assembly.color, 'package', side_effect=package_fixture
                    ):
                        if data == b'changed':
                            with self.assertRaisesRegex(AssertionError, 'demo.png differs'):
                                assembly.package(root / mode / 'color-gloss', archive)
                        else:
                            assembly.package(root / mode / 'color-gloss', archive)
