#!/usr/bin/env python3
"""Generate reference-colored 3x caps and separate stretchable wide-key light bands."""

import io
import json
import math
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import Image

HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / "design.json").read_text())
TILE, INSETS = tuple(DESIGN["tile"]), DESIGN["insets"]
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


def foreground_sets(target, bolds):
    light = DESIGN["light"]
    groups = {}
    chrome = set(target["ink"])
    bolds = set(bolds)
    for name in target["foregrounds"] + target["ink"]:
        if "HintForeground" in name:
            colors = (light["popup_ink"], light["popup_ink"])
        elif "HintSymbolsForeground" in name:
            colors = (light["popup_ink"], light["ink"])
        elif name in chrome:
            colors = (light["chrome_ink"], light["chrome_ink"])
        else:
            colors = (light["ink"], light["ink"])
        groups.setdefault((*colors, name in bolds), []).append(name)
    return [{"patch": {"normalColor": normal, "highlightColor": highlight}
                     | ({"fontWeight": "bold"} if bold else {}), "names": names}
            for (normal, highlight, bold), names in groups.items()]


def palette():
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
        "bowl": p["bowl"],
        "bold_groups": p["bold_groups"],
        "bold_index": p["bold_index"],
    }
    targets = json.loads((HERE.parent / "color-rime/targets.json").read_text())
    light = data | {
        "canvas": p["light"]["canvas"],
        "ink": p["light"]["ink"],
        "chrome_ink": p["light"]["chrome_ink"],
        "popup_ink": p["light"]["popup_ink"],
        "foreground_sets": {name: foreground_sets(t, p["bold_groups"][p["bold_index"][name]])
                            for name, t in targets.items()},
        "candidate": {"text": p["light"]["chrome_ink"],
                      "selected": p["light"]["selected"],
                      "pressed": p["light"]["pressed"]},
    }
    return {"light": light, "dark": data}


def smoothstep(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


def distance(x, y, depth=0, shift=0, shadow=0):
    s = DESIGN["shape"]
    w, h = TILE
    hx = w / 2 - s["margin_x"]
    hy = (h - 2 * s["margin_y"] - depth - shift) / 2
    # Inset the lower sides gradually; the wall disappears near mid-height.
    side = DESIGN["lighting"]["side_width"] * depth * smoothstep(
        (y - h * 0.48) / (h * 0.36)
    )
    qx = abs(x - w / 2) - hx + s["radius"] + side
    qy = abs(y - (h / 2 - depth / 2 + shift / 2 + shadow)) - hy + s["radius"]
    return ((max(qx, 0) ** s["exponent"] + max(qy, 0) ** s["exponent"])
            ** (1 / s["exponent"]) + min(max(qx, qy), 0) - s["radius"])


def reflection_geometry(pressed=False):
    s, light = DESIGN["shape"], DESIGN["lighting"]
    radius = (TILE[0] - 2 * s["margin_x"]) * light["reflection_diameter"] / 2
    cy = s["margin_y"] + (TILE[1] - 2 * s["margin_y"]) * light["reflection_y"]
    return TILE[0] / 2, cy + (s["pressed_shift"] if pressed else 0), radius


def reflection(x, y, pressed=False, kind="round"):
    cx, cy, radius = reflection_geometry(pressed)
    feather = DESIGN["lighting"]["reflection_feather"]
    if kind == "wide":
        # A Gaussian has no joins or flat-to-curve crease across a stretched key.
        return math.exp(-0.5 * ((y - cy) / (radius * 0.66)) ** 2)
    r = math.hypot(x - cx, y - cy)
    return smoothstep((radius - r) / feather)


def crescent(x, y, pressed=False, kind="round"):
    if kind == "wide":
        return 0
    cx, cy, radius = reflection_geometry(pressed)
    dx, dy = x - cx, y - cy
    radial = math.hypot(dx, dy)
    # Broad, low-amplitude inner menisci: dark upper-left, light lower-right.
    ring = math.exp(-0.5 * ((radial - radius + 5) / 3.0) ** 2)
    return ring * (dx + dy) / max(radial * math.sqrt(2), 1) * 2.0


@lru_cache(maxsize=10)
def stops(index):
    result = [rgb(c) for c in DESIGN["reference_stops"][index]]
    result[0] = tuple(v * DESIGN["top_tint_scale"] for v in result[0])
    return result


@lru_cache(maxsize=4096)
def gradient(index, y):
    s = DESIGN["shape"]
    colors = stops(index)
    t = (y - s["margin_y"]) / (TILE[1] - 2 * s["margin_y"])
    start, middle, end = DESIGN["gradient_stop_positions"]
    a, b = (colors[0], colors[1]) if t <= middle else (colors[1], colors[2])
    f = smoothstep((t - start) / (middle - start) if t <= middle
                   else (t - middle) / (end - middle))
    return tuple(a[i] * (1 - f) + b[i] * f for i in range(3))


def face_color(index, x, y, pressed=False, kind="round"):
    s, light = DESIGN["shape"], DESIGN["lighting"]
    shift = s["pressed_shift"] if pressed else 0
    # Hold the previous normal-state center RGB, rather than shifting the palette
    # when the bowl or wide-key light distribution changes.
    ax, ay = TILE[0] // 2 + 0.5, TILE[1] // 2 + 0.5
    spot = reflection(x, y, pressed, kind) - reflection(ax, ay, pressed, kind)
    optical = ((spot * light["reflection"]) if kind == "wide" else -light["reflection"])
    base, anchor = gradient(index, y - shift), gradient(index, ay)
    return [v + base[i] - anchor[i] + optical
            for i, v in enumerate(DESIGN["midpoint_rgb"][kind][index])]


@lru_cache(maxsize=2)
def outline_mask(pressed=False):
    scale = DESIGN["lighting"]["supersampling"]
    shift = DESIGN["shape"]["pressed_shift"] if pressed else 0
    mask = Image.new("L", (TILE[0] * scale, TILE[1] * scale))
    pixels = mask.load()
    for y in range(mask.height):
        for x in range(mask.width):
            d = distance((x + 0.5) / scale, (y + 0.5) / scale, shift=shift)
            pixels[x, y] = round(max(0, min(1, 0.5 - d * scale)) * 255)
    return mask


@lru_cache(maxsize=120)
def raw_keycap(index, pressed=False, kind="round", theme="dark"):
    if kind not in KINDS:
        raise ValueError("unknown reflection kind")
    s, light = DESIGN["shape"], DESIGN["lighting"]
    w, h = TILE
    face = Image.new("RGBA", TILE)
    ambient = Image.new("RGBA", face.size)
    pixels, shadows = face.load(), ambient.load()
    depth = s["pressed_depth"] if pressed else s["depth"]
    shift = s["pressed_shift"] if pressed else 0
    shadow_rgb = rgb(DESIGN["light"]["shadow"] if theme == "light" else light["shadow"])
    glow_rgb = tuple(round(v) for v in stops(index)[1])
    sigma = DESIGN["light"]["shadow_blur"] if theme == "light" else light["glow_radius"]
    offset = DESIGN["light"]["shadow_offset"] if theme == "light" else 2.5
    strength = DESIGN["light"]["glow"] if theme == "light" else light["glow"]
    for py in range(h):
        for px in range(w):
            x, y = px + 0.5, py + 0.5
            outer = distance(x, y, shift=shift)
            inner = distance(x, y, depth, shift)
            d_shadow = distance(x, y, shift=shift, shadow=offset)
            soft = 0.5 * math.erfc(d_shadow / (sigma * math.sqrt(2)))
            directional = smoothstep((y - s["margin_y"]) / 34)
            # Gaussian distance approximation keeps straight stretch bands exact.
            alpha = soft * strength * (1 if theme == "light" else directional)
            shadows[px, py] = (shadow_rgb if theme == "light" else glow_rgb) + (round(alpha * 255),)
            if outer > 2:
                continue
            # Eased vertical lighting reaches a plateau before either stretch band.
            if y < 45:
                sy = 12 + (66.5 - 12) * smoothstep((y - 12) / 33)
            elif y < 81:
                sy = 66.5
            else:
                sy = 66.5 + (120 - 66.5) * smoothstep((y - 81) / 39)
            fill = face_color(index, x, sy, pressed, kind)
            # Blend across a feathered, curved face/wall junction, including corners.
            wall_mix = smoothstep((inner + 0.7) / 1.5)
            wall_progress = smoothstep(max(0, inner) / max(depth, 1))
            wall = light["wall_top"] * (1 - wall_progress) + light["wall_bottom"] * wall_progress
            fill = [v * (1 - wall_mix + wall_mix * wall) for v in fill]
            rim = math.exp(-abs(inner + 0.65) / light["rim_width"]) * light["rim"]
            rim *= (1 - smoothstep((y - s["margin_y"] - shift - 3) / 26)) * (1 - wall_mix)
            fill = [v * (1 - rim) + 255 * rim for v in fill]
            if pressed:
                fill = [v * light["pressed_scale"] for v in fill]
                # Soft cavity shade at the newly exposed top; no solid gray strip.
                shade = 0.09 * math.exp(-max(0, y - s["margin_y"] - shift) / 3.0)
                fill = [v * (1 - shade) for v in fill]
            if theme == "light":
                outline = DESIGN["light"]["outline"] * math.exp(-abs(outer) / 0.7)
                fill = [v * (1 - outline) for v in fill]
            # Deterministic one-pixel triangular noise survives supersampling.
            ix, iy = int(x), int(y)
            seed = ((ix * 374761393 + iy * 668265263 + index * 982451653) ^ 0x5BD1E995) & 0xffffffff
            seed = ((seed ^ (seed >> 13)) * 1274126177) & 0xffffffff
            noise = (((seed & 65535) + ((seed >> 16) & 65535)) / 65535 - 1) * light["dither"]
            # Noise is confined to fixed corner regions, fading before the bands.
            noise *= (1 - smoothstep((x - 36) / 5) if x < w / 2 else smoothstep((x - 76) / 5))
            noise *= (1 - smoothstep((y - 40) / 5) if y < h / 2 else smoothstep((y - 81) / 5))
            pixels[px, py] = tuple(round(max(0, min(255, v + noise))) for v in fill) + (255,)
    # Shade at texture resolution; rasterize the contour independently at 4x.
    # The cached geometric mask is shared by every color and appearance.
    mask = outline_mask(pressed)
    face = face.resize(mask.size, Image.Resampling.BILINEAR)
    face.putalpha(mask)
    ambient = ambient.resize(mask.size, Image.Resampling.BILINEAR)
    if theme == "dark":
        ground = Image.new("RGBA", mask.size, rgb(light["shadow"]) + (0,))
        ground_alpha = Image.new("L", mask.size)
        ground_alpha.paste(mask, (0, round(s["shadow_depth"] * light["supersampling"])))
        ground.putalpha(ground_alpha)
        ambient = Image.alpha_composite(ambient, ground)
    result = Image.alpha_composite(ambient, face).resize(TILE, Image.Resampling.LANCZOS)
    # Quantization and filtering must not reintroduce variation inside a band.
    # Alpha is left intact and independently checked for exact straightness.
    for y in range(h):
        color = result.getpixel((w // 2, y))[:3]
        for x in range(INSETS["left"], w - INSETS["right"]):
            result.putpixel((x, y), color + (result.getpixel((x, y))[3],))
    for x in range(w):
        color = result.getpixel((x, h // 2))[:3]
        for y in range(DESIGN["landscape_insets"]["top"], h - DESIGN["landscape_insets"]["bottom"]):
            result.putpixel((x, y), color + (result.getpixel((x, y))[3],))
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
    (90, 129),
    (104, 149),
    (90, 120),
    (102, 144),
    (99, 162),
    (120, 90),
    (660, 144),
    (660, 162),
    TILE,
)


def luminance(color):
    values = [v / 255 for v in color]
    return sum(w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
               for w, v in zip((0.2126, 0.7152, 0.0722), values))


@lru_cache(maxsize=120)
def keycap(index, pressed=False, kind="round", theme="dark"):
    return surface(index, pressed, kind, theme)


def aspect_fit(image, size, insets=None):
    ins = insets or DESIGN["bowl"]["insets"]
    left, right, top, bottom = [ins[k] * DESIGN["scale"] for k in ("left", "right", "top", "bottom")]
    width, height = size
    side = max(1, round(min(width - left - right, height - top - bottom)))
    fitted = image.resize((side, side), Image.Resampling.BILINEAR)
    layer = Image.new("RGBA", size)
    layer.alpha_composite(fitted, (round(left + (width - left - right - side) / 2),
                                    round(top + (height - top - bottom - side) / 2)))
    return layer


@lru_cache(maxsize=20)
def bowl_image(index, pressed=False):
    size = DESIGN["bowl"]["tile"]
    scale = 4
    image = Image.new("RGBA", (size * scale, size * scale))
    pixels = image.load()
    radius = size * DESIGN["bowl"]["diameter"] / 2
    feather = DESIGN["bowl"]["feather_px"] * size / (TILE[0] - 14)
    for y in range(image.height):
        for x in range(image.width):
            dx, dy = (x + .5) / scale - size / 2, (y + .5) / scale - size / 2
            if pressed:
                dy -= DESIGN["shape"]["pressed_shift"] * size / TILE[0]
            r = math.hypot(dx, dy)
            alpha = smoothstep((radius - r) / feather)
            if not alpha:
                continue
            meniscus = math.exp(-.5 * ((r - radius + feather) / 2) ** 2) * (dx + dy) / max(r * math.sqrt(2), 1) * 2
            color = DESIGN["midpoint_rgb"]["round"][index]
            factor = DESIGN["lighting"]["pressed_scale"] if pressed else 1
            pixels[x, y] = tuple(round((v + meniscus) * factor) for v in color) + (round(alpha * 255),)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def composite_cap(tile, bowl, insets, size):
    base = nine_slice(tile, insets, size)
    if bowl is not None:
        base = Image.alpha_composite(base, aspect_fit(bowl, size))
    return base


def surface(index, pressed=False, kind="round", theme="dark", size=TILE, landscape=False):
    return composite_cap(raw_keycap(index, pressed, kind, theme),
                         bowl_image(index, pressed) if kind == "round" else None,
                         DESIGN["landscape_insets"] if landscape else INSETS, size)


def png(image):
    stream = io.BytesIO()
    image.save(stream, format="PNG", optimize=False)
    return stream.getvalue()


LANDSCAPE_SIZES = ((189, 112), (253, 105), (353, 112), (472, 112))


@lru_cache(maxsize=6)
def atlas_bytes(theme):
    w, h = TILE
    atlas = Image.new("RGBA", (10 * w, 4 * h))
    entries = {}
    for index in range(10):
        for k, kind in enumerate(KINDS):
            for row, state in enumerate(("normal", "pressed")):
                y = (k * 2 + row) * h
                atlas.paste(raw_keycap(index, bool(row), kind, theme), (index * w, y))
                entries[f"b{index}_{kind}_{state}"] = {
                    "rect": {"x": index * w, "y": y, "width": w, "height": h},
                    "insets": INSETS.copy(),
                }
    for name, entry in list(entries.items()):
        entries[name + "_landscape"] = entry | {"insets": DESIGN["landscape_insets"].copy()}
    return png(atlas), yaml.safe_dump(entries, sort_keys=False).encode()


@lru_cache(maxsize=6)
def background_bytes(theme):
    width, height = DESIGN["background_size"]
    desc = {"field": {"rect": {"x": 0, "y": 0, "width": width, "height": height}}}
    return (
        png(Image.new("RGB", (width, height), rgb(palette()[theme]["canvas"]))),
        yaml.safe_dump(desc, sort_keys=False).encode(),
    )


@lru_cache(maxsize=1)
def bowl_atlas_bytes():
    size = DESIGN["bowl"]["tile"]
    atlas = Image.new("RGBA", (size * 10, size * 2))
    entries = {}
    for band in range(10):
        for row, state in enumerate(("normal", "pressed")):
            atlas.paste(bowl_image(band, bool(row)), (band * size, row * size))
            entries[f"b{band}_{state}"] = {"rect": {"x": band * size, "y": row * size, "width": size, "height": size}}
    return png(atlas), yaml.safe_dump(entries, sort_keys=False).encode()


def generate(output):
    for theme in ("light", "dark"):
        for stem, data in [
            ("color-gloss-caps", atlas_bytes(theme)),
            ("color-gloss-field", background_bytes(theme)),
            ("color-gloss-bowls", bowl_atlas_bytes()),
        ]:
            for ext, content in zip(("png", "yaml"), data):
                dest = output / theme / "resources" / (stem + "." + ext)
                if dest.exists():
                    raise FileExistsError("reserved gloss asset already exists")
                dest.write_bytes(content)
