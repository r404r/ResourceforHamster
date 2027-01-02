"""Resolve nested stack and cell sizes for the generated v1 layout checks."""


def fraction(value):
    if isinstance(value, dict):
        value = value.get("percentage", 0)
    if isinstance(value, str) and "/" in value:
        a, b = value.split("/")
        return float(a) / float(b)
    return float(value or 0)


def key_sizes(doc, width):
    result = {}
    if "keyboardHeight" not in doc:
        return result

    def definition(item):
        if "Cell" in item:
            return doc.get(item["Cell"], {}) | item
        body = item.get("HStack", item.get("VStack", {}))
        return doc.get(body.get("style"), {}) | body

    def visit(items, axis, w, h):
        sizes = [fraction(definition(i).get("size", {}).get(axis)) for i in items]
        remaining = max(0, 1 - sum(sizes)) / max(1, sizes.count(0))
        for item, share in zip(items, sizes):
            ww = w * (share or remaining) if axis == "width" else w
            hh = h * (share or remaining) if axis == "height" else h
            node = definition(item)
            if "Cell" in item:
                bounds = node.get("bounds", {})
                bw = fraction(bounds.get("width", 1))
                size = (round(ww * bw * 3), round(hh * 3))
                if size[0] and size[1]:
                    result.setdefault(item["Cell"], set()).add(size)
            else:
                body = item.get("HStack", item.get("VStack", {}))
                children = body.get("subviews", [])
                rows = children and all("HStack" in child for child in children)
                child_axis = "height" if rows or "VStack" in item else "width"
                visit(children, child_axis, ww, hh)

    visit(doc["keyboardLayout"], "height", width, doc["keyboardHeight"])
    return result
