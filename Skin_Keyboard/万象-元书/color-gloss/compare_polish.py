#!/usr/bin/env python3
"""Compare supplied reference and two actual-layout previews at fourfold zoom."""

import argparse
import importlib.util
import json
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("polish_assembly", HERE / "assemble.py")
assembly = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assembly)


def atlas_tile(root, theme, band, kind, state="normal", size=None):
    resources = root / theme / "resources"
    entries = yaml.safe_load((resources / "color-gloss-caps.yaml").read_text())
    rect = entries[f"b{band}_{kind}_{state}"]["rect"]
    with Image.open(resources / "color-gloss-caps.png") as image:
        tile = image.crop((rect["x"], rect["y"], rect["x"] + rect["width"],
                           rect["y"] + rect["height"]))
    if kind == "round" and (resources / "color-gloss-bowls.png").exists():
        bowls = yaml.safe_load((resources / "color-gloss-bowls.yaml").read_text())
        r = bowls[f"b{band}_{state}"]["rect"]
        with Image.open(resources / "color-gloss-bowls.png") as image:
            bowl = image.crop((r["x"], r["y"], r["x"] + r["width"], r["y"] + r["height"]))
        return assembly.caps.composite_cap(tile, bowl, entries[f"b{band}_{kind}_{state}"]["insets"], size or tile.size)
    return assembly.caps.nine_slice(tile, entries[f"b{band}_{kind}_{state}"]["insets"], size or tile.size)


def compare(args):
    if args.output.exists():
        raise FileExistsError("comparison output already exists")
    args.output.mkdir(parents=True)
    reference = Image.open(args.reference).convert("RGB")
    font = ImageFont.truetype("DejaVuSans.ttf", 22)
    frames = {f["name"]: f["visible"]
              for f in assembly.layout_frames(assembly.render_document(args.after, "dark"))}
    rows = [
        ("LETTER W", "wButton", (510, 180, 724, 451), 190),
        ("FUNCTION", "shiftButton", (295, 751, 574, 1024), 255),
        ("SPACE / left section", "spaceButton", (1000, 1035, 1320, 1318), 0),
    ]
    for theme in ("dark", "light"):
        before = Image.open(args.before_preview / f"color-gloss-{theme}.png").convert("RGB")
        after = Image.open(args.after_preview / f"color-gloss-{theme}.png").convert("RGB")
        prepared = []
        for title, key, ref_rect, ref_width in rows:
            x, y, w, h = [round(v * 3) for v in frames[key]]
            # The supplied photograph cuts off most of the space key. Compare
            # matching left sections, not a fabricated continuation of the photo.
            crop_width = min(w, 138) if key == "spaceButton" else w
            actual = [image.crop((x, y, x + crop_width, y + h)) for image in (before, after)]
            ref = reference.crop(ref_rect)
            factor = (w - 14) / ref_width if ref_width else h / ref.height
            ref = ref.resize((round(ref.width * factor), round(ref.height * factor)),
                             Image.Resampling.LANCZOS)
            if key == "spaceButton":
                ref = ref.crop((0, 0, min(ref.width, crop_width), ref.height))
            images = [ref] + actual
            prepared.append((title, [im.resize((im.width * 4, im.height * 4),
                                               Image.Resampling.NEAREST) for im in images]))
        column = max(im.width for _, images in prepared for im in images) + 24
        heights = [max(im.height for im in images) + 54 for _, images in prepared]
        sheet = Image.new("RGB", (column * 3, sum(heights) + 70), "#242428")
        draw = ImageDraw.Draw(sheet)
        for col, label in enumerate(("SUPPLIED REFERENCE", "BEFORE / final2", "AFTER / final3")):
            draw.text((col * column + 12, 10), label, font=font, fill="white")
        draw.text((12, 40), f"{theme.upper()} / 4x native pixels; reference normalized by key width",
                  font=font, fill="#B8BAC6")
        y = 70
        for (title, images), height in zip(prepared, heights):
            for col, im in enumerate(images):
                draw.text((col * column + 12, y + 5), title, font=font, fill="white")
                sheet.paste(im, (col * column + 12, y + 36))
            y += height
        sheet.save(args.output / f"polish-{theme}-4x.png")
    # Pixel values are reported separately from generation parameters.
    import sys
    sys.path.insert(0, str(HERE.parents[2] / "tools/skin-check"))
    from gloss_optics import measure

    report = {phase: {theme: {f"b{band}_{kind}": measure(atlas_tile(root, theme, band, kind), kind)
                              for band, kind in ((1, "round"), (8, "wide"), (9, "wide"))}
                       for theme in ("light", "dark")}
              for phase, root in (("before", args.before), ("after", args.after))}
    centers = []
    for theme in ("light", "dark"):
        for band in range(10):
            for kind in ("round", "wide"):
                a, b = [atlas_tile(root, theme, band, kind).getpixel((58, 66))[:3]
                        for root in (args.before, args.after)]
                assert a == b, "normal center RGB changed"
                centers.append({"theme": theme, "band": band, "kind": kind, "rgb": list(b)})
    report["unchanged_normal_centers"] = centers
    report["parameters"] = {k: assembly.caps.DESIGN[k] for k in ("shape", "lighting", "light")}
    report["limits"] = ["Fonts and SF symbols are local approximations, not device screenshots.",
                        "The reference has no light appearance or pressed state.",
                        "Space reference and comparison show only the left section.",
                        "Corner radius is a sampled equivalent circle, not the nominal superellipse radius."]
    (args.output / "polish-measurements.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "before", "after", "before-preview", "after-preview", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    compare(parser.parse_args())
