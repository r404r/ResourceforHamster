#!/usr/bin/env python3
"""Verify depth-only changes, actions, contrast, atlas pixels and real packages."""
import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

from check_color_rime import check as check_palette, background_styles, load
from color_contrast import check_contrast, contrast
from semantic_keys import compare, semantics

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / 'Skin_Keyboard/万象-元书/WanxiangSkin'
COLOR = SOURCE.parent / 'color-rime'
BOX = SOURCE.parent / 'color-box'
sys.path.insert(0, str(BOX))
spec = importlib.util.spec_from_file_location('box_assembly', BOX / 'assemble.py')
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)

A_FIELDS = {'normalColor', 'highlightColor', 'colorLocation', 'shadowOpacity', 'shadowRadius',
            'shadowOffset', 'normalShadowColor', 'highlightShadowColor'}
B_FIELDS = {'buttonStyleType', 'contentMode', 'normalImage', 'highlightImage',
            'normalShadowColor', 'highlightShadowColor', 'normalLowerEdgeColor', 'highlightLowerEdgeColor',
            'shadowOpacity', 'shadowOffset', 'shadowRadius'}


def depth_targets(target):
    names = {name: 7 if name in {'systemButtonBackgroundStyle', 'enterButtonBlueBackgroundStyle'} else 4
             for name in target['backgrounds']}
    names.update({'colorRime_' + key + '_' + name: item['m']
                  for key, item in target['keys'].items() for name in item['allBackgrounds']})
    return names


def check_document(source, colored, actual, target, palette, profile, theme):
    """Whitelist only the depth fields; compare every other value exactly."""
    differences = list(compare(semantics(source, ignore_colors=True), semantics(actual, ignore_colors=True)))
    assert not differences, f'semantic differences: {differences[:4]}'
    names = depth_targets(target)
    fields = A_FIELDS if profile == 'A' else B_FIELDS
    restored = actual.copy()
    for name, m in names.items():
        old, new = colored[name], actual[name]
        assert {k: v for k, v in old.items() if k not in fields} == {
            k: v for k, v in new.items() if k not in fields}, f'{name}: non-depth field changed'
        if profile == 'A':
            colors = palette['keys'][m]
            assert new['normalColor'] == [colors['normal'][1], colors['normal'][0], colors['normal'][1], colors['edge'], colors['edge']]
            assert new['highlightColor'] == [colors['highlight'][0], colors['highlight'][1], colors['highlight'][0], colors['edge'], colors['edge']]
            assert new['normalColor'] != new['highlightColor'], f'{name}: no press feedback'
            assert new['colorLocation'] == [0, .06, .82, .86, 1]
            assert new['shadowRadius'] == 3 and new['shadowOffset'] == {'x': 0, 'y': 3}
            assert new['shadowOpacity'] == (.42 if theme == 'dark' else .28)
            assert new['normalShadowColor'] == colors['edge'] and new['highlightShadowColor'] == '#00000000'
        else:
            assert new['buttonStyleType'] == 'fileImage' and new['contentMode'] == 'scaleToFill'
            assert new['normalImage'] == {'file': 'color-box-caps', 'image': f'm{m}_normal'}, f'{name}: wrong normal tile'
            assert new['highlightImage'] == {'file': 'color-box-caps', 'image': f'm{m}_pressed'}, f'{name}: no press tile'
            assert not (B_FIELDS - {'buttonStyleType', 'contentMode', 'normalImage', 'highlightImage'}) & new.keys(), 'double shadow/edge'
        assert 'lowerEdgeHeight' not in new, 'unexpected version-gated field'
        restored[name] = old
    assert restored == colored, 'change outside known depth backgrounds'
    # Check every background state actually referenced by a key or notification.
    branches = 0
    for key in target['keys']:
        for node in [actual[key]] + [actual[n] for n in actual[key].get('notification', [])]:
            for ref in background_styles(node.get('backgroundStyle', [])):
                assert ref in names, f'{key}: untracked notification background {ref}'
                branches += 1
    return branches, check_contrast(actual, target)


def check_atlas(skin, theme):
    resources = skin / theme / 'resources'
    description = load(resources / 'color-box-caps.yaml')
    assert set(description) == {f'm{m}_{state}' for m in range(8) for state in ('normal', 'pressed')}, 'atlas entries'
    canvas = json.loads((COLOR / 'palette.json').read_text())[theme]['canvas']
    minimum = float('inf')
    with Image.open(resources / 'color-box-caps.png') as atlas:
        assert atlas.size == (512, 128) and atlas.mode == 'RGBA'
        for m in range(8):
            states = []
            for row, state in enumerate(('normal', 'pressed')):
                node = description[f'm{m}_{state}']
                assert node['rect'] == {'x': 64 * m, 'y': 64 * row, 'width': 64, 'height': 64}
                assert node['insets'] == {'top': 14, 'bottom': 16, 'left': 14, 'right': 14}
                tile = atlas.crop((64 * m, 64 * row, 64 * (m + 1), 64 * (row + 1)))
                states.append(tile.tobytes())
                opaque = {pixel[:3] for pixel in tile.getdata() if pixel[3] == 255}
                assert len(opaque) > 8, 'empty or flat keycap'
                for pixel in opaque:
                    ratio = contrast('#FFFFFF', '#' + ''.join(f'{c:02X}' for c in pixel), canvas)
                    assert ratio >= 3, f'{theme} m{m} {state}: image contrast {ratio:.3f}:1'
                    minimum = min(minimum, ratio)
            assert states[0] != states[1], f'{theme} m{m}: identical pressed pixels'
    return minimum


def check(baseline, palette_render, rendered, skin, profile):
    targets = json.loads((COLOR / 'targets.json').read_text())
    palettes = json.loads((COLOR / 'palette.json').read_text())
    paths = {p.relative_to(baseline) for p in baseline.rglob('*.yaml')}
    assert paths == {p.relative_to(rendered) for p in rendered.rglob('*.yaml')}, 'rendered file set'
    totals = {g: {'count': 0, 'minimum': float('inf')} for g in ('candidate', 'key', 'toolbar')}
    branches = 0
    for rel in sorted(paths):
        source, colored, actual = [load(root / rel) for root in (baseline, palette_render, rendered)]
        if rel.name == 'config.yaml':
            assert source | {'name': skin.name} == actual, 'config changed beyond name'
            assert actual == load(skin / 'config.yaml'), 'runtime config mismatch'
            continue
        count, results = check_document(source, colored, actual, targets[rel.stem], palettes[rel.parts[0]], profile, rel.parts[0])
        branches += count
        for group, result in results.items():
            totals[group]['count'] += result['count']
            totals[group]['minimum'] = min(totals[group]['minimum'], result['minimum'])
    if profile == 'B':
        for theme in ('dark', 'light'):
            print(f'{theme} opaque keycap pixel contrast minimum: {check_atlas(skin, theme):.3f}:1')
    print(f'profile {profile}: keyboard configurations {len(paths) - 1}; semantic differences: 0; non-depth differences: 0')
    print(f'key/notification background branches checked: {branches}')
    for group, result in totals.items():
        print(f'{group}: {result["count"]} contrast assertions; minimum {result["minimum"]:.3f}:1; failed: 0')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--profile', choices=['A', 'B'], default='B')
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--palette-render', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if out == REPO or REPO in out.parents:
        parser.error('output must be outside the repository')
    out.mkdir(parents=True, exist_ok=False)
    baseline = args.baseline.resolve() if args.baseline else out / 'baseline'
    if not args.baseline:
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(SOURCE / 'jsonnet'), str(baseline)], check=True)
    colored = args.palette_render.resolve() if args.palette_render else out / 'palette-render'
    if not args.palette_render:
        color_skin = out / 'palette' / 'color-rime'
        assembly.color.assemble(color_skin)
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(color_skin / 'jsonnet'), str(colored)], check=True)
    check_palette(baseline, colored)
    skin = assembly.assemble(out / 'color-box', 'check-' + args.profile, args.profile)
    rendered = out / 'render'
    subprocess.run([sys.executable, str(HERE / 'render.py'), str(skin / 'jsonnet'), str(rendered)], check=True)
    check(baseline, colored, rendered, skin, args.profile)
    if args.profile == 'B':
        assembly.generate(out / 'reproduced')
        for theme in ('dark', 'light'):
            for extension in ('png', 'yaml'):
                rel = f'{theme}/resources/color-box-caps.{extension}'
                assert (skin / rel).read_bytes() == (out / 'reproduced' / rel).read_bytes(), 'non-reproducible atlas'
    assembly.color.package(skin, out / 'color-box_check.cskin', preview_fn=assembly.preview, validate_fn=assembly.validate_package)


if __name__ == '__main__':
    main()
