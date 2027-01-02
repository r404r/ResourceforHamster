// Merge only named visual targets after the original layout/action overlay.
local original = import './wanxiang-overlay.libsonnet';
local palettes = import './color-palette.json';
local targets = import './color-targets.json';
local name = 'color-mono-' + palettes.profile;
local bgName(key, style) = 'colorRime_' + key + '_' + style;
local band(key, m) = if std.member(['spaceButton', 'spaceFirstButton', 'spaceSecondButton'], key) then 9
                     else if std.length(key) == 7 && std.substr(key, 1, 6) == 'Button' then m else 8;
local kind(key) = if std.length(key) == 7 && std.substr(key, 1, 6) == 'Button' then 'round' else 'wide';
local bowlName(b) = 'colorRime_glossBowl_' + b;
local foregroundFields = ['foregroundStyle', 'uppercasedStateForegroundStyle', 'capsLockedStateForegroundStyle'];
local bowlForeground(node, key, b) = if kind(key) != 'round' then {} else {
  [field]: [bowlName(b)] + (if std.isString(node[field]) then [node[field]] else node[field])
  for field in foregroundFields if std.objectHas(node, field)
};
local face(band, kind, suffix) = {
  insets: palettes.dark.background_insets,
  buttonStyleType: 'fileImage',
  contentMode: 'scaleToFill',
  normalImage::: { file: 'color-gloss-caps', image: 'b' + band + '_' + kind + '_normal' + suffix },
  highlightImage::: { file: 'color-gloss-caps', image: 'b' + band + '_' + kind + '_pressed' + suffix },
  normalShadowColor:: null, highlightShadowColor:: null,
  normalLowerEdgeColor:: null, highlightLowerEdgeColor:: null,
  shadowOpacity:: null, shadowOffset:: null, shadowRadius:: null,
  normalColor:: null, highlightColor:: null, colorLocation:: null,
  colorStartPoint:: null, colorEndPoint:: null, colorGradientType:: null,
};
{
  config: original.config { name: name },
  apply(prefix, theme, orientation, base)::
    local source = original.apply(prefix, theme, orientation, base);
    local t = targets[prefix + '_' + orientation];
    local p = palettes[theme];
    local bolds = p.bold_groups[p.bold_index[prefix + '_' + orientation]];
    local keys = std.objectFields(t.keys);
    local suffix = if orientation == 'landscape' then '_landscape' else '';
    local light = theme == 'light';
    local chromeInk = if light then p.chrome_ink else p.ink;
    local foregrounds = if light then p.foreground_sets[prefix + '_' + orientation] else [];
    local notificationName(key, n) = if std.member(t.sharedNotifications, n) then bgName(key, n) else n;
    local refs(key, old) = if std.isString(old) then bgName(key, old)
                          else [c { styleName: bgName(key, c.styleName) } for c in old];
    source
    + { [bowlName(b)]: {
          buttonStyleType: 'fileImage', contentMode: 'scaleAspectFit',
          insets: p.bowl.insets, center: p.bowl.center,
          normalImage: { file: 'color-gloss-bowls', image: 'b' + b + '_normal' },
          highlightImage: { file: 'color-gloss-bowls', image: 'b' + b + '_pressed' },
        } for b in std.set([band(key, t.keys[key].m) for key in keys if kind(key) == 'round']) }
    + { [s]: if std.length(std.findSubstr('Hint', s)) > 0 then source[s] { normalColor: p.candidate.selected, highlightColor: p.candidate.pressed } else source[s] + face(8, 'wide', suffix) for s in t.backgrounds }
    + { [bgName(key, s)]: source[s] + face(band(key, t.keys[key].m), kind(key), suffix)
        for key in keys for s in t.keys[key].allBackgrounds }
    + { [key]: source[key] { backgroundStyle: refs(key, source[key].backgroundStyle) }
        + bowlForeground(source[key], key, band(key, t.keys[key].m))
        + (if std.length([n for n in t.keys[key].notifications if std.member(t.sharedNotifications, n)]) > 0 then {
            notification: [if std.member(t.keys[key].notifications, n) then notificationName(key, n) else n for n in source[key].notification],
          } else {}) for key in keys }
    + { [notificationName(key, n)]: source[n] { backgroundStyle: refs(key, source[n].backgroundStyle) }
        + bowlForeground(source[n], key, band(key, t.keys[key].m))
        for key in keys for n in t.keys[key].notifications }
    + (if light then { [s]: source[s] + group.patch for group in foregrounds for s in group.names }
       else { [s]: source[s] { normalColor: p.ink, highlightColor: p.ink } for s in t.foregrounds + t.ink }
         + { [s]: source[s] { normalColor: p.ink, highlightColor: p.ink, fontWeight: 'bold' } for s in bolds })
    + (if light && std.objectHas(source, 'preeditForegroundStyle') then { preeditForegroundStyle+: { normalColor: chromeInk, highlightColor: chromeInk } } else {})
    + { [s]: source[s] {
          buttonStyleType: 'geometry', normalColor: p.canvas, highlightColor: p.canvas,
          normalImage:: null, highlightImage:: null,
        } for s in t.canvas }
    + { [s]: source[s] + { [field]:
          if std.member(['backgroundColor', 'normalColor', 'highlightColor'], field)
             && !(std.objectHas(source[s], 'buttonStyleType') && std.member(['text', 'systemImage', 'assetImage', 'fileImage'], source[s].buttonStyleType)) then p.canvas
          else if field == 'preferredBackgroundColor' then p.candidate.selected
          else if field == 'highlightBackgroundColor' then p.candidate.pressed
          else if light && s != 'cn2enButtonForegroundStyle' && s != 'en2cnButtonForegroundStyle' then chromeInk else p.ink
        for field in t.directColors[s] } for s in std.objectFields(t.directColors) }
    + (if std.objectHas(source, 'toolbarStyle') && std.objectHas(source, 'toolbarBackgroundStyle') then { toolbarStyle: source.toolbarStyle { backgroundStyle: 'toolbarBackgroundStyle' } } else {})
    + (if std.objectHas(source, 'preeditStyle') && std.objectHas(source, 'toolbarBackgroundStyle') then { preeditStyle: source.preeditStyle { backgroundStyle: 'toolbarBackgroundStyle' } } else {})
    + { keyboardBackgroundStyle: source.keyboardBackgroundStyle {
          buttonStyleType: 'fileImage', contentMode: 'scaleToFill',
          normalColor: p.canvas, highlightColor: p.canvas,
          normalImage::: { file: 'color-gloss-field', image: 'field' },
          highlightImage::: { file: 'color-gloss-field', image: 'field' },
        } },
}
