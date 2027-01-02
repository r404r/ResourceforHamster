"""Render actual keyboard frames and emitted atlas slices for comparison."""
import json
import _jsonnet
import yaml
from PIL import Image, ImageDraw, ImageFont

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


def preview(output, assets, theme="dark", destination=None, profile="a"):
    """Actual YAML layout at 390pt/3x; fonts and SF icons remain local approximations."""
    doc = render_document(output, theme)
    caps = assets.engine(profile, theme)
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
        "123": "123",
        "left": "‹",
        "right": "›",
        "head": "⇤",
        "tail": "⇥",
        "select": "↔",
        "cut": "✂",
        "copy": "▣",
        "paste": "▤",
        "backspace": "⌫",
        "cn2en": "中",
        "en2cn": "英",
        "shift": "⇧",
        "spaceRight": ",",
        "space": "—",
        "spaceFirst": "—",
        "spaceSecond": "—",
        "enter": "↵",
    }
    symbols = {"numbers": "123", "calendar": "日", "clock.circle": "时",
               "clock.arrow.circlepath": "↻", "arrowshape.up.circle.fill": "↑",
               "space": "—", "chevron.down": "⌄", "chevron.up": "⌃"}
    draw = ImageDraw.Draw(image)
    small = ImageFont.truetype("DejaVuSans.ttf", 13 * scale)
    try:
        candidate_font = ImageFont.truetype("NotoSansCJK-Regular.ttc", 13 * scale)
        candidate_text = "1 你好     2 你     3 好"
    except OSError:
        candidate_font, candidate_text = small, "1 ni hao     2 ni     3 hao"
    draw.text((15 * scale, 2 * scale), "ni hao", font=small, fill=rgba(caps.palette()[theme].get("chrome_ink", p["ink"])))
    draw.text(
        (15 * scale, 30 * scale),
        candidate_text,
        font=candidate_font,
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
            tile = caps.nine_slice(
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
            refs = [r if isinstance(r, str) else r["styleName"] for r in refs
                    if isinstance(r, str) or 0 in r.get("conditionValue", [0])]
            for foreground in refs:
                if not isinstance(foreground, str) or foreground not in doc:
                    continue
                fg = doc[foreground]
                if fg.get("buttonStyleType") == "fileImage" and fg.get("normalImage", {}).get("file") == "color-gloss-bowls":
                    b = int(fg["normalImage"]["image"].split("_")[0][1:])
                    bowl_entries = yaml.safe_load((resources / "color-gloss-bowls.yaml").read_text())
                    br = bowl_entries[f"b{b}_normal"]["rect"]
                    with Image.open(resources / "color-gloss-bowls.png") as bowl_atlas:
                        bowl = bowl_atlas.crop((br["x"], br["y"], br["x"] + br["width"], br["y"] + br["height"]))
                    layer = caps.aspect_fit(bowl, (round(w * scale), round(h * scale)), fg["insets"])
                    image.alpha_composite(layer, (round(x * scale), round(y * scale)))
                    continue
                center = fg.get("center", {"x": 0.5, "y": 0.5})
                size = fg.get("fontSize", 16)
                if not isinstance(size, (int, float)):
                    continue
                font_name = ("DejaVuSans-Bold.ttf" if fg.get("fontWeight") == "bold" else "DejaVuSans.ttf")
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
                if fg.get("buttonStyleType") in {"systemImage", "assetImage"}:
                    text = symbols.get(fg.get("systemImageName"), labels.get(name.removesuffix("Button"), "◇"))
                if any(ord(c) > 127 and c not in "‹›⇤⇥↔✂▣▤⌫⇧—↵◇" for c in text):
                    font_name = "NotoSansCJK-Bold.ttc" if fg.get("fontWeight") == "bold" else "NotoSansCJK-Regular.ttc"
                try:
                    font = ImageFont.truetype(font_name, max(1, round(size * scale)))
                except OSError:
                    font = ImageFont.truetype("DejaVuSans.ttf", max(1, round(size * scale)))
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
    banner = Image.new("RGB", (image.width, image.height + 96), "#202328")
    banner.paste(image.convert("RGB"), (0, 96))
    caption = ImageDraw.Draw(banner)
    caption.text((24, 10), f"color-mono-{profile} / {theme} / 390 pt at 3x", font=small, fill="white")
    caption.text((24, 52), "Rendered configuration + atlas; not a device screenshot", font=ImageFont.truetype("DejaVuSans.ttf", 26), fill="#D0D3DA")
    banner.save(destination or output / "demo.png")
