# color-mono

基于 color-gloss 定稿造型的冷灰低光泽纯色试用皮肤；`a` 石墨、`b` 雾白。
只覆盖命名的外观节点，保留上游布局、动作、通知与触摸区。

```sh
python3 Skin_Keyboard/万象-元书/color-mono/assemble.py <outside>/color-mono-a \
  --profile a --mode prerendered --version v-r1 --package <outside>/color-mono-a_v-r1.cskin
python3 Skin_Keyboard/万象-元书/color-mono/assemble.py <outside>/color-mono-b \
  --profile b --mode prerendered --version v-r1 --package <outside>/color-mono-b_v-r1.cskin
python3 tools/skin-check/check_color_mono.py <outside>/mono-check
python3 tools/skin-check/check_mono_regression.py <outside>/mono-regression
python3 -m unittest discover -s tools/skin-check -p 'test_color_gloss_mono.py' -v
```

输出路径必须位于仓库外且尚不存在；默认源码模式，预编译模式移除 `jsonnet/`。
检查命令导出两档浅深预览、与 color-gloss 并排的对照图和完整对比度表。
预览按实际配置和图集渲染，不是设备截图；字体、系统图标是本地近似。
两档深色所有配置和资源字节相同。拉伸带无噪点，正圆凹面独立等比缩放。
图集沿用 `color-gloss-*` 资源名，分别封装于各自皮肤根目录，供现有像素检查器复用。
键面对比度包含不透明亮边与按下态；未改变布局的长标签 em 框可能越出键帽，
单独导出 `label-overflows.json` 和完整 em 框对比度，设备字形缩放与截断待真机验证。
纯色集成测试沿用现有 `test_color_gloss*.py` CI 入口，第一轮不改 workflow。
本轮不接发布流程，PR 保持打开，待真机选档。
