// The palette overlay runs first; only its known background styles are merged.
local original = import './color-rime-overlay.libsonnet';
local palettes = import './color-palette.json';
local targets = import './color-targets.json';
local profile = import './box-profile.json';
local name = import './box-name.json';
local face(p, m, theme) = if profile == 'A' then {
  normalColor: [p.keys[m].normal[1], p.keys[m].normal[0], p.keys[m].normal[1], p.keys[m].edge, p.keys[m].edge],
  highlightColor: [p.keys[m].highlight[0], p.keys[m].highlight[1], p.keys[m].highlight[0], p.keys[m].edge, p.keys[m].edge],
  colorLocation: [0, 0.06, 0.82, 0.86, 1],
  shadowOpacity: if theme == 'dark' then 0.42 else 0.28,
  shadowRadius: 3,
  shadowOffset: { x: 0, y: 3 },
  normalShadowColor: p.keys[m].edge,
  highlightShadowColor: '#00000000',
} else {
  buttonStyleType: 'fileImage',
  contentMode: 'scaleToFill',
  normalImage: { file: 'color-box-caps', image: 'm' + m + '_normal' },
  highlightImage: { file: 'color-box-caps', image: 'm' + m + '_pressed' },
  // Keep the inherited colors as a fallback and for the shared color checks.
  normalShadowColor:: null,
  highlightShadowColor:: null,
  normalLowerEdgeColor:: null,
  highlightLowerEdgeColor:: null,
  shadowOpacity:: null,
  shadowOffset:: null,
  shadowRadius:: null,
};
{
  config: original.config { name: name },
  apply(prefix, theme, orientation, base)::
    local colored = original.apply(prefix, theme, orientation, base);
    local t = targets[prefix + '_' + orientation];
    local p = palettes[theme];
    colored
    + { [s]: colored[s] + face(p, if std.member(['systemButtonBackgroundStyle', 'enterButtonBlueBackgroundStyle'], s) then 7 else 4, theme)
        for s in t.backgrounds }
    + { ['colorRime_' + key + '_' + s]: colored['colorRime_' + key + '_' + s] + face(p, t.keys[key].m, theme)
        for key in std.objectFields(t.keys) for s in t.keys[key].allBackgrounds },
}
