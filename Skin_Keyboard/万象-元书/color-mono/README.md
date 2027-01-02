# color-mono

冷灰低光泽纯色皮肤，沿用 color-gloss 的大圆角、厚边、正圆凹面和加粗主标签，光泽强度为其 35%。成员选择的 B 档原样定稿，只有一个正式皮肤 `color-mono`。
浅色雾白键帽配深灰字（#F2F3F5 / #DCDFE4，文字 #3A3F47）；深色石墨键帽配白字（#4A4F57 / #33373D，文字 #F9FDFE）。背景分别为 #D0D3DA / #171719。
只覆盖命名外观节点，布局、动作、通知和触摸区保持 WanxiangSkin 的行为。

```sh
python3 Skin_Keyboard/万象-元书/color-mono/assemble.py <outside>/pre/color-mono \
  --mode prerendered --version v-final --package <outside>/color-mono_v-final.cskin
python3 Skin_Keyboard/万象-元书/color-mono/assemble.py <outside>/src/color-mono \
  --mode source --version v-final --package <outside>/color-mono-src_v-final.cskin
python3 tools/skin-check/check_color_mono.py <outside>/mono-check
python3 tools/skin-check/check_mono_regression.py <outside>/mono-regression
```

输出路径必须在仓库外且尚不存在。预编译包直接导入，含目录条目、无 `jsonnet/`；源码包自包含 Jsonnet，修改选项后需在元书皮肤开发者模式编译。同名的两个包只导入一种。
发布资产为 `color-mono_<tag>.cskin` / `color-mono-src_<tag>.cskin`，由统一发布流程组装。

![color-mono 真机截图，左半深色、右半浅色](demo.png)

demo.png 为成员 B 档全宽模式正常态真机截图的合成图，左深右浅；两包逐字节复制同一源图，打包校验拒绝替换。试用包 A/B 的导入与全宽深浅正常态已有成员截图。最终改名包单独导入、按下、横屏、Split、浅色长文字仍 **Unverified**（待真机验证）。

检查覆盖 32 配置、语义/布局/动作/通知/触摸差异及候选 >=4.5:1、主标签对键面 >=3:1。拉伸带无噪点，凹面独立等比缩放；资源名沿用 `color-gloss-*`，封装于本皮肤目录。完整 em 框和越界另报，不代表设备长标签已验证。移除试用轮的对照图检查；可选 `--previews` 仅导出本皮肤的渲染示意，不写入包内 demo。单测继续由现有 `test_color_gloss*.py` 入口执行。
