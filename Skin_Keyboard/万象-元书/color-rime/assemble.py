#!/usr/bin/env python3
"""Assemble a self-contained color-rime skin from the current WanxiangSkin."""
import argparse
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SOURCE = HERE.parent / 'WanxiangSkin'


def assemble(output, version=None):
    output = output.resolve()
    if output.name != 'color-rime':
        raise ValueError('output directory must be named color-rime')
    if output == REPO or REPO in output.parents:
        raise ValueError('assemble outside the repository')
    if output.exists():
        raise FileExistsError('output already exists; choose a new directory')
    reserved = ['wanxiang-overlay.libsonnet', 'color-palette.json', 'color-targets.json']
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
    cfg = yaml.safe_load((output / 'config.yaml').read_text())
    cfg['name'] = 'color-rime'
    (output / 'config.yaml').write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False))
    (output / 'README.md').rename(output / 'WANXIANG-README.md')
    shutil.copy2(HERE / 'README.md', output / 'README.md')
    shutil.copy2(REPO / 'LICENSE', output / 'WANXIANG-LICENSE')
    if version is not None:
        (output / 'version.txt').write_text(version + '\n')
    return output


def package(output, archive):
    archive = archive.resolve()
    if archive == REPO or REPO in archive.parents or output in archive.parents:
        raise ValueError('package outside the repository and assembled tree')
    archive.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive, 'x', compression=ZIP_DEFLATED) as bundle:
        for path in sorted(output.rglob('*')):
            if path.is_file():
                bundle.write(path, path.relative_to(output.parent))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--version')
    parser.add_argument('--package', type=Path, metavar='FILE.cskin')
    args = parser.parse_args()
    output = assemble(args.output, args.version)
    print('assembled color-rime')
    if args.package:
        package(output, args.package)
        print('packaged ' + args.package.name)


if __name__ == '__main__':
    main()
