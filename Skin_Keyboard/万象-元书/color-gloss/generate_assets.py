#!/usr/bin/env python3
"""Generate opaque glossy caps with a reflection inside a protected corner."""
import io
import json
import math
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / 'design.json').read_text())
TILE, INSETS = DESIGN['tile'], DESIGN['insets']
PROFILES = tuple(DESIGN['profiles'])


def rgb(value):
    return tuple(int(value.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))


def band(key, m):
    if key in {'spaceButton', 'spaceFirstButton', 'spaceSecondButton'}:
        return 9
    return m if len(key) == 7 and key[1:] == 'Button' else 8


def palette(profile):
    if profile not in PROFILES:
        raise ValueError('unknown gloss profile')
    p = DESIGN
    data = {'canvas': p['canvas'], 'ink': p['ink'],
            'candidate': {'text': p['ink'], 'selected': p['selected'], 'pressed': p['pressed']},
            'keys': [{'normal': [p['functional']] * 2, 'highlight': [p['functional']] * 2,
                      'edge': p['functional']} for _ in range(8)]}
    return {theme: data for theme in ('light', 'dark')}


def distance(x, y, depth=0, shift=0):
    s = DESIGN['shape']
    hx, hy = TILE / 2 - s['margin'], TILE / 2 - s['margin'] - depth / 2
    qx = abs(x - TILE / 2) - hx + s['radius']
    qy = abs(y - (TILE / 2 - depth / 2 + shift)) - hy + s['radius']
    return (max(qx, 0) ** s['exponent'] + max(qy, 0) ** s['exponent']) ** (1 / s['exponent']) + min(max(qx, qy), 0) - s['radius']


def reflection(x, y, pressed=False):
    """Compact circular highlight never crosses the protected top-left patch."""
    light = DESIGN['lighting']
    cx, cy = light['reflection_center']
    cy += DESIGN['shape']['pressed_shift'] if pressed else 0
    radius = light['reflection_radius']
    return max(0, 1 - math.hypot(x - cx, y - cy) ** 2 / radius ** 2) ** 2


def keycap(profile, index, pressed):
    palette(profile)
    s, light, p = DESIGN['shape'], DESIGN['lighting'], DESIGN['profiles'][profile]
    hues = DESIGN['hues_b' if profile == 'b' else 'hues_a'] + [DESIGN['functional'], DESIGN['space']]
    color = rgb(hues[index])
    size, ss = TILE * 3, 3
    face = Image.new('RGBA', (size, size))
    mask = Image.new('L', face.size)
    pixels, masks = face.load(), mask.load()
    depth = s['pressed_depth'] if pressed else s['depth']
    shift = s['pressed_shift'] if pressed else 0
    for py in range(size):
        for px in range(size):
            x, y = (px + .5) / ss, (py + .5) / ss
            outer, inner = distance(x, y), distance(x, y, depth, shift)
            coverage = max(0, min(1, .5 - outer * ss))
            masks[px, py] = round(coverage * 255)
            if not coverage:
                continue
            t = min(1, max(0, (y - s['margin'] - shift) / (TILE - 2 * s['margin'] - depth)))
            factor = DESIGN['brightness'] * p['brightness'] * (DESIGN['top_scale'] * (1 - t) + DESIGN['bottom_scale'] * t)
            factor *= light['pressed_scale'] if pressed else 1
            fill = [c * factor for c in color]
            if inner > 0:
                fill = [v * .38 for v in fill]
            else:
                # Directional fine rim, strongest along the top edge.
                rim = math.exp(inner / light['rim_width']) * light['rim'] * (1 - .6 * t)
                spot = reflection(x, y, pressed) * light['reflection'] * p['reflection']
                fill = [v * (1 - rim - spot) + (v * .48 + 100) * (rim + spot) for v in fill]
            pixels[px, py] = tuple(round(max(0, min(255, v))) for v in fill) + (round(coverage * 255),)
    glow = Image.new('RGBA', face.size, color + (0,))
    blurred = mask.filter(ImageFilter.GaussianBlur(light['glow_radius'] * ss))
    glow.putalpha(blurred.point(lambda a: round(a * light['glow'] * p['glow'] * (.6 if pressed else 1))))
    return Image.alpha_composite(glow, face).resize((TILE, TILE), Image.Resampling.LANCZOS)


def png(image):
    stream = io.BytesIO()
    image.save(stream, format='PNG', optimize=False)
    return stream.getvalue()


@lru_cache(maxsize=6)
def atlas_bytes(profile, theme):
    palette(profile)
    atlas = Image.new('RGBA', (10 * TILE, 2 * TILE))
    entries = {}
    for index in range(10):
        for row, state in enumerate(('normal', 'pressed')):
            atlas.paste(keycap(profile, index, bool(row)), (index * TILE, row * TILE))
            entries[f'b{index}_{state}'] = {
                'rect': {'x': index * TILE, 'y': row * TILE, 'width': TILE, 'height': TILE},
                'insets': INSETS.copy()}
    return png(atlas), yaml.safe_dump(entries, sort_keys=False).encode()


@lru_cache(maxsize=6)
def background_bytes(profile, theme):
    palette(profile)
    width, height = DESIGN['background_size']
    desc = {'field': {'rect': {'x': 0, 'y': 0, 'width': width, 'height': height}}}
    return png(Image.new('RGB', (width, height), rgb(DESIGN['canvas']))), yaml.safe_dump(desc, sort_keys=False).encode()


def generate(output, profile):
    for theme in ('light', 'dark'):
        for stem, data in [('color-gloss-caps', atlas_bytes(profile, theme)),
                           ('color-gloss-field', background_bytes(profile, theme))]:
            for ext, content in zip(('png', 'yaml'), data):
                dest = output / theme / 'resources' / (stem + '.' + ext)
                if dest.exists():
                    raise FileExistsError('reserved gloss asset already exists')
                dest.write_bytes(content)
