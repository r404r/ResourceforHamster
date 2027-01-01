"""Report conservative label boxes crossing the fully opaque cap contour."""

from PIL import ImageChops


def coverage(image, box):
    """Distances use each intersecting row/column, preserving rounded corners."""
    alpha = image.getchannel("A")
    opaque = alpha.point(lambda a: 255 if a == 255 else 0)
    crop = opaque.crop(box)
    missing = ImageChops.invert(crop)
    count = sum(missing.histogram()[1:])
    if not count:
        return None
    left, top, right, bottom = box
    bounds = opaque.getbbox()
    if bounds is None:
        raise ValueError("cap has no opaque area")
    excess = dict(left=0, right=0, top=0, bottom=0)
    for y in range(top, bottom):
        row = opaque.crop((0, y, image.width, y + 1)).getbbox()
        if row:
            excess["left"] = max(excess["left"], row[0] - left)
            excess["right"] = max(excess["right"], right - row[2])
    for x in range(left, right):
        column = opaque.crop((x, 0, x + 1, image.height)).getbbox()
        if column:
            excess["top"] = max(excess["top"], column[1] - top)
            excess["bottom"] = max(excess["bottom"], bottom - column[3])
    excess["left"] = max(excess["left"], bounds[0] - left)
    excess["right"] = max(excess["right"], right - bounds[2])
    excess["top"] = max(excess["top"], bounds[1] - top)
    excess["bottom"] = max(excess["bottom"], bottom - bounds[3])
    return {"em_box_px": list(box), "outside_opaque_pixels": count,
            "excess_px": excess}
