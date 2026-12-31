// Named targets keep the source layout, actions and notification conditions intact.
local original = import './color-rime-overlay.libsonnet';
local palettes = import './color-palette.json';
local targets = import './color-targets.json';
local name = import './glass-name.json';
local face(m) = {
  buttonStyleType: 'fileImage',
  contentMode: 'scaleToFill',
  normalImage: { file: 'color-glass-caps', image: 'm' + m + '_normal' },
  highlightImage: { file: 'color-glass-caps', image: 'm' + m + '_pressed' },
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
    + { [s]: colored[s] + face(if std.member(['systemButtonBackgroundStyle', 'enterButtonBlueBackgroundStyle'], s) then 7 else 4)
        for s in t.backgrounds }
    + { ['colorRime_' + key + '_' + s]: colored['colorRime_' + key + '_' + s] + face(t.keys[key].m)
        for key in std.objectFields(t.keys) for s in t.keys[key].allBackgrounds }
    + { [s]: colored[s] { normalColor: p.ink, highlightColor: p.ink } for s in t.foregrounds + t.ink }
    + { [s]: colored[s] + { [field]:
          if std.member(['backgroundColor', 'normalColor', 'highlightColor'], field)
             && !(std.objectHas(colored[s], 'buttonStyleType') && std.member(['text', 'systemImage', 'assetImage', 'fileImage'], colored[s].buttonStyleType)) then p.canvas
          else if field == 'preferredBackgroundColor' then p.candidate.selected
          else if field == 'highlightBackgroundColor' then p.candidate.pressed
          else p.ink
        for field in t.directColors[s] }
        for s in std.objectFields(t.directColors) },
}
