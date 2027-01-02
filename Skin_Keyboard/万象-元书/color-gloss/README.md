# color-gloss

只有一个正式目录与显示名color-gloss，采用成员选定的参考配色。浅色#D0D3DA实底/白字，深色#171719底/#F9FDFE白字。深浅两套键帽采用连续曲率大圆角、绕角厚边和羽化高光；正常键面中心RGB保持上一版。主标签bold；布局、动作、字号、位置、通知、触摸与动画继承WanxiangSkin。

导入前请先删除设备上的同名旧皮肤color-gloss，以及之前试用的color-gloss-a、color-gloss-b、color-gloss-c，再导入正式包。普通包和-src包同名，只选一种。

发布只有color-gloss_<tag>.cskin（预编译）与color-gloss-src_<tag>.cskin（源码）两个资产。不存在配色档位参数或选择开关。

demo.png是真机截图合成的预览图，左半深色、右半浅色；作为源文件提交，两种包均逐字节复制。`--previews`仍按实际YAML布局和资源输出本地近似预览，供检查和对照使用。

```sh
python3 tools/skin-check/check_color_gloss.py ../gloss-check
python3 Skin_Keyboard/万象-元书/color-gloss/assemble.py ../formal/color-gloss --mode prerendered --version v-final4 --package ../color-gloss_v-final4.cskin
python3 -m unittest discover -s tools/skin-check -p 'test_color_gloss*.py' -v
```

输出在仓库外的新目录。依赖tools/skin-check/requirements.txt、zip、预览用DejaVu字体；生成器不读取参考图或外部素材。参数集中在design.json，图片预先生成，旧schema运行时不绘制实时反射。

117×132px三倍切片对应39×44pt普通字母格；竖屏保护边距top52/bottom60/left44/right44，横屏条目复用相同PNG矩形，top48/bottom54合计34pt，低于实际功能行34.85pt。alpha拉伸带和四角字节断言保留。轮廓4倍超采样，渐变仅在固定角区加入确定性±1抖动，横纵拉伸带沿拉伸方向RGB差严格为0。普通键为独立scaleAspectFit前景图片层的大圆凹面，先画凹面再画原文字，约7px羽化，功能/宽键为平滑横向光带；顶部亮边向侧边淡出，深色柔光集中下方并恢复约3px近黑接地阴影，浅色投影偏移2.5px、模糊4.5px。按下态下移2.6px，约3px厚边，保持色相并加深约9%。柔光不越过背景bounds。

浅色与深色主标签/图标均按成员接受的外观只报告；候选文字/注释/序号两主题≥4.5:1，小角标另报。保守完整em框包含字号、center、targetScale、通知文本和抗锯齿余量；同时检查真实合成像素的最暗/最亮端点，不改成字形掩码。不为主标签对比度改变键面颜色、布局或字号。

背景RGB取自WanxiangSkin/jsonnet/design/appearance.libsonnet的D0D3DA03令牌，按已确认要求使用不透明实色。它是静态系统风格近似，不是动态UIKit色。工具栏、候选和预编辑保持黑色；长按气泡文字#2E2E2E，符号选中态白字，选中白底，阴影#797B7E，外部柔光为很淡中性投影。

本地preview按实际YAML布局、bounds、间距、字号和位置合成，独立于包内真机demo。字体/SF图标与iOS有差异；极窄键、长通知是否越出键帽、浅深切换、横屏/Split、系统底色匹配和新客户端迁移仍待真机验证。本次仅替换预览图，深浅两套键帽资源、文字、字号、布局与v-final3保持一致。YAML包含凹面图片层及其前景引用，检查器验证普通/大写/通知态的顺序并恢复引用后比较全部非外观数据。检查器从生成像素量取圆角、厚边绕角、凹面羽化和宽键二阶差分，并以负例防止回退。输出label-overflows.json列出保守em框越出不透明键帽的配置、键、文字、字号和四边像素；仅报告，不调整布局/字号。

能力依据：官方[v1 styles](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/styles/)、[v1 structure](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/structure/)。静态凹面反光、图片points缩放与本地em模型仍有设备验证边界。

真机尺寸记录：成员在final2浅色靠右模式认可整体观感，字母可见约90×129px、格距104×149px；本地检查同时覆盖可见尺寸和104×149完整格，以及132×149、200×149、420×149。v-final3的全宽模式深色与浅色正常态真机截图已确认凹面正常显示、保持正圆、位于白字下方；按下态、横屏、Split仍待真机验证。
