#!/usr/bin/env python3
"""Materialize the existing renderer output and validate source-free skin ZIPs."""
import io
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import yaml
from PIL import Image

HERE = Path(__file__).resolve().parent


def tree_files(directory):
    return {p.relative_to(directory).as_posix(): p.read_bytes()
            for p in directory.rglob('*') if p.is_file()}


def keyboard_files(config):
    """Resolve every device/orientation reference, including custom keyboards."""
    if not isinstance(config, dict):
        raise ValueError('config must be a mapping')
    names = set()

    def visit(node):
        if not isinstance(node, dict) or not node:
            raise ValueError('invalid keyboard configuration')
        for value in node.values():
            if isinstance(value, dict):
                visit(value)
            elif isinstance(value, str) and value and PurePosixPath(value).name == value and '\\' not in value and value not in {'.', '..'}:
                names.add(value + '.yaml')
            else:
                raise ValueError('invalid keyboard reference')

    for key, value in config.items():
        if key not in {'name', 'author', 'schemaVersion', 'fontFace'}:
            visit(value)
    if not names:
        raise ValueError('config has no keyboards')
    return {theme + '/' + name for theme in ('light', 'dark') for name in names}


def validate_files(files):
    if any('jsonnet' in PurePosixPath(name).parts or name.endswith(('.jsonnet', '.libsonnet')) for name in files):
        raise ValueError('prerendered package contains source')
    if not {'config.yaml', 'demo.png', 'README.md'} <= files.keys():
        raise ValueError('missing skin metadata or preview')
    with Image.open(io.BytesIO(files['demo.png'])) as demo:
        if demo.format != 'PNG' or min(demo.size) <= 0:
            raise ValueError('invalid demo.png')
        demo.verify()
    required = keyboard_files(yaml.safe_load(files['config.yaml']))
    if missing := required - files.keys():
        raise ValueError('missing keyboard files: ' + ', '.join(sorted(missing)))
    for name in required:
        if not isinstance(yaml.safe_load(files[name]), dict):
            raise ValueError('invalid keyboard YAML: ' + name)


def prerender(output, preview_fn):
    """Run render.py unchanged; copy its bytes without YAML reserialization."""
    preview_fn(output)
    with tempfile.TemporaryDirectory(prefix='skin-render-') as temporary:
        rendered = Path(temporary)
        subprocess.run([sys.executable, str(HERE / 'render.py'), str(output / 'jsonnet'),
                        str(rendered)], check=True)
        generated = tree_files(rendered)
        for name in generated:
            parts = PurePosixPath(name).parts
            if name != 'config.yaml' and not (len(parts) == 2 and parts[0] in {'dark', 'light'} and name.endswith('.yaml')):
                raise ValueError('unexpected renderer output: ' + name)
        if yaml.safe_load(generated['config.yaml']) != yaml.safe_load((output / 'config.yaml').read_bytes()):
            raise ValueError('rendered config differs from assembled config')
        expected = {name: content for name, content in tree_files(output).items()
                    if not name.startswith('jsonnet/')} | generated
        validate_files(expected)
        for name, content in generated.items():
            destination = output / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
    shutil.rmtree(output / 'jsonnet')
    if tree_files(output) != expected:
        raise ValueError('prerendered tree differs from rendered source')


def validate_package(archive, expected, root):
    """Compare all ZIP payload bytes to an independently prepared manifest."""
    with ZipFile(archive) as bundle:
        entries = bundle.infolist()
        names = [entry.filename for entry in entries]
        if not entries or names[0] != root + '/' or not entries[0].is_dir():
            raise ValueError('first archive entry must be the skin directory')
        if len(names) != len(set(names)):
            raise ValueError('duplicate archive member')
        files, directories = {}, set()
        for entry in entries:
            name = entry.filename
            path = PurePosixPath(name)
            if (not path.parts or path.parts[0] != root or '..' in path.parts
                    or '\\' in name or name.rstrip('/') != path.as_posix()):
                raise ValueError('invalid package namespace')
            if 'jsonnet' in path.parts:
                raise ValueError('prerendered package contains jsonnet directory')
            if entry.is_dir():
                directories.add(name)
            else:
                files['/'.join(path.parts[1:])] = bundle.read(entry)
        required_dirs = {root + '/'} | {
            str(parent) + '/' for name in files
            for parent in (PurePosixPath(root) / name).parents if str(parent) != '.'}
        if required_dirs != directories:
            raise ValueError('missing or unexpected directory entries')
        validate_files(files)
        if yaml.safe_load(files['config.yaml'])['name'] != root:
            raise ValueError('skin display name differs from root')
        if files.keys() != expected.keys():
            raise ValueError('package file set differs from rendered source')
        for name, content in files.items():
            if content != expected[name]:
                raise ValueError('package bytes differ from rendered source: ' + name)
        if bundle.testzip() is not None:
            raise ValueError('archive CRC failed')
    return len(files)
