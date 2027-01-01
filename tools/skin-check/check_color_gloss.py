#!/usr/bin/env python3
"""Verify emitted references, geometry, composited contrast and actual skin ZIPs."""
import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

from PIL import Image
from check_color_rime import load, nonvisual, notification_owners, background_styles
from color_contrast import rgba, over, luminance, style_names
from semantic_keys import semantics, compare, all_cells

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / 'Skin_Keyboard/万象-元书/WanxiangSkin'
GLOSS = SOURCE.parent / 'color-gloss'
spec = importlib.util.spec_from_file_location('gloss_assembly', GLOSS / 'assemble.py')
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)
FACE_FIELDS = {'buttonStyleType', 'contentMode', 'normalImage', 'highlightImage', 'normalColor', 'highlightColor',
               'normalShadowColor', 'highlightShadowColor', 'normalLowerEdgeColor', 'highlightLowerEdgeColor',
               'shadowOpacity', 'shadowRadius', 'shadowOffset', 'colorLocation', 'colorStartPoint', 'colorEndPoint', 'colorGradientType'}


@lru_cache(maxsize=4096)
def contrast_bounds(ink, low, high):
    """Conservative RGB box bound after source-over, including translucent ink."""
    fg = rgba(ink)
    low_l, high_l = luminance(low), luminance(high)
    fg_low, fg_high = luminance(over(fg, low)), luminance(over(fg, high))
    # Widening both intervals cannot overestimate contrast, even for colored ink.
    if fg_low > high_l:
        return (fg_low + .05) / (high_l + .05)
    if fg_high < low_l:
        return (low_l + .05) / (fg_high + .05)
    return 1.0


def bounds(pixels):
    pixels = list(pixels)
    return tuple(min(p[i] for p in pixels) / 255 for i in range(3)), tuple(max(p[i] for p in pixels) / 255 for i in range(3))


def composite_bounds(pixel, low, high):
    p = tuple(v / 255 for v in pixel)
    return over(p, low), over(p, high)


def check_slice_alpha(tile, insets):
    """Only straight edges may enter a stretch band; protect every corner."""
    alpha = tile.getchannel('A')
    width, height = tile.size
    left, right, top, bottom = [insets[k] for k in ('left', 'right', 'top', 'bottom')]
    assert 0 < left < width - right < width and 0 < top < height - bottom < height, 'invalid slice bands'
    center_column = alpha.crop((width // 2, 0, width // 2 + 1, height)).tobytes()
    center_row = alpha.crop((0, height // 2, width, height // 2 + 1)).tobytes()
    for x in range(left, width - right):
        assert alpha.crop((x, 0, x + 1, height)).tobytes() == center_column, f'curved alpha in stretch column {x}'
    for y in range(top, height - bottom):
        assert alpha.crop((0, y, width, y + 1)).tobytes() == center_row, f'curved alpha in stretch row {y}'
    # The smallest supported check size must keep a nonempty center band.
    assert left + right < 30 and top + bottom < 40, 'protected borders exceed narrow check size'


def check_document(old, new, target):
    # Restore only the intentionally changed draw type, then compare ALL other data.
    restored = new.copy()
    for name in target['backgrounds'] + target['canvas']:
        restored[name] = new[name].copy()
        if 'buttonStyleType' in old[name]:
            restored[name]['buttonStyleType'] = old[name]['buttonStyleType']
        else:
            restored[name].pop('buttonStyleType', None)
    owners = notification_owners(old, target['keys'])
    allowed = set()
    names = {name: 8 for name in target['backgrounds']}
    branches = 0
    assert set(target['keys']) == {k for k in all_cells(old['keyboardLayout']) if 'backgroundStyle' in old[k]}, 'stale targets'
    for key, item in target['keys'].items():
        band = assembly.caps.band(key, item['m'])
        for old_ref in item['allBackgrounds']:
            ref = 'colorRime_' + key + '_' + old_ref
            allowed.add(ref)
            names[ref] = band
            assert {k: v for k, v in old[old_ref].items() if k not in FACE_FIELDS} == {
                k: v for k, v in new[ref].items() if k not in FACE_FIELDS}, f'{ref}: visual frame changed'
        original = old[key].get('notification', [])
        expected = ['colorRime_' + key + '_' + n if len(owners.get(n, [])) > 1 else n for n in original]
        assert new[key].get('notification', []) == expected, 'notification reference changed'
        for a, b in zip(original, expected):
            assert nonvisual(old[a]) == nonvisual(new[b]), 'notification behavior changed'
            if a != b:
                allowed.add(b)
        if 'notification' in old[key]:
            restored[key] = new[key] | {'notification': original}
        def remap(ref):
            return ('colorRime_' + key + '_' + ref if isinstance(ref, str) else
                    [c | {'styleName': 'colorRime_' + key + '_' + c['styleName']} for c in ref])
        for before, after in [(old[key], new[key])] + [(old[a], new[b]) for a, b in zip(original, expected)]:
            if 'backgroundStyle' in before:
                assert after['backgroundStyle'] == remap(before['backgroundStyle']), 'key/state background changed'
        for state in [new[key]] + [new[n] for n in expected]:
            for ref in background_styles(state.get('backgroundStyle', [])):
                assert ref in names, 'notification lost gloss material'
                branches += 1
    assert {k for k in new if k.startswith('colorRime_')} == allowed, 'unexpected clone'
    assert nonvisual(old) == nonvisual(restored), 'nonvisual change'
    assert not list(compare(semantics(old, ignore_colors=True), semantics(restored, ignore_colors=True))), 'semantic change'
    # Touch geometry is preserved at every cell, stack, split and notification.
    for name, value in old.items():
        if isinstance(value, dict):
            for field in ('size', 'split', 'insets', 'bounds', 'fontFamily', 'fontSize', 'fontWeight', 'center', 'animation'):
                if field in value:
                    assert value[field] == new[name].get(field), f'{name}.{field}: touch geometry changed'
    for ref, band in names.items():
        node = new[ref]
        assert node['buttonStyleType'] == 'fileImage' and node['contentMode'] == 'scaleToFill', 'draw type'
        for field, state in [('normalImage', 'normal'), ('highlightImage', 'pressed')]:
            assert node[field] == {'file': 'color-gloss-caps', 'image': f'b{band}_{state}'}, 'wrong image/state'
        assert not {'normalShadowColor', 'highlightShadowColor', 'normalLowerEdgeColor', 'highlightLowerEdgeColor',
                    'shadowOpacity', 'shadowRadius', 'shadowOffset'} & node.keys(), 'double edge/shadow'
    bg = new['keyboardBackgroundStyle']
    assert bg['buttonStyleType'] == 'fileImage' and bg['normalImage'] == {'file': 'color-gloss-field', 'image': 'field'}, 'missing keyboard field'
    return branches


@lru_cache(maxsize=8)
def asset_bounds(skin_path, theme):
    skin = Path(skin_path)
    resources = skin / theme / 'resources'
    with Image.open(resources / 'color-gloss-field.png') as image:
        low, high = bounds(set(image.get_flattened_data()))
        assert image.size == tuple(assembly.caps.DESIGN['background_size']) and image.mode == 'RGB', 'field dimensions/mode'
        assert tuple(image.getpixel((0, 0))) == assembly.caps.rgb(assembly.caps.DESIGN['canvas']), 'field seam'
    # Include the solid top canvas and every candidate/collection background.
    canvas = rgba(assembly.caps.DESIGN['canvas'])[:3]
    low = tuple(min(a, b) for a, b in zip(low, canvas))
    high = tuple(max(a, b) for a, b in zip(high, canvas))
    entries = load(resources / 'color-gloss-caps.yaml')
    cap_bounds = {}
    with Image.open(resources / 'color-gloss-caps.png') as atlas:
        assert atlas.mode == 'RGBA' and atlas.size == (640, 128), 'atlas shape'
        assert set(entries) == {f'b{b}_{s}' for b in range(10) for s in ('normal', 'pressed')}, 'atlas entries'
        for name, desc in entries.items():
            r = desc['rect']
            assert desc['insets'] == assembly.caps.INSETS, 'slice insets'
            tile = atlas.crop((r['x'], r['y'], r['x'] + r['width'], r['y'] + r['height']))
            check_slice_alpha(tile, desc['insets'])
            pixels = set(tile.get_flattened_data())
            assert tile.getpixel((32, 32))[3] == 255, 'non-opaque face'
            for size in ((30, 40), (34, 48), (33, 54), (40, 30), (220, 48), (220, 54), (64, 64)):
                resized = assembly.nine_slice(tile, desc['insets'], size)
                pixels |= set(resized.get_flattened_data())
            # Cover ALL pixels including transparent corners, shadows and interpolated rims.
            composites = [composite_bounds(pixel, low, high) for pixel in pixels]
            cap_bounds[name] = (tuple(min(a[i] for a, _ in composites) for i in range(3)),
                                tuple(max(b[i] for _, b in composites) for i in range(3)))
        for band in range(10):
            assert atlas.crop((band * 64, 0, band * 64 + 64, 64)).tobytes() != atlas.crop((band * 64, 64, band * 64 + 64, 128)).tobytes(), 'identical pressed state'
    return low, high, cap_bounds


def check_contrast(doc, target, skin, theme):
    low, high, cap_bounds = asset_bounds(str(skin), theme)
    minimum = {'key': float('inf'), 'candidate': float('inf'), 'toolbar': float('inf')}
    counts = dict.fromkeys(minimum, 0)
    def require(group, ink, surface, label):
        ratio = contrast_bounds(ink, *surface)
        threshold = 4.5 if group == 'candidate' else 3
        assert ratio >= threshold, f'{label}: composited contrast {ratio:.3f} < {threshold}'
        minimum[group] = min(minimum[group], ratio)
        counts[group] += 1
    def surface(node, pressed):
        field = 'highlightImage' if pressed else 'normalImage'
        if node.get('buttonStyleType') == 'fileImage':
            desc = node[field]
            if desc['file'] == 'color-gloss-caps':
                return cap_bounds[desc['image']]
            assert desc == {'file': 'color-gloss-field', 'image': 'field'}, 'unknown image background'
            return low, high
        color = node.get('highlightColor' if pressed else 'normalColor', assembly.caps.DESIGN['canvas'])
        colors = color if isinstance(color, list) else [color]
        # Convex channel bounds cover every gradient interior, not endpoints alone.
        endpoints = [(over(rgba(c), low), over(rgba(c), high)) for c in colors]
        return (tuple(min(a[i] for a, _ in endpoints) for i in range(3)),
                tuple(max(b[i] for _, b in endpoints) for i in range(3)))
    for name in ('horizontalCandidateStyle', 'verticalCandidateStyle'):
        if name not in doc:
            continue
        node = doc[name]
        for field in ('textColor', 'commentColor', 'indexColor', 'preferredTextColor', 'preferredCommentColor', 'preferredIndexColor'):
            for bg in ('backgroundColor', 'preferredBackgroundColor', 'highlightBackgroundColor'):
                p = rgba(node.get(bg, assembly.caps.DESIGN['canvas']))
                require('candidate', node[field], (over(p, low), over(p, high)), f'{name}.{field}/{bg}')
    keyboard = set(all_cells(doc.get('keyboardLayout')))
    all_names = keyboard | set(all_cells(doc.get('toolbarLayout'))) | set(all_cells(doc.get('horizontalCandidatesLayout'))) | set(all_cells(doc.get('verticalCandidatesLayout')))
    for name in sorted(all_names):
        node = doc[name]
        states = [node] + [doc[n] for n in node.get('notification', [])]
        fgs = {ref for state in states for field, value in state.items()
               if field in {'foregroundStyle', 'uppercasedStateForegroundStyle', 'capsLockedStateForegroundStyle', 'swipeUpForegroundStyle', 'swipeDownForegroundStyle'} for ref in style_names(value)}
        bgs = {ref for state in states for ref in style_names(state.get('backgroundStyle'))}
        for fg in sorted(fgs):
            if fg not in doc:
                continue
            for pressed in (False, True):
                for field in (('highlightColor',) if pressed else ('normalColor',)):
                    ink = doc[fg].get(field, doc[fg].get('normalColor'))
                    if ink is not None:
                        for bg in bgs or {None}:
                            require('key' if name in keyboard else 'toolbar', ink, surface(doc[bg], pressed) if bg else (low, high), f'{name}/{fg}/{bg}/{field}')
    for name in set(target['foregrounds'] + target['ink']):
        for field in ('normalColor', 'highlightColor'):
            if field in doc[name]:
                # Covers optional labels, popups and collection icons outside visible cells.
                for pair in list(cap_bounds.values()) + [(low, high)]:
                    require('toolbar', doc[name][field], pair, name + '.' + field)
    return {k: {'minimum': minimum[k], 'count': counts[k]} for k in minimum}


def check(baseline, rendered, skin, profile):
    targets = json.loads((SOURCE.parent / 'color-rime/targets.json').read_text())
    before = {p.relative_to(baseline) for p in baseline.rglob('*.yaml')}
    assert before == {p.relative_to(rendered) for p in rendered.rglob('*.yaml')}, 'config set changed'
    branches = 0
    totals = {g: {'minimum': float('inf'), 'count': 0} for g in ('key', 'candidate', 'toolbar')}
    for rel in sorted(before):
        old, new = load(baseline / rel), load(rendered / rel)
        if rel.name == 'config.yaml':
            assert new == old | {'name': skin.name} == load(skin / rel), 'config changed beyond name'
            continue
        branches += check_document(old, new, targets[rel.stem])
        for group, result in check_contrast(new, targets[rel.stem], skin, rel.parts[0]).items():
            totals[group]['minimum'] = min(totals[group]['minimum'], result['minimum'])
            totals[group]['count'] += result['count']
    print(f'{profile}: {len(before)-1} configs; semantic/nonvisual/touch differences 0; {branches} key/notification branches')
    print('composited contrast: ' + json.dumps(totals))
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    assert out != REPO and REPO not in out.parents, 'output outside repository'
    out.mkdir(parents=True, exist_ok=False)
    baseline = args.baseline.resolve() if args.baseline else out / 'baseline'
    if not args.baseline:
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(SOURCE / 'jsonnet'), str(baseline)], check=True)
    reserved = {p.parent.name for p in (REPO / 'Skin_Keyboard').rglob('config.yaml')} | {'color-rime', 'color-box', 'color-glass-tinted', 'color-glass-neutral'}
    displays = {load(p)['name'] for p in (REPO / 'Skin_Keyboard').rglob('config.yaml')} | reserved
    for profile in assembly.caps.PROFILES:
        name = 'color-gloss-' + profile
        skin = assembly.assemble(out / profile / name, 'trial-1', profile)
        assert skin.name == load(skin / 'config.yaml')['name'] == name, 'comparison identity'
        assert name not in reserved and name not in displays, 'skin name collision'
        reserved.add(name)
        displays.add(name)
        rendered = out / profile / 'render'
        started = time.perf_counter()
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(skin / 'jsonnet'), str(rendered)], check=True)
        elapsed = time.perf_counter() - started
        totals = check(baseline, rendered, skin, profile)
        source_zip = out / (name + '-src.cskin')
        assembly.color.package(skin, source_zip, preview_fn=assembly.preview, validate_fn=assembly.validate_package)
        previews = out / 'previews'
        previews.mkdir(exist_ok=True)
        for theme in ('light', 'dark'):
            assembly.preview(skin, theme, previews / (name + '-' + theme + '.png'))
        pre = assembly.color.precompiled
        expected = {n: b for n, b in pre.tree_files(skin).items() if not n.startswith('jsonnet/')} | pre.tree_files(rendered)
        ready = assembly.assemble(out / profile / 'precompiled' / name, 'trial-1', profile, 'prerendered')
        archive = out / (name + '.cskin')
        assembly.color.package(ready, archive)
        pre.validate_package(archive, expected, name)
        generated = [p for p in skin.rglob('resources/color-gloss*.png')]
        png_bytes = sum(p.stat().st_size for p in generated)
        decoded_bytes = 0
        for p in generated:
            with Image.open(p) as image:
                decoded_bytes += image.width * image.height * 4
        assert png_bytes <= assembly.caps.DESIGN['budget']['generated_png_bytes'], 'PNG budget'
        assert decoded_bytes <= assembly.caps.DESIGN['budget']['generated_decoded_bytes'], 'decoded budget'
        metrics = {'profile': profile, 'render_seconds': round(elapsed, 3), 'contrast': totals,
                   'source_package_bytes': source_zip.stat().st_size, 'prerendered_package_bytes': archive.stat().st_size,
                   'package_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                   'source_package_sha256': hashlib.sha256(source_zip.read_bytes()).hexdigest(),
                   'generated_images': len(generated), 'generated_png_bytes': png_bytes, 'generated_decoded_bytes': decoded_bytes,
                   'all_images': len(list(skin.rglob('resources/*.png'))),
                   'all_images_bytes': sum(p.stat().st_size for p in skin.rglob('resources/*.png')),
                   'precompiled_byte_differences': 0}
        (out / profile / 'metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')
        print(json.dumps(metrics))


if __name__ == '__main__':
    main()
