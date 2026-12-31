#!/usr/bin/env python3
"""Assemble a self-contained color-rime skin from the current WanxiangSkin."""
import argparse
import io
import json
import re
import shutil
import sys
import subprocess
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import _jsonnet
import yaml
from PIL import Image, ImageColor, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SOURCE = HERE.parent / 'WanxiangSkin'
sys.path.insert(0, str(REPO / 'tools/skin-check'))
import prerender as precompiled


def assemble(output, version=None, variant='p2', mode='source'):
    if mode not in {'source', 'prerendered'}:
        raise ValueError('unknown assembly mode')
    output = output.resolve()
    if output.name != 'color-rime':
        raise ValueError('output directory must be named color-rime')
    if output == REPO or REPO in output.parents:
        raise ValueError('assemble outside the repository')
    if output.exists():
        raise FileExistsError('output already exists; choose a new directory')
    if variant not in {'p0', 'p1', 'p2'}:
        raise ValueError('unknown diagnostic variant')
    reserved = ['wanxiang-overlay.libsonnet', 'color-palette.json', 'color-targets.json', 'color-variant.json']
    if any((SOURCE / 'jsonnet' / name).exists() for name in reserved):
        raise ValueError('reserved wrapper filename now exists upstream')
    if any(path.is_symlink() for path in SOURCE.rglob('*')):
        raise ValueError('source tree contains symlinks')
    shutil.copytree(SOURCE, output, ignore=shutil.ignore_patterns(
        '.DS_Store', '._*', '__MACOSX', 'demo.png'))
    jdir = output / 'jsonnet'
    (jdir / 'overlay.libsonnet').rename(jdir / 'wanxiang-overlay.libsonnet')
    for source, target in [('overlay.libsonnet', 'overlay.libsonnet'),
                           ('palette.json', 'color-palette.json'),
                           ('targets.json', 'color-targets.json')]:
        shutil.copy2(HERE / source, jdir / target)
    (jdir / 'color-variant.json').write_text(json.dumps(variant) + '\n')
    cfg = yaml.safe_load((output / 'config.yaml').read_text())
    cfg['name'] = 'color-rime'
    (output / 'config.yaml').write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False))
    (output / 'README.md').rename(output / 'WANXIANG-README.md')
    shutil.copy2(HERE / 'PACKAGE-README.md', output / 'README.md')
    shutil.copy2(REPO / 'LICENSE', output / 'WANXIANG-LICENSE')
    if version is not None:
        (output / 'version.txt').write_text(version + '\n')
    if mode == 'prerendered':
        precompiled.prerender(output, preview)
    return output


def preview(output, theme='dark', destination=None):
    """Draw a schematic from the actual generated portrait key widths and colors."""
    entry = output / 'jsonnet/main.jsonnet'
    content = _jsonnet.evaluate_snippet(
        str(entry.parent / 'preview.jsonnet'),
        '(import "main.jsonnet")["' + theme + '/pinyin_26_portrait.yaml"]',
        jpathdir=[str(entry.parent)])
    doc = yaml.safe_load(json.loads(content))
    variant = json.loads((entry.parent / 'color-variant.json').read_text())
    canvas = doc['keyboardBackgroundStyle']['normalColor']

    def rgba(value):
        return ImageColor.getcolor('#' + value.lstrip('#'), 'RGBA')

    image = Image.new('RGBA', (1000, 750), rgba(canvas))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=26)
    for name in ['NotoSansCJK-Regular.ttc', 'Arial Unicode.ttf']:
        try:
            font = ImageFont.truetype(name, size=26)
            break
        except OSError:
            pass
    palette = json.loads((entry.parent / 'color-palette.json').read_text())[theme]
    ink = rgba(palette['ink'])
    draw.text((20, 8), f'color-rime {variant} / {theme} / pinyin portrait', font=font, fill=ink)
    draw.text((20, 48), 'Generated schematic, not a device screenshot; sample candidates', fill=ink)
    candidate = doc['horizontalCandidateStyle']
    selected = Image.new('RGBA', (310, 74), rgba(candidate['preferredBackgroundColor']))
    image.alpha_composite(selected, (15, 85))
    draw.text((25, 92), '1  你好', font=font, fill=rgba(candidate['preferredTextColor']))
    draw.text((135, 124), 'ni hao', fill=rgba(candidate['preferredCommentColor']))
    draw.text((350, 100), '2  你', font=font, fill=rgba(candidate['textColor']))
    draw.text((460, 124), 'ni', fill=rgba(candidate['commentColor']))
    draw.text((650, 100), '3  好', font=font, fill=rgba(candidate['textColor']))
    draw.text((760, 124), 'hao', fill=rgba(candidate['commentColor']))
    rows = []

    def visit(node):
        if isinstance(node, list):
            for child in node:
                visit(child)
        elif isinstance(node, dict):
            if 'HStack' in node:
                children = node['HStack'].get('subviews', [])
                if any('Cell' in child for child in children):
                    rows.append(children)
                else:
                    visit(children)

    visit(doc['keyboardLayout'])
    labels = {'shift': 'Shift', 'backspace': 'Del', 'space': 'Space', 'enter': 'Enter',
              'cn2en': 'EN', 'spaceRight': ',', 'left': '<', 'right': '>',
              'head': 'Home', 'tail': 'End', 'select': 'Sel', 'copy': 'Copy',
              'paste': 'Paste', 'cut': 'Cut'}
    height = 510 / len(rows)
    for row_index, row in enumerate(rows):
        cells = [(child['Cell'], doc[child['Cell']]) for child in row if 'Cell' in child]
        widths = [node.get('size', {}).get('width', {}).get('percentage', 0) for _, node in cells]
        total = sum(widths) or 1
        x = 10
        for (name, node), width in zip(cells, widths):
            w = 980 * width / total
            if w <= 0:
                continue
            y = 175 + row_index * height
            refs = node.get('backgroundStyle')
            if isinstance(refs, list):
                refs = refs[0]['styleName']
            style = doc.get(refs, {})
            colors = style.get('normalColor', '00000000')
            colors = colors if isinstance(colors, list) else [colors, colors]
            top, bottom = rgba(colors[0]), rgba(colors[-1])
            tile = Image.new('RGBA', (max(1, round(w - 6)), max(1, round(height - 8))))
            painter = ImageDraw.Draw(tile)
            for line in range(tile.height):
                ratio = line / max(1, tile.height - 1)
                color = tuple(round(a + (b - a) * ratio) for a, b in zip(top, bottom))
                painter.line((0, line, tile.width, line), fill=color)
            image.alpha_composite(tile, (round(x + 3), round(y)))
            label = name.removesuffix('Button')
            draw.text((x + w / 2, y + height / 2), labels.get(label, label.upper()),
                      anchor='mm', font=font, fill='white')
            x += w
    image.convert('RGB').save(destination or output / 'demo.png')


def validate_package(archive):
    """Check the actual ZIP, including files required by the v1 skin format."""
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        if len(names) != len(set(names)):
            raise ValueError('duplicate archive member')
        if not names or names[0] != 'color-rime/' or not bundle.infolist()[0].is_dir():
            raise ValueError('first archive entry must be color-rime/ directory')
        files = {}
        for name in names:
            parts = PurePosixPath(name).parts
            if not parts or parts[0] != 'color-rime' or '..' in parts or '\\' in name:
                raise ValueError('invalid package namespace')
            if not name.endswith('/'):
                files['/'.join(parts[1:])] = bundle.read(name)
        required = {p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*')
                    if p.is_file() and not any(part == '__MACOSX' or part == '.DS_Store' or part.startswith('._')
                                              for part in p.relative_to(SOURCE).parts)}
        required |= {'demo.png', 'jsonnet/wanxiang-overlay.libsonnet', 'jsonnet/color-palette.json',
                     'jsonnet/color-targets.json', 'jsonnet/color-variant.json',
                     'WANXIANG-README.md', 'WANXIANG-LICENSE'}
        if missing := required - files.keys():
            raise ValueError('missing required files: ' + ', '.join(sorted(missing)))
        if extra := files.keys() - required:
            raise ValueError('unexpected package files: ' + ', '.join(sorted(extra)))
        directories = {info.filename for info in bundle.infolist() if info.is_dir()}
        needed = {'color-rime/'} | {
            str(parent) + '/' for name in files
            for parent in (PurePosixPath('color-rime') / name).parents if str(parent) != '.'
        }
        if missing := needed - directories:
            raise ValueError('missing directory entries: ' + ', '.join(sorted(missing)))
        with Image.open(io.BytesIO(files['demo.png'])) as demo:
            if demo.format != 'PNG' or min(demo.size) <= 0:
                raise ValueError('invalid demo.png')
            demo.verify()
        config = yaml.safe_load(files['config.yaml'])
        original = yaml.safe_load((SOURCE / 'config.yaml').read_text())
        if config != original | {'name': 'color-rime'}:
            raise ValueError('config changed beyond name')
        for name in required - {'demo.png', 'config.yaml', 'version.txt', 'README.md', 'jsonnet/overlay.libsonnet'}:
            source = SOURCE / name
            if source.is_file() and source.read_bytes() != files[name]:
                raise ValueError('source or resource changed: ' + name)
        if files['jsonnet/wanxiang-overlay.libsonnet'] != (SOURCE / 'jsonnet/overlay.libsonnet').read_bytes():
            raise ValueError('original overlay changed')
        for name, content in files.items():
            if name.endswith(('.jsonnet', '.libsonnet')):
                for relative in re.findall(r'\bimport(?:str|bin)?\s+[\'"]([^\'"]+)[\'"]', content.decode()):
                    target = PurePosixPath(name).parent / relative
                    parts = []
                    for part in target.parts:
                        if part == '..':
                            if not parts:
                                raise ValueError('import escapes package')
                            parts.pop()
                        else:
                            parts.append(part)
                    if '/'.join(parts) not in files:
                        raise ValueError('missing import: ' + relative)
        if bundle.testzip() is not None:
            raise ValueError('archive CRC failed')
    return len(files)


def package(output, archive, *, preview_fn=None, validate_fn=None):
    archive = archive.resolve()
    if archive == REPO or REPO in archive.parents or output in archive.parents:
        raise ValueError('package outside the repository and assembled tree')
    archive.parent.mkdir(parents=True, exist_ok=True)
    if archive.exists():
        raise FileExistsError('package already exists')
    if (output / 'jsonnet').is_dir():
        (preview_fn or preview)(output)
    else:
        expected = precompiled.tree_files(output)
        precompiled.validate_files(expected)
        validate_fn = lambda archive: precompiled.validate_package(archive, expected, output.name)
    subprocess.run(['zip', '-r', str(archive), output.name, '-x', '*.DS_Store',
                    '-x', '__MACOSX', '-x', '._*'], cwd=output.parent, check=True,
                   stdout=subprocess.DEVNULL)
    print(f'package files checked: {(validate_fn or validate_package)(archive)}; directories, CRC, preview, imports and source files passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--version')
    parser.add_argument('--mode', choices=['source', 'prerendered'], default='source')
    parser.add_argument('--variant', choices=['p0', 'p1', 'p2'], default='p2')
    parser.add_argument('--package', type=Path, metavar='FILE.cskin')
    parser.add_argument('--previews', type=Path, help='export dark and light portrait schematics outside the skin')
    args = parser.parse_args()
    if args.mode == 'prerendered' and args.previews:
        parser.error('export extra previews with source mode before prerendering')
    output = assemble(args.output, args.version, args.variant, args.mode)
    print('assembled color-rime')
    if args.package:
        package(output, args.package)
        print('packaged ' + args.package.name)
    if args.previews:
        previews = args.previews.resolve()
        if previews == output or output in previews.parents or previews == REPO or REPO in previews.parents:
            parser.error('previews must be outside the repository and assembled tree')
        previews.mkdir(parents=True, exist_ok=False)
        for theme in ['dark', 'light']:
            preview(output, theme, previews / ('color-rime-' + theme + '.png'))


if __name__ == '__main__':
    main()
