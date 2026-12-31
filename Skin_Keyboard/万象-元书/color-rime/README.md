# color-rime

万象键盘的独立配色版本：沿用当前 `WanxiangSkin` 的布局、动作、手势、通知、资源和配置选项。字母键从左向右为青蓝、蓝、靛、紫、品红、玫红；Shift/123 用蓝侧，删除/回车用玫红侧，空格品红。深色底 `#18191D`，浅色底 `#EEF0F6`，键面白字。

本目录只存配色层、色值、已知样式名清单与组装脚本，不能直接导入。组装时复制同级 `WanxiangSkin`，保留原覆盖层为 `wanxiang-overlay.libsonnet`，包装层先运行原覆盖再叠配色；`main.jsonnet` 字节不变，所有 import 都在包内。

## 发布包选择

- `color-rime_<tag>.cskin`：预编译包，发布时用同一份源码运行 `tools/skin-check/render.py`，包含 `config.yaml` 和 light/dark 键盘 YAML、预览及资源，不带 `jsonnet/`。适合直接使用。
- `color-rime-src_<tag>.cskin`：源码包，保留自包含 Jsonnet；需要在手机上修改 `Custom.libsonnet` 等选项再生成时选它，并在元书皮肤开发者模式运行 `main.jsonnet`。

两种包的内部目录和显示名都为 `color-rime`，请分别测试，导入前移除设备上的同名旧皮肤，避免残留文件和缓存影响。预编译省去设备端 Jsonnet 生成，仍有 YAML 加载、复制或旧 schema 迁移耗时；实际导入/选择行为与等待时间待真机验证（Unverified），没有宣称 10 倍提速。

组装器默认 `--mode source`，预编译需显式指定：

```sh
python3 Skin_Keyboard/万象-元书/color-rime/assemble.py ../prebuilt/color-rime \
  --mode prerendered --version test --package ../color-rime_test.cskin
python3 tools/skin-check/check_prerendered.py ../prebuilt-check --skin color-rime
```

源码模式保留原有包内容，包内使用 `PACKAGE-README.md` 的既有文案；本页为仓库当前使用说明。预编译包与同源源码的渲染输出逐字节比对，资源、归属说明与预览均保留。预编译模式不接受 `--previews`；额外预览请先用源码模式导出。

## 组装和验证

在仓库根目录运行，Python 依赖见 `tools/skin-check/requirements.txt`：

```sh
python3 Skin_Keyboard/万象-元书/color-rime/assemble.py ../build/color-rime \
  --version test --package ../color-rime_test.cskin
python3 tools/skin-check/check_color_rime.py ../check-color
```

输出目录必须名为 `color-rime`，在仓库外且尚不存在；脚本不会覆盖已有目录或包。包内顶层目录及 `config.yaml` 的 name 均为 `color-rime`。导入包后可以与万象键盘并存。两种正式资产名见上方「发布包选择」。

打包需要系统 `zip`，与 WanxiangSkin 一样调用 `zip -r`；第一条必须是 `color-rime/` 目录，其它父目录也必须有独立条目。检查器会拒绝只有文件条目的 ZIP。`--previews ../portraits` 可额外导出带示例候选栏的深浅色拼音竖屏图，不把图片加到皮肤目录；预览图是生成配置示意，不能替代真机验证。

配色保留白字和原光谱色相；为达到主标签/图标 3:1，加深未达标的正常与按压渐变，保留 alpha、底沿和阴影。候选首选文字/注释/序号用白色；浅色普通候选用黑色。浅色按压背景 `#8762C6` 同时满足普通黑字和首选白字 4.5:1，深色按压背景沿用紫色。检查覆盖横纵候选的普通、首选、普通按压、首选按压四种状态。工具栏图标用栏区文字色，中英键图标用白色，避免把底板色用于前景。

`color_contrast.py` 从实际生成配置读取前景、背景与通知引用，合成透明色，采样渐变端点及内部的最低 sRGB 对比度；候选文字/注释/序号至少 4.5:1，工具栏及键面主标签/图标至少 3:1。缺省未输出的可选上/下划角标引用沿用源配置，由语义比较保持不变；没有把它们当作已渲染图标。

打包时从实际 Jsonnet 输出绘制 `demo.png`（深色竖屏主键面示意，非设备截图），并检查最终 ZIP 的必需文件、PNG、目录层级、config、资源字节、原 main/覆盖层、包内 import 和 CRC。CI 同时构建并检查实际包。源码包与现有 WanxiangSkin 发布资产一样携带自包含 Jsonnet 源码，不附预渲染键盘 YAML；元书实际读取的是编译后的 YAML，源包的设备编译结果仍需真机确认。只有本地 Jsonnet 成功不能证明设备可用。

排查安装问题时可用 `--variant p0|p1|p2`（默认 p2），版本号和外部文件名应同时带相应后缀：

- p0：原覆盖层再包一层，仅改显示名，不运行配色/通知克隆。
- p1：纯色键面，保留原布局、动作、同样的通知配色处理；不新增渐变、底沿或阴影字段，原皮肤已有的底沿保留。
- p2：完整配色，渐变、底沿与轻阴影。

三个包内部同名，按 p0 → p1 → p2 逐个导入并确认当前版本，不用来同时安装三款皮肤。p0 失败先收集导入/编译日志；p0 成功而 p1 失败缩小到配色与通知层；p1 成功而 p2 失败缩小到新增视觉字段。全成功只说明新版可用，不能单凭这一轮断定旧包唯一根因。

所有带背景的按键通知均定点改写为该键的配色背景；独占通知保留原名，共享通知按键克隆并保留独立色值，不改变触发条件和动作。检查覆盖输入态、反斜线反查态及回车类型切换。竖屏拼音/英文底行左侧的中英键使用 m2；临时拼音及 iPad 的中英键位于空格右侧，使用 m7。

`semantic_keys.py` 的比较模式忽略明确列举的颜色字段；历史 `--expect` 模式保持原颜色断言。发布时先判断 color-rime 是否有变化，再检查并组包；检查失败只跳过 color-rime，不影响其它皮肤资产。push/PR CI 仍要求全部检查通过。

`palette.json` 保存两主题 m0–m7 色表（正常渐变、按下渐变、底沿），`targets.json` 只记录当前默认产出的 8 类键盘在横竖屏下的按键与样式名；不是布局副本。当前覆盖拼音26、英文26、临时拼音、数字9、面板及 iPad 三类。改变布局选项或上游样式名后，须重新核对目标表并跑检查；未知键盘明确报错，不静默退回灰色。运行时只按清单合并已知样式，不递归重建整份结果。

背景渐变和轻阴影依据[元书 v1 样式文档](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/styles/)（查询 2026-12-30）。不引入 v2 states/decorations、灯效、声音或对方资源。圆角、边距、动画和触摸区沿用原皮肤。完整配色的源码包已在一台 iPhone 浅色外观下显示和输入；本轮对比度修正、其它设备兼容和性能仍待真机验证（Unverified）。

## 配色来源与许可

配色参考 **imfuxiao** 的 [CobraKeyboardSkins「月虹」](https://github.com/imfuxiao/CobraKeyboardSkins/tree/75fc41e9315c34d88c59b1aa65512adfeb1a1e9e/%E6%9C%88%E8%99%B9)，固定版本 `75fc41e9315c34d88c59b1aa65512adfeb1a1e9e`，取自 `dark/pinyinPortrait.yaml` 与 `light/pinyinPortrait.yaml` 的 `gd_m0`–`gd_m7`、`gs_m0`–`gs_m7` 色值（查询 2026-12-30）。原作采用 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)；本目录新增配色层与其色表同样以 CC BY-SA 4.0 提供。

改动：将色值适配为旧 schema 的单层键面渐变、底沿和轻阴影，映射到万象键盘现有按键，并为数字键、面板和栏区补充同色系配色。没有复制月虹的 YAML 结构、音频、图集或灯效。参考图仅用于确定外观方向。

布局与功能来源为 [BlackCCCat/ResourceforHamster](https://github.com/BlackCCCat/ResourceforHamster) 的 WanxiangSkin 及 r404r 原覆盖层；保留原作者信息与包内 `WANXIANG-README.md`、`WANXIANG-LICENSE`。配色层许可不替换原代码许可。实现记录：RIME-20261230-001。
