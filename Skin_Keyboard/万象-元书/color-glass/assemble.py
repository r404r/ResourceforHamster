#!/usr/bin/env python3
"""Assemble an independent v1 glass skin from the unchanged WanxiangSkin source."""
import argparse
import importlib.util
import io
import json
import shutil
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import _jsonnet
import yaml
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
COLOR = HERE.parent / 'color-rime'


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


color = module('glass_color_assembly', COLOR / 'assemble.py')
caps = module('glass_caps', HERE / 'generate_caps.py')


def assemble(output, version=None, profile='tinted', mode='source'):
    output = output.resolve()
    if mode not in {'source', 'prerendered'}:
        raise ValueError('unknown assembly mode')
    if profile not in caps.PROFILES:
        raise ValueError('unknown glass profile')
    if output.name not in {'color-glass', 'color-glass-' + profile}:
        raise ValueError('output name must match glass profile')
    if output == REPO or REPO in output.parents:
        raise ValueError('assemble outside repository')
    if output.exists():
        raise FileExistsError('output already exists')
    for name in ('glass-name.json', 'glass-profile.json', 'color-rime-overlay.libsonnet'):
        if (color.SOURCE / 'jsonnet' / name).exists():
            raise ValueError('reserved wrapper filename exists upstream')
    seed = output.parent / 'color-rime'
    color.assemble(seed, version)
    seed.rename(output)
    jdir = output / 'jsonnet'
    (jdir / 'overlay.libsonnet').rename(jdir / 'color-rime-overlay.libsonnet')
    shutil.copy2(HERE / 'overlay.libsonnet', jdir / 'overlay.libsonnet')
    (jdir / 'color-palette.json').write_text(json.dumps(caps.palette(profile), indent=2) + '\n')
    for name, value in [('glass-profile', profile), ('glass-name', output.name)]:
        (jdir / (name + '.json')).write_text(json.dumps(value) + '\n')
    config = yaml.safe_load((output / 'config.yaml').read_text())
    (output / 'config.yaml').write_text(yaml.safe_dump(config | {'name': output.name}, allow_unicode=True, sort_keys=False))
    (output / 'README.md').rename(output / 'COLOR-RIME-README.md')
    shutil.copy2(HERE / 'PACKAGE-README.md', output / 'README.md')
    caps.generate(output, profile)
    if mode == 'prerendered':
        color.precompiled.prerender(output, preview)
    return output


def nine_slice(tile, insets, size):
    left, right, top, bottom = [insets[k] for k in ('left', 'right', 'top', 'bottom')]
    width, height = size
    if width <= left + right or height <= top + bottom:
        return tile.resize(size, Image.Resampling.LANCZOS)
    xs, ys = [0, left, tile.width - right, tile.width], [0, top, tile.height - bottom, tile.height]
    dx, dy = [0, left, width - right, width], [0, top, height - bottom, height]
    image = Image.new('RGBA', size)
    for x in range(3):
        for y in range(3):
            part = tile.crop((xs[x], ys[y], xs[x + 1], ys[y + 1]))
            image.paste(part.resize((dx[x + 1] - dx[x], dy[y + 1] - dy[y]), Image.Resampling.BILINEAR), (dx[x], dy[y]))
    return image


def preview(output, theme='dark', destination=None):
    entry = output / 'jsonnet/main.jsonnet'
    doc = yaml.safe_load(json.loads(_jsonnet.evaluate_snippet(
        str(entry.parent / 'preview.jsonnet'), '(import "main.jsonnet")["' + theme + '/pinyin_26_portrait.yaml"]',
        jpathdir=[str(entry.parent)])))
    p = json.loads((entry.parent / 'color-palette.json').read_text())[theme]
    image = Image.new('RGBA', (1200, 820), p['canvas'])
    font = ImageFont.truetype('DejaVuSans.ttf', 23)
    draw = ImageDraw.Draw(image)
    draw.text((24, 14), output.name + ' / ' + theme, font=font, fill=p['ink'])
    draw.text((24, 49), 'Schematic / static glass; device appearance unverified', font=font, fill=p['ink'])
    draw.rounded_rectangle((20, 92, 350, 153), radius=15, fill=p['candidate']['selected'])
    draw.text((40, 109), '1  ni hao', font=font, fill=p['ink'])
    draw.text((400, 109), '2  ni       3  hao', font=font, fill=p['ink'])
    rows = []

    def visit(node):
        if isinstance(node, list):
            for child in node:
                visit(child)
        elif isinstance(node, dict):
            for kind in ('HStack', 'VStack'):
                if kind in node:
                    children = node[kind].get('subviews', [])
                    if kind == 'HStack' and any('Cell' in c for c in children):
                        rows.append(children)
                    else:
                        visit(children)

    visit(doc['keyboardLayout'])
    resources = output / theme / 'resources'
    entries = yaml.safe_load((resources / 'color-glass-caps.yaml').read_text())
    with Image.open(resources / 'color-glass-caps.png') as atlas:
        labels = {'left': '<', 'right': '>', 'head': 'Home', 'tail': 'End', 'select': 'Sel',
                  'backspace': 'Del', 'cn2en': 'EN', 'en2cn': 'CN', 'spaceRight': ',',
                  'space': 'Space', 'spaceFirst': 'Space', 'spaceSecond': 'Space'}
        height = 560 / len(rows)
        for row_index, row in enumerate(rows):
            cells = [(c['Cell'], doc[c['Cell']]) for c in row if 'Cell' in c]
            widths = [n.get('size', {}).get('width', {}).get('percentage', 0) for _, n in cells]
            total, x = sum(widths) or 1, 12
            for (name, node), width in zip(cells, widths):
                w = 1176 * width / total
                if w <= 0:
                    continue
                ref = node['backgroundStyle']
                style = doc[ref if isinstance(ref, str) else ref[0]['styleName']]
                desc = entries[style['normalImage']['image']]
                r = desc['rect']
                tile = atlas.crop((r['x'], r['y'], r['x'] + r['width'], r['y'] + r['height']))
                tile = nine_slice(tile, desc['insets'], (max(1, round(w - 3)), round(height - 6)))
                y = 170 + row_index * height
                image.alpha_composite(tile, (round(x), round(y)))
                label = name.removesuffix('Button')
                draw.text((x + w / 2, y + height / 2), labels.get(label, label.upper()),
                          font=font, fill=p['ink'], anchor='mm')
                x += w
    image.convert('RGB').save(destination or output / 'demo.png')


def validate_package(archive):
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert names and names[0] in {'color-glass/', 'color-glass-tinted/', 'color-glass-neutral/'}, 'invalid root'
        root = names[0].rstrip('/')
        assert bundle.infolist()[0].is_dir() and len(names) == len(set(names)), 'root/duplicates'
        files, directories = {}, set()
        for info in bundle.infolist():
            parts = PurePosixPath(info.filename).parts
            assert parts and parts[0] == root and '..' not in parts and '\\' not in info.filename, 'invalid namespace'
            assert info.filename.rstrip('/') == PurePosixPath(info.filename).as_posix(), 'noncanonical namespace'
            assert not (info.external_attr >> 16 & 0o170000 == 0o120000), 'symlink in package'
            if info.is_dir():
                directories.add(info.filename)
            else:
                files['/'.join(parts[1:])] = bundle.read(info)
        needed = {root + '/'} | {str(p) + '/' for f in files for p in (PurePosixPath(root) / f).parents if str(p) != '.'}
        assert needed == directories, 'missing or unexpected directory entries'
        profile = json.loads(files['jsonnet/glass-profile.json'])
        assert profile in caps.PROFILES and root in {'color-glass', 'color-glass-' + profile}, 'profile mismatch'
        assert json.loads(files['jsonnet/glass-name.json']) == root, 'runtime name mismatch'
        config = yaml.safe_load(files['config.yaml'])
        assert config['name'] == root, 'display name mismatch'
        assert json.loads(files['jsonnet/color-palette.json']) == caps.palette(profile), 'palette mismatch'
        assert files['jsonnet/overlay.libsonnet'] == (HERE / 'overlay.libsonnet').read_bytes(), 'glass overlay mismatch'
        assert files['jsonnet/color-rime-overlay.libsonnet'] == (COLOR / 'overlay.libsonnet').read_bytes(), 'base overlay mismatch'
        extras = {'jsonnet/glass-profile.json', 'jsonnet/glass-name.json', 'jsonnet/color-rime-overlay.libsonnet', 'COLOR-RIME-README.md'}
        for theme in ('light', 'dark'):
            for ext, expected in zip(('png', 'yaml'), caps.atlas_bytes(profile, theme)):
                rel = f'{theme}/resources/color-glass-caps.{ext}'
                extras.add(rel)
                assert files[rel] == expected, 'non-reproducible or altered glass atlas'
        assert bundle.testzip() is None, 'archive CRC failed'
        files['config.yaml'] = yaml.safe_dump(config | {'name': 'color-rime'}, allow_unicode=True, sort_keys=False).encode()
        files['jsonnet/overlay.libsonnet'] = files['jsonnet/color-rime-overlay.libsonnet']
        files['jsonnet/color-palette.json'] = (COLOR / 'palette.json').read_bytes()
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
    parser.add_argument('--profile', choices=caps.PROFILES, default='tinted')
    parser.add_argument('--mode', choices=['source', 'prerendered'], default='source')
    parser.add_argument('--package', type=Path)
    parser.add_argument('--previews', type=Path)
    args = parser.parse_args()
    if args.mode == 'prerendered' and args.previews:
        parser.error('export previews with source mode before prerendering')
    if args.previews:
        previews, output = args.previews.resolve(), args.output.resolve()
        if previews == REPO or REPO in previews.parents or previews == output or output in previews.parents:
            parser.error('previews must be outside repository and assembled tree')
        previews.mkdir(parents=True, exist_ok=False)
    output = assemble(args.output, args.version, args.profile, args.mode)
    if args.package:
        color.package(output, args.package, preview_fn=preview, validate_fn=validate_package)
    if args.previews:
        for theme in ('light', 'dark'):
            preview(output, theme, args.previews / (output.name + '-' + theme + '.png'))
    print('assembled ' + output.name)


if __name__ == '__main__':
    main()
