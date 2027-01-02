#!/usr/bin/env python3
"""Assemble an independent v1 gloss skin from the unchanged WanxiangSkin source."""

import argparse
import importlib.util
import io
import json
import shutil
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import _jsonnet
import yaml
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
COLOR = HERE.parent / "color-rime"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


color = module("gloss_color_assembly", COLOR / "assemble.py")
caps = module("gloss_caps", HERE / "generate_assets.py")


def assemble(output, version=None, mode="source"):
    output = output.resolve()
    if mode not in {"source", "prerendered"}:
        raise ValueError("unknown assembly mode")
    if output.name != "color-gloss":
        raise ValueError("output name must be color-gloss")
    if output == REPO or REPO in output.parents:
        raise ValueError("assemble outside repository")
    if output.exists():
        raise FileExistsError("output already exists")
    for name in (
        "color-rime-overlay.libsonnet",
    ):
        if (color.SOURCE / "jsonnet" / name).exists():
            raise ValueError("reserved wrapper filename exists upstream")
    seed = output.parent / "color-rime"
    color.assemble(seed, version)
    seed.rename(output)
    jdir = output / "jsonnet"
    (jdir / "overlay.libsonnet").rename(jdir / "color-rime-overlay.libsonnet")
    shutil.copy2(HERE / "overlay.libsonnet", jdir / "overlay.libsonnet")
    (jdir / "color-palette.json").write_text(
        json.dumps(caps.palette(), indent=2) + "\n"
    )
    config = yaml.safe_load((output / "config.yaml").read_text())
    (output / "config.yaml").write_text(
        yaml.safe_dump(
            config | {"name": output.name}, allow_unicode=True, sort_keys=False
        )
    )
    (output / "README.md").rename(output / "COLOR-RIME-README.md")
    shutil.copy2(HERE / "PACKAGE-README.md", output / "README.md")
    caps.generate(output)
    shutil.copy2(HERE / "THIRD-PARTY-NOTICES.txt", output / "THIRD-PARTY-NOTICES.txt")
    copy_demo(output)
    if mode == "prerendered":
        color.precompiled.prerender(output, copy_demo)
    return output


nine_slice = caps.nine_slice


def copy_demo(output):
    """Keep the device screenshot byte-identical in both package modes."""
    shutil.copy2(HERE / "demo.png", output / "demo.png")


def validate_demo(archive):
    with ZipFile(archive) as bundle:
        assert (
            bundle.read("color-gloss/demo.png") == (HERE / "demo.png").read_bytes()
        ), "demo.png differs from source screenshot"


def package(output, archive):
    color.package(output, archive, preview_fn=copy_demo, validate_fn=validate_package)
    validate_demo(archive)


def fraction(value, default=0):
    if isinstance(value, dict):
        return fraction(value.get("percentage", default), default)
    if isinstance(value, str) and "/" in value:
        numerator, denominator = value.split("/")
        return float(numerator) / float(denominator)
    return float(value if value is not None else default)


def layout_frames(doc, width=390):
    """Resolve the actual portrait rows, including unallocated cells and bounds."""
    result = []
    top = doc.get("preeditHeight", 0) + doc.get("toolbarHeight", 0)
    full_height = doc["keyboardHeight"]
    for root in doc["keyboardLayout"]:
        stack = root.get("HStack", root.get("VStack", {}))
        style = doc.get(stack.get("style"), {})
        height = full_height * fraction(
            style.get("size", {}).get("height"), 1 / len(doc["keyboardLayout"])
        )
        children = stack.get("subviews", [])
        rows = (
            [children]
            if any("Cell" in n for n in children)
            else [
                n.get("HStack", n.get("VStack", {})).get("subviews", [])
                for n in children
            ]
        )
        row_height = height / max(1, len(rows))
        for row_index, row in enumerate(rows):
            x = 0
            specified = sum(
                fraction(doc.get(n.get("Cell"), {}).get("size", {}).get("width"))
                for n in row
            )
            unspecified = [
                n
                for n in row
                if not doc.get(n.get("Cell"), {}).get("size", {}).get("width")
            ]
            remaining = max(0, 1 - specified) / max(1, len(unspecified))
            for item in row:
                name = item.get("Cell")
                node = doc.get(name, {})
                w = width * fraction(node.get("size", {}).get("width"), remaining)
                if name and w:
                    bounds = node.get("bounds", {})
                    vw = w * fraction(bounds.get("width"), 1)
                    alignment = bounds.get("alignment", "center")
                    vx = x + (
                        w - vw
                        if alignment == "right"
                        else 0 if alignment == "left" else (w - vw) / 2
                    )
                    result.append(
                        {
                            "name": name,
                            "cell": [x, top + row_index * row_height, w, row_height],
                            "visible": [
                                vx,
                                top + row_index * row_height,
                                vw,
                                row_height,
                            ],
                        }
                    )
                x += w
        top += height
    return result


def render_document(output, theme):
    entry = output / "jsonnet/main.jsonnet"
    return yaml.safe_load(
        json.loads(
            _jsonnet.evaluate_snippet(
                str(entry.parent / "preview.jsonnet"),
                '(import "main.jsonnet")["' + theme + '/pinyin_26_portrait.yaml"]',
                jpathdir=[str(entry.parent)],
            )
        )
    )


def preview(output, theme="dark", destination=None):
    """Actual YAML layout at 390pt/3x; fonts and SF icons remain local approximations."""
    doc = render_document(output, theme)
    p = caps.DESIGN
    from PIL import ImageColor

    def rgba(value):
        return ImageColor.getcolor("#" + str(value).lstrip("#"), "RGBA")

    scale, width = p["preview"]["scale"], p["preview"]["width_pt"]
    height = (
        doc.get("preeditHeight", 0)
        + doc.get("toolbarHeight", 0)
        + doc["keyboardHeight"]
    )
    image = Image.new(
        "RGBA", (round(width * scale), round(height * scale)), rgba(caps.palette()[theme]["canvas"])
    )
    resources = output / theme / "resources"
    entries = yaml.safe_load((resources / "color-gloss-caps.yaml").read_text())
    labels = {
        "left": "‹",
        "right": "›",
        "head": "⇤",
        "tail": "⇥",
        "select": "↔",
        "cut": "✂",
        "copy": "▣",
        "paste": "▤",
        "backspace": "⌫",
        "cn2en": "EN",
        "en2cn": "CN",
        "shift": "⇧",
        "spaceRight": ",",
        "space": "—",
        "spaceFirst": "—",
        "spaceSecond": "—",
        "enter": "↵",
    }
    draw = ImageDraw.Draw(image)
    small = ImageFont.truetype("DejaVuSans.ttf", 13 * scale)
    draw.text((15 * scale, 2 * scale), "ni hao", font=small, fill=rgba(caps.palette()[theme].get("chrome_ink", p["ink"])))
    draw.text(
        (15 * scale, 30 * scale),
        "1  ni hao     2  ni     3  hao",
        font=small,
        fill=rgba(caps.palette()[theme].get("chrome_ink", p["ink"])),
    )
    frames = layout_frames(doc, width)
    with Image.open(resources / "color-gloss-caps.png") as atlas:
        for frame in frames:
            name, (x, y, w, h) = frame["name"], frame["visible"]
            node = doc[name]
            if "backgroundStyle" not in node:
                continue
            ref = node["backgroundStyle"]
            style = doc[ref if isinstance(ref, str) else ref[0]["styleName"]]
            desc = entries[style["normalImage"]["image"]]
            r = desc["rect"]
            tile = atlas.crop(
                (r["x"], r["y"], r["x"] + r["width"], r["y"] + r["height"])
            )
            inset = style.get("insets", {})
            left, right, top, bottom = [
                inset.get(k, 0) for k in ("left", "right", "top", "bottom")
            ]
            tile = nine_slice(
                tile,
                desc["insets"],
                (
                    max(1, round((w - left - right) * scale)),
                    max(1, round((h - top - bottom) * scale)),
                ),
            )
            image.alpha_composite(
                tile, (round((x + left) * scale), round((y + top) * scale))
            )
            refs = node.get("foregroundStyle", [])
            refs = [refs] if isinstance(refs, str) else refs
            for foreground in refs:
                if not isinstance(foreground, str) or foreground not in doc:
                    continue
                fg = doc[foreground]
                if fg.get("buttonStyleType") == "fileImage" and fg.get("normalImage", {}).get("file") == "color-gloss-bowls":
                    b = int(fg["normalImage"]["image"].split("_")[0][1:])
                    layer = caps.aspect_fit(caps.bowl_image(b), (round(w * scale), round(h * scale)), fg["insets"])
                    image.alpha_composite(layer, (round(x * scale), round(y * scale)))
                    continue
                center = fg.get("center", {"x": 0.5, "y": 0.5})
                size = fg.get("fontSize", 16)
                if not isinstance(size, (int, float)):
                    continue
                font = ImageFont.truetype(
                    (
                        "DejaVuSans-Bold.ttf"
                        if fg.get("fontWeight") == "bold"
                        else "DejaVuSans.ttf"
                    ),
                    max(1, round(size * scale)),
                )
                text = str(
                    fg.get(
                        "text",
                        labels.get(
                            name.removesuffix("Button"), name.removesuffix("Button")
                        ),
                    )
                )
                if text.startswith("$"):
                    text = labels.get(name.removesuffix("Button"), "")
                if text:
                    draw.text(
                        (
                            (x + w * center.get("x", 0.5)) * scale,
                            (y + h * center.get("y", 0.5)) * scale,
                        ),
                        text,
                        font=font,
                        fill=rgba(fg.get("normalColor", p["ink"])),
                        anchor="mm",
                    )
    image.convert("RGB").save(destination or output / "demo.png")


def validate_package(archive):
    with ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert names and names[0] == "color-gloss/", "invalid root"
        root = names[0].rstrip("/")
        assert bundle.infolist()[0].is_dir() and len(names) == len(
            set(names)
        ), "root/duplicates"
        files, directories = {}, set()
        for info in bundle.infolist():
            parts = PurePosixPath(info.filename).parts
            assert (
                parts
                and parts[0] == root
                and ".." not in parts
                and "\\" not in info.filename
            ), "invalid namespace"
            assert (
                info.filename.rstrip("/") == PurePosixPath(info.filename).as_posix()
            ), "noncanonical namespace"
            assert not (
                info.external_attr >> 16 & 0o170000 == 0o120000
            ), "symlink in package"
            if info.is_dir():
                directories.add(info.filename)
            else:
                files["/".join(parts[1:])] = bundle.read(info)
        needed = {root + "/"} | {
            str(p) + "/"
            for f in files
            for p in (PurePosixPath(root) / f).parents
            if str(p) != "."
        }
        assert needed == directories, "missing or unexpected directory entries"
        config = yaml.safe_load(files["config.yaml"])
        assert (
            files["demo.png"] == (HERE / "demo.png").read_bytes()
        ), "demo.png differs from source screenshot"
        assert config["name"] == root, "display name mismatch"
        assert json.loads(files["jsonnet/color-palette.json"]) == caps.palette(), "palette mismatch"
        assert (
            files["jsonnet/overlay.libsonnet"]
            == (HERE / "overlay.libsonnet").read_bytes()
        ), "gloss overlay mismatch"
        assert (
            files["jsonnet/color-rime-overlay.libsonnet"]
            == (COLOR / "overlay.libsonnet").read_bytes()
        ), "base overlay mismatch"
        extras = {
            "THIRD-PARTY-NOTICES.txt",
            "jsonnet/color-rime-overlay.libsonnet",
            "COLOR-RIME-README.md",
        }
        assert (
            files["THIRD-PARTY-NOTICES.txt"]
            == (HERE / "THIRD-PARTY-NOTICES.txt").read_bytes()
        ), "notice mismatch"
        for theme in ("light", "dark"):
            for stem, data in [
                ("color-gloss-caps", caps.atlas_bytes(theme)),
                ("color-gloss-field", caps.background_bytes(theme)),
                ("color-gloss-bowls", caps.bowl_atlas_bytes()),
            ]:
                for ext, expected in zip(("png", "yaml"), data):
                    rel = f"{theme}/resources/{stem}.{ext}"
                    extras.add(rel)
                    assert (
                        files[rel] == expected
                    ), "non-reproducible or altered gloss asset"
        assert bundle.testzip() is None, "archive CRC failed"
        files["config.yaml"] = yaml.safe_dump(
            config | {"name": "color-rime"}, allow_unicode=True, sort_keys=False
        ).encode()
        files["jsonnet/overlay.libsonnet"] = files[
            "jsonnet/color-rime-overlay.libsonnet"
        ]
        files["jsonnet/color-palette.json"] = (COLOR / "palette.json").read_bytes()
        files["README.md"] = files["COLOR-RIME-README.md"]
        memory = io.BytesIO()
        with ZipFile(memory, "w") as inherited:
            for directory in sorted(directories, key=lambda d: (len(d), d)):
                inherited.writestr("color-rime/" + directory[len(root) + 1 :], b"")
            for name, data in files.items():
                if name not in extras:
                    inherited.writestr("color-rime/" + name, data)
        memory.seek(0)
        color.validate_package(memory)
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version")
    parser.add_argument("--mode", choices=["source", "prerendered"], default="source")
    parser.add_argument("--package", type=Path)
    parser.add_argument("--previews", type=Path)
    args = parser.parse_args()
    if args.mode == "prerendered" and args.previews:
        parser.error("export previews with source mode before prerendering")
    if args.previews:
        previews, output = args.previews.resolve(), args.output.resolve()
        if (
            previews == REPO
            or REPO in previews.parents
            or previews == output
            or output in previews.parents
        ):
            parser.error("previews must be outside repository and assembled tree")
        previews.mkdir(parents=True, exist_ok=False)
    output = assemble(args.output, args.version, args.mode)
    if args.package:
        package(output, args.package)
    if args.previews:
        for theme in ("light", "dark"):
            preview(output, theme, args.previews / (output.name + "-" + theme + ".png"))
    print("assembled " + output.name)


if __name__ == "__main__":
    main()
