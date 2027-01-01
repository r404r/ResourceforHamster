#!/usr/bin/env python3
"""Display a supplied reference beside the emitted preview; never used by assembly."""

import argparse
import importlib.util
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "gloss_comparison_assembly", HERE / "assemble.py"
)
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--skin", type=Path, required=True)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    doc = assembly.render_document(args.skin, "dark")
    frames = assembly.layout_frames(doc)
    q = next(f for f in frames if f["name"] == "qButton")["visible"]
    caps = assembly.caps
    tile = caps.keycap(1)
    w, h = tile.size
    shape, light = caps.DESIGN["shape"], caps.DESIGN["lighting"]
    alpha = tile.getchannel("A")
    # Scan the half-alpha silhouette of the body in the center row, excluding transparent halo.
    xs = [x for x in range(w) if alpha.getpixel((x, h // 2)) >= 128]
    visible_width = len(xs)
    factor = 190 / visible_width
    reference = Image.open(args.reference).convert("RGB").crop((288, 178, 1320, 1325))
    preview = Image.open(args.preview).convert("RGB")
    y0 = round(q[1] * 3)
    crop = preview.crop(
        (
            0,
            y0,
            round(reference.width / factor),
            min(preview.height, y0 + round(reference.height / factor)),
        )
    )
    crop = crop.resize(
        (round(crop.width * factor), round(crop.height * factor)),
        Image.Resampling.LANCZOS,
    )
    header, gap = 92, 24
    result = Image.new(
        "RGB",
        (
            reference.width + crop.width + gap,
            max(reference.height, crop.height) + header,
        ),
        "#171719",
    )
    result.paste(reference, (0, header))
    result.paste(crop, (reference.width + gap, header))
    draw = ImageDraw.Draw(result)
    font = ImageFont.truetype("DejaVuSans.ttf", 24)
    draw.text((18, 12), "REFERENCE / supplied image", font=font, fill="white")
    draw.text(
        (reference.width + gap + 18, 12),
        "color-gloss / actual YAML + emitted assets",
        font=font,
        fill="white",
    )
    draw.text(
        (reference.width + gap + 18, 48),
        "Same key width: 190px; aspect ratio preserved",
        font=font,
        fill="white",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    result.save(args.output / "reference-vs-color-gloss.png")
    ratios = {}
    for index in range(10):
        cap = caps.keycap(index, kind="wide" if index >= 8 else "round")
        center = cap.getpixel((w // 2, h // 2))[:3]
        ratios[str(index)] = {
            "middle_rgb": "#" + "".join(f"{c:02X}" for c in center),
            "target": caps.DESIGN["reference_stops"][index][1],
            "middle_contrast": round(((caps.luminance(caps.rgb(caps.DESIGN["ink"])) + 0.05) / (caps.luminance(center) + 0.05)), 4),
        }
    # Measured color samples avoid the rim and reflection at x=.75.
    gradient_samples = [
        tile.getpixel(
            (
                round(w * 0.75),
                round(shape["margin_y"] + (h - 2 * shape["margin_y"]) * t),
            )
        )[:3]
        for t in (0.1, 0.5, 0.9)
    ]

    def rgb_mean(c):
        return sum(c) / 3

    center_x = w // 2
    body_rows = [
        y
        for y in range(h)
        if alpha.getpixel((center_x, y)) >= 128
        and max(tile.getpixel((center_x, y))[:3]) >= 50
    ]
    # Measure the reflection by subtracting a separately regenerated unlit cap.
    before = light["reflection"]
    light["reflection"] = 0
    caps.raw_keycap.cache_clear()
    unlit = caps.raw_keycap(1, False, "round")
    light["reflection"] = before
    caps.raw_keycap.cache_clear()
    delta = [
        (
            x,
            y,
            max(tile.getpixel((x, y))[i] - unlit.getpixel((x, y))[i] for i in range(3)),
        )
        for y in range(h)
        for x in range(w)
    ]
    reflection_pixels = [(x, y) for x, y, d in delta if d >= 1]
    reflection_width = (
        max(x for x, y in reflection_pixels) - min(x for x, y in reflection_pixels) + 1
    )
    core = [(x, y) for x, y, d in delta if d >= 2]
    core_width = max(x for x, y in core) - min(x for x, y in core) + 1
    rim_before = light["rim"]
    light["rim"] = 0
    caps.raw_keycap.cache_clear()
    rim_off = caps.raw_keycap(1)
    light["rim"] = rim_before
    caps.raw_keycap.cache_clear()
    rim_column = [
        max(
            tile.getpixel((center_x, y))[i] - rim_off.getpixel((center_x, y))[i]
            for i in range(3)
        )
        for y in range(h)
    ]
    import math

    rim_pixels = sum(d >= max(rim_column) / math.e for d in rim_column)
    depth_before = shape["depth"]
    shape["depth"] = 0
    caps.raw_keycap.cache_clear()
    wall_off = caps.raw_keycap(1)
    shape["depth"] = depth_before
    caps.raw_keycap.cache_clear()
    wall_pixels = sum(
        max(
            wall_off.getpixel((center_x, y))[i] - tile.getpixel((center_x, y))[i]
            for i in range(3)
        )
        >= 20
        and alpha.getpixel((center_x, y)) >= 128
        for y in range(h // 2, h)
    )
    center_column = [tile.getpixel((center_x, y)) for y in range(h)]
    body_bottom = max(body_rows)
    shadow_rows = [y for y in range(body_bottom + 1, h) if center_column[y][3] >= 128]
    measured = {
        "body_height_px": len(body_rows),
        "reflection_support_width_px": reflection_width,
        "reflection_core_width_px": core_width,
        "rim_e_fold_height_px": rim_pixels,
        "sidewall_delta20_height_px": wall_pixels,
        "reflection_support_width_fraction": reflection_width / visible_width,
        "reflection_peak_delta_rgb": max(d for _, _, d in delta),
        "ground_shadow_opaque_height_px": len(shadow_rows),
        "top_rim_rgb": list(tile.getpixel((center_x, min(body_rows)))[:3]),
        "bottom_sidewall_rgb": list(tile.getpixel((center_x, body_bottom - 1)))[:3],
        "ground_shadow_rgb": list(tile.getpixel((center_x, body_bottom + 2)))[:3],
        "gap_boundary_rgba": list(tile.getpixel((0, h // 2))),
        "canvas_rgb": list(caps.rgb(caps.DESIGN["canvas"])),
    }
    report = {
        "native_tile_pixels": [w, h],
        "actual_q_cell_pt": q,
        "opaque_midline_width_px": visible_width,
        "width_occupancy": round(visible_width / (q[2] * 3), 6),
        "body_height_px": len(body_rows),
        "height_occupancy": round(len(body_rows) / (q[3] * 3), 6),
        "radius_fraction": round(shape["radius"] / visible_width, 6),
        "w_gradient_samples": [list(c) for c in gradient_samples],
        "top_bottom_rgb_brightness_ratio": round(
            rgb_mean(gradient_samples[0]) / rgb_mean(gradient_samples[-1]), 6
        ),
        "center_colors_and_contrast": ratios,
        "measured_features": measured,
        "nominal_ratios": {
            "rim_height": light["rim_width"] / (h - 2 * shape["margin_y"]),
            "sidewall_height": shape["depth"] / (h - 2 * shape["margin_y"]),
            "ground_shadow_height": shape["shadow_depth"] / (h - 2 * shape["margin_y"]),
            "sidewall_width": light["side_width"],
            "reflection_diameter": light["reflection_diameter"],
            "reflection_additive_rgb": light["reflection"] / 255,
            "glow_sigma_width": light["glow_radius"] / visible_width,
        },
        "limits": [
            "390pt/3x local resampling; device units and clipping unverified",
            "reference key aspect 231/190 differs from retained Wanxiang cell aspect",
            "local fonts and SF-symbol approximations; no typography parity claim",
            "nominal_ratios are design dimensions, not independent image measurements",
        ],
    }
    (args.output / "visual-metrics.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
