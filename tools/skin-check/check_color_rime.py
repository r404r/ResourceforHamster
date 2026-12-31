#!/usr/bin/env python3
"""Build color-rime and check every emitted keyboard against WanxiangSkin."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

from semantic_keys import VISUAL, all_cells, compare, semantics
from color_contrast import check_contrast

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / 'Skin_Keyboard/万象-元书/WanxiangSkin'
COLOR = SOURCE.parent / 'color-rime'
VISUAL_FIELDS = VISUAL | {
    'colorLocation', 'colorStartPoint', 'colorEndPoint', 'colorGradientType',
    'normalShadowColor', 'highlightShadowColor', 'shadowOpacity',
}


def load(path):
    return yaml.safe_load(path.read_text())


def nonvisual(value, path=()):
    """Preserve all nonvisual data, including nodes outside semantic_keys coverage."""
    if isinstance(value, dict):
        return {k: nonvisual(v, path + (k,)) for k, v in value.items()
                if not k.startswith('colorRime_')
                and not (k in VISUAL_FIELDS and not (k == 'insets' and path and path[-1] in {'keyboardStyle', 'split'}))
                and not k.endswith('Color')
                and not (path == ('keyboardBackgroundStyle',) and k == 'buttonStyleType')}
    if isinstance(value, list):
        return [nonvisual(v, path + (str(i),)) for i, v in enumerate(value)]
    return value


def expected_face(palette, index, variant='p2'):
    p = palette['keys'][index]
    if variant == 'p1':
        return {'normalColor': p['normal'][0], 'highlightColor': p['highlight'][0]}
    return {
        'normalColor': p['normal'], 'highlightColor': p['highlight'],
        'normalLowerEdgeColor': p['edge'], 'highlightLowerEdgeColor': p['edge'],
        'normalShadowColor': p['edge'], 'highlightShadowColor': p['edge'],
        'shadowOpacity': 0.25, 'shadowRadius': 2, 'shadowOffset': {'x': 0, 'y': 2},
        'colorLocation': [0, 1], 'colorStartPoint': {'x': 0.5, 'y': 0},
        'colorEndPoint': {'x': 0.5, 'y': 1}, 'colorGradientType': 'axial',
    }


def background_styles(reference):
    return [reference] if isinstance(reference, str) else [c['styleName'] for c in reference]


def notification_owners(doc, keys):
    owners = {}
    for key in keys:
        for name in set(doc[key].get('notification', [])):
            if 'backgroundStyle' in doc[name]:
                owners.setdefault(name, []).append(key)
    return owners


def check_notification_colors(old, new, key, spec, palette, owners, variant='p2'):
    """Check every background branch without changing notification behavior."""
    originals = old[key].get('notification', [])
    expected = ['colorRime_' + key + '_' + n if len(owners.get(n, [])) > 1 else n for n in originals]
    assert new[key].get('notification', []) == expected, f'{key}: notification references changed'
    count = edges = 0
    face = expected_face(palette, spec['m'], variant)
    for original, clone in zip(originals, expected):
        if 'backgroundStyle' not in old[original]:
            continue
        node = new[clone]
        assert nonvisual(old[original]) == nonvisual(node), f'{key}: {original} behavior changed'
        reference = old[original]['backgroundStyle']
        replacement = ('colorRime_' + key + '_' + reference if isinstance(reference, str) else
                       [c | {'styleName': 'colorRime_' + key + '_' + c['styleName']} for c in reference])
        assert node['backgroundStyle'] == replacement, f'{key}: {original} restored a shared background'
        for style in background_styles(reference):
            name = 'colorRime_' + key + '_' + style
            assert {k: v for k, v in new[name].items() if k not in face} == {
                k: v for k, v in old[style].items() if k not in face
            }, f'{key}: notification background geometry changed: {name}'
            for field, want in face.items():
                assert new[name][field] == want, f'{key}: {original}.{field} differs from m{spec["m"]}'
                count += 1
            edges += 1
    return count, edges


def check(baseline, rendered, variant='p2'):
    targets = json.loads((COLOR / 'targets.json').read_text())
    palettes = json.loads((COLOR / 'palette.json').read_text())
    before = {p.relative_to(baseline) for p in baseline.rglob('*.yaml')}
    after = {p.relative_to(rendered) for p in rendered.rglob('*.yaml')}
    assert before == after, 'rendered file set changed'
    count = semantic_count = strict_count = notification_count = 0
    contrast_totals = {group: {'count': 0, 'minimum': float('inf')} for group in ('candidate', 'key', 'toolbar')}
    for rel in sorted(before):
        old, new = load(baseline / rel), load(rendered / rel)
        if rel.name == 'config.yaml':
            assert new['name'] == 'color-rime', 'incorrect skin name'
            assert old | {'name': 'color-rime'} == new, 'config changed beyond name'
            continue
        if variant == 'p0':
            assert new == old, f'{rel}: rename-only control changed keyboard content'
            continue
        semantic_count += len(list(compare(semantics(old, ignore_colors=True), semantics(new, ignore_colors=True))))
        normalized = new.copy()
        t, p = targets[rel.stem], palettes[rel.parts[0]]
        owners = notification_owners(old, t['keys'])
        assert set(t['sharedNotifications']) == {n for n, keys in owners.items() if len(keys) > 1}, f'{rel}: stale notification owners'
        actual_keys = {k for k in all_cells(old['keyboardLayout']) if 'backgroundStyle' in old[k]}
        assert actual_keys == set(t['keys']), f'{rel}: unmapped key or stale target'
        visual_names = {k for k, v in old.items() if isinstance(v, dict) and
                        (v.get('buttonStyleType') in {'geometry', 'text', 'systemImage'} or
                         any(f.endswith('Color') for f in v) or k == 'keyboardBackgroundStyle')}
        covered = set(t['foregrounds'] + t['backgrounds'] + t['canvas'] + t['ink']) | set(t['directColors'])
        assert visual_names == covered, f'{rel}: untracked visual style: {visual_names ^ covered}'
        for key, spec in t['keys'].items():
            actual_notifications = list(dict.fromkeys(n for n in old[key].get('notification', [])
                                                       if 'backgroundStyle' in old[n]))
            assert spec['notifications'] == actual_notifications, f'{rel}: stale notifications for {key}'
            actual_backgrounds = list(dict.fromkeys(spec['backgrounds'] + [
                style for name in actual_notifications for style in background_styles(old[name]['backgroundStyle'])
            ]))
            assert spec['allBackgrounds'] == actual_backgrounds, f'{rel}: stale notification backgrounds for {key}'
            checked, edges = check_notification_colors(old, new, key, spec, p, owners, variant)
            count += checked
            notification_count += edges
            # Clone names are visual plumbing; their contents are checked above.
            if 'notification' in old[key]:
                normalized[key] = new[key] | {'notification': old[key]['notification']}
            refs = new[key]['backgroundStyle']
            refs = [refs] if isinstance(refs, str) else [c['styleName'] for c in refs]
            expected_refs = ['colorRime_' + key + '_' + s for s in spec['backgrounds']]
            assert refs == expected_refs, f'{rel}: wrong background for {key}'
            face = expected_face(p, spec['m'], variant)
            for ref, original in zip(refs, spec['backgrounds']):
                assert {k: v for k, v in new[ref].items() if k not in face} == {
                    k: v for k, v in old[original].items() if k not in face
                }, f'{rel}: original background geometry changed: {ref}'
                for field, want in face.items():
                    assert new[ref][field] == want, f'{rel}: {ref}.{field}'
                    count += 1
        for style in t['backgrounds']:
            index = 7 if style in {'systemButtonBackgroundStyle', 'enterButtonBlueBackgroundStyle'} else 4
            for field, want in expected_face(p, index, variant).items():
                assert new[style][field] == want, f'{rel}: shared {style}.{field}'
                count += 1
        for style in t['canvas']:
            assert new[style]['normalColor'] == p['canvas'], f'{rel}: canvas {style}'
            assert 'normalImage' not in new[style], f'{rel}: canvas image masks color'
            count += 2
        for style in t['foregrounds'] + t['ink']:
            want = '#FFFFFF' if style in t['foregrounds'] else p['ink']
            for field in ['normalColor', 'highlightColor']:
                assert new[style][field] == want, f'{rel}: {style}.{field}'
                count += 1
        for style, fields in t['directColors'].items():
            for field in fields:
                if 'ForegroundStyle' in style:
                    want = p['ink'] if style.startswith('toolbar') else '#FFFFFF'
                elif field == 'preferredBackgroundColor':
                    want = p['candidate']['selected']
                elif field == 'highlightBackgroundColor':
                    want = p['candidate']['pressed']
                elif field.startswith('preferred'):
                    want = '#FFFFFF'
                elif field in {'backgroundColor', 'normalColor', 'highlightColor'}:
                    want = p['canvas']
                else:
                    want = p['ink'] if field == 'separatorColor' else p['candidate']['text']
                assert new[style][field] == want, f'{rel}: {style}.{field}'
                count += 1
        for group, result in check_contrast(new, t).items():
            contrast_totals[group]['count'] += result['count']
            contrast_totals[group]['minimum'] = min(contrast_totals[group]['minimum'], result['minimum'])
        strict_count += len(list(compare(nonvisual(old), nonvisual(normalized))))
    print(f'keyboard configurations checked: {len(before) - 1}')
    print(f'diagnostic variant checked: {variant}')
    print(f'semantic differences: {semantic_count}')
    print(f'nonvisual differences: {strict_count}')
    print(f'notification background branches checked: {notification_count}')
    print(f'color assertions: {count}; failed: 0')
    if variant != 'p0':
        for group, result in contrast_totals.items():
            print(f'{group} contrast assertions: {result["count"]}; minimum: {result["minimum"]:.3f}:1; failed: 0')
    assert semantic_count == 0 and strict_count == 0, 'behavior changed'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='a new directory outside the repository')
    parser.add_argument('--baseline', type=Path, help='reuse an existing check.sh render')
    parser.add_argument('--variant', choices=['p0', 'p1', 'p2'], default='p2')
    args = parser.parse_args()
    out = args.output.resolve()
    if out == REPO or REPO in out.parents:
        parser.error('output must be outside the repository')
    out.mkdir(parents=True, exist_ok=False)
    assembled, rendered = out / 'color-rime', out / 'render'
    subprocess.run([sys.executable, str(COLOR / 'assemble.py'), str(assembled), '--variant', args.variant], check=True)
    baseline = args.baseline.resolve() if args.baseline else out / 'baseline'
    if not args.baseline:
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(SOURCE / 'jsonnet'), str(baseline)], check=True)
    subprocess.run([sys.executable, str(HERE / 'render.py'), str(assembled / 'jsonnet'), str(rendered)], check=True)
    assert (assembled / 'jsonnet/main.jsonnet').read_bytes() == (SOURCE / 'jsonnet/main.jsonnet').read_bytes()
    assert (assembled / 'jsonnet/wanxiang-overlay.libsonnet').read_bytes() == (SOURCE / 'jsonnet/overlay.libsonnet').read_bytes()
    tracked_config = load(assembled / 'config.yaml')
    assert tracked_config == load(rendered / 'config.yaml'), 'packaged config differs from runtime config'
    for path in SOURCE.rglob('*'):
        if path.is_file() and 'resources' in path.relative_to(SOURCE).parts:
            assert path.read_bytes() == (assembled / path.relative_to(SOURCE)).read_bytes(), 'resource changed'
    check(baseline, rendered, args.variant)
    subprocess.run([sys.executable, str(COLOR / 'assemble.py'), str(out / 'package' / 'color-rime'),
                    '--variant', args.variant, '--version', 'check-' + args.variant,
                    '--package', str(out / 'color-rime_check.cskin')], check=True)


if __name__ == '__main__':
    main()
