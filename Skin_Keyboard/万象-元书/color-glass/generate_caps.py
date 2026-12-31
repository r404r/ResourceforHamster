#!/usr/bin/env python3
"""Generate original translucent nine-slice glass caps without external assets."""
import argparse
import colorsys
import io
import json
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
TILE = 64
INSETS = {'top': 14, 'bottom': 16, 'left': 14, 'right': 14}
PROFILES = ('tinted', 'neutral')


def palette(profile):
    if profile not in PROFILES:
        raise ValueError('unknown glass profile')
    original = json.loads((HERE.parent / 'color-rime/palette.json').read_text())
    result = {}
    for theme, old in original.items():
        light = theme == 'light'
        keys = []
        for item in old['keys']:
            rgb = tuple(int(item['normal'][0].lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
            hue = colorsys.rgb_to_hls(*rgb)[0]
            saturation = .48 if profile == 'tinted' else 0

            def color(luminance, alpha):
                channels = colorsys.hls_to_rgb(hue, luminance, saturation)
                return '#' + ''.join(f'{round(c * 255):02X}' for c in channels) + f'{alpha:02X}'

            keys.append({
                'normal': [color(.91 if light else .16, 224), color(.82 if light else .10, 232)],
                'highlight': [color(.79 if light else .25, 240), color(.72 if light else .18, 240)],
                'edge': color(.70 if light else .12, 244),
            })
        result[theme] = {
            'canvas': '#DCE2EB' if light else '#191E28',
            'ink': '#111820' if light else '#FFFFFF',
            'candidate': {'text': '#111820' if light else '#FFFFFF',
                          'selected': '#B6C7DD' if light else '#35465C',
                          'pressed': '#A8BBD4' if light else '#40536B'},
            'keys': keys,
        }
    return result


def rgba(value):
    return tuple(int(value.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4, 6))


def keycap(colors, light, pressed=False):
    """A three-stop face, fine rim, top glint, lower lip and soft shadow."""
    scale = 4
    size = TILE * scale
    image = Image.new('RGBA', (size, size))
    shadow = Image.new('RGBA', image.size)
    ImageDraw.Draw(shadow).rounded_rectangle((3 * scale, 5 * scale, 61 * scale, 62 * scale),
                                             radius=11 * scale, fill=(0, 0, 0, 28 if pressed else 55))
    image = Image.alpha_composite(image, shadow.filter(ImageFilter.GaussianBlur(scale)))
    top, bottom = map(rgba, colors['highlight' if pressed else 'normal'])
    middle = tuple(round((a + b) / 2) for a, b in zip(top, bottom))
    face = Image.new('RGBA', image.size)
    draw = ImageDraw.Draw(face)
    for y in range(size):
        ratio = min(1, max(0, (y / scale - 2) / 58))
        a, b, t = (top, middle, ratio / .38) if ratio < .38 else (middle, bottom, (ratio - .38) / .62)
        value = tuple(round(c + (d - c) * t) for c, d in zip(a, b))
        draw.line((0, y, size, y), fill=value)
    mask = Image.new('L', image.size)
    ImageDraw.Draw(mask).rounded_rectangle((2 * scale, 2 * scale, 61 * scale, 60 * scale), radius=11 * scale, fill=255)
    image.paste(face, (0, 0), mask)
    draw = ImageDraw.Draw(image)
    rim = (255, 255, 255, 210) if light else (108, 128, 151, 225)
    draw.rounded_rectangle((2 * scale, 2 * scale, 61 * scale, 60 * scale), radius=11 * scale,
                           outline=rim, width=scale)
    draw.line((14 * scale, 3 * scale, 49 * scale, 3 * scale),
              fill=(255, 255, 255, 230) if light else (120, 139, 162, 230), width=scale)
    draw.line((14 * scale, 59 * scale, 49 * scale, 59 * scale), fill=rgba(colors['edge']), width=scale)
    return image.resize((TILE, TILE), Image.Resampling.LANCZOS)


def atlas_bytes(profile, theme):
    p = palette(profile)[theme]
    atlas = Image.new('RGBA', (8 * TILE, 2 * TILE))
    entries = {}
    for index, colors in enumerate(p['keys']):
        for row, state in enumerate(('normal', 'pressed')):
            atlas.paste(keycap(colors, theme == 'light', bool(row)), (index * TILE, row * TILE))
            entries[f'm{index}_{state}'] = {
                'rect': {'x': index * TILE, 'y': row * TILE, 'width': TILE, 'height': TILE},
                'insets': INSETS.copy(),
            }
    stream = io.BytesIO()
    atlas.save(stream, format='PNG', optimize=False)
    return stream.getvalue(), yaml.safe_dump(entries, sort_keys=False).encode()


def generate(output, profile='tinted'):
    for theme in ('light', 'dark'):
        resources = output / theme / 'resources'
        resources.mkdir(parents=True, exist_ok=True)
        for ext, data in zip(('png', 'yaml'), atlas_bytes(profile, theme)):
            target = resources / ('color-glass-caps.' + ext)
            if target.exists():
                raise FileExistsError('glass resource already exists')
            target.write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--profile', choices=PROFILES, default='tinted')
    args = parser.parse_args()
    generate(args.output, args.profile)
