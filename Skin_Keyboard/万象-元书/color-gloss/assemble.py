#!/usr/bin/env python3
"""Assemble an independent v1 gloss skin from the unchanged WanxiangSkin source."""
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


color = module('gloss_color_assembly', COLOR / 'assemble.py')
caps = module('gloss_caps', HERE / 'generate_assets.py')


def assemble(output, version=None, profile='a', mode='source'):
    output = output.resolve()
    if mode not in {'source', 'prerendered'}:
        raise ValueError('unknown assembly mode')
    if profile not in caps.PROFILES:
        raise ValueError('unknown gloss profile')
    if output.name not in {'color-gloss', 'color-gloss-' + profile}:
        raise ValueError('output name must match gloss profile')
    if output == REPO or REPO in output.parents:
        raise ValueError('assemble outside repository')
    if output.exists():
        raise FileExistsError('output already exists')
    for name in ('gloss-name.json', 'gloss-profile.json', 'color-rime-overlay.libsonnet'):
        if (color.SOURCE / 'jsonnet' / name).exists():
            raise ValueError('reserved wrapper filename exists upstream')
    seed = output.parent / 'color-rime'
    color.assemble(seed, version)
    seed.rename(output)
    jdir = output / 'jsonnet'
    (jdir / 'overlay.libsonnet').rename(jdir / 'color-rime-overlay.libsonnet')
    shutil.copy2(HERE / 'overlay.libsonnet', jdir / 'overlay.libsonnet')
    (jdir / 'color-palette.json').write_text(json.dumps(caps.palette(profile), indent=2) + '\n')
    for name, value in [('gloss-profile', profile), ('gloss-name', output.name)]:
        (jdir / (name + '.json')).write_text(json.dumps(value) + '\n')
    config = yaml.safe_load((output / 'config.yaml').read_text())
    (output / 'config.yaml').write_text(yaml.safe_dump(config | {'name': output.name}, allow_unicode=True, sort_keys=False))
    (output / 'README.md').rename(output / 'COLOR-RIME-README.md')
    shutil.copy2(HERE / 'PACKAGE-README.md', output / 'README.md')
    caps.generate(output, profile)
    shutil.copy2(HERE / 'THIRD-PARTY-NOTICES.txt', output / 'THIRD-PARTY-NOTICES.txt')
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
    """Composite the shipped background and nine-slice caps, using emitted widths."""
    entry = output / 'jsonnet/main.jsonnet'
    doc = yaml.safe_load(json.loads(_jsonnet.evaluate_snippet(
        str(entry.parent / 'preview.jsonnet'), '(import "main.jsonnet")["' + theme + '/pinyin_26_portrait.yaml"]',
        jpathdir=[str(entry.parent)])))
    profile = json.loads((entry.parent / 'gloss-profile.json').read_text())
    p = caps.DESIGN
    from PIL import ImageColor
    def rgba(value):
        return ImageColor.getcolor(value, 'RGBA')
    scale, width = 3, 1170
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
    key_top, row_height = 224, 142
    key_height = round(row_height * len(rows))
    image = Image.new('RGBA', (width, key_top + key_height + 76), rgba(p['canvas']))
    resources = output / theme / 'resources'
    with Image.open(resources / 'color-gloss-field.png') as field:
        image.alpha_composite(field.convert('RGBA').resize((width, key_height), Image.Resampling.BILINEAR), (0, key_top))
    title = ImageFont.truetype('DejaVuSans.ttf', 22)
    font = ImageFont.truetype('DejaVuSans.ttf', 40)
    small = ImageFont.truetype('DejaVuSans.ttf', 22)
    draw = ImageDraw.Draw(image)
    draw.text((24, 14), output.name + ' / ' + theme + ' / ' + {'a': 'A Cyan violet', 'b': 'B Rime hues', 'c': 'C Strong gloss'}[profile], font=title, fill=rgba(p['ink']))
    draw.text((24, 49), 'Composited schematic; device rendering unverified', font=small, fill=rgba(p['ink']))
    draw.text((24, 88), 'ni hao', font=small, fill=rgba(p['ink']))
    draw.rounded_rectangle((18, 125, 320, 208), radius=18, fill=rgba(p['selected']))
    draw.text((40, 147), '1  ni hao', font=font, fill=rgba(p['ink']))
    draw.text((380, 147), '2  ni       3  hao', font=font, fill=rgba(p['ink']))
    entries = yaml.safe_load((resources / 'color-gloss-caps.yaml').read_text())
    labels = {'left': '‹', 'right': '›', 'head': '⇤', 'tail': '⇥', 'select': 'Sel',
              'backspace': '⌫', 'cn2en': 'EN', 'en2cn': 'CN', 'shift': '⇧',
              'spaceRight': ',', 'space': 'Space', 'spaceFirst': 'Space', 'spaceSecond': 'Space',
              'enter': '↵'}
    with Image.open(resources / 'color-gloss-caps.png') as atlas:
        for row_index, row in enumerate(rows):
            cells = [(c['Cell'], doc[c['Cell']]) for c in row if 'Cell' in c]
            widths = [n.get('size', {}).get('width', {}).get('percentage', 0) for _, n in cells]
            total, x = sum(widths) or 1, 0
            for (name, node), percentage in zip(cells, widths):
                w = width * percentage / total
                if w <= 0:
                    continue
                ref = node['backgroundStyle']
                style = doc[ref if isinstance(ref, str) else ref[0]['styleName']]
                desc = entries[style['normalImage']['image']]
                r = desc['rect']
                tile = atlas.crop((r['x'], r['y'], r['x'] + r['width'], r['y'] + r['height']))
                inset = style.get('insets', {})
                left, right, top, bottom = [round(inset.get(k, 0) * scale) for k in ('left', 'right', 'top', 'bottom')]
                # Resource pixels/insets are rendered at the same schematic scale.
                scaled_insets = {k: v * scale for k, v in desc['insets'].items()}
                tile = nine_slice(tile.resize((tile.width * scale, tile.height * scale), Image.Resampling.BILINEAR),
                                  scaled_insets, (max(1, round(w) - left - right), round(row_height) - top - bottom))
                y = key_top + row_index * row_height
                image.alpha_composite(tile, (round(x) + left, round(y) + top))
                label = name.removesuffix('Button')
                draw.text((x + w / 2, y + row_height / 2 + 4), labels.get(label, label.upper()), font=font, fill=rgba(p['ink']), anchor='mm')
                x += w
    draw.text((24, key_top + key_height + 20), 'Opaque caps • protected round reflection • original hit areas', font=small, fill=rgba(p['ink']))
    image.convert('RGB').save(destination or output / 'demo.png')


def validate_package(archive):
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert names and names[0] in {'color-gloss/', 'color-gloss-a/', 'color-gloss-b/', 'color-gloss-c/'}, 'invalid root'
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
        profile = json.loads(files['jsonnet/gloss-profile.json'])
        assert profile in caps.PROFILES and root in {'color-gloss', 'color-gloss-' + profile}, 'profile mismatch'
        assert json.loads(files['jsonnet/gloss-name.json']) == root, 'runtime name mismatch'
        config = yaml.safe_load(files['config.yaml'])
        assert config['name'] == root, 'display name mismatch'
        assert json.loads(files['jsonnet/color-palette.json']) == caps.palette(profile), 'palette mismatch'
        assert files['jsonnet/overlay.libsonnet'] == (HERE / 'overlay.libsonnet').read_bytes(), 'gloss overlay mismatch'
        assert files['jsonnet/color-rime-overlay.libsonnet'] == (COLOR / 'overlay.libsonnet').read_bytes(), 'base overlay mismatch'
        extras = {'THIRD-PARTY-NOTICES.txt', 'jsonnet/gloss-profile.json', 'jsonnet/gloss-name.json', 'jsonnet/color-rime-overlay.libsonnet', 'COLOR-RIME-README.md'}
        assert files['THIRD-PARTY-NOTICES.txt'] == (HERE / 'THIRD-PARTY-NOTICES.txt').read_bytes(), 'notice mismatch'
        for theme in ('light', 'dark'):
            for stem, data in [('color-gloss-caps', caps.atlas_bytes(profile, theme)),
                               ('color-gloss-field', caps.background_bytes(profile, theme))]:
                for ext, expected in zip(('png', 'yaml'), data):
                    rel = f'{theme}/resources/{stem}.{ext}'
                    extras.add(rel)
                    assert files[rel] == expected, 'non-reproducible or altered gloss asset'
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
    parser.add_argument('--profile', choices=caps.PROFILES, default='a')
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
