"""Regression checks for preserved interaction, opaque optics and release isolation."""

import copy
import subprocess
import unittest
from pathlib import Path

import yaml

from check_color_gloss import (
    assembly,
    check_document,
    check_slice_alpha,
    contrast_bounds,
    composite_bounds,
)

REPO = Path(__file__).resolve().parents[2]


class GlossTests(unittest.TestCase):
    def test_all_corners_preserved_at_narrow_and_wide_sizes(self):
        c = assembly.caps
        left, right, top, bottom = [
            c.INSETS[k] for k in ("left", "right", "top", "bottom")
        ]
        tw, th = c.TILE
        for pressed in (False, True):
            for kind in c.KINDS:
                tile = c.keycap(9, pressed, kind)
                check_slice_alpha(tile, c.INSETS)
                for width, height in ((90, 120), (102, 144), (660, 144)):
                    resized = assembly.nine_slice(tile, c.INSETS, (width, height))
                    for a, b in [
                        ((0, 0, left, top), (0, 0, left, top)),
                        ((tw - right, 0, tw, top), (width - right, 0, width, top)),
                        (
                            (0, th - bottom, left, th),
                            (0, height - bottom, left, height),
                        ),
                        (
                            (tw - right, th - bottom, tw, th),
                            (width - right, height - bottom, width, height),
                        ),
                    ]:
                        with self.subTest(
                            kind=kind,
                            pressed=pressed,
                            size=(width, height),
                            corner=a,
                        ):
                            self.assertEqual(
                                tile.crop(a).tobytes(), resized.crop(b).tobytes()
                            )

    def test_curved_stretch_band_and_original_insets_rejected(self):
        c = assembly.caps
        cap = c.keycap(9)
        for bad in (
            {"top": 22, "bottom": 12, "left": 18, "right": 8},
            c.INSETS | {"bottom": 1},
        ):
            with self.subTest(insets=bad), self.assertRaisesRegex(
                AssertionError, "curved alpha"
            ):
                check_slice_alpha(cap, bad)
        bad = cap.copy()
        bad.putpixel((c.TILE[0] // 2, c.TILE[1] // 2), (0, 0, 0, 254))
        with self.assertRaisesRegex(AssertionError, "curved alpha"):
            check_slice_alpha(bad, c.INSETS)

    def test_opaque_center_and_pressed_state(self):
        c = assembly.caps
        center = tuple(v // 2 for v in c.TILE)
        for band in range(10):
            cap = c.keycap(band)
            down = c.keycap(band, True)
            self.assertEqual(cap.getpixel(center)[3], 255)
            self.assertEqual(down.getpixel(center)[3], 255)
            self.assertNotEqual(cap.tobytes(), down.tobytes())
            self.assertLess(
                sum(down.getpixel(center)[:3]), sum(cap.getpixel(center)[:3])
            )

    def test_wide_reflection_is_horizontal_band(self):
        c = assembly.caps
        y = (
            c.DESIGN["shape"]["margin_y"]
            + (c.TILE[1] - 2 * c.DESIGN["shape"]["margin_y"])
            * c.DESIGN["lighting"]["reflection_y"]
        )
        for x in range(c.TILE[0]):
            self.assertAlmostEqual(
                c.reflection(x, y, kind="wide"),
                c.reflection(c.TILE[0] / 2, y, kind="wide"),
            )
        for key in (
            "spaceButton",
            "spaceFirstButton",
            "shiftButton",
            "enterButton",
            "123Button",
            "collectionCell",
        ):
            self.assertEqual(c.kind(key), "wide")
        self.assertEqual(c.kind("qButton"), "round")
        self.assertEqual(c.kind("aButton"), "round")

    def test_round_reflection_is_large_and_centered(self):
        c = assembly.caps
        cx = c.TILE[0] / 2
        cy = (
            c.DESIGN["shape"]["margin_y"]
            + (c.TILE[1] - 2 * c.DESIGN["shape"]["margin_y"])
            * c.DESIGN["lighting"]["reflection_y"]
        )
        r = (c.TILE[0] - 2 * c.DESIGN["shape"]["margin_x"]) * 0.84 / 2
        self.assertGreater(c.reflection(cx, cy), 0)
        self.assertEqual(c.reflection(cx - r - 1, cy), 0)
        self.assertGreater(c.reflection(cx - r + 2, cy), 0)
        self.assertAlmostEqual(c.reflection(cx - 10, cy), c.reflection(cx + 10, cy))

    def test_reference_midpoints_preserved(self):
        c = assembly.caps
        center = tuple(v // 2 for v in c.TILE)
        for band in range(10):
            cap = c.keycap(band)
            target = c.rgb(c.DESIGN["reference_stops"][band][1])
            self.assertLessEqual(max(abs(x-y) for x,y in zip(cap.getpixel(center)[:3], target)), 6)

    def test_function_and_space_midpoints_use_their_actual_wide_images(self):
        c = assembly.caps
        center = tuple(v // 2 for v in c.TILE)
        for band in (8, 9):
            cap = c.keycap(band, kind="wide")
            target = c.rgb(c.DESIGN["reference_stops"][band][1])
            self.assertLessEqual(
                max(abs(x - y) for x, y in zip(cap.getpixel(center)[:3], target)), 6
            )

    def test_notification_text_and_icon_scale_change_coverage(self):
        c = assembly.caps
        basic = {
            "fontSize": 20,
            "text": "a",
            "center": {"x": 0.5, "y": 0.54},
            "buttonStyleType": "text",
        }
        a = c.glyph_box(basic, c.TILE)
        b = c.glyph_box(basic | {"text": "[a]"}, c.TILE)
        self.assertLess(b[0], a[0])
        self.assertGreater(b[2], a[2])
        icon = basic | {"buttonStyleType": "systemImage", "targetScale": 0.7}
        icon_box = c.glyph_box(icon, c.TILE)
        self.assertGreaterEqual(icon_box[3] - icon_box[1], 60)
        enlarged = c.glyph_box(icon | {"targetScale": 1.5}, c.TILE)
        self.assertGreater(enlarged[3] - enlarged[1], icon_box[3] - icon_box[1])

    def test_preview_respects_actual_height_bounds_and_gaps(self):
        doc = {
            "keyboardHeight": 240,
            "preeditHeight": 15,
            "toolbarHeight": 50,
            "main": {"size": {"height": {"percentage": 0.73}}},
            "keyboardLayout": [
                {
                    "HStack": {
                        "style": "main",
                        "subviews": [
                            {
                                "HStack": {
                                    "subviews": [
                                        {"Cell": "aButton"},
                                        {"Cell": "sButton"},
                                        {},
                                    ]
                                }
                            }
                        ],
                    }
                }
            ],
            "aButton": {
                "size": {"width": {"percentage": 0.15}},
                "bounds": {"width": "2/3", "alignment": "right"},
            },
            "sButton": {"size": {"width": {"percentage": 0.1}}},
        }
        frames = assembly.layout_frames(doc)
        self.assertEqual(frames[0]["cell"], [0, 65, 58.5, 175.2])
        self.assertEqual(frames[0]["visible"], [19.5, 65, 39.0, 175.2])
        self.assertEqual(frames[1]["cell"][0], 58.5)

    def test_themes_separate_chrome_and_preserve_key_ink(self):
        themes = assembly.caps.palette()
        self.assertEqual(themes["dark"]["canvas"], "#171719")
        self.assertEqual(themes["light"]["canvas"], "#D0D3DA")
        self.assertEqual(themes["light"]["chrome_ink"], "#000000")
        self.assertEqual(themes["light"]["ink"], "#F9FDFE")
        self.assertEqual(themes["dark"]["ink"], "#F9FDFE")
        self.assertEqual(assembly.caps.band("spaceButton", 0), 9)
        self.assertEqual(assembly.caps.band("shiftButton", 4), 8)
        self.assertEqual(assembly.caps.band("qButton", 3), 3)

    def test_landscape_protects_corners_below_actual_function_row(self):
        c = assembly.caps
        insets = c.DESIGN["landscape_insets"]
        self.assertLess(insets["top"] + insets["bottom"], 205 * 0.17 * 3)
        for theme in ("light", "dark"):
            for pressed in (False, True):
                for kind in c.KINDS:
                    tile = c.keycap(9, pressed, kind, theme)
                    check_slice_alpha(tile, insets, landscape=True)
                    resized = c.nine_slice(tile, insets, (253, 105))
                    self.assertEqual(tile.crop((0, 0, 44, 48)).tobytes(),
                                     resized.crop((0, 0, 44, 48)).tobytes())

    def test_composited_contrast_rejects_bright_surface(self):
        low, high = composite_bounds((250, 250, 250, 255), (0.01,) * 3, (0.1,) * 3)
        self.assertLess(contrast_bounds("#FFFFFF", low, high), 3)
        low, high = composite_bounds((255, 255, 255, 0), (0.02,) * 3, (0.02,) * 3)
        self.assertGreater(contrast_bounds("#FFFFFF", low, high), 4.5)

    def test_checker_rejects_interaction_geometry_and_font_changes(self):
        face = {"buttonStyleType": "geometry", "insets": {"left": 2.5}}
        old = {
            "keyboardLayout": [{"HStack": {"subviews": [{"Cell": "qButton"}]}}],
            "qButton": {
                "action": {"character": "q"},
                "backgroundStyle": "face",
                "foregroundStyle": "label",
                "size": {"width": 0.1},
                "animation": ["press"],
                "notification": ["notice"],
            },
            "notice": {"conditionKey": "$hasPreedit", "backgroundStyle": "face"},
            "face": face,
            "label": {"fontWeight": "regular", "center": {"x": 0.5}},
            "keyboardBackgroundStyle": {"buttonStyleType": "geometry"},
        }
        target = {
            "keys": {"qButton": {"m": 0, "allBackgrounds": ["face"]}},
            "backgrounds": ["face"],
            "canvas": ["keyboardBackgroundStyle"],
        }
        new = copy.deepcopy(old)

        def material(band):
            return face | {
                "buttonStyleType": "fileImage",
                "contentMode": "scaleToFill",
                "normalImage": {
                    "file": "color-gloss-caps",
                    "image": f'b{band}_{"wide" if band == 8 else "round"}_normal',
                },
                "highlightImage": {
                    "file": "color-gloss-caps",
                    "image": f'b{band}_{"wide" if band == 8 else "round"}_pressed',
                },
            }

        new["face"] = material(8)
        new["colorRime_qButton_face"] = material(0)
        new["qButton"]["backgroundStyle"] = new["notice"]["backgroundStyle"] = (
            "colorRime_qButton_face"
        )
        new["qButton"]["foregroundStyle"] = ["colorRime_glossBowl_0", "label"]
        new["keyboardBackgroundStyle"] = {
            "buttonStyleType": "fileImage",
            "normalImage": {"file": "color-gloss-field", "image": "field"},
        }
        new["colorRime_glossBowl_0"] = {
            "buttonStyleType": "fileImage", "contentMode": "scaleAspectFit",
            "insets": assembly.caps.DESIGN["bowl"]["insets"],
            "center": assembly.caps.DESIGN["bowl"]["center"],
            "normalImage": {"file": "color-gloss-bowls", "image": "b0_normal"},
            "highlightImage": {"file": "color-gloss-bowls", "image": "b0_pressed"},
        }
        check_document(old, new, target)
        changes = [
            ("qButton", "action", "space"),
            ("qButton", "size", {"width": 0.2}),
            ("qButton", "animation", []),
            ("notice", "conditionKey", "$wrong"),
            ("notice", "backgroundStyle", "face"),
            ("label", "fontWeight", "bold"),
            ("label", "center", {"x": 0.9}),
            ("qButton", "foregroundStyle", ["label", "colorRime_glossBowl_0"]),
            ("colorRime_glossBowl_0", "contentMode", "scaleToFill"),
        ]
        for node, field, value in changes:
            bad = copy.deepcopy(new)
            bad[node][field] = value
            with self.subTest(node=node, field=field), self.assertRaises(
                AssertionError
            ):
                check_document(old, bad, target)

    def test_release_adds_step_without_altering_existing_steps(self):
        def steps(s):
            return yaml.safe_load(s)["jobs"]["build-and-release"]["steps"]

        old = steps(
            subprocess.check_output(
                ["git", "show", "origin/main:.github/workflows/cskin_release.yml"],
                cwd=REPO,
            )
        )
        new = steps((REPO / ".github/workflows/cskin_release.yml").read_text())
        self.assert_release_steps(old, new)
        # A main checkout already contains the step; all assertions still run.
        self.assert_release_steps(new, new)

    def assert_release_steps(self, old, new):
        for step in old:
            current = next(s for s in new if s["name"] == step["name"])
            if step.get("id") != "all_files":
                self.assertEqual(step, current)
        added = [s for s in new if s["name"] not in {s["name"] for s in old}]
        expected = [key for key in ("color_gloss_dir", "color_mono_dir")
                    if not any(s.get("id") == key for s in old)]
        self.assertEqual([s["id"] for s in added], expected)
        gloss = [s for s in new if s.get("id") == "color_gloss_dir"]
        self.assertEqual(len(gloss), 1)
        script = gloss[0]["run"]
        self.assertIn("--mode prerendered", script)
        self.assertIn("--mode source", script)
        self.assertIn("check_color_gloss.py", script)


class ThemeDiagnosticsTests(unittest.TestCase):
    def test_nested_actual_landscape_sizes_keep_borders_within_shortest_row(self):
        from gloss_layout import key_sizes

        doc = {
            "keyboardHeight": 205,
            "function": {"size": {"height": {"percentage": 0.17}}},
            "main": {"size": {"height": {"percentage": 0.73}}},
            "left": {"size": {"width": "2/5"}},
            "key": {"size": {"width": "146/784"}},
            "keyboardLayout": [
                {"HStack": {"style": "function", "subviews": [{"Cell": "tool"}]}},
                {"HStack": {"style": "main", "subviews": [
                    {"VStack": {"style": "left", "subviews": [
                        {"HStack": {"subviews": [{"Cell": "key"}]}}
                        for _ in range(4)
                    ]}}
                ]}},
            ],
        }
        sizes = key_sizes(doc, 844)
        self.assertEqual(sizes["tool"], {(2532, 105)})
        self.assertEqual(sizes["key"], {(189, 112)})
        self.assertEqual(key_sizes({"keyboardLayout": []}, 844), {})

    def test_main_only_reports_in_both_themes(self):
        from unittest.mock import patch
        import check_color_gloss as checker

        doc = {"keyboardHeight": 205,
               "keyboardLayout": [{"HStack": {"subviews": [{"Cell": "key"}]}}],
               "key": {"foregroundStyle": "fg"},
               "fg": {"buttonStyleType": "text", "fontSize": 20,
                      "text": "x", "normalColor": "#FFFFFF"}}
        target = {"foregrounds": ["fg"], "ink": []}
        with patch.object(checker, "asset_bounds", return_value=((0.7,) * 3, (0.7,) * 3, {})), patch.object(checker, "REPORT_ONLY_CONTRAST", False):
            result = checker.check_contrast(doc, target, Path("unused"), "dark")
            self.assertLess(result["key"]["minimum"], 3)
            result = checker.check_contrast(doc, target, Path("unused"), "light")
            self.assertLess(result["key"]["minimum"], 3)

    def test_diagnostic_mode_records_failure_and_strict_mode_rejects_it(self):
        from unittest.mock import patch
        import check_color_gloss as checker

        candidate = {field: "#FFFFFF" for field in (
            "textColor", "commentColor", "indexColor", "preferredTextColor",
            "preferredCommentColor", "preferredIndexColor",
        )}
        doc = {"horizontalCandidateStyle": candidate, "keyboardLayout": [], "keyboardHeight": 205}
        target = {"foregrounds": [], "ink": []}
        with patch.object(checker, "asset_bounds", return_value=((0.7,) * 3, (0.7,) * 3, {})):
            with patch.object(checker, "REPORT_ONLY_CONTRAST", False):
                with self.assertRaisesRegex(AssertionError, "composited contrast"):
                    checker.check_contrast(doc, target, Path("unused"), "light")
            with patch.object(checker, "REPORT_ONLY_CONTRAST", True):
                result = checker.check_contrast(doc, target, Path("unused"), "light")
                self.assertLess(result["candidate"]["minimum"], 4.5)
                self.assertTrue(checker.CONTRAST_FAILURES)

    def test_standalone_key_notification_does_not_become_toolbar(self):
        from unittest.mock import patch
        import check_color_gloss as checker

        doc = {"keyboardLayout": [], "keyboardHeight": 205,
               "notice": {"foregroundStyle": "fg", "backgroundStyle": "face"},
               "fg": {"buttonStyleType": "text", "fontSize": 20,
                      "text": "Search", "normalColor": "#F9FDFE"},
               "face": {"buttonStyleType": "fileImage", "normalImage": {
                   "file": "color-gloss-caps", "image": "cap"}}}
        with patch.object(checker, "asset_bounds", return_value=((0.7,) * 3, (0.7,) * 3, {})), \
             patch.object(checker, "label_surface", return_value=[((0.7,) * 3, (0.7,) * 3)]):
            result = checker.check_contrast(doc, {"foregrounds": ["fg"], "ink": []}, Path("unused"), "light")
            self.assertLess(result["key"]["minimum"], 3)
            self.assertEqual(result["toolbar"]["count"], 0)


class DarkInkTests(unittest.TestCase):
    def test_surface_extrema_reject_black_ink_over_a_dark_pixel(self):
        from unittest.mock import patch
        from PIL import Image
        import check_color_gloss as checker

        tile = Image.new("RGBA", (2, 1))
        tile.putdata([(0, 0, 0, 255), (255, 255, 255, 255)])
        checker.full_surface.cache_clear()
        with patch.object(checker, "asset_bounds", return_value=((0.7,) * 3, (0.7,) * 3, {"mixed": tile})):
            surfaces = checker.full_surface("unit", "light", "mixed")
            self.assertEqual(min(contrast_bounds("#000000", *p) for p in surfaces), 1)
            self.assertEqual(min(contrast_bounds("#FFFFFF", *p) for p in surfaces), 1)
        checker.full_surface.cache_clear()

    def test_normal_centers_match_previous_appearance_in_both_themes(self):
        c = assembly.caps
        for band in range(10):
            for theme in ("light", "dark"):
                for kind in c.KINDS:
                    self.assertEqual(c.keycap(band, False, kind, theme).getpixel((58, 66))[:3],
                                     tuple(c.DESIGN["midpoint_rgb"][kind][band]))


class OpticsTests(unittest.TestCase):
    def test_rgb_stretch_bands_constant_and_noise_regressions_rejected(self):
        from check_color_gloss import check_slice_rgb

        c = assembly.caps
        for theme in ("light", "dark"):
            for pressed in (False, True):
                for kind in c.KINDS:
                    tile = c.raw_keycap(1, pressed, kind, theme)
                    check_slice_rgb(tile, c.INSETS)
                    check_slice_rgb(tile, c.DESIGN["landscape_insets"])
        for point, message in (((48, 20), "horizontal"), ((20, 55), "vertical")):
            tile = c.raw_keycap(8, kind="wide").copy()
            pixel = tile.getpixel(point)
            tile.putpixel(point, (pixel[0] + 1,) + pixel[1:])
            with self.assertRaisesRegex(AssertionError, message):
                check_slice_rgb(tile, c.DESIGN["landscape_insets"])

    def test_bowl_remains_circular_at_device_and_landscape_sizes(self):
        c = assembly.caps
        for pressed in (False, True):
            bowl = c.bowl_image(1, pressed)
            for size in ((90, 129), (104, 149), (132, 149), (189, 112), (253, 105)):
                layer = c.aspect_fit(bowl, size)
                box = layer.getchannel("A").point(lambda a: 255 if a >= 128 else 0).getbbox()
                self.assertLessEqual(abs((box[2] - box[0]) - (box[3] - box[1])), 1)
        self.assertIn((90, 129), c.CHECK_SIZES)
        self.assertIn((104, 149), c.CHECK_SIZES)

    def test_dark_ground_shadow_restored_below_deeper_wall(self):
        c = assembly.caps
        tile = c.raw_keycap(1)
        for y in (121, 122):
            pixel = tile.getpixel((58, y))
            self.assertGreaterEqual(pixel[3], 220)
            self.assertLess(max(pixel[:3]), 35)
        self.assertLess(sum(tile.getpixel((58, 117))[:3]), 200)

    def test_emitted_pixels_meet_polish_gates(self):
        from gloss_optics import require_polish

        for theme in ("light", "dark"):
            for band, kind in ((1, "round"), (8, "wide"), (9, "wide")):
                with self.subTest(theme=theme, band=band):
                    require_polish(assembly.caps.keycap(band, kind=kind, theme=theme), kind)

    def test_square_corner_regression_rejected(self):
        from gloss_optics import require_polish
        from PIL import ImageDraw

        cap = assembly.caps.keycap(1).copy()
        # Restore the old nearly rectangular upper corner, leaving other pixels.
        ImageDraw.Draw(cap).rectangle((12, 12, 30, 35), fill=(97, 157, 216, 255))
        with self.assertRaisesRegex(AssertionError, "corner radius"):
            require_polish(cap)

    def test_flat_sidewall_junction_regression_rejected(self):
        from gloss_optics import require_polish

        cap = assembly.caps.keycap(1).copy()
        for y in range(95, 120):
            for x in range(10, 107):
                if cap.getpixel((x, y))[3] >= 240:
                    cap.putpixel((x, y), cap.getpixel((58, y))[:3] + (cap.getpixel((x, y))[3],))
        with self.assertRaisesRegex(AssertionError, "flat sidewall"):
            require_polish(cap)

    def test_hard_bowl_outline_regression_rejected(self):
        from gloss_optics import require_polish, measure

        cap = assembly.caps.keycap(1).copy()
        for y in range(55, 62):
            low = cap.getpixel((14, y))[:3]
            for x in range(13, 31):
                value = low if x < 19 else tuple(v + 11 for v in low)
                cap.putpixel((x, y), value + (255,))
        self.assertGreater(measure(cap)["bowl_inside_delta_rgb"], 8)
        with self.assertRaisesRegex(AssertionError, "bowl feather"):
            require_polish(cap)

    def test_weak_bowl_regression_rejected(self):
        from gloss_optics import require_polish

        cap = assembly.caps.keycap(1).copy()
        for y in range(55, 62):
            for x in range(13, 40):
                cap.putpixel((x, y), cap.getpixel((35, y)))
        with self.assertRaisesRegex(AssertionError, "bowl brightness"):
            require_polish(cap)

    def test_wide_face_crease_regression_rejected(self):
        from gloss_optics import require_polish

        for band in (8, 9):
            cap = assembly.caps.keycap(band, kind="wide").copy()
            for y in range(58, 90):
                for x in range(35, 82):
                    p = cap.getpixel((x, y))
                    cap.putpixel((x, y), tuple(v + 4 for v in p[:3]) + (p[3],))
            with self.assertRaisesRegex(AssertionError, "wide face crease"):
                require_polish(cap, "wide")

    def test_pressed_shift_depth_and_saturation(self):
        c = assembly.caps
        from gloss_optics import brightness

        for theme in ("light", "dark"):
            normal, pressed = [c.keycap(1, p, theme=theme) for p in (False, True)]
            top = [next(y for y in range(30) if tile.getpixel((58, y))[3] >= 128)
                   for tile in (normal, pressed)]
            self.assertIn(top[1] - top[0], (2, 3))
            scales = [pressed.getpixel((58, 66))[i] / normal.getpixel((58, 66))[i]
                      for i in range(3)]
            self.assertTrue(all(0.88 <= scale <= 0.93 for scale in scales))
            self.assertLess(max(scales) - min(scales), 0.02)
            wall = [y for y in range(105, 120)
                    if brightness(pressed, 58, y) < brightness(pressed, 58, 100) * 0.8]
            self.assertIn(len(wall), (3, 4))

    def test_all_four_landscape_corners_survive_stretching(self):
        c = assembly.caps
        ins = c.DESIGN["landscape_insets"]
        left, right, top, bottom = [ins[k] for k in ("left", "right", "top", "bottom")]
        for theme in ("light", "dark"):
            for pressed in (False, True):
                for kind in c.KINDS:
                    tile = c.keycap(9, pressed, kind, theme)
                    check_slice_alpha(tile, ins, landscape=True)
                    for width, height in ((90, 105), (2532, 105), (189, 112)):
                        resized = c.nine_slice(tile, ins, (width, height))
                        for sx, dx, cw in ((0, 0, left), (117 - right, width - right, right)):
                            for sy, dy, ch in ((0, 0, top), (132 - bottom, height - bottom, bottom)):
                                self.assertEqual(tile.crop((sx, sy, sx + cw, sy + ch)).tobytes(),
                                                 resized.crop((dx, dy, dx + cw, dy + ch)).tobytes())


class CoverageTests(unittest.TestCase):
    def test_box_excess_uses_contour_and_reports_pixels(self):
        from PIL import Image, ImageDraw
        from gloss_label_coverage import coverage

        image = Image.new("RGBA", (20, 20))
        ImageDraw.Draw(image).rectangle((4, 5, 15, 14), fill=(50, 80, 100, 255))
        self.assertIsNone(coverage(image, (5, 6, 15, 14)))
        result = coverage(image, (2, 3, 18, 17))
        self.assertEqual(result["excess_px"], dict(left=2, right=2, top=2, bottom=2))
        self.assertEqual(result["outside_opaque_pixels"], 16 * 14 - 12 * 10)
        image.putpixel((5, 6), (50, 80, 100, 254))
        self.assertEqual(coverage(image, (5, 6, 15, 14))["outside_opaque_pixels"], 1)


if __name__ == "__main__":
    unittest.main()
