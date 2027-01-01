#!/usr/bin/env python3
"""Compare color-liquid against the approved neutral v-final archive."""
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


def compare(before_path, after_path):
    before = files(before_path, 'color-liquid-a')
    after = files(after_path, 'color-liquid')
    allowed = {'version.txt', 'README.md'}
    changed = sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
    # Only the name scalar may differ; require every other config byte unchanged.
    old_config, new_config = before['config.yaml'], after['config.yaml']
    assert old_config.count(b'color-liquid-a') == 1, 'unexpected baseline config'
    assert new_config == old_config.replace(b'color-liquid-a', b'color-liquid'), 'config changed beyond name'
    assert yaml.safe_load(new_config) == yaml.safe_load(old_config) | {'name': 'color-liquid'}, 'config changed beyond name'
    assert not set(changed) - allowed - {'config.yaml'}, 'payload changed: ' + str(set(changed) - allowed - {'config.yaml'})
    payload = sorted((before.keys() | after.keys()) - allowed - {'config.yaml'})
    result = {'skin': 'color-liquid', 'baseline': 'color-liquid-a_v-final',
              'identical_payload_files': len(payload), 'byte_differences': 0,
              'changed_files': changed, 'sha256': hashlib.sha256(after_path.read_bytes()).hexdigest(),
              'bytes': after_path.stat().st_size}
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
