# color-box

万象键盘 → color-rime 配色 → 独立立体键帽。布局、动作、手势、通知、字体和触摸区沿用万象；配色直接使用 color-rime 的深浅色表。默认 B 为脚本生成的图片键帽，A 为几何渐变。正式目录与显示名为 color-box；对照包 color-box-A / color-box-B 可以同时安装。导入前先删除设备上的同名旧皮肤。

## 发布包选择

- `color-box_<tag>.cskin`：预编译包，发布时用同一份源码运行 `tools/skin-check/render.py`，包含 `config.yaml` 和 light/dark 键盘 YAML、预览及资源，不带 `jsonnet/`。适合直接使用。
- `color-box-src_<tag>.cskin`：源码包，保留自包含 Jsonnet；需要在手机上修改 `Custom.libsonnet` 等选项再生成时选它，并在元书皮肤开发者模式运行 `main.jsonnet`。

两种包的内部目录和显示名都为 `color-box`，请分别测试，导入前移除设备上的同名旧皮肤，避免残留文件和缓存影响。预编译省去设备端 Jsonnet 生成，仍有 YAML 加载、复制或旧 schema 迁移耗时；实际导入/选择行为与等待时间待真机验证（Unverified），没有宣称 10 倍提速。

组装器默认 `--mode source`，预编译需显式指定：

```sh
python3 Skin_Keyboard/万象-元书/color-box/assemble.py ../prebuilt/color-box \
  --mode prerendered --version test --package ../color-box_test.cskin
python3 tools/skin-check/check_prerendered.py ../prebuilt-check --skin color-box
```

源码模式保留原有包内容，包内使用 `PACKAGE-README.md` 的既有文案；本页为仓库当前使用说明。预编译包与同源源码的渲染输出逐字节比对，资源、归属说明与预览均保留。预编译模式不接受 `--previews`；额外预览请先用源码模式导出。

本目录保存立体层与生成脚本，不可直接导入。仓库根目录运行（依赖 tools/skin-check/requirements.txt 和系统 zip）：

```sh
python3 Skin_Keyboard/万象-元书/color-box/assemble.py ../box/color-box \
  --version test --package ../color-box_test.cskin --previews ../box-previews
python3 Skin_Keyboard/万象-元书/color-box/assemble.py ../box-a/color-box-A \
  --profile A --version compare-A --package ../color-box-A.cskin
python3 tools/skin-check/check_color_box.py ../box-check --profile B
```

输出目录在仓库外且必须不存在；同一父目录的 color-rime 临时名称也不得预先存在。仅一个 --profile A|B 参数控制方案。组装器调用现有 color-rime 组装入口，保留原配色覆盖层，再包装立体层；打包复用 zip -r 入口与原包校验器。原皮肤的 main.jsonnet 和资源保持。源码包内含自包含源码，预编译包仅保留渲染结果与资源；图片在组装时生成，生成物不入库。

A：多段渐变表现顶光与深底带，增强阴影，按下改色且隐藏阴影；无法表现真正的二维内层。B：64×64 原创键帽平铺为两主题各一张 512×128 图集，正常/按下各一行，包含内层面、外裙边、底沿、顶光与投影。按下内层下移 3 px、减薄底沿并换色；文字位置保持原样。PNG 和描述 YAML 由 generate_caps.py 确定性生成，保护区为 top/left/right=14、bottom=16 px。只用 v1 fileImage / geometry，不新增有版本门槛的 lowerEdgeHeight。

依据[官方 v1 样式](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/styles/)与[图集结构](https://ihsiao.com/apps/hamster/v3/docs/guides/skins/v1/structure/)（查询 2026-12-31）。预览是实际配置与图集绘制的示意图；设备导入、保护区缩放、启动/内存、按下手感和与参考图接近程度均 Unverified，需真机验证。

对比度检查沿用 color-rime（候选 ≥4.5:1，键面/工具栏 ≥3:1）；B 另查实际图集不透明键帽像素，透明轮廓及投影不作为字面背景。布局语义与严格非视觉数据保持；所有通知背景分支均覆盖。发布时独立检查 color-box，失败跳过它，保留其它资产。

布局与原代码来自 BlackCCCat/ResourceforHamster 的 WanxiangSkin 及 r404r 覆盖层；包内保留 WANXIANG-README.md / WANXIANG-LICENSE。配色来自 color-rime，出处与 CC BY-SA 4.0 说明见 COLOR-RIME-README.md。本立体层及脚本生成图沿用 CC BY-SA 4.0；外观参考 imfuxiao/CobraKeyboardSkins 月虹，未复制其图片、图集、YAML 或音频。实现记录 RIME-20261231-001。
