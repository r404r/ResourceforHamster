# skin-check：WanxiangSkin 覆盖层检查

## color 预编译发布包

两个组装入口支持 `--mode source|prerendered`（默认 source）。预编译直接调用未修改的 `render.py`，保留输出字节、原资源和预览，移除 `jsonnet/`。正式资产为预编译，`-src` 资产保留自包含源码。

```sh
python3 tools/skin-check/check_prerendered.py ../prerendered-check
python3 -m unittest discover -s tools/skin-check -p test_prerendered.py -v
```

检查器分别构建源码包、独立渲染，再构建预编译包；比对所有 YAML、资源、README 和预览的字节，检查每个 config 引用在双主题下存在、源码缺席、ZIP 根目录首条及所有父目录条目。负例覆盖漏文件/目录、引用错误、源码残留、字节篡改、重复成员和越界路径。两个检查均接入 push/PR CI，发布的 color 步骤也运行同源检查。
## color-glass

`check_color_glass.py` 检查 tinted / neutral 的 32 份配置、布局/动作/通知、非外观字段、
真实图集与九宫格缩放后的透明合成、候选文字对比度和 zip -r 包。
键面 ≥3:1，候选 ≥4.5:1；透明键面按黑/白背板的最不利合成界限计算。
亮边/投影不放字；内部检查区是每个 tile 四周去掉 8px，并补查宽键和窄键缩放。

```sh
python3 tools/skin-check/check_color_glass.py ../glass-check
python3 -m unittest discover -s tools/skin-check -p test_color_glass.py -v
```

正式皮肤为 `color-glass-tinted` 和 `color-glass-neutral`，各有预编译与 `-src` 包，
共四个资产。检查器核对两个目录名和显示名互异且不与已有皮肤重名。
发布将四资产纳入共用汇总，保留构建日期和对比基准；无变更时跳过，检查或任一组装失败时
整组不加入发布清单。现有皮肤的四个打包步骤保持原样。

`test_color_glass_release.py` 从实际 workflow 提取 shell，隔离替换耗时的 Python 构建命令，
检查四资产编排、跳过/失败和独有 glass 资产的汇总；真实包的生成与字节比较由检查器及本地 workflow 重放完成。

成员已选择两个方案都保留；缺少分场景记录的设备外观、iOS 26 顶圆角及旧 schema 透明合成仍 Unverified。

## color-box 立体版本

`check_color_box.py` 沿用 color-rime 的配色检查与对比度断言，并比较与 WanxiangSkin 的全部语义。
相对配色输出只允许已知背景样式的明确立体字段变化，通知条件、动作和布局仍精确比较。
图片方案另查实际 PNG 不透明像素的白字对比度、正常/按下差异、图集描述和逐字节可复现性。

```sh
python3 tools/skin-check/check_color_box.py ../box-check --profile B
python3 -m unittest discover -s tools/skin-check -p test_color_box.py -v
```

A 为几何对照，B 为默认图片键帽。两者的 ZIP 均检查根目录、父目录条目、原资源与包内 import。
完整说明见 [color-box](../../Skin_Keyboard/万象-元书/color-box/README.md)；真机缩放和立体效果待验证。

## color-rime 配色版本

`check_color_rime.py` 在仓库外组装独立皮肤，比较全部 32 个键盘配置的按键语义与完整非视觉字段，
并检查每个键面、按下态、底沿、阴影、文字、候选栏和状态通知的配色。它也校验包内 config 与运行时 config 一致、
原 main.jsonnet / 覆盖层与资源字节不变。样式清单有新增或遗漏时检查失败，避免上游变化后静默漏色。

每个目标键的所有通知背景分支都须与该键色表一致；共享通知按键克隆，另核对克隆保留原动作与触发条件。
回归测试包含恢复共用背景的负例。发布检查只在 color-rime 有变化时运行，失败则跳过该包并继续发布其它资产；
push/PR 检查仍整体报失败。

```sh
tools/skin-check/check.sh ../baseline
python3 tools/skin-check/check_color_rime.py ../color-check --baseline ../baseline
python3 -m unittest discover -s tools/skin-check -p test_color_rime.py -v
```

输出目录须尚不存在。语义对比忽略明确列举的候选颜色字段（`semantics(..., ignore_colors=True)`，CLI 比较模式同样如此）；
历史 `--expect` 模式保持原行为，继续检查 expect.json 中已有颜色路径。动作、通知、布局、尺寸和容器边距仍参与比较。
检查同时在推送、PR 与发布打包前运行。详见 [color-rime](../../Skin_Keyboard/万象-元书/color-rime/README.md)。

r404r 的个人定制不改上游源码，全部写在
`Skin_Keyboard/万象-元书/WanxiangSkin/jsonnet/overlay.libsonnet`（覆盖层，在渲染结果上做深合并），
另外还有 `Custom.libsonnet` 的几个选项与已提交的 `config.yaml` 显示名。

覆盖层引用的是渲染结果中的样式名（如 `qButtonUpForegroundStyle`）。上游改名或重构后，覆盖可能**静默失效**：
皮肤能正常生成，但你的按键习惯变回了上游的样子。这里的检查就是为了发现这种情况。

| 文件 | 作用 |
|---|---|
| `render.py` | 用 Python jsonnet 渲染 WanxiangSkin（与在元书中运行 `main.jsonnet` 的结果相同） |
| `semantic_keys.py` | 提取每个按键的"语义"：动作、上下划、长按、输入时通知、布局、候选栏、工具栏、面板尺寸等；可以对比两次渲染，也可以按 `expect.json` 断言 |
| `expect.json` | 覆盖层负责的约 490 条期望值（已人工验收的 v7 状态） |
| `make_expect.py` | 从验收过的渲染结果重新生成 `expect.json` |
| `check.sh` | 渲染 + 断言；任一断言失败即以非 0 退出 |

## 自动运行

- `.github/workflows/skin-check.yml`：推送涉及 `WanxiangSkin/` 或本目录时运行，也可以手动触发。
- `.github/workflows/cskin_release.yml`：打包前运行；**检查失败则不打包、不发布**。

## 本地运行

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r tools/skin-check/requirements.txt
tools/skin-check/check.sh            # 最后一行应为 "assertions failed: 0"
```

## 有意修改覆盖层时

检查失败是预期的：先确认失败项正好是你想改的地方，再更新期望值。

```sh
tools/skin-check/check.sh /tmp/before || true                       # 可选：保留修改前的渲染
# …修改 overlay.libsonnet / Custom.libsonnet…
python3 tools/skin-check/render.py Skin_Keyboard/万象-元书/WanxiangSkin/jsonnet /tmp/after
python3 tools/skin-check/semantic_keys.py /tmp/before /tmp/after      # 只应出现预期的变化
python3 tools/skin-check/make_expect.py /tmp/after > tools/skin-check/expect.json
tools/skin-check/check.sh                                            # 0 失败
```

新增定制时，如果它不在 `make_expect.py` 的 `RULES` 覆盖范围内，要在 `RULES` 中加上对应的路径规则。

## 跟进上游（BlackCCCat/ResourceforHamster）

建议在上游发布新版时，或每月一次：

```sh
git remote add upstream https://github.com/BlackCCCat/ResourceforHamster.git   # 仅第一次
git fetch upstream
git switch -c merge/upstream-YYYYMMDD main
git merge upstream/main
```

1. **冲突**：上游源码一律以上游为准；`overlay.libsonnet`（上游没有这个文件）不会冲突；
   `main.jsonnet` 的覆盖层钩子（3 行）、`Custom.libsonnet` 中 r404r 改过的选项、`config.yaml` 的显示名要保留我方版本；
   `.github/workflows/cskin_release.yml` 保留我方版本。
2. `git push -u origin merge/upstream-YYYYMMDD` → `skin-check.yml` 自动运行。
3. 如果检查失败：对照失败项找到上游改名 / 改结构的地方，修改 `overlay.libsonnet`，直到检查通过。
   **不要**为了让检查通过而直接重新生成 `expect.json`，除非确认这项变化是你想要的。
4. 与合并前渲染做 `semantic_keys.py` 对比，看上游带来了哪些新行为，决定是否接受。
5. 快进合并到 `main`；导入测试包在真机上确认后，再打 `release/vX.Y.Z.W` tag 发布。
