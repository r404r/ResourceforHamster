#!/usr/bin/env python3
"""Verify both satin profiles with the existing geometry and contrast inspector."""

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw, ImageFont
from check_color_rime import load
from color_contrast import style_names
from gloss_layout import key_sizes

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MONO = REPO / "Skin_Keyboard/万象-元书/color-mono"
SOURCE = MONO.parent / "WanxiangSkin"

import importlib.util


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


assembly = module("mono_assembly", MONO / "assemble.py")


def inspector(profile):
    """A private inspector instance reuses the exact emitted-pixel checks."""
    result = module("mono_inspector_" + profile, HERE / "check_color_gloss.py")
    caps = assembly.caps.engine(profile, "dark")
    result.assembly = SimpleNamespace(caps=SimpleNamespace(
        DESIGN=caps.DESIGN, TILE=caps.TILE, KINDS=caps.KINDS,
        INSETS=caps.INSETS, CHECK_SIZES=caps.CHECK_SIZES,
        LANDSCAPE_SIZES=caps.LANDSCAPE_SIZES,
        rgb=caps.rgb, band=caps.band, kind=caps.kind,
        glyph_box=caps.glyph_box, composite_cap=caps.composite_cap,
        palette=lambda: assembly.caps.palette(profile),
    ))
    return result


def face_contrast(verify, skin, profile, theme):
    """Measure the label ink against opaque emitted cap pixels, including the rim.

    The whole em envelope is reported separately: it can leave the key on the
    unchanged upstream layout. It is not the same as label-to-keyface contrast.
    """
    c = assembly.caps.engine(profile, theme)
    ink = assembly.caps.colors(profile, theme)["ink"]
    minimum = float("inf")
    worst = None
    for band, kind in ((0, "round"), (8, "wide")):
        for state in ("normal", "pressed"):
            for landscape in (False, True):
                image_name = f"b{band}_{kind}_{state}" + ("_landscape" if landscape else "")
                sizes = c.LANDSCAPE_SIZES if landscape else c.CHECK_SIZES
                for size in sizes:
                    image = verify.emitted_surface(str(skin), theme, image_name, size)
                    pixels = {p[:3] for p in image.get_flattened_data() if p[3] >= 254}
                    assert pixels, "missing opaque keyface"
                    low, high = verify.bounds(pixels)
                    ratio = verify.contrast_bounds(ink, low, high)
                    if ratio < minimum:
                        minimum, worst = ratio, {"image": image_name, "size_px": list(size)}
    return {"minimum": minimum, "worst": worst, "ink": ink,
            "scope": "all opaque cap pixels including rim; normal/pressed; portrait/landscape envelopes"}


def check_key_ink(doc, target, profile, theme):
    expected = assembly.caps.colors(profile, theme)["ink"]
    count = 0
    for key in target["keys"]:
        for state in [doc[key]] + [doc[n] for n in doc[key].get("notification", [])]:
            for field in ("foregroundStyle", "uppercasedStateForegroundStyle", "capsLockedStateForegroundStyle"):
                for ref in style_names(state.get(field)):
                    if ref not in doc:
                        continue
                    fg = doc[ref]
                    size = fg.get("fontSize", 0)
                    if fg.get("buttonStyleType") not in {"text", "systemImage", "assetImage"} or not isinstance(size, (int, float)) or size < 14:
                        continue
                    for color in ("normalColor", "highlightColor"):
                        if color in fg:
                            assert fg[color] == expected, f"{key}/{ref}/{color}: unexpected main-label ink"
                            count += 1
    return count


def check_documents(baseline, rendered, skin, profile):
    verify = inspector(profile)
    targets = json.loads((MONO.parent / "color-rime/targets.json").read_text())
    before = {p.relative_to(baseline) for p in baseline.rglob("*.yaml")}
    assert before == {p.relative_to(rendered) for p in rendered.rglob("*.yaml")}, "config set changed"
    totals = {t: {g: {"minimum": float("inf"), "count": 0}
                  for g in ("key", "candidate", "toolbar", "hint")}
              for t in ("light", "dark")}
    branches, ink_branches, dimensions = 0, 0, {}
    for rel in sorted(before):
        old, new = load(baseline / rel), load(rendered / rel)
        if rel.name == "config.yaml":
            assert new == old | {"name": skin.name} == load(skin / rel), "config changed beyond name"
            continue
        landscape, ipad = rel.stem.endswith("_landscape"), rel.stem.startswith("ipad_")
        width = (1194 if landscape else 834) if ipad else (844 if landscape else 390)
        dimensions[str(rel)] = {k: sorted(v) for k, v in key_sizes(new, width).items()}
        branches += verify.check_document(old, new, targets[rel.stem], landscape)
        ink_branches += check_key_ink(new, targets[rel.stem], profile, rel.parts[0])
        for group, result in verify.check_contrast(new, targets[rel.stem], skin,
                                                 rel.parts[0], landscape, ipad, str(rel)).items():
            total = totals[rel.parts[0]][group]
            total["minimum"] = min(total["minimum"], result["minimum"])
            total["count"] += result["count"]
    faces = {theme: face_contrast(verify, skin, profile, theme) for theme in totals}
    (rendered.parent / "contrast-details.json").write_text(json.dumps(verify.CONTRAST_REPORT, indent=2) + "\n")
    (rendered.parent / "label-overflows.json").write_text(json.dumps(verify.LABEL_OVERFLOWS, indent=2) + "\n")
    (rendered.parent / "key-sizes.json").write_text(json.dumps(dimensions, indent=2) + "\n")
    for theme, groups in totals.items():
        assert faces[theme]["minimum"] >= 3, f"{profile}/{theme}/keyface: {faces[theme]['minimum']:.4f} < 3"
        assert groups["candidate"]["minimum"] >= 4.5, "candidate contrast below 4.5"
    print(f"{skin.name}: {len(before)-1} configs; semantic/nonvisual/touch differences 0; {branches} key/notification branches", flush=True)
    print("composited contrast: " + json.dumps(totals), flush=True)
    print("keyface contrast: " + json.dumps(faces), flush=True)
    return {"by_theme_em_box": totals, "keyface": faces, "label_overflows": len(verify.LABEL_OVERFLOWS),
            "configs": len(before) - 1, "branches": branches, "main_ink_branches": ink_branches}


def render(skin, destination):
    started = time.perf_counter()
    subprocess.run([sys.executable, str(HERE / "render.py"), str(skin / "jsonnet"),
                    str(destination)], check=True)
    return time.perf_counter() - started


def build(out, baseline, profile, version):
    name = "color-mono-" + profile
    out.mkdir(parents=True, exist_ok=False)
    skin = assembly.assemble(out / name, version, profile=profile)
    rendered = out / "render"
    elapsed = render(skin, rendered)
    contrast = check_documents(baseline, rendered, skin, profile)
    source_zip = out / (name + "-src_" + version + ".cskin")
    assembly.package(skin, source_zip)
    previews = out / "previews"
    previews.mkdir()
    for theme in ("light", "dark"):
        assembly.preview(skin, theme, previews / (name + "-" + theme + ".png"))
    pre = assembly.color.precompiled
    expected = {n: b for n, b in pre.tree_files(skin).items() if not n.startswith("jsonnet/")} | pre.tree_files(rendered)
    ready = assembly.assemble(out / "precompiled" / name, version, "prerendered", profile)
    archive = out / (name + "_" + version + ".cskin")
    assembly.package(ready, archive)
    pre.validate_package(archive, expected, name)
    generated = list(skin.rglob("resources/color-gloss*.png"))
    png_bytes = sum(p.stat().st_size for p in generated)
    decoded = 0
    for p in generated:
        with Image.open(p) as image:
            decoded += image.width * image.height * 4
    budget = assembly.caps.GEOMETRY["budget"]
    assert png_bytes <= budget["generated_png_bytes"], "PNG budget"
    assert decoded <= budget["generated_decoded_bytes"], "decoded budget"
    metrics = {"name": name, "contrast": contrast, "render_seconds": round(elapsed, 3),
               "package_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
               "package_bytes": archive.stat().st_size,
               "payload_files": len(expected), "precompiled_byte_differences": 0,
               "generated_png_bytes": png_bytes, "generated_decoded_bytes": decoded}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    return metrics


def compare_dark(a, b):
    pre = assembly.color.precompiled
    before = {n: v for n, v in pre.tree_files(a).items() if n.startswith("dark/")}
    after = {n: v for n, v in pre.tree_files(b).items() if n.startswith("dark/")}
    assert before and before == after, "A/B dark payload differs"
    return len(before)


def comparison(out, a, b):
    gloss = assembly.module("mono_comparison_gloss", MONO.parent / "color-gloss/assemble.py")
    skin = gloss.assemble(out / "reference" / "color-gloss", "comparison")
    paths = {}
    for theme in ("light", "dark"):
        path = out / ("color-gloss-" + theme + ".png")
        gloss.preview(skin, theme, path)
        paths[theme] = path
    width, header, row_height = 1170, 140, 1200
    canvas = Image.new("RGB", (width * 3, header + row_height * 2), "#202328")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("DejaVuSans.ttf", 42)
    draw.text((24, 12), "Rendered configuration + atlas; not device screenshots", font=font, fill="white")
    for column, (name, root) in enumerate((("color-gloss", None), ("color-mono-a", a), ("color-mono-b", b))):
        draw.text((column * width + 24, 76), name, font=font, fill="white")
        for row, theme in enumerate(("light", "dark")):
            path = paths[theme] if root is None else root / "previews" / (name + "-" + theme + ".png")
            with Image.open(path) as image:
                canvas.paste(image, (column * width, header + row * row_height + (96 if root is None else 0)))
    canvas.save(out / "color-mono-vs-gloss.png")


def run(out, baseline=None, version="v-r1", previews=True):
    out = out.resolve()
    assert out != REPO and REPO not in out.parents, "output outside repository"
    out.mkdir(parents=True, exist_ok=False)
    if baseline is None:
        baseline = out / "baseline"
        subprocess.run([sys.executable, str(HERE / "render.py"), str(SOURCE / "jsonnet"), str(baseline)], check=True)
    metrics = [build(out / p, baseline, p, version) for p in ("a", "b")]
    dark_files = compare_dark(out / "a/precompiled/color-mono-a", out / "b/precompiled/color-mono-b")
    if previews:
        comparison(out, out / "a", out / "b")
    report = {"profiles": metrics, "identical_dark_files": dark_files}
    (out / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--version", default="v-r1")
    args = parser.parse_args()
    run(args.output, args.baseline, args.version)


if __name__ == "__main__":
    main()
