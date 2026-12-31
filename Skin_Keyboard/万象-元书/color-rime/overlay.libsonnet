// The original overlay always runs first. Only named visual targets are merged here.
local original = import './wanxiang-overlay.libsonnet';
local palettes = import './color-palette.json';
local targets = import './color-targets.json';
local variant = import './color-variant.json';
local bgName(key, style) = 'colorRime_' + key + '_' + style;
local face(p, i) = if variant == 'p1' then {
  normalColor: p.keys[i].normal[0],
  highlightColor: p.keys[i].highlight[0],
} else {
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
  local keys = std.objectFields(t.keys);
  local notifications(key) = if std.objectHas(base[key], 'notification') then base[key].notification else [];
  local notificationName(key, n) = if std.member(t.sharedNotifications, n) then bgName(key, n) else n;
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
  + { [n]:
      local foreground = std.member(['cn2enButtonForegroundStyle', 'en2cnButtonForegroundStyle', 'toolbarButtonswitchKeyboardForegroundStyle'], n);
      base[n] + { [field]:
      if foreground then
        if n == 'toolbarButtonswitchKeyboardForegroundStyle' then p.ink else '#FFFFFF'
      else if field == 'preferredBackgroundColor' then p.candidate.selected
      else if field == 'highlightBackgroundColor' then p.candidate.pressed
      else if std.member(['preferredTextColor', 'preferredCommentColor', 'preferredIndexColor'], field) then '#FFFFFF'
      else if std.member(['backgroundColor', 'normalColor', 'highlightColor'], field) then p.canvas
      else if field == 'separatorColor' then p.ink
      else p.candidate.text
    for field in t.directColors[n] } for n in std.objectFields(t.directColors) }
  + { [key]: base[key] { backgroundStyle: refs(key, base[key].backgroundStyle) }
      + (if std.length([n for n in t.keys[key].notifications if std.member(t.sharedNotifications, n)]) > 0 then {
          notification: [if std.member(t.keys[key].notifications, n) then notificationName(key, n) else n for n in notifications(key)],
        } else {})
      for key in keys }
  + { [bgName(key, style)]: base[style] + face(p, t.keys[key].m)
      for key in keys for style in t.keys[key].allBackgrounds }
  // Clone shared notifications; keep names for notifications with a single owner.
  + { [notificationName(key, n)]:
        local node = base[n];
        node { backgroundStyle: refs(key, node.backgroundStyle) }
      for key in keys for n in t.keys[key].notifications };
{
  config: original.config { name: 'color-rime' },
  apply(prefix, theme, orientation, base)::
    local originalBase = original.apply(prefix, theme, orientation, base);
    if variant == 'p0' then originalBase
    else applyColors(prefix, theme, orientation, originalBase),
}
