# color-liquid

独立旧 schema 皮肤。真正半透明的键帽叠在自带静态色场上，布局、动作、手势、通知和触摸区域取自 WanxiangSkin。图片生成不依赖外部素材。

| 档位 | 正式目录/显示名 | 做法 |
|---|---|---|
| A 原生 | color-liquid-a | 中性色场、清透冷灰玻璃，默认档 |
| C 流光 | color-liquid-c | 同材质，冷青/淡紫低对比色场与底色关联边光 |

A、C 都是正式皮肤，源码只维护此目录一份，不再产出名为 `color-liquid` 的包。两者可并存。发布四个资产：

| 正式皮肤 | 预编译（直接导入） | 源码（修改选项后编译） |
|---|---|---|
| A 原生 | `color-liquid-a_<tag>.cskin` | `color-liquid-a-src_<tag>.cskin` |
| C 流光 | `color-liquid-c_<tag>.cskin` | `color-liquid-c-src_<tag>.cskin` |

同名普通包与源码包只导入一种。更换前删除设备同名旧皮肤，避免缓存。

```sh
python3 Skin_Keyboard/万象-元书/color-liquid/assemble.py ../liquid/color-liquid-a \
  --profile a --mode prerendered --version vX --package ../color-liquid-a_vX.cskin
python3 Skin_Keyboard/万象-元书/color-liquid/assemble.py ../liquid-c/color-liquid-c \
  --profile c --mode source --version vX --previews ../liquid-previews --package ../color-liquid-c-src_vX.cskin
python3 tools/skin-check/check_color_liquid.py ../liquid-check
python3 -m unittest discover -s tools/skin-check -p 'test_color_liquid*.py' -v
python3 tools/skin-check/check_liquid_regression.py ../liquid-regression --ref origin/main
```

输出放在仓库外的新目录，需要 `tools/skin-check/requirements.txt` 和 zip。预编译包直接读 YAML；源码包更改 Jsonnet 选项后需在元书编译。包用 zip -r，包含根目录条目；校验显示名、路径、目录、CRC、import、继承源码和确定性生成图片。普通包与独立源码渲染的全部 payload 逐字节比较。包内不保留未使用的 color-rime 覆盖层副本及说明；仍保留上游说明与许可。对照包到正式包除 version.txt 和说明文档外须逐字节一致，可用 `check_liquid_payload.py <第一轮包目录> <正式包目录> --tag <tag>` 复核。

`design.json` 集中键面 alpha、轮廓/斜面、定向高光、按下内收、背景色场与资源预算。浅色中心白色 alpha .46，深色中心冷灰 alpha .24；文字用比参考值略强的 alpha（浅色 .94、深色 .96）以保证保守合成对比度。阴影只放轮廓外，不把清透中心涂厚。功能键同材质；三档边光是静态色场关联线索，不是精确位置的实时折射。超椭圆转角由九宫格保护，宽键延续同样曲率；极窄键的具体插值由设备决定。

检查器按真实发出的前景/背景引用，覆盖普通、按下、大小写、通知、候选文字/注释/序号、工具图标。背景 RGB 通道界限覆盖整张底图；每张键帽所有像素（含阴影/透明角/九宫格插值）先 source-over，再求前景合成亮度区间，保守要求键/图标≥3:1、候选≥4.5:1。不是用裸 RGBA 或仅取渐变端点。资源预算是本皮肤的预算，不是已知的平台硬上限。

预览从真实配置读取布局/宽度并合成实际底图和键帽；为示意，不模拟系统字体/角标、iOS 宿主圆角、交互动画或全部状态，也不代表真机截图。无真机验证结果。

本方案做到半透明、多主题、原按键响应；斜面、Fresnel、边光、按下内收是预先计算的静态近似。不能读取宿主画面或实时折射/模糊，也没有新增弹性动画/触摸放大镜。B 透底未出：旧 schema 下能否透出 iOS 26 宿主系统玻璃及未知背景可读性均未验证。v1 已有 scale 等动画，但本轮保留原引用，只新增按下图片；不迁移 Schema v2。新客户端可能自动迁移旧包，须真机核对。

参考公式和许可见 `THIRD-PARTY-NOTICES.txt`；没有复制 CobraKeyboardSkins 的文件。已有四个皮肤和 WanxiangSkin 均不修改。
