#!/usr/bin/env python3
"""Compare the formal skin with the selected color-gloss-a comparison archive."""
import argparse
import hashlib
import json
from pathlib import Path

import yaml
from check_liquid_payload import files


def compare(baseline, formal):
    before = files(baseline, 'color-gloss-a')
    after = files(formal, 'color-gloss')
    assert before.keys() == after.keys(), 'payload file set changed'
    old = before['config.yaml']
    assert old.count(b'color-gloss-a') == 1, 'unexpected baseline config'
    assert after['config.yaml'] == old.replace(b'color-gloss-a', b'color-gloss'), 'config changed beyond name'
    assert yaml.safe_load(after['config.yaml']) == yaml.safe_load(old) | {'name': 'color-gloss'}
    allowed = {'config.yaml', 'version.txt', 'README.md'}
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('formal', type=Path)
    args = parser.parse_args()
    compare(args.baseline, args.formal)


if __name__ == '__main__':
    main()
