"""Measure emitted cap pixels; no design parameters enter the regression gates."""

import math
from statistics import mean


def brightness(tile, x, y):
    return mean(tile.getpixel((x, y))[:3])


def measure(tile, kind="round"):
    w, h = tile.size
    cx = w // 2
    body = [y for y in range(h) if tile.getpixel((cx, y))[3] >= 128 and max(tile.getpixel((cx, y))[:3]) >= 30]
    top, bottom = min(body), max(body)
    left = min(x for x in range(w) if tile.getpixel((x, h // 2))[3] >= 128)
    row = top + 5
    corner = min(x for x in range(w) if tile.getpixel((x, row))[3] >= 128)
    inset = corner - left
    # Equivalent circular radius through this sampled point, not nominal radius.
    radius = inset + 5 + math.sqrt(10 * inset)

    def wall_y(x):
        face = mean(brightness(tile, x, y) for y in range(88, 94))
        return next(y for y in range(95, bottom + 1)
                    if brightness(tile, x, y) < face * 0.80)

    center_wall, corner_wall = wall_y(cx), wall_y(left + 7)
    rim_base = mean(brightness(tile, cx, y) for y in range(top + 9, top + 14))
    rim_profile = [brightness(tile, cx, y) - rim_base for y in range(top, top + 10)]
    rim_width = sum(v >= max(rim_profile) * 0.5 for v in rim_profile)
    out = {
        "equivalent_corner_radius_px": round(radius, 3),
        "body_top_px": top,
        "body_bottom_px": bottom,
        "wall_height_px": bottom - center_wall + 1,
        "wall_corner_rise_px": center_wall - corner_wall,
        "top_rim_half_peak_width_px": rim_width,
        "center_rgb": list(tile.getpixel((cx, h // 2))[:3]),
    }
    if kind == "round":
        profile = [mean(brightness(tile, x, y) for y in range(55, 62))
                   for x in range(w)]
        low = mean(profile[13:16])
        high = mean(profile[30:40])
        amplitude = high - low
        ten = next(x for x in range(15, 35) if profile[x] >= low + amplitude * 0.1)
        ninety = next(x for x in range(15, 35) if profile[x] >= low + amplitude * 0.9)
        out.update(bowl_inside_delta_rgb=round(amplitude, 3),
                   bowl_edge_10_90_width_px=ninety - ten)
    else:
        # Average a horizontal strip to avoid mistaking one dither pixel for a crease.
        profile = [mean(brightness(tile, x, y) for x in range(35, 82))
                   for y in range(h)]
        smoothed = [mean(profile[max(0, y - 2):y + 3]) for y in range(h)]
        second = max(abs(smoothed[y + 1] - 2 * smoothed[y] + smoothed[y - 1])
                     for y in range(30, 87))
        out["wide_max_second_difference_rgb"] = round(second, 4)
    return out


def require_polish(tile, kind="round"):
    measured = measure(tile, kind)
    assert 23 <= measured["equivalent_corner_radius_px"] <= 29, "corner radius regression"
    assert measured["wall_corner_rise_px"] >= 6, "flat sidewall junction regression"
    assert 7 <= measured["wall_height_px"] <= 10, "sidewall thickness regression"
    assert 2 <= measured["top_rim_half_peak_width_px"] <= 5, "top rim regression"
    if kind == "round":
        assert 8 <= measured["bowl_inside_delta_rgb"] <= 14, "bowl brightness regression"
        assert 4 <= measured["bowl_edge_10_90_width_px"] <= 9, "bowl feather regression"
    else:
        assert measured["wide_max_second_difference_rgb"] < 0.65, "wide face crease regression"
    return measured
