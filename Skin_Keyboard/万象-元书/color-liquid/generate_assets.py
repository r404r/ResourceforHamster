#!/usr/bin/env python3
"""Bake transparent surface optics and quiet static fields; no runtime shader."""
import io
import json
import math
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import Image, ImageChops, ImageFilter

HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / 'design.json').read_text())
PROFILES = ('a', 'c')
INSETS = DESIGN['insets']
TILE = DESIGN['tile']


def rgb(value):
    return tuple(int(value.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))


def palette(profile):
    if profile not in PROFILES:
        raise ValueError('unknown liquid profile')
    result = {}
    for theme in ('light', 'dark'):
        p = DESIGN[theme]
        fill = '#' + ''.join(f'{v:02X}' for v in p['fill'])
        result[theme] = {'canvas': p['canvas'], 'ink': p['ink'],
                         'candidate': {'text': p['ink'], 'selected': p['selected'], 'pressed': p['pressed']},
                         'keys': [{'normal': [fill, fill], 'highlight': [fill, fill], 'edge': fill} for _ in range(8)]}
    return result


def bevel(t):
    """Fourth-power convex shoulder, from the cited MIT optical reference."""
    return (1 - (1 - max(0, min(1, t))) ** 4) ** .25


def distance(x, y, pressed):
    s = DESIGN['shape']
    half = TILE / 2 - s['margin'] - (s['press_inset'] if pressed else 0)
    qx, qy = abs(x - TILE / 2) - half + s['radius'], abs(y - TILE / 2) - half + s['radius']
    return (max(qx, 0) ** s['exponent'] + max(qy, 0) ** s['exponent']) ** (1 / s['exponent']) + min(max(qx, qy), 0) - s['radius']


def keycap(theme, profile, band, pressed):
    p, light = DESIGN[theme], DESIGN['lighting']
    fields = p['neutral_fields' if profile == 'a' else 'flow_fields']
    tint = fields[band]
    size, ss = TILE * 2, 2
    face = Image.new('RGBA', (size, size))
    shadow_mask = Image.new('L', face.size)
    pixels, mask = face.load(), shadow_mask.load()
    dx, dy = light['direction']
    norm = math.hypot(dx, dy)
    for py in range(size):
        for px in range(size):
            x, y = (px + .5) / ss, (py + .5) / ss
            d = distance(x, y, pressed)
            coverage = max(0, min(1, .5 - d * ss))
            mask[px, py] = round(coverage * 255)
            if coverage == 0:
                continue
            depth = max(0, -d)
            gx = distance(x + .05, y, pressed) - distance(x - .05, y, pressed)
            gy = distance(x, y + .05, pressed) - distance(x, y - .05, pressed)
            gn = math.hypot(gx, gy) or 1
            along = (gx * dx + gy * dy) / gn / norm
            directional = max(0, along) ** 2 + light['return'] * max(0, -along) ** 3
            shoulder = 1 - bevel(depth / DESIGN['shape']['bevel'])
            sharp = math.exp(-depth / light['sharp_width'])
            soft = max(0, 1 - depth / light['soft_width']) ** 2.6
            fresnel = shoulder ** 3
            rim = min(.9, p['rim_alpha'] * directional * (sharp + .35 * soft) * (1.18 if pressed else 1))
            fill_alpha = p['pressed_alpha' if pressed else 'alpha']
            # Premultiplied source-over: tint the rim, keep the center clear.
            edge_rgb = [min(255, v * .20 + 204) for v in tint]
            alpha = rim + fill_alpha * (1 - rim)
            color = [(edge_rgb[i] * rim + p['fill'][i] * fill_alpha * (1 - rim)) / alpha for i in range(3)]
            # A delicate dark contour complements the lit side, not a heavy lip.
            outline = .07 * math.exp(-depth / .55) * (1 - directional)
            color = [c * (1 - outline) + v * outline for c, v in zip(color, (20, 30, 50))]
            # Static Fresnel tint; it never samples a host image.
            color = [c * (1 - fresnel * .05) + v * fresnel * .05 for c, v in zip(color, tint)]
            pixels[px, py] = tuple(round(c) for c in color) + (round(alpha * coverage * 255),)
    shadow = Image.new('RGBA', face.size, (12, 18, 30, 0))
    shifted = Image.new('L', face.size)
    shifted.paste(shadow_mask, (0, ss if not pressed else 0))
    shifted = shifted.filter(ImageFilter.GaussianBlur(1.1 * ss))
    outside = ImageChops.multiply(shifted, ImageChops.invert(shadow_mask))
    shadow.putalpha(outside.point(lambda v: round(v * light['shadow_alpha'] * (.55 if pressed else 1))))
    return Image.alpha_composite(shadow, face).resize((TILE, TILE), Image.Resampling.LANCZOS)


def png(image):
    stream = io.BytesIO()
    image.save(stream, format='PNG', optimize=False)
    return stream.getvalue()


@lru_cache(maxsize=4)
def atlas_bytes(profile, theme):
    palette(profile)
    atlas = Image.new('RGBA', (3 * TILE, 2 * TILE))
    entries = {}
    for band in range(3):
        for row, state in enumerate(('normal', 'pressed')):
            atlas.paste(keycap(theme, profile, band, bool(row)), (band * TILE, row * TILE))
            entries[f'b{band}_{state}'] = {'rect': {'x': band * TILE, 'y': row * TILE, 'width': TILE, 'height': TILE}, 'insets': INSETS.copy()}
    return png(atlas), yaml.safe_dump(entries, sort_keys=False).encode()


@lru_cache(maxsize=4)
def background_bytes(profile, theme):
    palette(profile)
    p = DESIGN[theme]
    width, height = DESIGN['background_size']
    image = Image.new('RGB', (width, height))
    pixels = image.load()
    base = rgb(p['canvas'])
    fields = p['neutral_fields' if profile == 'a' else 'flow_fields']
    centers = ((.04, .55), (.76, .40), (.65, 1.02))
    for y in range(height):
        yy = y / (height - 1)
        # A constant top border joins the toolbar/candidate canvas seamlessly.
        fade = max(0, min(1, (yy - .10) / .30))
        fade = fade * fade * (3 - 2 * fade)
        for x in range(width):
            weights = [math.exp(-(((x / (width - 1) - cx) / .52) ** 2 + ((yy - cy) / .60) ** 2) * 2) for cx, cy in centers]
            total = sum(weights)
            strength = .85 * fade * min(1, total)
            field = [sum(w * c[i] for w, c in zip(weights, fields)) / total for i in range(3)]
            pixels[x, y] = tuple(round(a * (1 - strength) + b * strength) for a, b in zip(base, field))
    desc = {'field': {'rect': {'x': 0, 'y': 0, 'width': width, 'height': height}}}
    return png(image), yaml.safe_dump(desc, sort_keys=False).encode()


def generate(output, profile):
    for theme in ('light', 'dark'):
        resources = output / theme / 'resources'
        for stem, data in (('color-liquid-caps', atlas_bytes(profile, theme)), ('color-liquid-field', background_bytes(profile, theme))):
            for ext, content in zip(('png', 'yaml'), data):
                dest = resources / (stem + '.' + ext)
                if dest.exists():
                    raise FileExistsError('reserved liquid asset already exists')
                dest.write_bytes(content)
