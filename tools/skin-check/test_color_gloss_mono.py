"""Satin integration and negative cases, included by the existing gloss CI glob."""

import copy
import io
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from check_color_rime import load
import check_color_mono as mono


class MonoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="mono-test-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.out = Path(cls.temporary.name) / "check"
        runner = os.environ.get("RUNNER_TEMP")
        baseline = Path(runner) / "render" if runner else None
        if baseline and not (baseline / "config.yaml").exists():
            baseline = None
        cls.report = mono.run(cls.out, baseline=baseline)
        cls.targets = json.loads((mono.MONO.parent / "color-rime/targets.json").read_text())

    def test_all_configs_and_contrast_gates(self):
        result = self.report
        self.assertEqual(result["contrast"]["configs"], 32)
        self.assertEqual(result["precompiled_byte_differences"], 0)
        for theme in ("light", "dark"):
            self.assertGreaterEqual(result["contrast"]["keyface"][theme]["minimum"], 3)
            self.assertGreaterEqual(result["contrast"]["by_theme_em_box"][theme]["candidate"]["minimum"], 4.5)

    def test_all_columns_are_uniform(self):
        for theme in ("light", "dark"):
            e = mono.assembly.caps.engine(theme)
            pixels = [e.raw_keycap(b).getpixel((58, 66)) for b in range(10)]
            self.assertEqual(len(set(pixels[:8])), 1)
            self.assertEqual(pixels[8], pixels[9])
            self.assertNotEqual(pixels[0], pixels[8])
            self.assertLess(max(pixels[0][:3]) - min(pixels[0][:3]), 20)

    def test_original_gloss_renderer_is_not_mutated(self):
        from check_color_gloss import assembly as gloss
        self.assertEqual(gloss.caps.DESIGN["lighting"]["rim"], 0.46)
        self.assertNotEqual(gloss.caps.stops(0), gloss.caps.stops(1))

    def test_noise_and_curved_alpha_in_stretch_bands_are_rejected(self):
        verify = mono.inspector()
        e = mono.assembly.caps.engine("light")
        for landscape in (False, True):
            insets = e.DESIGN["landscape_insets"] if landscape else e.INSETS
            tile = e.raw_keycap(0)
            verify.check_slice_alpha(tile, insets, landscape)
            verify.check_slice_rgb(tile, insets)
            bad = tile.copy()
            bad.putpixel((58, 66), (255, 0, 0, 255))
            with self.assertRaisesRegex(AssertionError, "RGB varies"):
                verify.check_slice_rgb(bad, insets)
            bad.putpixel((58, 66), (0, 0, 0, 254))
            with self.assertRaisesRegex(AssertionError, "curved alpha"):
                verify.check_slice_alpha(bad, insets, landscape)

    def test_bowl_is_not_stretched_on_wide_landscape_keys(self):
        e = mono.assembly.caps.engine("light")
        for size in ((90, 129), (660, 144), (353, 112)):
            fitted = e.aspect_fit(e.bowl_image(0), size)
            box = fitted.getchannel("A").point(lambda a: 255 if a >= 128 else 0).getbbox()
            self.assertLessEqual(abs((box[2] - box[0]) - (box[3] - box[1])), 1)

    def test_actions_touch_fonts_and_bowl_layer_mutations_are_rejected(self):
        baseline = self.out / "baseline"
        if not baseline.exists():
            baseline = Path(os.environ["RUNNER_TEMP"]) / "render"
        old = load(baseline / "light/pinyin_26_portrait.yaml")
        new = load(self.out / "skin/render/light/pinyin_26_portrait.yaml")
        target = self.targets["pinyin_26_portrait"]
        verify = mono.inspector()
        verify.check_document(old, new, target)
        cases = [("qButton", "action", "space"), ("qButton", "size", {"width": 0.2}),
                 ("qButtonForegroundStyle", "fontSize", 24),
                 ("qButton", "foregroundStyle", ["qButtonForegroundStyle", "colorRime_glossBowl_0"]),
                 ("colorRime_glossBowl_0", "contentMode", "scaleToFill")]
        for node, field, value in cases:
            bad = copy.deepcopy(new)
            bad[node][field] = value
            with self.subTest(node=node, field=field), self.assertRaises(AssertionError):
                verify.check_document(old, bad, target)

    def test_payload_negative_cases_are_rejected(self):
        root = "color-mono"
        archive = self.out / "skin/color-mono_v-final.cskin"
        expected = mono.assembly.color.precompiled.tree_files(self.out / "skin/precompiled" / root)
        with ZipFile(archive) as good:
            entries = [(i, good.read(i)) for i in good.infolist()]
        for mutation in ("missing-directory", "source", "asset", "symlink"):
            memory = io.BytesIO()
            with ZipFile(memory, "w") as bad:
                for info, data in entries:
                    info = copy.copy(info)
                    if mutation == "missing-directory" and info.filename == root + "/light/":
                        continue
                    if mutation == "asset" and info.filename.endswith("color-gloss-caps.png"):
                        data += b"tampered"
                    if mutation == "symlink" and info.filename.endswith("demo.png"):
                        info.external_attr = 0o120777 << 16
                    bad.writestr(info, data)
                if mutation == "source":
                    bad.writestr(root + "/jsonnet/", b"")
                    bad.writestr(root + "/jsonnet/main.jsonnet", b"{}")
            memory.seek(0)
            with self.subTest(mutation=mutation), self.assertRaises((AssertionError, ValueError)):
                mono.assembly.validate_payload(memory, expected, root)

    def test_repacking_is_byte_reproducible(self):
        tree = self.out / "skin/precompiled/color-mono"
        rebuilt = self.out / "skin/repacked.cskin"
        mono.assembly.package(tree, rebuilt)
        self.assertEqual(rebuilt.read_bytes(), (self.out / "skin/color-mono_v-final.cskin").read_bytes())

    def test_wrong_name_profile_switch_and_overwrite_are_rejected(self):
        with self.assertRaises(ValueError):
            mono.assembly.assemble(self.out / "color-mono-a")
        with self.assertRaises(TypeError):
            mono.assembly.assemble(self.out / "color-mono", profile="b")
        with self.assertRaises(FileExistsError):
            mono.assembly.assemble(self.out / "skin/color-mono")

    def test_accepted_screenshot_is_byte_identical_in_both_packages(self):
        data = (mono.MONO / "demo.png").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "3d0aa7d6528dc89d8ba959556b6c1f043ef80d7f0436df61949e23d98bf0914c")
        with Image.open(io.BytesIO(data)) as image:
            self.assertEqual(image.size, (1320, 870))
            image.verify()
        for suffix in ("", "-src"):
            with ZipFile(self.out / "skin" / f"color-mono{suffix}_v-final.cskin") as bundle:
                self.assertEqual(bundle.read("color-mono/demo.png"), data)

    def test_valid_substituted_preview_rejected_even_if_expected_matches(self):
        png = io.BytesIO()
        Image.new("RGB", (1320, 870)).save(png, format="PNG")
        for mode, suffix in (("precompiled", ""), ("", "-src")):
            root = self.out / "skin" / mode / "color-mono"
            expected = mono.assembly.color.precompiled.tree_files(root)
            expected["demo.png"] = png.getvalue()
            memory = io.BytesIO()
            with ZipFile(self.out / "skin" / f"color-mono{suffix}_v-final.cskin") as good, ZipFile(memory, "w") as bad:
                for entry in good.infolist():
                    bad.writestr(entry, png.getvalue() if entry.filename.endswith("/demo.png") else good.read(entry))
            memory.seek(0)
            with self.subTest(mode=mode), self.assertRaisesRegex(AssertionError, "demo.png differs"):
                mono.assembly.validate_payload(memory, expected, "color-mono")

    def test_packaging_rejects_replaced_preview_in_each_assembled_mode(self):
        for mode in ("", "precompiled"):
            root = self.out / "skin" / mode / "color-mono"
            path = root / "demo.png"
            data = path.read_bytes()
            try:
                path.write_bytes(b"replaced preview")
                with self.subTest(mode=mode), self.assertRaisesRegex(AssertionError, "demo.png differs"):
                    mono.assembly.package(root, self.out / (mode + "-bad.cskin"))
            finally:
                path.write_bytes(data)

    def test_preview_uses_emitted_atlas_and_is_labelled_as_rendering(self):
        for theme in ("light", "dark"):
            path = self.out / "skin/previews" / f"color-mono-{theme}.png"
            with Image.open(path) as image:
                self.assertEqual(image.width, 1170)
                self.assertEqual(image.getpixel((0, 0)), (32, 35, 40))
                self.assertGreater(image.height, 900)


if __name__ == "__main__":
    unittest.main()
