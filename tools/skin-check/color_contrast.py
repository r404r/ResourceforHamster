"""Contrast checks on emitted v1 colors, including alpha and gradient interiors."""
from semantic_keys import all_cells


def rgba(value):
    if value == 0:
        return (0, 0, 0, 0)
    value = value.lstrip('#')
    assert len(value) in {6, 8}, f'invalid color: {value}'
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (
        int(value[6:8], 16) / 255 if len(value) == 8 else 1,)


def over(color, background):
    return tuple(c * color[3] + b * (1 - color[3]) for c, b in zip(color[:3], background))


def luminance(rgb):
    return sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
               for c, w in zip(rgb, (0.2126, 0.7152, 0.0722)))


def contrast(foreground, background, canvas):
    bg = over(rgba(background), rgba(canvas)[:3])
    fg = over(rgba(foreground), bg)
    a, b = sorted((luminance(fg), luminance(bg)))
    return (b + 0.05) / (a + 0.05)


def minimum_contrast(foreground, background, canvas):
    colors = background if isinstance(background, list) else [background]
    if len(colors) == 1:
        return contrast(foreground, colors[0], canvas)
    samples = []
    for start, end in zip(colors, colors[1:]):
        start, end = rgba(start), rgba(end)
        for step in range(101):
            fraction = step / 100
            bg = over(tuple(a + (b - a) * fraction for a, b in zip(start, end)), rgba(canvas)[:3])
            fg = over(rgba(foreground), bg)
            a, b = sorted((luminance(fg), luminance(bg)))
            samples.append((b + 0.05) / (a + 0.05))
    return min(samples)


def style_names(reference):
    if isinstance(reference, str):
        return [reference]
    if isinstance(reference, list):
        return [name for item in reference for name in style_names(item)]
    if isinstance(reference, dict) and 'styleName' in reference:
        return [reference['styleName']]
    return []


def check_contrast(doc, targets):
    """Use actual style references, not palette values, for every assertion."""
    canvas = doc['keyboardBackgroundStyle']['normalColor']
    minima = {'candidate': float('inf'), 'key': float('inf'), 'toolbar': float('inf')}
    counts = dict.fromkeys(minima, 0)

    def require(group, label, foreground, background, threshold):
        ratio = minimum_contrast(foreground, background, canvas)
        assert ratio >= threshold, f'{label}: contrast {ratio:.3f}:1 < {threshold}:1'
        minima[group] = min(minima[group], ratio)
        counts[group] += 1

    for name in ('horizontalCandidateStyle', 'verticalCandidateStyle'):
        if name not in doc:
            continue
        node = doc[name]
        ordinary = node.get('backgroundColor', canvas)
        for preferred in (False, True):
            prefix = 'preferred' if preferred else ''
            for pressed in (False, True):
                background = (node['highlightBackgroundColor'] if pressed else
                              node['preferredBackgroundColor'] if preferred else ordinary)
                for part in ('Text', 'Comment', 'Index'):
                    field = prefix + part + 'Color' if preferred else part.lower() + 'Color'
                    require('candidate', f'{name}.{field} pressed={pressed}', node[field], background, 4.5)

    for name, fields in targets['directColors'].items():
        if doc[name].get('buttonStyleType') in {'text', 'systemImage', 'assetImage', 'fileImage'}:
            for field in fields:
                assert rgba(doc[name][field]) != rgba(canvas), f'{name}.{field}: foreground equals canvas'

    # Menu/collection toolbar icons need coverage even when absent from visible cells.
    for name in targets.get('ink', []):
        for field in ('normalColor', 'highlightColor'):
            require('toolbar', f'{name}.{field}', doc[name][field], canvas, 3)

    keyboard = set(all_cells(doc.get('keyboardLayout')))
    cells = keyboard | set(all_cells(doc.get('toolbarLayout'))) | set(
        all_cells(doc.get('horizontalCandidatesLayout'))) | set(all_cells(doc.get('verticalCandidatesLayout')))
    for cell in sorted(cells):
        node = doc[cell]
        group = 'key' if cell in keyboard else 'toolbar'
        # Notifications and conditional foregrounds can replace either reference.
        nodes = [node] + [doc[n] for n in node.get('notification', [])]
        foregrounds = {ref for state in nodes for field, value in state.items()
                       if field in {'foregroundStyle', 'uppercasedStateForegroundStyle', 'capsLockedStateForegroundStyle'}
                       for ref in style_names(value)}
        backgrounds = {ref for state in nodes for ref in style_names(state.get('backgroundStyle'))}
        assert not foregrounds or foregrounds & doc.keys(), f'{cell}: no emitted foreground style'
        for fg_name in sorted(foregrounds):
            # The source keeps a few references to omitted optional swipe labels.
            # Existing semantic/nonvisual comparisons preserve those references.
            if fg_name not in doc:
                continue
            foreground = doc[fg_name]
            if not {'normalColor', 'highlightColor'} & foreground.keys():
                continue
            for pressed in (False, True):
                field = 'highlightColor' if pressed else 'normalColor'
                fg = foreground.get(field, foreground.get('normalColor'))
                for bg_name in sorted(backgrounds) or [None]:
                    bg = doc[bg_name].get(field, doc[bg_name].get('normalColor', canvas)) if bg_name else canvas
                    require(group, f'{cell}/{fg_name}/{bg_name}/{field}', fg, bg, 3)
    return {group: {'count': counts[group], 'minimum': minima[group]} for group in counts}
