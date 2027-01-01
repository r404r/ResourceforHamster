#!/usr/bin/env python3
"""Compare formal liquid archives with the original A/C comparison archives."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import yaml


def files(path, name):
    with ZipFile(path) as bundle:
        entries = bundle.infolist()
        assert entries and entries[0].filename == name + '/' and entries[0].is_dir(), 'invalid root'
        assert len(entries) == len({e.filename for e in entries}), 'duplicate members'
        assert bundle.testzip() is None, 'invalid CRC'
        result = {}
        for entry in entries:
            assert entry.filename.startswith(name + '/'), 'unexpected namespace'
            if not entry.is_dir():
                rel = entry.filename[len(name) + 1:]
                assert '..' not in Path(rel).parts and not rel.startswith('jsonnet/'), 'invalid precompiled payload'
                result[rel] = bundle.read(entry)
        assert yaml.safe_load(result['config.yaml'])['name'] == name, 'display mismatch'
        return result


def compare(before_path, after_path, name):
    before, after = files(before_path, name), files(after_path, name)
    allowed = {'version.txt', 'README.md', 'COLOR-RIME-README.md'}
    changed = sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
    assert not set(changed) - allowed, 'payload changed: ' + str(set(changed) - allowed)
    payload = sorted((before.keys() | after.keys()) - allowed)
    result = {'skin': name, 'identical_payload_files': len(payload), 'byte_differences': 0,
              'changed_files': changed, 'sha256': hashlib.sha256(after_path.read_bytes()).hexdigest(),
              'bytes': after_path.stat().st_size}
    print(json.dumps(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('formal', type=Path)
    parser.add_argument('--tag', required=True)
    args = parser.parse_args()
    for profile in ('a', 'c'):
        name = 'color-liquid-' + profile
        compare(args.baseline / (name + '.cskin'), args.formal / (name + '_' + args.tag + '.cskin'), name)


if __name__ == '__main__':
    main()
