#!/usr/bin/env python3
"""Assemble color-box on top of the unchanged color-rime palette layer."""
import argparse
import importlib.util
import io
import json
import shutil
import sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import _jsonnet
import yaml
from PIL import Image, ImageColor, ImageDraw, ImageFont

from generate_caps import generate

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
COLOR = HERE.parent / 'color-rime'
sys.path.insert(0, str(REPO / 'tools/skin-check'))
import prerender as precompiled
spec = importlib.util.spec_from_file_location('color_rime_assembly', COLOR / 'assemble.py')
color = importlib.util.module_from_spec(spec)
spec.loader.exec_module(color)


def assemble(output, version=None, profile='B', mode='source'):
    if mode not in {'source', 'prerendered'}:
        raise ValueError('unknown assembly mode')
    output = output.resolve()
    if output.name not in {'color-box', 'color-box-A', 'color-box-B'}:
        raise ValueError('output name must be color-box, color-box-A or color-box-B')
    if output.name != 'color-box' and output.name != 'color-box-' + profile:
        raise ValueError('comparison name must match the profile')
    if profile not in {'A', 'B'}:
        raise ValueError('unknown profile')
    if output == REPO or REPO in output.parents:
        raise ValueError('assemble outside the repository')
    if output.exists():
        raise FileExistsError('output already exists')
    seed = output.parent / 'color-rime'
    color.assemble(seed, version)
    seed.rename(output)
    jdir = output / 'jsonnet'
    (jdir / 'overlay.libsonnet').rename(jdir / 'color-rime-overlay.libsonnet')
    shutil.copy2(HERE / 'overlay.libsonnet', jdir / 'overlay.libsonnet')
    (jdir / 'box-profile.json').write_text(json.dumps(profile) + '\n')
    (jdir / 'box-name.json').write_text(json.dumps(output.name) + '\n')
    config = yaml.safe_load((output / 'config.yaml').read_text())
    config['name'] = output.name
    (output / 'config.yaml').write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False))
    (output / 'README.md').rename(output / 'COLOR-RIME-README.md')
    shutil.copy2(HERE / 'PACKAGE-README.md', output / 'README.md')
    if profile == 'B':
        generate(output)
    if mode == 'prerendered':
        precompiled.prerender(output, preview)
    return output


def nine_slice(tile, insets, size):
    """Approximate the documented protected regions for exported schematics."""
    left, right = insets['left'], insets['right']
    top, bottom = insets['top'], insets['bottom']
    width, height = size
    # Small preview cells scale the whole tile; runtime resizing is device-owned.
    if width <= left + right or height <= top + bottom:
        return tile.resize(size, Image.Resampling.LANCZOS)
    xs, ys = [0, left, tile.width - right, tile.width], [0, top, tile.height - bottom, tile.height]
    dx, dy = [0, left, width - right, width], [0, top, height - bottom, height]
    image = Image.new('RGBA', size)
    for x in range(3):
        for y in range(3):
            part = tile.crop((xs[x], ys[y], xs[x + 1], ys[y + 1]))
            part = part.resize((dx[x + 1] - dx[x], dy[y + 1] - dy[y]), Image.Resampling.BILINEAR)
            image.paste(part, (dx[x], dy[y]))
    return image


def preview(output, theme='dark', destination=None):
    entry = output / 'jsonnet/main.jsonnet'
    doc = yaml.safe_load(json.loads(_jsonnet.evaluate_snippet(
        str(entry.parent / 'preview.jsonnet'), '(import "main.jsonnet")["' + theme + '/pinyin_26_portrait.yaml"]',
        jpathdir=[str(entry.parent)])))
    profile = json.loads((entry.parent / 'box-profile.json').read_text())
    # Reuse the original schematic for candidates and the actual layout widths.
    color.preview(output, theme, destination or output / 'demo.png')
    target = destination or output / 'demo.png'
    image = Image.open(target).convert('RGBA')
    draw = ImageDraw.Draw(image)
    canvas = '#' + doc['keyboardBackgroundStyle']['normalColor'].lstrip('#')
    ink = '#EBEBF0' if theme == 'dark' else '#333340'
    draw.rectangle((0, 0, 1000, 80), fill=canvas)
    font = ImageFont.truetype('DejaVuSans.ttf', 24)
    draw.text((20, 8), f'{output.name} / {profile} / {theme}', fill=ink, font=font)
    draw.text((20, 48), 'Generated schematic; device rendering and press feel are unverified', fill=ink)
    draw.rectangle((0, 170, 1000, 750), fill=canvas)
    rows = []

    def visit(node):
        if isinstance(node, list):
            for child in node:
                visit(child)
        elif isinstance(node, dict) and 'HStack' in node:
            children = node['HStack'].get('subviews', [])
            if any('Cell' in child for child in children):
                rows.append(children)
            else:
                visit(children)

    visit(doc['keyboardLayout'])
    height = 510 / len(rows)
    for row_index, row in enumerate(rows):
        cells = [(child['Cell'], doc[child['Cell']]) for child in row if 'Cell' in child]
        widths = [node.get('size', {}).get('width', {}).get('percentage', 0) for _, node in cells]
        total, x = sum(widths) or 1, 10
        for (name, node), width in zip(cells, widths):
            w = 980 * width / total
            if w <= 0:
                continue
            y = 175 + row_index * height
            refs = node['backgroundStyle']
            style = doc[refs if isinstance(refs, str) else refs[0]['styleName']]
            size = (max(1, round(w - 6)), round(height - 8))
            if style['buttonStyleType'] == 'fileImage':
                ref = style['normalImage']
                resources = output / theme / 'resources'
                desc = yaml.safe_load((resources / (ref['file'] + '.yaml')).read_text())[ref['image']]
                rect = desc['rect']
                with Image.open(resources / (ref['file'] + '.png')) as atlas:
                    tile = atlas.crop((rect['x'], rect['y'], rect['x'] + rect['width'], rect['y'] + rect['height']))
                tile = nine_slice(tile, desc['insets'], size)
            else:
                tile = Image.new('RGBA', size)
                colors = [ImageColor.getcolor(c, 'RGBA') for c in style['normalColor']]
                stops = style['colorLocation']
                painter = ImageDraw.Draw(tile)
                for line in range(tile.height):
                    ratio = line / max(1, tile.height - 1)
                    index = next((i for i in range(len(stops) - 1) if ratio <= stops[i + 1]), len(stops) - 2)
                    fraction = (ratio - stops[index]) / (stops[index + 1] - stops[index])
                    value = tuple(round(a + (b - a) * fraction) for a, b in zip(colors[index], colors[index + 1]))
                    painter.line((0, line, tile.width, line), fill=value)
                mask = Image.new('L', size)
                ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=12, fill=255)
                tile.putalpha(Image.composite(tile.getchannel('A'), Image.new('L', size), mask))
            image.alpha_composite(tile, (round(x + 3), round(y)))
            label = name.removesuffix('Button')
            labels = {'shift': 'Shift', 'backspace': 'Del', 'space': 'Space', 'enter': 'Enter',
                      'cn2en': 'EN', 'spaceRight': ',', 'left': '<', 'right': '>', 'head': 'Home',
                      'tail': 'End', 'select': 'Sel', 'copy': 'Copy', 'paste': 'Paste', 'cut': 'Cut', '123': '123'}
            draw.text((x + w / 2, y + height / 2 - 4), labels.get(label, label.upper()),
                      font=font, fill='white', anchor='mm')
            x += w
    image.convert('RGB').save(target)


def validate_package(archive):
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert names and names[0] in {'color-box/', 'color-box-A/', 'color-box-B/'}
        root = names[0].rstrip('/')
        assert bundle.infolist()[0].is_dir() and len(names) == len(set(names)), 'invalid root or duplicate'
        files = {}
        directories = set()
        for info in bundle.infolist():
            parts = PurePosixPath(info.filename).parts
            assert parts[0] == root and '..' not in parts and '\\' not in info.filename, 'invalid namespace'
            rel = '/'.join(parts[1:])
            if info.is_dir():
                directories.add(info.filename)
            else:
                files[rel] = bundle.read(info)
        required_dirs = {root + '/'} | {str(p) + '/' for f in files for p in (PurePosixPath(root) / f).parents if str(p) != '.'}
        assert required_dirs <= directories, 'missing directory entries'
        assert bundle.testzip() is None, 'archive CRC failed'
        profile = json.loads(files['jsonnet/box-profile.json'])
        assert profile in {'A', 'B'} and (root == 'color-box' or root == 'color-box-' + profile)
        assert json.loads(files['jsonnet/box-name.json']) == root, 'runtime name mismatch'
        assert yaml.safe_load(files['config.yaml'])['name'] == root, 'package name mismatch'
        assert files['jsonnet/overlay.libsonnet'] == (HERE / 'overlay.libsonnet').read_bytes(), 'depth overlay changed'
        assert files['jsonnet/color-rime-overlay.libsonnet'] == (COLOR / 'overlay.libsonnet').read_bytes(), 'palette overlay changed'
        for source, target in [('palette.json', 'color-palette.json'), ('targets.json', 'color-targets.json')]:
            assert files['jsonnet/' + target] == (COLOR / source).read_bytes(), 'palette inputs changed'
        extras = {'jsonnet/box-profile.json', 'jsonnet/box-name.json', 'jsonnet/color-rime-overlay.libsonnet', 'COLOR-RIME-README.md'}
        if profile == 'B':
            for theme in ('dark', 'light'):
                for suffix in ('png', 'yaml'):
                    extras.add(f'{theme}/resources/color-box-caps.{suffix}')
                with Image.open(io.BytesIO(files[f'{theme}/resources/color-box-caps.png'])) as atlas:
                    assert atlas.size == (512, 128) and atlas.format == 'PNG'
                    atlas.verify()
        # Validate the inherited package with its original validator, after undoing
        # just the explicit depth additions in an in-memory view of the archive.
        config = yaml.safe_load(files['config.yaml'])
        files['config.yaml'] = yaml.safe_dump(config | {'name': 'color-rime'}, allow_unicode=True, sort_keys=False).encode()
        files['jsonnet/overlay.libsonnet'] = files['jsonnet/color-rime-overlay.libsonnet']
        files['README.md'] = files['COLOR-RIME-README.md']
        memory = io.BytesIO()
        with ZipFile(memory, 'w') as inherited:
            for directory in sorted(directories, key=lambda d: (len(d), d)):
                inherited.writestr('color-rime/' + directory[len(root) + 1:], b'')
            for name, data in files.items():
                if name not in extras:
                    inherited.writestr('color-rime/' + name, data)
        memory.seek(0)
        color.validate_package(memory)
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--version')
    parser.add_argument('--mode', choices=['source', 'prerendered'], default='source')
    parser.add_argument('--profile', choices=['A', 'B'], default='B')
    parser.add_argument('--package', type=Path)
    parser.add_argument('--previews', type=Path)
    args = parser.parse_args()
    if args.mode == 'prerendered' and args.previews:
        parser.error('export extra previews with source mode before prerendering')
    if args.previews:
        previews = args.previews.resolve()
        output = args.output.resolve()
        if previews == REPO or REPO in previews.parents or previews == output or output in previews.parents:
            parser.error('previews must be outside the repository and assembled skin')
        previews.mkdir(parents=True, exist_ok=False)
    output = assemble(args.output, args.version, args.profile, args.mode)
    print(f'assembled {output.name}; profile {args.profile}')
    if args.package:
        color.package(output, args.package, preview_fn=preview, validate_fn=validate_package)
    if args.previews:
        for theme in ('dark', 'light'):
            preview(output, theme, previews / (output.name + '-' + theme + '.png'))


if __name__ == '__main__':
    main()
