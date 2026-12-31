# color-glass

两款独立旧 schema 正式皮肤，布局和动作来自 WanxiangSkin。按列着色的 `tinted` 与无彩色的 `neutral` 共用本目录的一份源码。成员看过第一轮对照后决定两个都保留；正式包沿用对照包的目录和显示名，外观保持一致。

| 皮肤目录和显示名 | 普通发布资产 | 源码发布资产 |
|---|---|---|
| color-glass-tinted（彩色） | `color-glass-tinted_<tag>.cskin` | `color-glass-tinted-src_<tag>.cskin` |
| color-glass-neutral（中性） | `color-glass-neutral_<tag>.cskin` | `color-glass-neutral-src_<tag>.cskin` |

不发布名为 `color-glass` 的包。两个正式皮肤可并存；同一皮肤的普通包与源码包目录和显示名相同，只选一种导入。

原创生成的半透明九宫格键帽包含三段柔和渐变、顶部高光、细亮边、底沿和微投影。按下态换成不同明度的静态图片，没有动画。文字、图标、手势和通知仍由源皮肤绘制与响应。两个主题使用固定中性底色；不依赖动态背景、实时模糊或折射。

```sh
python3 Skin_Keyboard/万象-元书/color-glass/assemble.py ../glass-tinted/color-glass-tinted \
  --profile tinted --mode prerendered --version vX --package ../color-glass-tinted_vX.cskin
python3 Skin_Keyboard/万象-元书/color-glass/assemble.py ../glass-neutral/color-glass-neutral \
  --profile neutral --mode prerendered --version vX --package ../color-glass-neutral_vX.cskin
python3 tools/skin-check/check_color_glass.py ../glass-check
python3 -m unittest discover -s tools/skin-check -p 'test_color_glass*.py' -v
```

输出必须在仓库外且不存在。需要 requirements.txt 中的依赖及 zip。组装树和图片不入库；zip -r 含目录条目，校验资源、命名、CRC、来源文件与 import。图片确定性可复现，ZIP 时间戳不是可复现保证。

组装支持 `--mode source|prerendered`，默认 source。正式发布普通包使用 `--mode prerendered`，直接包含 32 份 YAML、资源及预览，无 jsonnet/；`-src` 包保留源码。跟随 main 的同源预编译工具，检查器独立渲染后逐字节比较所有预编译 payload。

构建源码包时改为 `--mode source`，输出目录仍用对应皮肤名，资产文件名加 `-src`。
可在源码组装时用 `--previews <仓库外新目录>` 导出示意图。发布流程显式组装两个档位、四个资产，纳入共用 Release 清单；仅本皮肤有变更时也保留构建日期和对比基准，无变更时跳过。

检查所有 32 配置的动作、布局、通知和非外观字段；半透明键面按 source-over 合成到黑/白最不利背板后检查文字及图标 ≥3:1，候选文字/注释/序号 ≥4.5:1。图集检查覆盖整个可放字内区及实际九宫格缩放内区；亮边与透明投影不放字。示意图使用实际配置与图集，不是设备截图。

外观参考：[CobraKeyboardSkins](https://github.com/imfuxiao/CobraKeyboardSkins) 中石墨玻璃、暮紫玻璃的通透层次；仅参考外观，未复制 YAML、图片或音频。实现依据：[官方 v1 样式](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/styles/)（查询 2027-01-01）。

成员已认可两个方案并选择保留；未提供设备型号、系统版本或分场景记录。Unverified：本包旧 schema 的实际透明合成、iOS 26 宿主顶部圆角/候选栏、宽键九宫格与资源占用。导入前删除设备同名旧皮肤；浅色/深色、横屏/竖屏、中文/英文、数字/符号、靠右布局、候选筛选与按压仍需分场景真机记录。
