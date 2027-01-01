// Merge only named visual targets after the original layout/action overlay.
local original = import './wanxiang-overlay.libsonnet';
local palettes = import './color-palette.json';
local targets = import './color-targets.json';
local name = import './liquid-name.json';
local bgName(key, style) = 'colorRime_' + key + '_' + style;
local face(band) = {
  buttonStyleType: 'fileImage',
  contentMode: 'scaleToFill',
  normalImage::: { file: 'color-liquid-caps', image: 'b' + band + '_normal' },
  highlightImage::: { file: 'color-liquid-caps', image: 'b' + band + '_pressed' },
  normalShadowColor:: null, highlightShadowColor:: null,
  normalLowerEdgeColor:: null, highlightLowerEdgeColor:: null,
  shadowOpacity:: null, shadowOffset:: null, shadowRadius:: null,
};
{
  config: original.config { name: name },
  apply(prefix, theme, orientation, base)::
    local source = original.apply(prefix, theme, orientation, base);
    local t = targets[prefix + '_' + orientation];
    local p = palettes[theme];
    local keys = std.objectFields(t.keys);
    local notificationName(key, n) = if std.member(t.sharedNotifications, n) then bgName(key, n) else n;
    local refs(key, old) = if std.isString(old) then bgName(key, old)
                          else [c { styleName: bgName(key, c.styleName) } for c in old];
    source
    + { [s]: source[s] + face(1) for s in t.backgrounds }
    + { [bgName(key, s)]: source[s] + face(if t.keys[key].m < 3 then 0 else if t.keys[key].m > 5 then 2 else 1)
        for key in keys for s in t.keys[key].allBackgrounds }
    + { [key]: source[key] { backgroundStyle: refs(key, source[key].backgroundStyle) }
        + (if std.length([n for n in t.keys[key].notifications if std.member(t.sharedNotifications, n)]) > 0 then {
            notification: [if std.member(t.keys[key].notifications, n) then notificationName(key, n) else n for n in source[key].notification],
          } else {}) for key in keys }
    + { [notificationName(key, n)]: source[n] { backgroundStyle: refs(key, source[n].backgroundStyle) }
        for key in keys for n in t.keys[key].notifications }
    + { [s]: source[s] { normalColor: p.ink, highlightColor: p.ink } for s in t.foregrounds + t.ink }
    + { [s]: source[s] {
          buttonStyleType: 'geometry', normalColor: p.canvas, highlightColor: p.canvas,
          normalImage:: null, highlightImage:: null,
        } for s in t.canvas }
    + { [s]: source[s] + { [field]:
          if std.member(['backgroundColor', 'normalColor', 'highlightColor'], field)
             && !(std.objectHas(source[s], 'buttonStyleType') && std.member(['text', 'systemImage', 'assetImage', 'fileImage'], source[s].buttonStyleType)) then p.canvas
          else if field == 'preferredBackgroundColor' then p.candidate.selected
          else if field == 'highlightBackgroundColor' then p.candidate.pressed
          else p.ink
        for field in t.directColors[s] } for s in std.objectFields(t.directColors) }
    + (if std.objectHas(source, 'toolbarStyle') && std.objectHas(source, 'toolbarBackgroundStyle') then { toolbarStyle: source.toolbarStyle { backgroundStyle: 'toolbarBackgroundStyle' } } else {})
    + (if std.objectHas(source, 'preeditStyle') && std.objectHas(source, 'toolbarBackgroundStyle') then { preeditStyle: source.preeditStyle { backgroundStyle: 'toolbarBackgroundStyle' } } else {})
    + { keyboardBackgroundStyle: source.keyboardBackgroundStyle {
          buttonStyleType: 'fileImage', contentMode: 'scaleToFill',
          normalColor: p.canvas, highlightColor: p.canvas,
          normalImage::: { file: 'color-liquid-field', image: 'field' },
          highlightImage::: { file: 'color-liquid-field', image: 'field' },
        } },
}
