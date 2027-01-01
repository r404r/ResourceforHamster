#!/usr/bin/env python3
"""Generate reference-colored 3x caps and separate stretchable wide-key light bands."""

import colorsys
import io
import json
import math
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / "design.json").read_text())
TILE, INSETS = tuple(DESIGN["tile"]), DESIGN["insets"]
PROFILES = tuple(DESIGN["profiles"])
KINDS = ("round", "wide")


def rgb(value):
    return tuple(int(value.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))


def band(key, m):
    if key in {"spaceButton", "spaceFirstButton", "spaceSecondButton"}:
        return 9
    return m if len(key) == 7 and key[1:] == "Button" else 8


def kind(key):
    # Every functional/collection key gets a stretch-safe horizontal reflection.
    return "round" if len(key) == 7 and key[1:] == "Button" else "wide"


def palette(profile):
    if profile not in PROFILES:
        raise ValueError("unknown gloss profile")
    p = DESIGN
    color = p["reference_stops"][8][1]
    data = {
        "canvas": p["canvas"],
        "ink": p["ink"],
        "candidate": {
            "text": p["ink"],
            "selected": p["selected"],
            "pressed": p["pressed"],
        },
        "keys": [
            {"normal": [color] * 2, "highlight": [color] * 2, "edge": color}
            for _ in range(8)
        ],
        "background_insets": p["background_insets"],
        "bold_groups": p["bold_groups"],
        "bold_index": p["bold_index"],
    }
    light = data | {
        "canvas": p["light"]["canvas"],
        "ink": p["light"]["ink"],
        "chrome_ink": p["light"]["chrome_ink"],
        "candidate": {"text": p["light"]["chrome_ink"],
                      "selected": p["light"]["selected"],
                      "pressed": p["light"]["pressed"]},
    }
    return {"light": light, "dark": data}


def distance(x, y, depth=0, shift=0, shadow=0):
    s = DESIGN["shape"]
    w, h = TILE
    hx = w / 2 - s["margin_x"]
    hy = h / 2 - s["margin_y"] - depth / 2
    qx = abs(x - w / 2) - hx + s["radius"]
    qy = abs(y - (h / 2 - depth / 2 + shift + shadow)) - hy + s["radius"]
    return (
        (max(qx, 0) ** s["exponent"] + max(qy, 0) ** s["exponent"])
        ** (1 / s["exponent"])
        + min(max(qx, qy), 0)
        - s["radius"]
    )


def reflection(x, y, pressed=False, kind="round"):
    s, light = DESIGN["shape"], DESIGN["lighting"]
    visible = TILE[0] - 2 * s["margin_x"]
    radius = visible * light["reflection_diameter"] / 2
    cx = TILE[0] / 2
    cy = s["margin_y"] + (TILE[1] - 2 * s["margin_y"]) * light["reflection_y"]
    if pressed:
        cy += s["pressed_shift"]
    if kind == "wide":
        return max(0, 1 - ((y - cy) / radius) ** 2) ** 2 * max(
            0, min(1, (cy + radius - y) / radius)
        )
    r = math.hypot(x - cx, y - cy) / radius
    # A defined upper arc fades smoothly down the circular bowl.
    return max(0, min(1, (1 - r) * 12)) * max(
        0, min(1, (cy + radius - y) / (radius * 1.8))
    )


def stops(profile, index):
    result = [rgb(c) for c in DESIGN["reference_stops"][index]]
    result[0] = tuple(v * DESIGN["top_tint_scale"] for v in result[0])
    if profile == "c" and index < 8:
        hue = colorsys.rgb_to_hls(*(c / 255 for c in rgb(DESIGN["rime_hues"][index])))[
            0
        ]
        result = [
            tuple(
                v * 255
                for v in colorsys.hls_to_rgb(
                    hue, *colorsys.rgb_to_hls(*(c / 255 for c in color))[1:]
                )
            )
            for color in result
        ]
    return result


def ratio(color):
    def lum(c):
        return sum(
            w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
            for v, w in zip((v / 255 for v in c), (0.2126, 0.7152, 0.0722))
        )

    return (lum(rgb(DESIGN["ink"])) + 0.05) / (lum(color) + 0.05)


@lru_cache(maxsize=120)
def raw_keycap(profile, index, pressed=False, kind="round", theme="dark"):
    palette(profile)
    if kind not in KINDS:
        raise ValueError("unknown reflection kind")
    s, light = DESIGN["shape"], DESIGN["lighting"]
    colors = stops(profile, index)
    if kind == "wide":
        colors = [
            tuple(v + DESIGN["wide_face_bias"] for v in color) for color in colors
        ]
    w, h = TILE
    ss = 2
    face = Image.new("RGBA", (w * ss, h * ss))
    mask = Image.new("L", face.size)
    pixels, masks = face.load(), mask.load()
    depth = s["pressed_depth"] if pressed else s["depth"]
    shift = s["pressed_shift"] if pressed else 0
    vh = h - 2 * s["margin_y"]
    for py in range(h * ss):
        for px in range(w * ss):
            x, y = (px + 0.5) / ss, (py + 0.5) / ss
            outer, inner = distance(x, y), distance(x, y, depth, shift)
            coverage = max(0, min(1, 0.5 - outer * ss))
            masks[px, py] = round(coverage * 255)
            if not coverage:
                continue
            t = min(1, max(0, (y - s["margin_y"] - shift) / vh))
            start, middle, end = DESIGN["gradient_stop_positions"]
            a, b = (colors[0], colors[1]) if t <= middle else (colors[1], colors[2])
            f = (
                max(0, min(1, (t - start) / (middle - start)))
                if t <= middle
                else max(0, min(1, (t - middle) / (end - middle)))
            )
            fill = [a[i] * (1 - f) + b[i] * f for i in range(3)]
            if inner > 0:
                # Same-hue sidewall, a little darker toward its ground contact.
                wall = 0.48 - 0.16 * max(0, min(1, inner / max(depth, 1)))
                fill = [v * wall for v in fill]
            else:
                rim = (
                    math.exp(min(0, inner) / light["rim_width"])
                    * light["rim"]
                    * max(0, 1 - t * 2)
                )
                spot = reflection(x, y, pressed, kind) * light["reflection"]
                fill = [v * (1 - rim) + 255 * rim + spot for v in fill]
                side = max(
                    0,
                    1
                    - (
                        min(x - s["margin_x"], w - s["margin_x"] - x)
                        / ((w - 2 * s["margin_x"]) * light["side_width"])
                    ),
                )
                side *= max(0, min(1, (t - 0.45) * 2))
                fill = [v * (1 - side * 0.45) for v in fill]
            if pressed:
                fill = [v * light["pressed_scale"] for v in fill]
            if theme == "light":
                # A subtle neutral inner contour keeps the rim distinct on gray.
                outline = DESIGN["light"]["outline"] * math.exp(-abs(outer) / 0.7)
                fill = [v * (1 - outline) for v in fill]
            pixels[px, py] = tuple(round(max(0, min(255, v))) for v in fill) + (
                round(coverage * 255),
            )
    glow_color = (121, 123, 126) if theme == "light" else tuple(round(v) for v in colors[1])
    glow_strength = DESIGN["light"]["glow"] if theme == "light" else light["glow"]
    glow = Image.new("RGBA", face.size, glow_color + (0,))
    blurred = mask.filter(ImageFilter.GaussianBlur(light["glow_radius"] * ss))
    glow.putalpha(
        blurred.point(lambda a: round(a * glow_strength * (0.6 if pressed else 1)))
    )
    shadow = Image.new("RGBA", face.size, rgb(DESIGN["light"]["shadow"] if theme == "light" else light["shadow"]) + (0,))
    shmask = Image.new("L", face.size)
    for py in range(h * ss):
        for px in range(w * ss):
            d = distance((px + 0.5) / ss, (py + 0.5) / ss, shadow=s["shadow_depth"])
            shmask.putpixel((px, py), round(max(0, min(1, 0.5 - d * ss)) * 255))
    shadow.putalpha(shmask)
    result = Image.alpha_composite(Image.alpha_composite(glow, shadow), face).resize(
        TILE, Image.Resampling.LANCZOS
    )
    return result


def nine_slice(tile, insets, size):
    left, right, top, bottom = [insets[k] for k in ("left", "right", "top", "bottom")]
    width, height = size
    if width <= left + right or height <= top + bottom:
        return tile.resize(size, Image.Resampling.LANCZOS)
    xs, ys = [0, left, tile.width - right, tile.width], [
        0,
        top,
        tile.height - bottom,
        tile.height,
    ]
    dx, dy = [0, left, width - right, width], [0, top, height - bottom, height]
    image = Image.new("RGBA", size)
    for x in range(3):
        for y in range(3):
            part = tile.crop((xs[x], ys[y], xs[x + 1], ys[y + 1]))
            image.paste(
                part.resize(
                    (dx[x + 1] - dx[x], dy[y + 1] - dy[y]), Image.Resampling.BILINEAR
                ),
                (dx[x], dy[y]),
            )
    return image


def glyph_box(fg, size):
    width, height = size
    center = fg.get("center", {})
    font = fg.get("fontSize", 16) * DESIGN["scale"]
    text = str(fg.get("text", ""))
    if fg.get("buttonStyleType") == "systemImage":
        scale = fg.get("targetScale", 1)
        scale = max(1, scale) if isinstance(scale, (int, float)) else 1
        fw, fh = font * 1.6 * scale, font * 1.2 * scale
    else:
        # Conservative full em-height and overhang, 1.1em per glyph except
        # narrow punctuation. Dynamic labels may occupy the entire width.
        fw = (
            width
            if not text or text.startswith("$")
            else font * sum(0.55 if c in "[](){}.,:;!'|" else 1.1 for c in text)
        )
        fh = font * 1.1
    cx, cy = center.get("x", 0.5) * width, center.get("y", 0.5) * height
    return (
        max(0, int(cx - fw / 2 - 2)),
        max(0, int(cy - fh / 2 - 2)),
        min(width, math.ceil(cx + fw / 2 + 2)),
        min(height, math.ceil(cy + fh / 2 + 2)),
    )


CHECK_SIZES = (
    (90, 120),
    (102, 144),
    (99, 162),
    (120, 90),
    (660, 144),
    (660, 162),
    TILE,
)


@lru_cache(maxsize=60)
def darkening(profile, index, kind="round", theme="dark"):
    if theme == "light":
        return darkening(profile, index, kind, "dark")
    if not DESIGN["profiles"][profile]["minimum_contrast"]:
        return 1.0
    normal = raw_keycap(profile, index, False, kind, theme)
    models = DESIGN["contrast_envelopes"].get(f"b{index}_{kind}", [])
    if not models:
        models = [{"fontSize": 20, "text": "W", "center": {"x": 0.5, "y": 0.54}}]
    pixels = set()
    for size in CHECK_SIZES:
        tile = nine_slice(normal, INSETS, size)
        for model in models:
            pixels.update(tile.crop(glyph_box(model, size)).get_flattened_data())
    canvas = rgb(palette(profile)[theme]["canvas"])

    def valid(factor):
        for r, g, b, a in pixels:
            color = tuple(
                round(c * factor) * a / 255 + v * (1 - a / 255)
                for c, v in zip((r, g, b), canvas)
            )
            if ratio(color) < 3.015:
                return False
        return True

    if valid(1):
        low = 1.0
    else:
        low, high = 0.0, 1.0
        for _ in range(18):
            f = (low + high) / 2
            if valid(f):
                low = f
            else:
                high = f
    # Scaling then resampling can overshoot differently from resampling then
    # scaling, especially with the narrow-size Lanczos fallback. Verify the
    # actual operation order and spend at most one 8-bit step per correction.
    for _ in range(256):
        shaded = normal.point(
            [round(c * low) for c in range(256)] * 3 + list(range(256))
        )
        actual = set()
        for size in CHECK_SIZES:
            image = nine_slice(shaded, INSETS, size)
            for model in models:
                actual.update(image.crop(glyph_box(model, size)).get_flattened_data())
        if all(
            ratio(
                tuple(
                    c * a / 255 + v * (1 - a / 255) for c, v in zip((r, g, b), canvas)
                )
            )
            >= 3.001
            for r, g, b, a in actual
        ):
            return low
        low = max(0, low - 1 / 255)
    raise AssertionError("no contrast-preserving image scale")


def luminance(color):
    values = [v / 255 for v in color]
    return sum(w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
               for w, v in zip((0.2126, 0.7152, 0.0722), values))


@lru_cache(maxsize=65536)
def light_ink_pixel(pixel):
    """Lift only dark pressed/sidewall pixels; retain every original alpha value."""
    *color, alpha = pixel
    canvas = rgb(DESIGN["light"]["canvas"])
    threshold = DESIGN["light"]["minimum_ink_contrast"]

    def valid(values):
        composite = [c * alpha / 255 + bg * (1 - alpha / 255)
                     for c, bg in zip(values, canvas)]
        return (luminance(composite) + 0.05) / 0.05 >= threshold

    if valid(color):
        return pixel
    low, high = 0.0, 1.0
    for _ in range(12):
        factor = (low + high) / 2
        lifted = [round(c + (255 - c) * factor) for c in color]
        if valid(lifted):
            high = factor
        else:
            low = factor
    return tuple(round(c + (255 - c) * high) for c in color) + (alpha,)


@lru_cache(maxsize=120)
def keycap(profile, index, pressed=False, kind="round", theme="dark"):
    result = raw_keycap(profile, index, pressed, kind, theme)
    factor = darkening(profile, index, kind, theme)
    if factor < 1:
        result = result.point(
            [round(c * factor) for c in range(256)] * 3 + list(range(256))
        )
    if theme == "light":
        result.putdata([light_ink_pixel(pixel) for pixel in result.get_flattened_data()])
    return result


def png(image):
    stream = io.BytesIO()
    image.save(stream, format="PNG", optimize=False)
    return stream.getvalue()


LANDSCAPE_SIZES = ((189, 112), (253, 105), (353, 112), (472, 112))


@lru_cache(maxsize=6)
def atlas_bytes(profile, theme):
    palette(profile)
    w, h = TILE
    atlas = Image.new("RGBA", (10 * w, 4 * h))
    entries = {}
    for index in range(10):
        for k, kind in enumerate(KINDS):
            for row, state in enumerate(("normal", "pressed")):
                y = (k * 2 + row) * h
                atlas.paste(keycap(profile, index, bool(row), kind, theme), (index * w, y))
                entries[f"b{index}_{kind}_{state}"] = {
                    "rect": {"x": index * w, "y": y, "width": w, "height": h},
                    "insets": INSETS.copy(),
                }
    for name, entry in list(entries.items()):
        entries[name + "_landscape"] = entry | {"insets": DESIGN["landscape_insets"].copy()}
    return png(atlas), yaml.safe_dump(entries, sort_keys=False).encode()


@lru_cache(maxsize=6)
def background_bytes(profile, theme):
    palette(profile)
    width, height = DESIGN["background_size"]
    desc = {"field": {"rect": {"x": 0, "y": 0, "width": width, "height": height}}}
    return (
        png(Image.new("RGB", (width, height), rgb(palette(profile)[theme]["canvas"]))),
        yaml.safe_dump(desc, sort_keys=False).encode(),
    )


def generate(output, profile):
    for theme in ("light", "dark"):
        for stem, data in [
            ("color-gloss-caps", atlas_bytes(profile, theme)),
            ("color-gloss-field", background_bytes(profile, theme)),
        ]:
            for ext, content in zip(("png", "yaml"), data):
                dest = output / theme / "resources" / (stem + "." + ext)
                if dest.exists():
                    raise FileExistsError("reserved gloss asset already exists")
                dest.write_bytes(content)
