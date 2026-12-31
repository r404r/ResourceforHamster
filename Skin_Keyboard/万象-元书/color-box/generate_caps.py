#!/usr/bin/env python3
"""Generate original keycap atlases using the existing color-rime palette."""
import argparse
import json
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFilter

PALETTE = Path(__file__).resolve().parent.parent / 'color-rime/palette.json'
TILE = 64
CAP_INSETS = {'top': 14, 'bottom': 16, 'left': 14, 'right': 14}


def rgb(color, canvas):
    value = color.lstrip('#')
    channels = [int(value[i:i + 2], 16) for i in (0, 2, 4)]
    alpha = int(value[6:8], 16) / 255 if len(value) == 8 else 1
    return tuple(round(c * alpha + b * (1 - alpha)) for c, b in zip(channels, canvas))


def keycap(palette, index, pressed=False, size=TILE):
    """Paint skirt, face, highlight and shadow; labels stay in the original skin."""
    scale = 4
    canvas = rgb(palette['canvas'], (0, 0, 0))
    colors = palette['keys'][index]
    top, bottom = [rgb(c, canvas) for c in colors['highlight' if pressed else 'normal']]
    edge = rgb(colors['edge'], canvas)
    image = Image.new('RGBA', (size * scale, size * scale))
    shift = 3 if pressed else 0

    def box(values):
        return tuple(round(v * scale) for v in values)

    shadow = Image.new('RGBA', image.size)
    alpha = 100 if palette['canvas'] == '#18191D' else 55
    ImageDraw.Draw(shadow).rounded_rectangle(box((2, 5 + shift, 61, 62)), radius=12 * scale,
                                             fill=(0, 0, 0, alpha // (2 if pressed else 1)))
    image = Image.alpha_composite(image, shadow.filter(ImageFilter.GaussianBlur(1.2 * scale)))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(box((1, 2 + shift, 62, 61)), radius=12 * scale, fill=edge + (255,))
    mask = Image.new('L', image.size)
    ImageDraw.Draw(mask).rounded_rectangle(box((4, 4 + shift, 59, 54 + shift)), radius=10 * scale, fill=255)
    face = Image.new('RGBA', image.size)
    painter = ImageDraw.Draw(face)
    for y in range((4 + shift) * scale, (54 + shift) * scale + 1):
        ratio = (y / scale - 4 - shift) / 50
        color = tuple(round(a + (b - a) * ratio) for a, b in zip(top, bottom))
        painter.line((0, y, image.width, y), fill=color + (255,))
    image.paste(face, (0, 0), mask)
    # An inset contour defines the top rim without introducing a brighter palette.
    ImageDraw.Draw(image).rounded_rectangle(box((3, 3 + shift, 60, 55 + shift)),
                                           radius=11 * scale, outline=bottom + (255,), width=scale)
    image = image.resize((size, size), Image.Resampling.LANCZOS)
    # Limit resampling overshoot to the palette envelope, including the rim.
    maxima = tuple(max(a, b, c) for a, b, c in zip(top, bottom, edge))
    image.putdata([tuple(min(c, maximum) for c, maximum in zip(pixel[:3], maxima)) + (pixel[3],)
                   for pixel in image.getdata()])
    return image


def generate(output):
    palettes = json.loads(PALETTE.read_text())
    for theme, palette in palettes.items():
        resources = output / theme / 'resources'
        resources.mkdir(parents=True, exist_ok=True)
        png, descriptor = resources / 'color-box-caps.png', resources / 'color-box-caps.yaml'
        if png.exists() or descriptor.exists():
            raise FileExistsError('keycap resources already exist')
        atlas = Image.new('RGBA', (8 * TILE, 2 * TILE))
        entries = {}
        for index in range(8):
            for row, state in enumerate(('normal', 'pressed')):
                atlas.paste(keycap(palette, index, bool(row)), (index * TILE, row * TILE))
                entries[f'm{index}_{state}'] = {
                    'rect': {'x': index * TILE, 'y': row * TILE, 'width': TILE, 'height': TILE},
                    'insets': CAP_INSETS.copy(),
                }
        atlas.save(png, optimize=False)
        descriptor.write_text(yaml.safe_dump(entries, sort_keys=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    generate(parser.parse_args().output)
