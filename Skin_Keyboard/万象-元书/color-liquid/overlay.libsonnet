// Merge only known visual nodes; all layout, state conditions and actions survive.
local original = import './color-rime-overlay.libsonnet';
local palettes = import './color-palette.json';
local targets = import './color-targets.json';
local name = import './liquid-name.json';
local face(band) = {
  buttonStyleType: 'fileImage',
  contentMode: 'scaleToFill',
  normalImage: { file: 'color-liquid-caps', image: 'b' + band + '_normal' },
  highlightImage: { file: 'color-liquid-caps', image: 'b' + band + '_pressed' },
  normalShadowColor:: null, highlightShadowColor:: null,
  normalLowerEdgeColor:: null, highlightLowerEdgeColor:: null,
  shadowOpacity:: null, shadowOffset:: null, shadowRadius:: null,
};
{
  config: original.config { name: name },
  apply(prefix, theme, orientation, base)::
    local colored = original.apply(prefix, theme, orientation, base);
    local t = targets[prefix + '_' + orientation];
    local p = palettes[theme];
    colored
    + { [s]: colored[s] + face(1) for s in t.backgrounds }
    + { ['colorRime_' + key + '_' + s]: colored['colorRime_' + key + '_' + s] + face(if t.keys[key].m < 3 then 0 else if t.keys[key].m > 5 then 2 else 1)
        for key in std.objectFields(t.keys) for s in t.keys[key].allBackgrounds }
    + { [s]: colored[s] { normalColor: p.ink, highlightColor: p.ink } for s in t.foregrounds + t.ink }
    + { [s]: colored[s] + { [field]:
          if std.member(['backgroundColor', 'normalColor', 'highlightColor'], field)
             && !(std.objectHas(colored[s], 'buttonStyleType') && std.member(['text', 'systemImage', 'assetImage', 'fileImage'], colored[s].buttonStyleType)) then p.canvas
          else if field == 'preferredBackgroundColor' then p.candidate.selected
          else if field == 'highlightBackgroundColor' then p.candidate.pressed
          else p.ink
        for field in t.directColors[s] } for s in std.objectFields(t.directColors) }
    + (if std.objectHas(colored, 'toolbarStyle') && std.objectHas(colored, 'toolbarBackgroundStyle') then { toolbarStyle: colored.toolbarStyle { backgroundStyle: 'toolbarBackgroundStyle' } } else {})
    + (if std.objectHas(colored, 'preeditStyle') && std.objectHas(colored, 'toolbarBackgroundStyle') then { preeditStyle: colored.preeditStyle { backgroundStyle: 'toolbarBackgroundStyle' } } else {})
    + { keyboardBackgroundStyle: colored.keyboardBackgroundStyle {
          buttonStyleType: 'fileImage', contentMode: 'scaleToFill',
          normalImage::: { file: 'color-liquid-field', image: 'field' },
          highlightImage::: { file: 'color-liquid-field', image: 'field' },
        } },
}
