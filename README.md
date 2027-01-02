# 介绍
fork 自 [BlackCCCat](https://github.com/BlackCCCat/ResourceforHamster)，定期合并上游。

# r404r 主要内容

## 概要
- 主要维护 **万象键盘皮肤**，发布包见 [release](https://github.com/r404r/ResourceforHamster/releases)。
  - v7 起基于上游 `WanxiangSkin`，个人定制集中在 `WanxiangSkin/jsonnet/overlay.libsonnet`（覆盖层，不改上游源码）。
  - v6 及以前为旧结构 `26键-万象-元书`，已于 v7.0.0.0 退役（历史见 tag `release/v6.0.1.0`）。
  - 另有七个基于万象键盘的 **color 系列配色皮肤**，介绍和预览见下方[color 系列配色皮肤](#color-系列配色皮肤)。
- 收集了其它来自网络的 **元书** 键盘皮肤，主要是自己使用，若有侵权请联系我。其它皮肤不作为主要维护对象。

## 元书键盘皮肤
- [万象键盘 r404r（WanxiangSkin + 覆盖层，v7）](Skin_Keyboard/万象-元书/WanxiangSkin)（主要维护）
- [color 系列配色皮肤（color-rime / color-box / color-glass-tinted / color-glass-neutral / color-liquid / color-gloss / color-mono）](#color-系列配色皮肤)
- [元书-仿仓默认](Skin_Keyboard/元书-仿仓默认)
- [元书-空山素影](Skin_Keyboard/元书-空山素影)
- [元书-送你一朵小红花](Skin_Keyboard/元书-送你一朵小红花-元书)

### color 系列配色皮肤

以下七个皮肤都基于万象键盘（`WanxiangSkin`），布局、动作和按键响应不变，只改外观。每个皮肤发布两个资产：预编译包 `<名>_<tag>.cskin`（直接导入）和源码包 `<名>-src_<tag>.cskin`（自包含 Jsonnet，修改选项后需在元书的皮肤开发者模式里编译）。同名的两个包只导入一种。`<tag>` 形如 `v7.2.1.3`，到 [Releases](https://github.com/r404r/ResourceforHamster/releases) 下载。

> **导入前请先在元书里删除设备上的同名旧皮肤**，否则导入后可能没有变化。

| **color-rime** | **color-box** |
|:--|:--|
| <img src="Skin_Keyboard/%E4%B8%87%E8%B1%A1-%E5%85%83%E4%B9%A6/assets/color-previews/color-rime.png" width="360" alt="color-rime"> | <img src="Skin_Keyboard/%E4%B8%87%E8%B1%A1-%E5%85%83%E4%B9%A6/assets/color-previews/color-box.png" width="360" alt="color-box"> |
| 月虹光谱配色：字母键从左向右青蓝、蓝、靛、紫、品红、玫红，键面白字；有浅色和深色。<br>资产：`color-rime_<tag>.cskin`、`color-rime-src_<tag>.cskin`<br>源码：[color-rime](Skin_Keyboard/万象-元书/color-rime)<br>预览：深色竖屏，渲染示意图 | 在 color-rime 配色上加立体键帽（默认图片键帽，带顶光、外裙边、底沿和投影，按下时内层下移）；有浅色和深色。<br>资产：`color-box_<tag>.cskin`、`color-box-src_<tag>.cskin`<br>源码：[color-box](Skin_Keyboard/万象-元书/color-box)<br>预览：深色竖屏，渲染示意图 |

| **color-glass-tinted** | **color-glass-neutral** |
|:--|:--|
| <img src="Skin_Keyboard/%E4%B8%87%E8%B1%A1-%E5%85%83%E4%B9%A6/assets/color-previews/color-glass-tinted.png" width="360" alt="color-glass-tinted"> | <img src="Skin_Keyboard/%E4%B8%87%E8%B1%A1-%E5%85%83%E4%B9%A6/assets/color-previews/color-glass-neutral.png" width="360" alt="color-glass-neutral"> |
| 静态半透明玻璃键帽，按列着色；有浅色和深色。与 neutral 共用 `color-glass` 一份源码（tinted 档）。<br>资产：`color-glass-tinted_<tag>.cskin`、`color-glass-tinted-src_<tag>.cskin`<br>源码：[color-glass](Skin_Keyboard/万象-元书/color-glass)<br>预览：深色，渲染示意图 | 同样的静态半透明玻璃键帽，无彩色；有浅色和深色。与 tinted 共用 `color-glass` 一份源码（neutral 档）。<br>资产：`color-glass-neutral_<tag>.cskin`、`color-glass-neutral-src_<tag>.cskin`<br>源码：[color-glass](Skin_Keyboard/万象-元书/color-glass)<br>预览：深色，渲染示意图 |

| **color-liquid** | **color-gloss** |
|:--|:--|
| <img src="Skin_Keyboard/%E4%B8%87%E8%B1%A1-%E5%85%83%E4%B9%A6/assets/color-previews/color-liquid.png" width="360" alt="color-liquid"> | <img src="Skin_Keyboard/%E4%B8%87%E8%B1%A1-%E5%85%83%E4%B9%A6/color-gloss/demo.png" width="360" alt="color-gloss"> |
| 静态液态玻璃近似：中性色场上的清透冷灰玻璃键帽；有浅色和深色。<br>资产：`color-liquid_<tag>.cskin`、`color-liquid-src_<tag>.cskin`<br>源码：[color-liquid](Skin_Keyboard/万象-元书/color-liquid)<br>预览：深色，渲染示意图（图内标注沿用历史名 `color-liquid-a`） | 不透明亮面彩色键帽：大圆角、厚边和羽化高光，主标签加粗；浅色为 `#D0D3DA` 底，深色为 `#171719` 底，均为白字。<br>资产：`color-gloss_<tag>.cskin`、`color-gloss-src_<tag>.cskin`<br>源码：[color-gloss](Skin_Keyboard/万象-元书/color-gloss)<br>预览：真机截图，左半深色、右半浅色 |

| **color-mono** |
|:---:|
| <img src="Skin_Keyboard/%E4%B8%87%E8%B1%A1-%E5%85%83%E4%B9%A6/color-mono/demo.png" width="360" alt="color-mono"> |
| 冷灰低光泽纯色键帽：沿用大圆角、厚边、正圆凹面与加粗主标签；浅色雾白键帽配深灰字，深色石墨键帽配白字。<br>资产：`color-mono_<tag>.cskin`、`color-mono-src_<tag>.cskin`<br>源码：[color-mono](Skin_Keyboard/万象-元书/color-mono)<br>预览：真机截图，左半深色、右半浅色 |

预览图取自对应预编译包内的 `demo.png`。color-gloss 和 color-mono 是真机截图；其余五张是按实际配置和图集渲染的示意图，不是设备截图。真机验证的范围有限，尚有不少场景（如横屏、按下反馈）待验证；各皮肤已验证和未验证的内容见其目录下的 `README.md`。

---

# 说明
1. 高度适配[万象拼音方案](https://github.com/amzxyz/rime_wanxiang)，推荐使用该方案
2. 建议使用全平台（包含iOS）[万象拼音方案下载更新](https://github.com/rimeinn/rime-wanxiang-update-tools)进行方案管理，iOS端也可以使用下面的**万象方案管理**，有可视化的界面操作
3. iOS输入法前端：
    - [仓输入法](https://apps.apple.com/us/app/%E4%BB%93%E8%BE%93%E5%85%A5%E6%B3%95/id6446617683)（该输入法的皮肤不再更新，因此不推荐使用）
    - [元书输入法](https://apps.apple.com/us/app/%E5%85%83%E4%B9%A6%E8%BE%93%E5%85%A5%E6%B3%95/id6744464701)（推荐）
4. iOS端[万象方案管理](https://github.com/BlackCCCat/Scripting-Scripts)，基于[Scripting](https://apps.apple.com/us/app/scripting/id6479691128)

# 目录
- ~~[自定义键盘配置](https://github.com/BlackCCCat/ResourceforHamster/tree/main/Custom_Keyboard)~~ 不推荐使用
- [皮肤配置](https://github.com/BlackCCCat/ResourceforHamster/tree/main/Skin_Keyboard/万象-元书)
- [键盘脚本](https://github.com/BlackCCCat/ResourceforHamster/tree/main/Keyboard_Script)
- [输入法方案自定义部分](https://github.com/BlackCCCat/ResourceforHamster/tree/main/Input_Method)

# 工具
- ~~[皮肤配置修改](https://github.com/BlackCCCat/ResourceforHamster/tree/main/Python_Tools) （仅适用于仓的皮肤修改）~~
- [万象皮肤（元书）皮肤修改skill](https://github.com/BlackCCCat/ResourceforHamster/tree/main/Skin_Keyboard/万象-元书/WanxiangSkin-modifier)：可用于支持skill的app中，通过ai进行皮肤的修改
  - 主要面向 `wanxiang` 目录，适合做 `Custom.libsonnet` 配置调整、toolbar 按钮修改、按键功能调整等功能


# 其他
- 仓皮肤未设置iPad皮肤，需要的可以自行设置
- 元书皮肤可以正常在iPad上使用
