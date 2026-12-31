#!/usr/bin/env python3
"""Verify v1 glass semantics, actual translucent pixels, packages and state coverage."""
import argparse
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

from check_color_rime import background_styles, load, nonvisual, notification_owners
from color_contrast import check_contrast, contrast, rgba
from semantic_keys import all_cells, compare, semantics

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / 'Skin_Keyboard/万象-元书/WanxiangSkin'
GLASS = SOURCE.parent / 'color-glass'
spec = importlib.util.spec_from_file_location('glass_assembly', GLASS / 'assemble.py')
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)
FACE_FIELDS = {'buttonStyleType', 'contentMode', 'normalImage', 'highlightImage', 'normalColor', 'highlightColor',
               'normalShadowColor', 'highlightShadowColor', 'normalLowerEdgeColor', 'highlightLowerEdgeColor',
               'shadowOpacity', 'shadowRadius', 'shadowOffset', 'colorLocation', 'colorStartPoint',
               'colorEndPoint', 'colorGradientType'}


def worst_contrast(ink, pixel):
    """Opaque ink on an RGBA surface over any RGB background (extreme bounds)."""
    assert rgba(ink)[3] == 1, 'glass labels must use opaque ink'
    value = '#' + ''.join(f'{c:02X}' for c in pixel)
    # Source-over is monotone in each background channel. Both endpoint
    # luminances must stay on the same side of the ink for this bound to hold.
    from color_contrast import luminance, over
    low = luminance(over(rgba(value), (0, 0, 0)))
    high = luminance(over(rgba(value), (1, 1, 1)))
    ink_luminance = luminance(rgba(ink)[:3])
    if low <= ink_luminance <= high:
        return 1.0
    return min(contrast(ink, value, backdrop) for backdrop in ('#000000', '#FFFFFF'))


def check_atlas(skin, theme, profile):
    resources = skin / theme / 'resources'
    entries = load(resources / 'color-glass-caps.yaml')
    assert set(entries) == {f'm{i}_{state}' for i in range(8) for state in ('normal', 'pressed')}, 'atlas entries'
    ink = assembly.caps.palette(profile)[theme]['ink']
    minimum = float('inf')
    with Image.open(resources / 'color-glass-caps.png') as atlas:
        assert atlas.mode == 'RGBA' and atlas.size == (512, 128), 'atlas dimensions/mode'
        for i in range(8):
            states = []
            for row, state in enumerate(('normal', 'pressed')):
                desc = entries[f'm{i}_{state}']
                assert desc == {'rect': {'x': 64 * i, 'y': 64 * row, 'width': 64, 'height': 64},
                                'insets': assembly.caps.INSETS}, 'invalid nine-slice descriptor'
                tile = atlas.crop((64 * i, 64 * row, 64 * (i + 1), 64 * (row + 1)))
                states.append(tile.tobytes())
                inner = set(tile.crop((8, 8, 56, 56)).get_flattened_data())
                assert len(inner) > 8 and any(0 < p[3] < 255 for p in inner), 'flat or opaque face'
                for size in ((64, 64), (32, 40), (220, 54), (42, 30)):
                    scaled = assembly.nine_slice(tile, desc['insets'], size)
                    inner |= set(scaled.crop((8, 8, size[0] - 8, size[1] - 8)).get_flattened_data())
                for pixel in inner:
                    ratio = worst_contrast(ink, pixel)
                    assert ratio >= 3, f'{theme} m{i} {state}: composited contrast {ratio:.3f}:1'
                    minimum = min(minimum, ratio)
            assert states[0] != states[1], 'identical normal/pressed images'
    return minimum


def check_document(source, actual, target, palette):
    diffs = list(compare(semantics(source, ignore_colors=True), semantics(actual, ignore_colors=True)))
    assert not diffs, f'semantic differences: {diffs[:3]}'
    assert set(target['keys']) == {k for k in all_cells(source['keyboardLayout']) if 'backgroundStyle' in source[k]}, 'stale key targets'
    restored = actual.copy()
    for name in target['backgrounds'] + target['canvas']:
        restored[name] = actual[name].copy()
        if 'buttonStyleType' in source[name]:
            restored[name]['buttonStyleType'] = source[name]['buttonStyleType']
        else:
            restored[name].pop('buttonStyleType', None)
    owners = notification_owners(source, target['keys'])
    names = {n: 7 if n in {'systemButtonBackgroundStyle', 'enterButtonBlueBackgroundStyle'} else 4 for n in target['backgrounds']}
    branches = 0
    allowed_clones = set()
    for key, item in target['keys'].items():
        for old in item['allBackgrounds']:
            name = 'colorRime_' + key + '_' + old
            names[name] = item['m']
            allowed_clones.add(name)
            left = {k: v for k, v in source[old].items() if k not in FACE_FIELDS}
            right = {k: v for k, v in actual[name].items() if k not in FACE_FIELDS}
            assert left == right, f'{name}: geometry changed'
        original_notifications = source[key].get('notification', [])
        expected_notifications = ['colorRime_' + key + '_' + n if len(owners.get(n, [])) > 1 else n for n in original_notifications]
        assert actual[key].get('notification', []) == expected_notifications, 'notification reference changed'
        for old, new in zip(original_notifications, expected_notifications):
            assert nonvisual(source[old]) == nonvisual(actual[new]), 'notification content changed'
            if new != old:
                allowed_clones.add(new)
        if 'notification' in source[key]:
            restored[key] = actual[key] | {'notification': source[key]['notification']}
        for node in [actual[key]] + [actual[n] for n in actual[key].get('notification', [])]:
            for ref in background_styles(node.get('backgroundStyle', [])):
                assert ref in names, f'{key}: notification reverted to non-glass face'
                branches += 1
    assert {k for k in actual if k.startswith('colorRime_')} == allowed_clones, 'unexpected cloned nodes'
    assert nonvisual(source) == nonvisual(restored), 'nonvisual change outside key semantics'
    for name, m in names.items():
        node = actual[name]
        assert node['buttonStyleType'] == 'fileImage' and node['contentMode'] == 'scaleToFill'
        for field, state in [('normalImage', 'normal'), ('highlightImage', 'pressed')]:
            assert node[field] == {'file': 'color-glass-caps', 'image': f'm{m}_{state}'}, 'wrong glass image/state'
        assert not {'normalShadowColor', 'highlightShadowColor', 'normalLowerEdgeColor',
                    'highlightLowerEdgeColor', 'shadowOpacity', 'shadowRadius', 'shadowOffset'} & node.keys(), 'double shadow/edge'
        for field in ('normalColor', 'highlightColor'):
            for value in node[field]:
                pixel = tuple(round(c * 255) for c in rgba(value))
                assert worst_contrast(palette['ink'], pixel) >= 3, 'fallback transparency contrast'
    for name in target['foregrounds'] + target['ink']:
        for field in ('normalColor', 'highlightColor'):
            assert actual[name][field] == palette['ink'], 'untracked foreground color'
    for name in target['canvas']:
        assert actual[name]['normalColor'] == palette['canvas'], 'unexpected canvas'
    return branches, check_contrast(actual, target)


def check(baseline, rendered, skin, profile):
    targets = json.loads((SOURCE.parent / 'color-rime/targets.json').read_text())
    palettes = assembly.caps.palette(profile)
    before = {p.relative_to(baseline) for p in baseline.rglob('*.yaml')}
    assert before == {p.relative_to(rendered) for p in rendered.rglob('*.yaml')}, 'configuration file set'
    branches = 0
    minima = dict.fromkeys(('candidate', 'key', 'toolbar'), float('inf'))
    for rel in sorted(before):
        old, new = load(baseline / rel), load(rendered / rel)
        if rel.name == 'config.yaml':
            assert old | {'name': skin.name} == new == load(skin / rel), 'config changed beyond name'
            continue
        count, results = check_document(old, new, targets[rel.stem], palettes[rel.parts[0]])
        branches += count
        for group, result in results.items():
            minima[group] = min(minima[group], result['minimum'])
    for theme in ('light', 'dark'):
        print(f'{profile}/{theme}: worst-backdrop actual RGBA key contrast {check_atlas(skin, theme, profile):.3f}:1')
    print(f'{profile}: {len(before) - 1} configurations; semantic/nonvisual differences 0; {branches} key/notification branches')
    print('contrast minima: ' + json.dumps(minima))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if out == REPO or REPO in out.parents:
        parser.error('output must be outside repository')
    out.mkdir(parents=True, exist_ok=False)
    baseline = args.baseline.resolve() if args.baseline else out / 'baseline'
    if not args.baseline:
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(SOURCE / 'jsonnet'), str(baseline)], check=True)
    existing_configs = list((REPO / 'Skin_Keyboard').rglob('config.yaml'))
    directory_names = {p.parent.name for p in existing_configs} | {'color-rime', 'color-box'}
    display_names = {load(p)['name'] for p in existing_configs} | {'color-rime', 'color-box'}
    for profile in assembly.caps.PROFILES:
        skin = assembly.assemble(out / profile / ('color-glass-' + profile), 'trial-1', profile)
        display_name = load(skin / 'config.yaml')['name']
        assert skin.name == display_name == 'color-glass-' + profile, 'official skin identity'
        assert skin.name not in directory_names, 'directory collision'
        assert display_name not in display_names, 'display name collision'
        directory_names.add(skin.name)
        display_names.add(display_name)
        rendered = out / profile / 'render'
        started = time.perf_counter()
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(skin / 'jsonnet'), str(rendered)], check=True)
        elapsed = time.perf_counter() - started
        check(baseline, rendered, skin, profile)
        source_zip = out / ('color-glass-' + profile + '-src.cskin')
        assembly.color.package(skin, source_zip,
                               preview_fn=assembly.preview, validate_fn=assembly.validate_package)
        previews = out / 'previews'
        previews.mkdir(exist_ok=True)
        for theme in ('light', 'dark'):
            assembly.preview(skin, theme, previews / (skin.name + '-' + theme + '.png'))
        precompiled = assembly.color.precompiled
        expected = {name: data for name, data in precompiled.tree_files(skin).items()
                    if not name.startswith('jsonnet/')} | precompiled.tree_files(rendered)
        ready = assembly.assemble(out / profile / 'prerendered' / skin.name, 'trial-1', profile, 'prerendered')
        archive = out / (skin.name + '.cskin')
        assembly.color.package(ready, archive)
        precompiled.validate_package(archive, expected, skin.name)
        keyboards = [p for p in rendered.rglob('*.yaml') if p.name != 'config.yaml']
        metrics = {'profile': profile, 'render_seconds': round(elapsed, 3),
                   'source_package_bytes': source_zip.stat().st_size, 'prerendered_package_bytes': archive.stat().st_size,
                   'config_bytes': {p.relative_to(rendered).as_posix(): p.stat().st_size for p in keyboards},
                   'images_bytes': sum(p.stat().st_size for p in skin.rglob('resources/*.png')),
                   'glass_images_bytes': sum((skin / theme / 'resources/color-glass-caps.png').stat().st_size for theme in ('light', 'dark')),
                   'precompiled_byte_differences': 0}
        (out / profile / 'metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')
        print(json.dumps({k: v for k, v in metrics.items() if k != 'config_bytes'}))


if __name__ == '__main__':
    main()
