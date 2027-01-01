# color-gloss

独立旧 schema 皮肤；布局、动作、通知、触摸区域与动画继承 WanxiangSkin。深色保留 `#171719`，浅色采用万象浅色令牌 RGB `#D0D3DA`。第三轮按已确认方案使用浅色黑字、深色白字。第二轮按参考配色重建亮面键帽，主标签浅色 `#000000`、深色 `#F9FDFE` / bold；字号、位置、上下划角标位置与字重不变。

| 档位 | 目录与显示名 | 配色和对比度 |
|---|---|---|
| A（默认） | color-gloss-a | 忠实参考配色；报告文字对比度，不为达标压暗 |
| B | color-gloss-b | A 配色；只将主标签 / 图标覆盖区域不足 3:1 的色带加深 |
| C | color-gloss-c | color-rime 色相，A 的亮度层次和光泽；同样保底 3:1 |

正式名 color-gloss；发布入口仍只新增 color-gloss 与 color-gloss-src 两资产，默认 A，最终选择待真机反馈。同名普通包与源码包只选一种。

```sh
python3 tools/skin-check/check_color_gloss.py ../gloss-check
python3 -m unittest discover -s tools/skin-check -p test_color_gloss.py -v
python3 tools/skin-check/check_gloss_regression.py ../gloss-regression --ref origin/main
python3 Skin_Keyboard/万象-元书/color-gloss/assemble.py ../gloss/color-gloss --mode prerendered --version trial-2 --package ../color-gloss.cskin
python3 Skin_Keyboard/万象-元书/color-gloss/compare_reference.py --reference ../reference.png --skin ../gloss-check/a/color-gloss-a --preview ../gloss-check/previews/color-gloss-a-dark.png --output ../gloss-comparison
```

输出须在仓库外的新目录；依赖 tools/skin-check/requirements.txt、zip 和本地预览用 DejaVu 字体。生成器本身不依赖字体文件，不读取参考图或外部素材。比较工具只在左侧显示单独提供的参考图，不参与生成或打包；参考图及比较产物不入库。

参数集中在 design.json。117×132px 的原生三倍像素切片对应 39×44pt 的普通字母格；图片保护边距按像素记录，竖屏顶部 52、底部 60、左右 44；横屏条目复用同一像素 rect，改为顶部48、底部54（合计34pt），小于实际功能行34.85pt。轮廓/落地阴影/柔光的 alpha 曲线完整处于保护区，逐列/行检查拉伸带，90×120px 窄图和 660×144px 宽图的四角字节不变。小于保护边距和的尺寸在本地预览中整图等比采样到目标框；设备压缩规则仍待真机验证。

普通字母用居中的大圆形反光，所有功能键、空格、集合键采用独立 wide 图片，内含横向光带；没有把圆反光拉成长椭圆来模拟宽键。圆图在超出设计字母宽度的屏幕/分体情况下仍可能变形，标 Unverified。提示气泡保留 geometry 并使用深色底，保证较大的提示字也清楚。没有增加触摸区域或越界绘制；柔光限制在图片与背景 bounds 内。

对比度使用实际 PNG source-over 实际底色。检查根据完整 em 高度、1.1em 保守字宽（窄标点 0.55em；SF 图标覆盖 1.6×1.2em）、原 center、图标 targetScale（缩小图标仍保守覆盖原 em）、2px 抗锯齿余量、通知文本（含 `[a]`）取样，覆盖普通 / 按下和七组宽高插值；逐像素计算，避免把不同像素的 RGB 极值拼成不存在的颜色。主标签加粗采用按配置分组的精确名单覆盖，避免运行时逐样式判断；检查器仍逐配置核对字号、位置和加粗范围。B/C 的调暗因子由原配置的主标签模型计算，按下图使用同一因子，避免按下反而变亮。模型保存在 design.json，可由当前 YAML 独立复核；配置变化后检查器仍按新配置重新计算，不以模型作为验收结果。

A 只报告；B/C 的主标签/图标≥3:1，候选文字/注释/序号 ≥4.5:1。小角标独立报告，不宣称它们达 3:1；未能关联的样式按全部键帽像素保守报告。`key-contrast.json` 是逐标签/状态数据；metrics.json 是汇总和包 SHA256。字体 em 边界是保守模型，无法替代 iOS 字体栅格化与真机验证。

预览从渲染 YAML 读取 keyboardHeight、布局容器百分比、行数、Cell.width、bounds/alignment、前景字号和位置，以 390pt / 3x 合成。保留空格，不把第二行宽度归一化撑满；原生字母格 39×43.8pt。预览中的拉丁字体与 SF 图标近似不等于真机字形。比较图只统一键宽，不改变纵横比例：参考键帽高宽比 231/190，而原万象格子使本方案约为 108/103，二者高度仍有差异。

能力依据：
- 官方 [v1 styles](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/styles/)：fileImage、scaleToFill、text/systemImage 的 fontWeight。
- 官方 [v1 structure](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/structure/)：rect 与 insets 是像素保护区域。
- 官方旧仓 [图片处理说明](https://ihsiao.com/apps/hamster/docs/guides/keyboard_skins/)：像素/point 比较及建议三倍出图。将旧仓缩放行为用于元书 v1 仍为 INFERENCE；未找到越界绘制保证。

已做到：参考中部配色、纵向渐变、亮边、厚底、阴影、大圆 / 宽键光带、较淡柔光、按下态。近似：静态凹面反光、超椭圆和 em 范围。待真机验证：图片单位、窄键压缩、横屏、Split、新客户端迁移和最终外观选择。

第三轮浅色底取自 WanxiangSkin/jsonnet/design/appearance.libsonnet 的 D0D3DA03，仅使用 RGB 作不透明底；它是静态系统风格近似，不是动态系统色。候选/工具栏黑字、选中白底，浅色气泡深字；外部柔光改极淡中性投影，阴影 #797B7E，键面色与反光参数继承第二轮。默认检查在对比度失败时退出非零；--report-only-contrast仅供诊断，不用于发布。浅色黑字只对不足3.6:1的按下/厚边像素作最小同向增亮，alpha不改；正常键面中部与反光参数保持。检查同时取实际合成像素的最暗与最亮端点，不能把黑字误用到只取最亮背景的模型中。3.6的离线余量用于覆盖窄键重采样的暗色过冲，实际验收阈值仍为3:1。深色生成路径不变。
