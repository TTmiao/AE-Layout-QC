[English](README.en.md)　·　**简体中文**　·　[使用手册](docs/guide.zh-CN.md)　·　[离线样例](examples/README.md)

![AE Layout QC · 图文、尺寸、行框和网格四层分解示意](docs/assets/cover.png)

# AE 排版设计与自检

**让 Codex 在动手前提出版式建议，在交付前把每一行量一遍。** 适合 After Effects 产品信息板、展厅多屏包装和中英混排。可以先用截图讨论，也可以从 AE 工程提取数据，对照透明 PNG 和逐帧采样复核。

例如，三行之间的两道空隙分别是 **16 px 和 8 px**，平均正好 12 px。要求每道间隙都是 12 px 时，两处都得改。仓库里的[问题样例](examples/manifest-faults.json)能复现这类偏差。

## 先试一次

如果已经安装，直接在 Codex 对话中输入下面这段。附件可以是截图，也可以指定能访问的工程和合成。

> $ae-layout-qc 这组展厅信息板每五秒换一组。先看最密的一屏，给我一个能读清型号、避开屏缝的排法。把缺的信息一次问完，等我确认。

已经确定方向时，可以直接指定检查范围。

> $ae-layout-qc 只读检查带图版。复测哪些双行能放回一行，检查正文居中、相邻间距、末行描边和完整留读时间。允许导出检查用 PNG，列出缺测项，不保存工程。

![四个阶段依次是确认观看条件、试排难例、对照定帧、回看换场](docs/diagrams/workflow-zh-cn.svg)

## 安装与更新

有 Git 的环境可将仓库克隆到 [Codex 用户技能目录](https://developers.openai.com/codex/skills/)。若已有同名技能，先确认当前使用的路径，保留自己的修改，避免装两份。

```sh
git clone https://github.com/TTmiao/ae-layout-qc.git "$HOME/.agents/skills/ae-layout-qc"
cd "$HOME/.agents/skills/ae-layout-qc"
```

新对话里输入 `$ae-layout-qc`。如果列表未刷新，可重启 Codex。通过 Git 安装后，在仓库中先运行 `git status --short`，工作区干净时用 `git pull --ff-only` 更新。

**不用 AE 也能试。** 在仓库根目录用 Python 3.9 或更高版本运行以下命令。第一条故意返回退出码 1，第二条应通过。

```sh
python -B scripts/audit_layout.py examples/manifest-faults.json
python -B scripts/audit_layout.py examples/manifest.json
```

几何、动效检查只用 Python 标准库。像素、对比度检查和全部测试还需要 NumPy 和 Pillow。建议在自己的虚拟环境中运行 `python -m pip install -r requirements.txt`。

## 交付前查什么

| 检查层 | 依据 | 能发现的问题 |
| --- | --- | --- |
| [版式与字形](references/checks.md) | 同级文字样式、真实墨迹框、单行测宽、底框和图窗 | 字号漂移、短词错断、双行偏心、图片变形、末行被裁 |
| [渲染像素](references/pixels.md) | 同一时刻的原尺寸透明 PNG | 实际字形偏移、行间隙异常、底描边缺失 |
| [入场与停留](references/motion.md) | 每帧位置和透明度、关键帧、换场边界 | 顺序错误、遮挡、到位超时、完整阅读窗口过短 |
| [对比度抽测](references/contrast.md) | 同帧无字底片和指定文字颜色 | 文字经过亮暗背景时局部难读，单独运行 |

![检查决策图。证据不足时补采或标明缺测，发现异常时修正、复测，再交付。](docs/diagrams/validation-zh-cn.svg)

### 在真实工程中使用

按[从图层映射到复检的操作手册](docs/guide.zh-CN.md)准备独立检查目录。内置采集器面向二维的「宿主 → 信息板 → 行 → 点文本与矩形框」。复杂父级、3D、段落文本和时间重映射需要另行取证。脚本负责诊断，实际修正由制作者或能操作 AE 的智能体在授权范围内完成。

> [!IMPORTANT]
> `measure --isolated` 生成的脚本只交给新建、可丢弃的独立 AE 实例，测完会退出该实例。请勿在工作实例运行。生成的 JSX、JSON、定帧和报告可能包含工程路径与客户内容，放在公开仓库以外。

## 维护与迭代

交付时，Skill 会对照[复盘记录](references/lessons.md)区分通用问题和客户特例。已授权并在本机配置维护的使用者，可把新问题整理为匿名样例和回归测试，验证后更新本机版。公开推送每次单独确认。未配置时只给建议，详见[维护流程](references/iteration.md)。

- [SKILL.md](SKILL.md) 决定首轮沟通、执行边界与验收步骤。[设计方法](references/design.md) 和 [参考资料](references/sources.md) 说明取舍依据。
- 调整检查规则时，在 [scripts](scripts) 补一个能复现问题的测试，运行 `python -B -m unittest discover -s scripts -p "test_*.py"`。
- 两种语言的图解共用 [Python 图源](tools/build_diagrams.py)。修改后运行 `python tools/build_diagrams.py`，再用 `python tools/build_diagrams.py --check` 确认 [SVG 和独立 HTML](docs/diagrams) 可复现。封面和字形示意图为生成式插图，不能作为工程测量依据。
