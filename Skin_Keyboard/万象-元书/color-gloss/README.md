# color-gloss

只有一个正式目录与显示名color-gloss，采用成员选定的参考配色。浅色#D0D3DA实底/黑字，深色#171719底/#F9FDFE白字。正常键面中部与光泽参数保持，浅色按下态和厚边仅作必要增亮，alpha不变。主标签bold；布局、动作、字号、位置、通知、触摸与动画继承WanxiangSkin。

导入前请先删除设备上的同名旧皮肤color-gloss，以及之前试用的color-gloss-a、color-gloss-b、color-gloss-c，再导入正式包。普通包和-src包同名，只选一种。

发布只有color-gloss_<tag>.cskin（预编译）与color-gloss-src_<tag>.cskin（源码）两个资产。不存在配色档位参数或选择开关。

```sh
python3 tools/skin-check/check_color_gloss.py ../gloss-check
python3 Skin_Keyboard/万象-元书/color-gloss/assemble.py ../formal/color-gloss --mode prerendered --version v-final --package ../color-gloss_v-final.cskin
python3 tools/skin-check/check_gloss_payload.py ../color-gloss-a-r3.cskin ../color-gloss_v-final.cskin
python3 -m unittest discover -s tools/skin-check -p 'test_color_gloss*.py' -v
```

输出在仓库外的新目录。依赖tools/skin-check/requirements.txt、zip、预览用DejaVu字体；生成器不读取参考图或外部素材。参数集中在design.json，图片预先生成，旧schema运行时不绘制实时反射。

117×132px三倍切片对应39×44pt普通字母格；竖屏保护边距top52/bottom60/left44/right44，横屏条目复用相同PNG矩形，top48/bottom54合计34pt，低于实际功能行34.85pt。原alpha拉伸带和四角字节断言保留。普通键为大圆反光，功能/宽键为独立横向光带，柔光不越过背景bounds。

浅色主标签与图标严格≥3:1，深色主标签按成员接受的外观只报告；候选文字/注释/序号两主题≥4.5:1，小角标另报。保守完整em框包含字号、center、targetScale、通知文本和抗锯齿余量；同时检查真实合成像素的最暗/最亮端点，不改成字形掩码。浅色离线3.6余量只用于覆盖重采样暗色过冲，实际阈值仍是3:1；明亮像素和每像素alpha保持。

背景RGB取自WanxiangSkin/jsonnet/design/appearance.libsonnet的D0D3DA03令牌，按已确认要求使用不透明实色。它是静态系统风格近似，不是动态UIKit色。工具栏、候选、预编辑与气泡文字统一黑色，选中白底，阴影#797B7E，外部柔光为很淡中性投影。

preview/demo按实际YAML布局、bounds、间距、字号和位置合成。字体/SF图标与iOS有差异；极窄键、长通知是否越出键帽、浅深切换、横屏/Split、系统底色匹配和新客户端迁移仍待真机验证。正式包通过payload比较器保证除config显示名、version.txt、README外，与选定试用包逐字节一致。

能力依据：官方[v1 styles](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/styles/)、[v1 structure](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/structure/)。静态凹面反光、图片points缩放与本地em模型仍有设备验证边界。
