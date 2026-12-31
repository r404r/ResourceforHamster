#!/usr/bin/env python3
"""Build both release modes and compare ZIP bytes to an independent render.py run."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from zipfile import ZipFile

from prerender import tree_files, validate_package

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def check(output, skin):
    work = output / skin
    work.mkdir(parents=True, exist_ok=False)
    script = REPO / 'Skin_Keyboard/万象-元书' / skin / 'assemble.py'
    source = work / 'source' / skin
    source_zip = work / (skin + '-src_test.cskin')
    subprocess.run([sys.executable, str(script), str(source), '--version', 'test',
                    '--package', str(source_zip)], check=True)
    rendered = work / 'render'
    started = time.perf_counter()
    subprocess.run([sys.executable, str(HERE / 'render.py'), str(source / 'jsonnet'),
                    str(rendered)], check=True)
    elapsed = time.perf_counter() - started
    expected = {name: content for name, content in tree_files(source).items()
                if not name.startswith('jsonnet/')} | tree_files(rendered)
    archive = work / (skin + '_test.cskin')
    subprocess.run([sys.executable, str(script), str(work / 'prerendered' / skin),
                    '--mode', 'prerendered', '--version', 'test', '--package', str(archive)], check=True)
    count = validate_package(archive, expected, skin)
    keyboards = {name: content for name, content in tree_files(rendered).items()
                 if name != 'config.yaml'}
    with ZipFile(archive) as bundle:
        assert bundle.namelist()[0] == skin + '/'
    result = {
        'skin': skin, 'render_seconds': round(elapsed, 3),
        'source_package_bytes': source_zip.stat().st_size,
        'prerendered_package_bytes': archive.stat().st_size,
        'keyboard_count': len(keyboards),
        'keyboard_bytes': sum(map(len, keyboards.values())),
        'portrait_pinyin_bytes': len(keyboards['light/pinyin_26_portrait.yaml']),
        'package_files': count, 'byte_differences': 0,
    }
    (work / 'metrics.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--skin', choices=['color-rime', 'color-box'])
    args = parser.parse_args()
    output = args.output.resolve()
    if output == REPO or REPO in output.parents:
        parser.error('output must be outside the repository')
    for skin in [args.skin] if args.skin else ['color-rime', 'color-box']:
        check(output, skin)


if __name__ == '__main__':
    main()
