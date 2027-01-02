#!/usr/bin/env python3
"""Configure isolated copies of the established cap renderer for satin gray keys."""

import copy
import importlib.util
import json
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
GLOSS = HERE.parent / "color-gloss"
DESIGN = json.loads((HERE / "design.json").read_text())
GEOMETRY = json.loads((GLOSS / "design.json").read_text())
TILE = tuple(GEOMETRY["tile"])
INSETS = GEOMETRY["insets"]
KINDS = ("round", "wide")


def require_profile(profile):
    if profile not in DESIGN["profiles"]:
        raise ValueError("unknown mono profile")
    return profile


def colors(profile, theme):
    require_profile(profile)
    if theme not in {"light", "dark"}:
        raise ValueError("unknown appearance")
    return DESIGN[theme] | (DESIGN["profiles"][profile] if theme == "light" else {})


@lru_cache(maxsize=4)
def engine(profile, theme):
    """No globals or caches in the existing skin modules are modified."""
    p = colors(profile, theme)
    spec = importlib.util.spec_from_file_location("mono_caps_" + profile + theme,
                                                 GLOSS / "generate_assets.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    d = result.DESIGN = copy.deepcopy(GEOMETRY)
    strength = DESIGN["gloss_scale"]
    d["reference_stops"] = [[p["letter"]] * 3 for _ in range(8)] + [[p["function"]] * 3 for _ in range(2)]
    d["top_tint_scale"] = 1
    d["midpoint_rgb"] = {kind: [list(result.rgb(stops[0])) for stops in d["reference_stops"]]
                         for kind in KINDS}
    for key in ("rim", "reflection", "glow"):
        d["lighting"][key] *= strength
    for key in ("wall_top", "wall_bottom"):
        d["lighting"][key] = 1 - (1 - d["lighting"][key]) * strength
    d["lighting"]["dither"] = 0
    d["lighting"]["shadow"] = DESIGN["dark"]["shadow"]
    d["light"]["glow"] *= strength
    d["light"]["outline"] *= strength
    d["light"] |= {k: p[k] for k in ("canvas", "ink", "selected", "pressed", "chrome_ink", "shadow")}
    d["light"]["popup_ink"] = "#2E2E2E"
    d.update({k: p[k] for k in ("canvas", "ink", "selected", "pressed")})
    original_bowl = result.bowl_image

    @lru_cache(maxsize=20)
    def satin_bowl(index, pressed=False):
        image = original_bowl(index, pressed).copy()
        factor = d["lighting"]["pressed_scale"] if pressed else 1
        center = [v * factor for v in d["midpoint_rgb"]["round"][index]]
        pixels = image.load()
        for y in range(image.height):
            for x in range(image.width):
                value = pixels[x, y]
                if value[3]:
                    pixels[x, y] = tuple(round(c + (v - c) * strength)
                                         for c, v in zip(center, value[:3])) + (value[3],)
        return image

    result.bowl_image = satin_bowl
    return result


@lru_cache(maxsize=2)
def palette(profile="a"):
    return {theme: engine(profile, theme).palette()[theme] for theme in ("light", "dark")}


def asset_bytes(profile, theme):
    e = engine(profile, theme)
    return {"color-gloss-caps": e.atlas_bytes(theme),
            "color-gloss-bowls": e.bowl_atlas_bytes(),
            "color-gloss-field": e.background_bytes(theme)}


def generate(output, profile):
    for theme in ("light", "dark"):
        for stem, data in asset_bytes(profile, theme).items():
            for ext, content in zip(("png", "yaml"), data):
                path = output / theme / "resources" / (stem + "." + ext)
                if path.exists():
                    raise FileExistsError("reserved mono asset already exists")
                path.write_bytes(content)
