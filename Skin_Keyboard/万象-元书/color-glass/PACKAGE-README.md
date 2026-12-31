# color-glass

静态半透明玻璃键帽；布局、输入与手势来自 WanxiangSkin。
`tinted` 是按列彩色玻璃，`neutral` 是中性玻璃；第一轮供真机选择，尚未定稿。

普通 `.cskin` 是预编译包：直接使用，无需开启皮肤开发者模式或手动编译。
`-src` 是自包含源码包：修改 `jsonnet/Custom.libsonnet` 后，需在元书皮肤开发者模式中编译 `jsonnet/main.jsonnet`。
同方案两个包的目录名和显示名相同，只选一种导入；导入前先删除设备上同名旧皮肤。

图片由原创脚本生成，字形和图标由元书绘制；没有动态模糊、折射或动画。
外观参考：[CobraKeyboardSkins](https://github.com/imfuxiao/CobraKeyboardSkins) 的石墨玻璃、暮紫玻璃，未复制其 YAML、图片、音频。

Unverified：本包的真机透明合成、宽键缩放、iOS 26 顶部圆角与候选栏、资源占用。
请比较浅色/深色、横屏/竖屏、中英/数字/符号、靠右布局，以及普通/输入中/按下时的反馈。
