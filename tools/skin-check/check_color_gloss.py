#!/usr/bin/env python3
"""Verify emitted references, geometry, composited contrast and actual skin ZIPs."""

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

from PIL import Image
from check_color_rime import load, nonvisual, notification_owners, background_styles
from color_contrast import rgba, over, luminance, style_names
from gloss_layout import key_sizes
from gloss_label_coverage import coverage
from gloss_optics import require_polish
from semantic_keys import semantics, compare, all_cells

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / "Skin_Keyboard/万象-元书/WanxiangSkin"
GLOSS = SOURCE.parent / "color-gloss"
spec = importlib.util.spec_from_file_location("gloss_assembly", GLOSS / "assemble.py")
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)
CONTRAST_REPORT = {}
CONTRAST_FAILURES = {}
LABEL_OVERFLOWS = []
REPORT_ONLY_CONTRAST = False
FOREGROUND_FIELDS = ("foregroundStyle", "uppercasedStateForegroundStyle", "capsLockedStateForegroundStyle")

FACE_FIELDS = {
    "buttonStyleType",
    "contentMode",
    "normalImage",
    "highlightImage",
    "normalColor",
    "highlightColor",
    "normalShadowColor",
    "highlightShadowColor",
    "normalLowerEdgeColor",
    "highlightLowerEdgeColor",
    "shadowOpacity",
    "shadowRadius",
    "shadowOffset",
    "insets",
    "colorLocation",
    "colorStartPoint",
    "colorEndPoint",
    "colorGradientType",
}


@lru_cache(maxsize=4096)
def contrast_bounds(ink, low, high):
    """Conservative RGB box bound after source-over, including translucent ink."""
    fg = rgba(ink)
    low_l, high_l = luminance(low), luminance(high)
    fg_low, fg_high = luminance(over(fg, low)), luminance(over(fg, high))
    # Widening both intervals cannot overestimate contrast, even for colored ink.
    if fg_low > high_l:
        return (fg_low + 0.05) / (high_l + 0.05)
    if fg_high < low_l:
        return (low_l + 0.05) / (fg_high + 0.05)
    return 1.0


def bounds(pixels):
    pixels = list(pixels)
    return tuple(min(p[i] for p in pixels) / 255 for i in range(3)), tuple(
        max(p[i] for p in pixels) / 255 for i in range(3)
    )


def composite_bounds(pixel, low, high):
    p = tuple(v / 255 for v in pixel)
    return over(p, low), over(p, high)


def check_slice_alpha(tile, insets, landscape=False):
    """Only straight edges may enter a stretch band; protect every corner."""
    alpha = tile.getchannel("A")
    width, height = tile.size
    left, right, top, bottom = [insets[k] for k in ("left", "right", "top", "bottom")]
    assert (
        0 < left < width - right < width and 0 < top < height - bottom < height
    ), "invalid slice bands"
    center_column = alpha.crop((width // 2, 0, width // 2 + 1, height)).tobytes()
    center_row = alpha.crop((0, height // 2, width, height // 2 + 1)).tobytes()
    for x in range(left, width - right):
        assert (
            alpha.crop((x, 0, x + 1, height)).tobytes() == center_column
        ), f"curved alpha in stretch column {x}"
    for y in range(top, height - bottom):
        assert (
            alpha.crop((0, y, width, y + 1)).tobytes() == center_row
        ), f"curved alpha in stretch row {y}"
    # The smallest supported check size must keep a nonempty center band.
    assert (
        left + right < 30 * assembly.caps.DESIGN["scale"]
        and top + bottom < (36 if landscape else 40) * assembly.caps.DESIGN["scale"]
    ), "protected borders exceed narrow check size"


def check_slice_rgb(tile, insets):
    width, height = tile.size
    for y in range(height):
        row = [tile.getpixel((x, y))[:3] for x in range(insets["left"], width - insets["right"])]
        assert len(set(row)) == 1, "RGB varies along horizontal stretch band"
    for x in range(width):
        column = [tile.getpixel((x, y))[:3] for y in range(insets["top"], height - insets["bottom"])]
        assert len(set(column)) == 1, "RGB varies along vertical stretch band"


def bowl_name(band):
    return f"colorRime_glossBowl_{band}"


def check_document(old, new, target, landscape=False):
    # Restore only the intentionally changed draw type, then compare ALL other data.
    restored = new.copy()
    for name in target["backgrounds"] + target["canvas"]:
        restored[name] = new[name].copy()
        if "buttonStyleType" in old[name]:
            restored[name]["buttonStyleType"] = old[name]["buttonStyleType"]
        else:
            restored[name].pop("buttonStyleType", None)
    owners = notification_owners(old, target["keys"])
    allowed = set()
    bowls = set()
    names = {name: (8, "wide") for name in target["backgrounds"] if "Hint" not in name}
    branches = 0
    assert set(target["keys"]) == {
        k for k in all_cells(old["keyboardLayout"]) if "backgroundStyle" in old[k]
    }, "stale targets"
    for key, item in target["keys"].items():
        band = assembly.caps.band(key, item["m"])
        if assembly.caps.kind(key) == "round":
            expected_bowl = bowl_name(band)
            bowls.add(expected_bowl)
            allowed.add(expected_bowl)
        for old_ref in item["allBackgrounds"]:
            ref = "colorRime_" + key + "_" + old_ref
            allowed.add(ref)
            names[ref] = (band, assembly.caps.kind(key))
            assert {k: v for k, v in old[old_ref].items() if k not in FACE_FIELDS} == {
                k: v for k, v in new[ref].items() if k not in FACE_FIELDS
            }, f"{ref}: visual frame changed"
        original = old[key].get("notification", [])
        expected = [
            "colorRime_" + key + "_" + n if len(owners.get(n, [])) > 1 else n
            for n in original
        ]
        assert (
            new[key].get("notification", []) == expected
        ), "notification reference changed"
        for a, b in zip(original, expected):
            restored_notice = new[b].copy()
            if assembly.caps.kind(key) == "round":
                for field in FOREGROUND_FIELDS:
                    if field in old[a]:
                        restored_notice[field] = old[a][field]
            assert nonvisual(old[a]) == nonvisual(restored_notice), "notification behavior changed"
            if a != b:
                allowed.add(b)
        if "notification" in old[key]:
            restored[key] = new[key] | {"notification": original}

        def remap(ref):
            return (
                "colorRime_" + key + "_" + ref
                if isinstance(ref, str)
                else [
                    c | {"styleName": "colorRime_" + key + "_" + c["styleName"]}
                    for c in ref
                ]
            )

        for before, after in [(old[key], new[key])] + [
            (old[a], new[b]) for a, b in zip(original, expected)
        ]:
            if assembly.caps.kind(key) == "round":
                for field in FOREGROUND_FIELDS:
                    if field in before:
                        old_refs = [before[field]] if isinstance(before[field], str) else before[field]
                        assert after[field] == [bowl_name(band)] + old_refs, "bowl layer/reference order changed"
            if "backgroundStyle" in before:
                assert after["backgroundStyle"] == remap(
                    before["backgroundStyle"]
                ), "key/state background changed"
        for state in [new[key]] + [new[n] for n in expected]:
            for ref in background_styles(state.get("backgroundStyle", [])):
                assert ref in names, "notification lost gloss material"
                branches += 1
        for before_name, after_name in [(key, key)] + list(zip(original, expected)):
            if assembly.caps.kind(key) == "round":
                restored[after_name] = restored[after_name].copy()
                for field in FOREGROUND_FIELDS:
                    if field in old[before_name]:
                        restored[after_name][field] = old[before_name][field]
    for name in bowls:
        band = int(name.rsplit("_", 1)[1])
        assert new[name] == {
            "buttonStyleType": "fileImage", "contentMode": "scaleAspectFit",
            "insets": assembly.caps.DESIGN["bowl"]["insets"],
            "center": assembly.caps.DESIGN["bowl"]["center"],
            "normalImage": {"file": "color-gloss-bowls", "image": f"b{band}_normal"},
            "highlightImage": {"file": "color-gloss-bowls", "image": f"b{band}_pressed"},
        }, "bowl image/aspect/geometry changed"
    assert {k for k in new if k.startswith("colorRime_")} == allowed, "unexpected clone"
    # Only main-label bold and named background insets are allowed visual changes.
    for name, value in old.items():
        if not isinstance(value, dict):
            continue
        if name in set(
            target.get("foregrounds", []) + target.get("ink", [])
        ) and main_foreground(value):
            assert new[name].get("fontWeight") == "bold", (
                name + ": missing main label weight"
            )
            restored[name] = new[name].copy()
            if "fontWeight" in value:
                restored[name]["fontWeight"] = value["fontWeight"]
            else:
                restored[name].pop("fontWeight", None)
        else:
            assert value.get("fontWeight") == new[name].get("fontWeight"), (
                name + ": unexpected font weight"
            )
        if "insets" in value and name not in target["backgrounds"] + target["canvas"]:
            assert value["insets"] == new[name].get("insets"), name + ": insets changed"
    assert nonvisual(old) == nonvisual(restored), "nonvisual change"
    assert not list(
        compare(
            semantics(old, ignore_colors=True), semantics(restored, ignore_colors=True)
        )
    ), "semantic change"
    # Touch geometry is preserved at every cell, stack, split and notification.
    for name, value in old.items():
        if isinstance(value, dict):
            for field in (
                "size",
                "split",
                "bounds",
                "fontFamily",
                "fontSize",
                "center",
                "animation",
            ):
                if field in value:
                    assert value[field] == new[name].get(
                        field
                    ), f"{name}.{field}: touch geometry changed"
    for ref, (band, kind) in names.items():
        node = new[ref]
        assert (
            node["buttonStyleType"] == "fileImage"
            and node["contentMode"] == "scaleToFill"
        ), "draw type"
        for field, state in [("normalImage", "normal"), ("highlightImage", "pressed")]:
            assert node[field] == {
                "file": "color-gloss-caps",
                "image": f"b{band}_{kind}_{state}" + ("_landscape" if landscape else ""),
            }, "wrong image/state"
        assert (
            not {
                "normalShadowColor",
                "highlightShadowColor",
                "normalLowerEdgeColor",
                "highlightLowerEdgeColor",
                "shadowOpacity",
                "shadowRadius",
                "shadowOffset",
            }
            & node.keys()
        ), "double edge/shadow"
    bg = new["keyboardBackgroundStyle"]
    assert bg["buttonStyleType"] == "fileImage" and bg["normalImage"] == {
        "file": "color-gloss-field",
        "image": "field",
    }, "missing keyboard field"
    return branches


def main_foreground(node):
    return (
        node.get("buttonStyleType") in {"text", "systemImage"}
        and isinstance(node.get("fontSize"), (int, float))
        and node["fontSize"] >= 14
    )


@lru_cache(maxsize=8)
def asset_bounds(skin_path, theme):
    skin = Path(skin_path)
    resources = skin / theme / "resources"
    with Image.open(resources / "color-gloss-field.png") as image:
        low, high = bounds(set(image.get_flattened_data()))
        assert (
            image.size == tuple(assembly.caps.DESIGN["background_size"])
            and image.mode == "RGB"
        ), "field dimensions/mode"
        assert tuple(image.getpixel((0, 0))) == assembly.caps.rgb(
            assembly.caps.palette()[theme]["canvas"]
        ), "field seam"
    entries = load(resources / "color-gloss-caps.yaml")
    cap_bounds = {}
    w, h = assembly.caps.TILE
    with Image.open(resources / "color-gloss-caps.png") as atlas:
        assert atlas.mode == "RGBA" and atlas.size == (10 * w, 4 * h), "atlas shape"
        assert set(entries) == {
            f"b{b}_{k}_{s}"
            for b in range(10)
            for k in assembly.caps.KINDS
            for s in ("normal", "pressed", "normal_landscape", "pressed_landscape")
        }, "atlas entries"
        for name, desc in entries.items():
            r = desc["rect"]
            landscape = name.endswith("_landscape")
            expected_insets = assembly.caps.DESIGN["landscape_insets"] if landscape else assembly.caps.INSETS
            assert desc["insets"] == expected_insets, "slice insets"
            tile = atlas.crop(
                (r["x"], r["y"], r["x"] + r["width"], r["y"] + r["height"])
            )
            check_slice_alpha(tile, desc["insets"], landscape)
            check_slice_rgb(tile, desc["insets"])
            assert tile.getpixel((w // 2, h // 2))[3] == 255, "non-opaque face"
            # Keep actual pixels, including rim, available for each emitted foreground.
            cap_bounds[name] = tile.copy()
        for band in range(10):
            for kind in assembly.caps.KINDS:
                a, b = [
                    entries[f"b{band}_{kind}_{state}"]["rect"]
                    for state in ("normal", "pressed")
                ]
                assert (
                    atlas.crop((a["x"], a["y"], a["x"] + w, a["y"] + h)).tobytes()
                    != atlas.crop((b["x"], b["y"], b["x"] + w, b["y"] + h)).tobytes()
                ), "identical pressed state"
    return low, high, cap_bounds


@lru_cache(maxsize=192)
def emitted_bowl(skin_path, theme, image_name):
    if "_round_" not in image_name:
        return None
    band, _, state, *_ = image_name.split("_")
    root = Path(skin_path) / theme / "resources"
    entries = load(root / "color-gloss-bowls.yaml")
    desc = entries[f"{band}_{state}"]
    assert "insets" not in desc, "bowl must not be nine-sliced"
    r = desc["rect"]
    with Image.open(root / "color-gloss-bowls.png") as atlas:
        return atlas.crop((r["x"], r["y"], r["x"] + r["width"], r["y"] + r["height"]))


@lru_cache(maxsize=128)
def emitted_surface(skin_path, theme, image_name, size):
    tile = asset_bounds(skin_path, theme)[2][image_name]
    ins = assembly.caps.DESIGN["landscape_insets"] if image_name.endswith("_landscape") else assembly.caps.INSETS
    return assembly.caps.composite_cap(tile, emitted_bowl(skin_path, theme, image_name), ins, size)


@lru_cache(maxsize=240)
def full_surface(skin_path, theme, name):
    low, high, caps = asset_bounds(skin_path, theme)
    candidates = [
        composite_bounds(pixel, low, high)[1]
        for pixel in set(emitted_surface(skin_path, theme, name, caps[name].size).get_flattened_data())
    ]
    brightest = max(candidates, key=luminance)
    darkest = min(candidates, key=luminance)
    return [(darkest, darkest), (brightest, brightest)]


def geometry_json(fg):
    # Keep the real text and targetScale: notifications such as [a] are wider
    # than a plain letter; SF symbols can explicitly use a smaller em box.
    return json.dumps(
        {
            k: fg[k]
            for k in ("center", "fontSize", "text", "buttonStyleType", "targetScale")
            if k in fg
        },
        sort_keys=True,
    )


@lru_cache(maxsize=16384)
def label_surface(skin_path, theme, image_name, fg_json, sizes_json="null"):
    low, high, caps = asset_bounds(skin_path, theme)
    fg = json.loads(fg_json)
    tile = caps[image_name]
    pixels = set()
    landscape = image_name.endswith("_landscape")
    sizes = json.loads(sizes_json) or (assembly.caps.LANDSCAPE_SIZES if landscape else assembly.caps.CHECK_SIZES)
    insets = assembly.caps.DESIGN["landscape_insets"] if landscape else assembly.caps.INSETS
    for size in sizes:
        resized = emitted_surface(skin_path, theme, image_name, tuple(size))
        box = assembly.caps.glyph_box(fg, size)
        pixels.update(resized.crop(box).get_flattened_data())
    composites = [composite_bounds(pixel, low, high) for pixel in pixels]
    # Actual luminance extrema cover black and white ink without combining
    # unrelated RGB channel extrema into a color that never existed.
    brightest = max((b for _, b in composites), key=luminance)
    darkest = min((a for a, _ in composites), key=luminance)
    return [(darkest, darkest), (brightest, brightest)]


@lru_cache(maxsize=32768)
def label_coverage(skin_path, image_name, fg_json, size):
    tile = asset_bounds(skin_path, "light")[2][image_name]
    insets = assembly.caps.DESIGN["landscape_insets"] if image_name.endswith("_landscape") else assembly.caps.INSETS
    image = emitted_surface(skin_path, "light", image_name, size)
    return coverage(image, assembly.caps.glyph_box(json.loads(fg_json), size))


def check_contrast(doc, target, skin, theme, landscape=False, ipad=False, configuration=None):
    low, high, cap_tiles = asset_bounds(str(skin), theme)
    minimum = dict.fromkeys(("key", "candidate", "toolbar", "hint"), float("inf"))
    counts = dict.fromkeys(minimum, 0)

    def require(group, ink, surfaces, label):
        ratio = min(contrast_bounds(ink, *pair) for pair in surfaces)
        threshold = 4.5 if group == "candidate" else 3
        if group == "candidate" or (group == "toolbar" and theme == "light"):
            if ratio < threshold:
                CONTRAST_FAILURES[label] = {"ratio": ratio, "required": threshold}
                assert REPORT_ONLY_CONTRAST, f"{label}: composited contrast {ratio:.3f} < {threshold}"
        CONTRAST_REPORT.setdefault(group, {})[label] = min(
            CONTRAST_REPORT.get(group, {}).get(label, float("inf")), ratio
        )
        minimum[group] = min(minimum[group], ratio)
        counts[group] += 1

    actual_sizes = key_sizes(doc, (1194 if landscape else 834) if ipad else (844 if landscape else 390))
    current_sizes = None

    def surface(node, pressed, fg):
        field = "highlightImage" if pressed else "normalImage"
        if node.get("buttonStyleType") == "fileImage":
            desc = node.get(field, node.get("normalImage"))
            if desc["file"] == "color-gloss-caps":
                if theme == "light" and configuration is not None and ink.upper() == "#F9FDFE":
                    sizes = current_sizes or (assembly.caps.LANDSCAPE_SIZES if landscape else assembly.caps.CHECK_SIZES)
                    for size in sizes:
                        result = label_coverage(str(skin), desc["image"], geometry_json(fg), tuple(size))
                        if result:
                            LABEL_OVERFLOWS.append({
                                "configuration": configuration, "key": owner, "branch": name, "foreground": fg_name,
                                "text": fg.get("text", fg.get("systemImageName", "")),
                                "font_size_pt": fg.get("fontSize", 16),
                                "state": "pressed" if pressed else "normal", "image": desc["image"],
                                "size_px": list(size),
                                "size_source": "layout" if current_sizes else "fallback-envelope", **result,
                            })
                return (
                    label_surface(str(skin), theme, desc["image"], geometry_json(fg), json.dumps(current_sizes) if theme == "light" or landscape else "null")
                    if main_foreground(fg)
                    else full_surface(str(skin), theme, desc["image"])
                )
            assert desc == {
                "file": "color-gloss-field",
                "image": "field",
            }, "unknown image background"
            return [(low, high)]
        color = node.get(
            "highlightColor" if pressed else "normalColor",
            assembly.caps.palette()[theme]["canvas"],
        )
        colors = color if isinstance(color, list) else [color]
        endpoints = [(over(rgba(c), low), over(rgba(c), high)) for c in colors]
        return [
            (
                tuple(min(a[i] for a, _ in endpoints) for i in range(3)),
                tuple(max(b[i] for _, b in endpoints) for i in range(3)),
            )
        ]

    for name in ("horizontalCandidateStyle", "verticalCandidateStyle"):
        if name not in doc:
            continue
        node = doc[name]
        for field in (
            "textColor",
            "commentColor",
            "indexColor",
            "preferredTextColor",
            "preferredCommentColor",
            "preferredIndexColor",
        ):
            for bg in (
                "backgroundColor",
                "preferredBackgroundColor",
                "highlightBackgroundColor",
            ):
                p = rgba(node.get(bg, assembly.caps.palette()[theme]["canvas"]))
                require(
                    "candidate",
                    node[field],
                    [(over(p, low), over(p, high))],
                    f"{theme}/{name}.{field}/{bg}",
                )
    keyboard = set(all_cells(doc.get("keyboardLayout")))
    all_names = (
        {
            name
            for name, node in doc.items()
            if isinstance(node, dict)
            and "foregroundStyle" in node
            and "backgroundStyle" in node
        }
        | keyboard
        | set(all_cells(doc.get("toolbarLayout")))
        | set(all_cells(doc.get("horizontalCandidatesLayout")))
        | set(all_cells(doc.get("verticalCandidatesLayout")))
    )
    seen = set()
    for name in sorted(all_names):
        node = doc[name]
        states = [node] + [doc[n] for n in node.get("notification", [])]
        fgs = {
            ref
            for state in states
            for field, value in state.items()
            if field
            in {
                "foregroundStyle",
                "uppercasedStateForegroundStyle",
                "capsLockedStateForegroundStyle",
                "swipeUpForegroundStyle",
                "swipeDownForegroundStyle",
            }
            for ref in style_names(value)
        }
        bgs = {
            ref for state in states for ref in style_names(state.get("backgroundStyle"))
        }
        for fg in sorted(fgs):
            fg_name = fg
            if fg not in doc:
                continue
            seen.add(fg)
            for pressed in (False, True):
                field = "highlightColor" if pressed else "normalColor"
                ink = doc[fg].get(field, doc[fg].get("normalColor"))
                if ink is not None:
                    for bg in bgs or {None}:
                        owner = bg.split("_", 2)[1] if bg and bg.startswith("colorRime_") else name
                        current_sizes = sorted(actual_sizes.get(owner, [])) or None
                        group = (
                            ("key" if name in keyboard or (bg and doc[bg].get("normalImage", {}).get("file") == "color-gloss-caps") else "toolbar")
                            if main_foreground(doc[fg])
                            else "hint"
                        )
                        require(
                            group,
                            ink,
                            surface(doc[bg], pressed, doc[fg]) if bg else [(low, high)],
                            f"{theme}/{name}/{fg}/{bg}/{field}",
                        )
    # Popup/collection labels are reported against all cap surfaces with their
    # full em boxes, rather than silently dropping unlocated foreground styles.
    for name in set(target["foregrounds"] + target["ink"]) - seen:
        fg = doc[name]
        for field in ("normalColor", "highlightColor"):
            if field in fg:
                for cap in cap_tiles:
                    require(
                        "hint",
                        fg[field],
                        full_surface(str(skin), theme, cap),
                        name + "." + field,
                    )
    return {k: {"minimum": minimum[k], "count": counts[k]} for k in minimum}


def check(baseline, rendered, skin):
    CONTRAST_REPORT.clear()
    CONTRAST_FAILURES.clear()
    LABEL_OVERFLOWS.clear()
    targets = json.loads((SOURCE.parent / "color-rime/targets.json").read_text())
    before = {p.relative_to(baseline) for p in baseline.rglob("*.yaml")}
    assert before == {
        p.relative_to(rendered) for p in rendered.rglob("*.yaml")
    }, "config set changed"
    branches = 0
    totals = {
        g: {"minimum": float("inf"), "count": 0}
        for g in ("key", "candidate", "toolbar", "hint")
    }
    dimensions = {}
    by_theme = {t: {g: {"minimum": float("inf"), "count": 0} for g in totals} for t in ("light", "dark")}
    for rel in sorted(before):
        old, new = load(baseline / rel), load(rendered / rel)
        if rel.name == "config.yaml":
            assert (
                new == old | {"name": skin.name} == load(skin / rel)
            ), "config changed beyond name"
            continue
        width = (1194 if rel.stem.endswith("_landscape") else 834) if rel.stem.startswith("ipad_") else (844 if rel.stem.endswith("_landscape") else 390)
        dimensions[str(rel)] = {k: sorted(v) for k, v in key_sizes(new, width).items()}
        branches += check_document(old, new, targets[rel.stem], rel.stem.endswith("_landscape"))
        for group, result in check_contrast(
            new, targets[rel.stem], skin, rel.parts[0], rel.stem.endswith("_landscape"), rel.stem.startswith("ipad_"), str(rel)
        ).items():
            totals[group]["minimum"] = min(totals[group]["minimum"], result["minimum"])
            totals[group]["count"] += result["count"]
            themed = by_theme[rel.parts[0]][group]
            themed["minimum"] = min(themed["minimum"], result["minimum"])
            themed["count"] += result["count"]
    print(
        f"{skin.name}: {len(before)-1} configs; semantic/nonvisual/touch differences 0; {branches} key/notification branches"
    )
    print("composited contrast: " + json.dumps(totals))
    (rendered.parent / "key-contrast.json").write_text(
        json.dumps(CONTRAST_REPORT, indent=2) + "\n"
    )
    (rendered.parent / "key-sizes.json").write_text(json.dumps(dimensions, indent=2) + "\n")
    (rendered.parent / "contrast-failures.json").write_text(json.dumps(CONTRAST_FAILURES, indent=2) + "\n")
    (rendered.parent / "label-overflows.json").write_text(json.dumps(LABEL_OVERFLOWS, indent=2, ensure_ascii=False) + "\n")
    totals["label_overflows"] = len(LABEL_OVERFLOWS)
    totals["contrast_failures"] = len(CONTRAST_FAILURES)
    totals["by_theme"] = by_theme
    totals["optics"] = {
        theme: {f"b{band}_{kind}": require_polish(
            emitted_surface(str(skin), theme, f"b{band}_{kind}_normal", assembly.caps.TILE), kind)
            for band, kind in ((1, "round"), (8, "wide"), (9, "wide"))}
        for theme in ("light", "dark")
    }
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--version", default="v-final")
    parser.add_argument("--report-only-contrast", action="store_true",
                        help="Build diagnostic previews and record failures; does not certify contrast")
    args = parser.parse_args()
    global REPORT_ONLY_CONTRAST
    REPORT_ONLY_CONTRAST = args.report_only_contrast
    out = args.output.resolve()
    assert out != REPO and REPO not in out.parents, "output outside repository"
    out.mkdir(parents=True, exist_ok=False)
    baseline = args.baseline.resolve() if args.baseline else out / "baseline"
    if not args.baseline:
        subprocess.run(
            [
                sys.executable,
                str(HERE / "render.py"),
                str(SOURCE / "jsonnet"),
                str(baseline),
            ],
            check=True,
        )
    reserved = {
        p.parent.name for p in (REPO / "Skin_Keyboard").rglob("config.yaml")
    } | {"color-rime", "color-box", "color-glass-tinted", "color-glass-neutral"}
    displays = {
        load(p)["name"] for p in (REPO / "Skin_Keyboard").rglob("config.yaml")
    } | reserved
    name = "color-gloss"
    skin = assembly.assemble(out / name, args.version)
    assert (
        skin.name == load(skin / "config.yaml")["name"] == name
    ), "comparison identity"
    assert name not in reserved and name not in displays, "skin name collision"
    reserved.add(name)
    displays.add(name)
    rendered = out / "render"
    started = time.perf_counter()
    subprocess.run(
        [
            sys.executable,
            str(HERE / "render.py"),
            str(skin / "jsonnet"),
            str(rendered),
        ],
        check=True,
    )
    elapsed = time.perf_counter() - started
    totals = check(baseline, rendered, skin)
    source_zip = out / (name + "-src.cskin")
    assembly.color.package(
        skin,
        source_zip,
        preview_fn=assembly.preview,
        validate_fn=assembly.validate_package,
    )
    previews = out / "previews"
    previews.mkdir(exist_ok=True)
    for theme in ("light", "dark"):
        assembly.preview(skin, theme, previews / (name + "-" + theme + ".png"))
    pre = assembly.color.precompiled
    expected = {
        n: b
        for n, b in pre.tree_files(skin).items()
        if not n.startswith("jsonnet/")
    } | pre.tree_files(rendered)
    ready = assembly.assemble(
        out / "precompiled" / name, args.version, "prerendered"
    )
    archive = out / (name + ".cskin")
    assembly.color.package(ready, archive)
    pre.validate_package(archive, expected, name)
    generated = [p for p in skin.rglob("resources/color-gloss*.png")]
    png_bytes = sum(p.stat().st_size for p in generated)
    decoded_bytes = 0
    for p in generated:
        with Image.open(p) as image:
            decoded_bytes += image.width * image.height * 4
    assert (
        png_bytes <= assembly.caps.DESIGN["budget"]["generated_png_bytes"]
    ), "PNG budget"
    assert (
        decoded_bytes <= assembly.caps.DESIGN["budget"]["generated_decoded_bytes"]
    ), "decoded budget"
    metrics = {
        "name": name,
        "render_seconds": round(elapsed, 3),
        "contrast": totals,
        "source_package_bytes": source_zip.stat().st_size,
        "prerendered_package_bytes": archive.stat().st_size,
        "package_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "source_package_sha256": hashlib.sha256(
            source_zip.read_bytes()
        ).hexdigest(),
        "generated_images": len(generated),
        "generated_png_bytes": png_bytes,
        "generated_decoded_bytes": decoded_bytes,
        "all_images": len(list(skin.rglob("resources/*.png"))),
        "all_images_bytes": sum(
            p.stat().st_size for p in skin.rglob("resources/*.png")
        ),
        "precompiled_byte_differences": 0,
    }
    (out / "metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
    print(json.dumps(metrics))


if __name__ == "__main__":
    main()
