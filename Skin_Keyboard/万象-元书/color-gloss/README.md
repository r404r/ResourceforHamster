# color-gloss

独立旧 schema 皮肤；不透明彩色键帽与近黑背景，深浅外观共用一套深色资源。布局、动作、滑动、长按、通知、动画和触摸几何继承 WanxiangSkin。

| 档位 | 目录与显示名 | 配色 / 光泽 |
|---|---|---|
| A（默认） | color-gloss-a | 青、蓝、紫、粉；功能蓝、空格粉紫 |
| B | color-gloss-b | color-rime 深色按列色相；同样的亮面效果 |
| C | color-gloss-c | A 色相；圆形反光 2.2 倍、柔光 1.8 倍 |

正式目录名和显示名为 color-gloss，预编译资产 color-gloss_<version>.cskin，源码资产 color-gloss-src_<version>.cskin；默认 A 供首轮发布入口验证，最终选型待真机反馈。三种对照包互不覆盖。不应同时导入同名普通包与 -src 包。

```sh
python3 Skin_Keyboard/万象-元书/color-gloss/assemble.py ../gloss/color-gloss --mode prerendered --version trial-1 --package ../color-gloss.cskin
python3 Skin_Keyboard/万象-元书/color-gloss/assemble.py ../gloss-a/color-gloss-a --profile a --previews ../gloss-previews --package ../color-gloss-a-src.cskin
python3 tools/skin-check/check_color_gloss.py ../gloss-check
python3 -m unittest discover -s tools/skin-check -p test_color_gloss.py -v
python3 tools/skin-check/check_gloss_regression.py ../gloss-regression --ref origin/main
```

输出须为仓库外的新目录；依赖 tools/skin-check/requirements.txt 和 zip。运行检查器会生成 A/B/C 的预编译和源码包及合成预览，并记录 metrics.json。ZIP 使用 zip -r，第一项根目录，检查目录/显示名、所有父目录、CRC、import、上游源码和确定性生成资源；预编译与独立源码渲染全部 payload 字节一致。

参数集中在 design.json：配色、渐变、轮廓、厚边、按下位移/深度、亮线、反光、柔光、九宫格和资源预算。脚本不读取参考图像素，也不依赖外部图像。保留全部字体、字号、字重与上下划角标位置，仅改为白色；不宣称复刻参考字体。

四边保护区为 top/bottom 18、left/right 14；轮廓半径 8，反光圆心 (8,10)、半径 5。normal / pressed 的四个圆角和反光完整留在保护区内，逐列/逐行验证拉伸带 alpha 与中心列/行完全一致。34×48 窄键及 220×48 空格键的四角保护区字节不变，30px 检查下限也大于 28px 水平保护边距总和。极窄/矮键尺寸小于保护边距总和时，预览采用整图缩放回退；设备具体压缩方式 Unverified。柔光烘焙在图片轮廓外的透明留白内，再受原背景样式 insets 约束；没有扩大 bounds 或触摸区域。按下图颜色加深、面下移、厚边变薄，保留原动画引用。

对比度检查使用真实 PNG（含所有边缘、角、反光、按下态和多尺寸九宫格插值）source-over 实际深底后，计算保守 RGB 区间；覆盖配置发出的前景/背景及大小写、滑动、通知状态，键/图标 ≥3:1，候选文字/注释/序号 ≥4.5:1。资源预算仅是本皮肤预算。

预览读取真实布局/宽度并合成发出的图片，文字为示意；不模拟系统字体、全部角标、真实动画、iOS 圆角或全部屏幕尺寸，不是设备截图。

已做到：不透明纵向渐变、亮边、厚边、按下态、列色、深底。近似：超椭圆连续曲率、静态凹面反光、留白柔光。做不到/不提供：实时反射、越界柔光保证、参考图的布局/字体。官方 v1 fileImage 文档：https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/styles/ ；资源保护边距的当前文档：https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v2/reference/ （旧 keys-reference/ 入口跳转至此，查询 2027-01-01）。这是 v2 的 FACT；迁用于 v1 是基于既有图片包与本地重采样验证的 INFERENCE，设备端仍待验证。未找到越界绘制保证，标 Unverified。旧包在新版客户端可能自动迁移，实际光泽、窄键和横屏/分体效果待真机验证。
