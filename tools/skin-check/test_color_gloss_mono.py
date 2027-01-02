"""Satin integration and negative cases, included by the existing gloss CI glob."""

import copy
import io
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
        cls.report = mono.run(cls.out, baseline=baseline, previews=False)
        cls.targets = json.loads((mono.MONO.parent / "color-rime/targets.json").read_text())

    def test_both_profiles_pass_all_configs_and_contrast_gates(self):
        for result in self.report["profiles"]:
            self.assertEqual(result["contrast"]["configs"], 32)
            self.assertEqual(result["precompiled_byte_differences"], 0)
            for theme in ("light", "dark"):
                self.assertGreaterEqual(result["contrast"]["keyface"][theme]["minimum"], 3)
                self.assertGreaterEqual(result["contrast"]["by_theme_em_box"][theme]["candidate"]["minimum"], 4.5)

    def test_dark_payload_is_identical_in_both_profiles(self):
        self.assertGreater(self.report["identical_dark_files"], 16)

    def test_light_profiles_are_visibly_distinct_and_all_columns_are_uniform(self):
        faces = []
        for profile in ("a", "b"):
            e = mono.assembly.caps.engine(profile, "light")
            pixels = [e.raw_keycap(b).getpixel((58, 66)) for b in range(10)]
            self.assertEqual(len(set(pixels[:8])), 1)
            self.assertEqual(pixels[8], pixels[9])
            self.assertNotEqual(pixels[0], pixels[8])
            self.assertLess(max(pixels[0][:3]) - min(pixels[0][:3]), 20)
            faces.append(pixels[0][:3])
        self.assertGreater(sum(faces[1]) / 3 - sum(faces[0]) / 3, 100)

    def test_original_gloss_renderer_is_not_mutated(self):
        from check_color_gloss import assembly as gloss
        self.assertEqual(gloss.caps.DESIGN["lighting"]["rim"], 0.46)
        self.assertNotEqual(gloss.caps.stops(0), gloss.caps.stops(1))

    def test_noise_and_curved_alpha_in_stretch_bands_are_rejected(self):
        verify = mono.inspector("a")
        e = mono.assembly.caps.engine("a", "light")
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
        e = mono.assembly.caps.engine("a", "light")
        for size in ((90, 129), (660, 144), (353, 112)):
            fitted = e.aspect_fit(e.bowl_image(0), size)
            box = fitted.getchannel("A").point(lambda a: 255 if a >= 128 else 0).getbbox()
            self.assertLessEqual(abs((box[2] - box[0]) - (box[3] - box[1])), 1)

    def test_actions_touch_fonts_and_bowl_layer_mutations_are_rejected(self):
        baseline = self.out / "baseline"
        if not baseline.exists():
            baseline = Path(os.environ["RUNNER_TEMP"]) / "render"
        old = load(baseline / "light/pinyin_26_portrait.yaml")
        new = load(self.out / "a/render/light/pinyin_26_portrait.yaml")
        target = self.targets["pinyin_26_portrait"]
        verify = mono.inspector("a")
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
        root = "color-mono-a"
        archive = self.out / "a/color-mono-a_v-r1.cskin"
        expected = mono.assembly.color.precompiled.tree_files(self.out / "a/precompiled" / root)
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
        tree = self.out / "a/precompiled/color-mono-a"
        rebuilt = self.out / "a/repacked.cskin"
        mono.assembly.package(tree, rebuilt)
        self.assertEqual(rebuilt.read_bytes(), (self.out / "a/color-mono-a_v-r1.cskin").read_bytes())

    def test_output_profile_mismatch_and_overwrite_are_rejected(self):
        with self.assertRaises(ValueError):
            mono.assembly.assemble(self.out / "color-mono-a", profile="b")
        with self.assertRaises(ValueError):
            mono.assembly.assemble(self.out / "color-mono-a", profile="unknown")
        with self.assertRaises(FileExistsError):
            mono.assembly.assemble(self.out / "a/color-mono-a", profile="a")

    def test_preview_uses_emitted_atlas_and_is_labelled_as_rendering(self):
        for profile in ("a", "b"):
            for theme in ("light", "dark"):
                path = self.out / profile / "previews" / f"color-mono-{profile}-{theme}.png"
                with Image.open(path) as image:
                    self.assertEqual(image.width, 1170)
                    self.assertEqual(image.getpixel((0, 0)), (32, 35, 40))
                    self.assertGreater(image.height, 900)


if __name__ == "__main__":
    unittest.main()
