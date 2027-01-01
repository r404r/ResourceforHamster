# color-liquid

静态液态玻璃近似；布局、动作与触摸区域来自万象键盘。A 原生为中性色场，C 流光为低对比冷青/淡紫色场，各自含深浅主题。
预编译包直接使用；源码包更改选项后在元书编译。普通包与源码包同名，只导入一种。
导入前删除设备上的同名旧皮肤，避免缓存；正式皮肤以 -a / -c 区分，可并存；源码统一维护在 `color-liquid/`。发布四个资产：`color-liquid-a_<tag>.cskin`、`color-liquid-c_<tag>.cskin` 直接使用；对应 `color-liquid-a-src_<tag>.cskin`、`color-liquid-c-src_<tag>.cskin` 带源码。
光学效果预先算在图片里，不读取宿主画面，不提供实时折射。预览为合成示意，外观和导入性能待真机验证。
