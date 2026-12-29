// The original overlay always runs first. Only named visual targets are merged here.
local original = import './wanxiang-overlay.libsonnet';
local palettes = import './color-palette.json';
local targets = import './color-targets.json';
local bgName(key, style) = 'colorRime_' + key + '_' + style;
local face(p, i) = {
  normalColor: p.keys[i].normal,
  highlightColor: p.keys[i].highlight,
  colorLocation: [0, 1],
  colorStartPoint: { x: 0.5, y: 0 },
  colorEndPoint: { x: 0.5, y: 1 },
  colorGradientType: 'axial',
  normalLowerEdgeColor: p.keys[i].edge,
  highlightLowerEdgeColor: p.keys[i].edge,
  normalShadowColor: p.keys[i].edge,
  highlightShadowColor: p.keys[i].edge,
  shadowOpacity: 0.25,
  shadowRadius: 2,
  shadowOffset: { x: 0, y: 2 },
};
local recolor(p, c) = { normalColor: c, highlightColor: c };
local applyColors(prefix, theme, orientation, base) =
  local p = palettes[theme];
  local t = targets[prefix + '_' + orientation];
  local refs(key, old) =
    if std.isString(old) then bgName(key, old)
    else [c { styleName: bgName(key, c.styleName) } for c in old];
  base
  + { [n]: base[n] + face(p, if std.member(['systemButtonBackgroundStyle', 'enterButtonBlueBackgroundStyle'], n) then 7 else 4) for n in t.backgrounds }
  + { [n]: base[n] + recolor(p, '#FFFFFF') for n in t.foregrounds }
  + { [n]: base[n] + recolor(p, p.ink) for n in t.ink }
  + { [n]: base[n] + {
      normalColor: p.canvas, highlightColor: p.canvas,
      normalImage:: null, highlightImage:: null,
      buttonStyleType: 'geometry',
    } for n in t.canvas }
  + { [n]: base[n] + { [field]:
      if std.member(['preferredBackgroundColor', 'highlightBackgroundColor'], field) then p.keys[4].normal[0]
      else if std.member(['backgroundColor', 'normalColor', 'highlightColor'], field) then p.canvas
      else p.ink
    for field in t.directColors[n] } for n in std.objectFields(t.directColors) }
  + { [key]: base[key] { backgroundStyle: refs(key, base[key].backgroundStyle) } for key in std.objectFields(t.keys) }
  + { [bgName(key, style)]: base[style] + face(p, t.keys[key].m)
      for key in std.objectFields(t.keys) for style in t.keys[key].backgrounds }
  // Notifications may restore a background after the initial render.
  + (if std.objectHas(t.keys, 'shiftButton') && std.member(t.foregrounds, 'shiftButtonPreeditForegroundStyle') then {
      shiftButtonPreeditNotification+: { backgroundStyle: bgName('shiftButton', 'systemButtonBackgroundStyle') },
    } else {});
{
  config: original.config { name: 'color-rime' },
  apply(prefix, theme, orientation, base)::
    applyColors(prefix, theme, orientation, original.apply(prefix, theme, orientation, base)),
}
