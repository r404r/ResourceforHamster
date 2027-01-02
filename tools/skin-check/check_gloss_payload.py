#!/usr/bin/env python3
"""Compare formal skin payloads, including a strict dark-only revision check."""
import argparse
import hashlib
import json
from pathlib import Path

import yaml
from check_liquid_payload import files


def compare_dark(baseline, formal):
    before = files(baseline, 'color-gloss')
    after = files(formal, 'color-gloss')
    old_dark = {p: b for p, b in before.items() if p.startswith('dark/')}
    new_dark = {p: b for p, b in after.items() if p.startswith('dark/')}
    assert old_dark and old_dark.keys() == new_dark.keys(), 'dark file set changed'
    changed = [p for p in old_dark if old_dark[p] != new_dark[p]]
    assert not changed, 'dark appearance changed: ' + str(changed)
    result = {'skin': 'color-gloss', 'identical_dark_files': len(old_dark),
              'byte_differences': 0}
    print(json.dumps(result))
    return result


def compare(baseline, formal):
    before = files(baseline, 'color-gloss-a')
    after = files(formal, 'color-gloss')
    assert before.keys() == after.keys(), 'payload file set changed'
    old = before['config.yaml']
    assert old.count(b'color-gloss-a') == 1, 'unexpected baseline config'
    assert after['config.yaml'] == old.replace(b'color-gloss-a', b'color-gloss'), 'config changed beyond name'
    assert yaml.safe_load(after['config.yaml']) == yaml.safe_load(old) | {'name': 'color-gloss'}
    allowed = {'config.yaml', 'version.txt', 'README.md', 'demo.png'}
    changed = sorted(p for p in before if before[p] != after[p])
    assert not set(changed) - allowed, 'payload changed: ' + str(set(changed) - allowed)
    deep = [p for p in before if p.startswith('dark/')]
    assert all(before[p] == after[p] for p in deep), 'dark appearance changed'
    result = {'skin': 'color-gloss', 'baseline': 'color-gloss-a-r3',
              'identical_payload_files': len(before) - len(allowed),
              'identical_dark_files': len(deep), 'byte_differences': 0,
              'changed_files': changed,
              'sha256': hashlib.sha256(formal.read_bytes()).hexdigest(),
              'bytes': formal.stat().st_size}
    print(json.dumps(result))
    return result


def compare_preview(baseline, formal):
    """Require every keyboard and resource byte to match the accepted package."""
    before = files(baseline, 'color-gloss')
    after = files(formal, 'color-gloss')
    assert before.keys() == after.keys(), 'payload file set changed'
    allowed = {'demo.png', 'version.txt', 'README.md'}
    changed = sorted(p for p in before if before[p] != after[p])
    assert not set(changed) - allowed, 'payload changed: ' + str(set(changed) - allowed)
    result = {'skin': 'color-gloss', 'identical_payload_files': len(before) - len(changed),
              'total_files': len(before), 'changed_files': changed,
              'byte_differences_outside_allowlist': 0,
              'sha256': hashlib.sha256(formal.read_bytes()).hexdigest(),
              'bytes': formal.stat().st_size}
    print(json.dumps(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('formal', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dark-only', action='store_true')
    mode.add_argument('--preview-only', action='store_true')
    args = parser.parse_args()
    check = compare_preview if args.preview_only else compare_dark if args.dark_only else compare
    check(args.baseline, args.formal)


if __name__ == '__main__':
    main()
