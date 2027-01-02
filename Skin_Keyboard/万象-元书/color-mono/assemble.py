#!/usr/bin/env python3
"""Assemble one independently named satin profile from unchanged public sources."""

import argparse
import importlib.util
import json
import shutil
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


color = module("mono_base_assembly", HERE.parent / "color-rime/assemble.py")
caps = module("mono_assets", HERE / "generate_assets.py")
renderer = module("mono_preview", HERE / "preview.py")


def profile_of(output):
    name = Path(output).name
    if name not in {"color-mono-a", "color-mono-b"}:
        raise ValueError("skin root must be color-mono-a or color-mono-b")
    return name[-1]


def preview(output, theme="dark", destination=None):
    return renderer.preview(output, caps, theme, destination, profile_of(output))


def assemble(output, version=None, mode="source", profile="a"):
    caps.require_profile(profile)
    output = output.resolve()
    if mode not in {"source", "prerendered"}:
        raise ValueError("unknown assembly mode")
    if profile_of(output) != profile:
        raise ValueError("output name must match profile")
    if output == REPO or REPO in output.parents:
        raise ValueError("assemble outside repository")
    if output.exists():
        raise FileExistsError("output already exists")
    reserved = "color-rime-overlay.libsonnet"
    if (color.SOURCE / "jsonnet" / reserved).exists():
        raise ValueError("reserved wrapper filename exists upstream")
    seed = output.parent / "color-rime"
    color.assemble(seed, version)
    seed.rename(output)
    jdir = output / "jsonnet"
    (jdir / "overlay.libsonnet").rename(jdir / reserved)
    shutil.copy2(HERE / "overlay.libsonnet", jdir / "overlay.libsonnet")
    (jdir / "color-palette.json").write_text(json.dumps(caps.palette(profile) | {"profile": profile}, indent=2) + "\n")
    config = yaml.safe_load((output / "config.yaml").read_text())
    (output / "config.yaml").write_text(yaml.safe_dump(config | {"name": output.name}, allow_unicode=True, sort_keys=False))
    (output / "README.md").rename(output / "COLOR-RIME-README.md")
    shutil.copy2(HERE / "PACKAGE-README.md", output / "README.md")
    shutil.copy2(HERE / "THIRD-PARTY-NOTICES.txt", output / "THIRD-PARTY-NOTICES.txt")
    caps.generate(output, profile)
    preview(output)
    if mode == "prerendered":
        color.precompiled.prerender(output, lambda _: None)
    return output


def validate_payload(archive, expected, root):
    profile = profile_of(Path(root))
    with ZipFile(archive) as bundle:
        entries = bundle.infolist()
        names = [e.filename for e in entries]
        assert entries and names[0] == root + "/" and entries[0].is_dir(), "invalid root"
        assert len(names) == len(set(names)), "duplicate members"
        files, directories = {}, set()
        for entry in entries:
            path = PurePosixPath(entry.filename)
            assert path.parts and path.parts[0] == root and ".." not in path.parts, "invalid namespace"
            assert "\\" not in entry.filename and entry.filename.rstrip("/") == path.as_posix(), "noncanonical namespace"
            assert entry.external_attr >> 16 & 0o170000 != 0o120000, "symlink in package"
            if entry.is_dir():
                directories.add(entry.filename)
            else:
                files["/".join(path.parts[1:])] = bundle.read(entry)
        required = {root + "/"} | {str(p) + "/" for name in files for p in (PurePosixPath(root) / name).parents if str(p) != "."}
        assert required == directories, "missing or unexpected directory entries"
        assert files == expected, "payload differs from expected source bytes"
        assert yaml.safe_load(files["config.yaml"])["name"] == root, "display mismatch"
        assert bundle.testzip() is None, "CRC failed"
        for theme in ("light", "dark"):
            for stem, data in caps.asset_bytes(profile, theme).items():
                for ext, content in zip(("png", "yaml"), data):
                    assert files[f"{theme}/resources/{stem}.{ext}"] == content, "altered mono asset"
        if "jsonnet/overlay.libsonnet" in files:
            assert files["jsonnet/overlay.libsonnet"] == (HERE / "overlay.libsonnet").read_bytes(), "overlay mismatch"
            assert json.loads(files["jsonnet/color-palette.json"]) == caps.palette(profile) | {"profile": profile}, "palette mismatch"
        else:
            color.precompiled.validate_package(archive, expected, root)
    return len(files)


def package(output, archive):
    archive = archive.resolve()
    if archive == REPO or REPO in archive.parents or output == archive or output in archive.parents:
        raise ValueError("package outside repository and assembled tree")
    expected = color.precompiled.tree_files(output)
    archive.parent.mkdir(parents=True, exist_ok=True)
    # Fixed metadata makes rebuilds reproducible, including archive SHA256.
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as bundle:
        paths = [output] + sorted(output.rglob("*"))
        for path in paths:
            if path.is_symlink():
                raise ValueError("symlink in assembled tree")
            name = output.name + "/" + path.relative_to(output).as_posix()
            if path == output:
                name = output.name + "/"
            elif path.is_dir():
                name += "/"
            info = ZipInfo(name, date_time=(2027, 1, 2, 0, 0, 0))
            info.create_system = 3
            info.external_attr = ((0o40755 if path.is_dir() else 0o100644) << 16) | (0x10 if path.is_dir() else 0)
            info.compress_type = ZIP_DEFLATED
            bundle.writestr(info, b"" if path.is_dir() else path.read_bytes())
    count = validate_payload(archive, expected, output.name)
    print(f"package files checked: {count}; directories, CRC, identity and payload passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", choices=["a", "b"], default="a")
    parser.add_argument("--mode", choices=["source", "prerendered"], default="source")
    parser.add_argument("--version", default="v-r1")
    parser.add_argument("--package", type=Path)
    parser.add_argument("--previews", type=Path)
    args = parser.parse_args()
    if args.previews:
        previews = args.previews.resolve()
        output = args.output.resolve()
        if previews == REPO or REPO in previews.parents or previews == output or output in previews.parents:
            parser.error("previews outside repository and assembled tree")
        if args.mode != "source":
            parser.error("export previews from source mode")
        previews.mkdir(parents=True, exist_ok=False)
    output = assemble(args.output, args.version, args.mode, args.profile)
    if args.package:
        package(output, args.package)
    if args.previews:
        for theme in ("light", "dark"):
            preview(output, theme, args.previews / (output.name + "-" + theme + ".png"))
    print("assembled " + output.name)


if __name__ == "__main__":
    main()
