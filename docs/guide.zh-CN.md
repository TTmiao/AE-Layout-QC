# 用 AE 排版自检检查第一张信息板

[English](guide.en.md) · [返回首页](../README.md)

## 先告诉 Codex 你要做什么

安装后，在能使用此技能的 Codex 对话里输入 `$ae-layout-qc`，附上批准的参考图、交付合成名或已有工程位置。可以从这两种请求开始。

> $ae-layout-qc 先只提方案。观众会先看到产品，再读参数。请看我给的三屏截图，推荐一种能避开拼缝的排法，讲清楚取舍。缺的信息一次问完，等我确认。

> $ae-layout-qc 只读检查已打开工程的 Info Host 合成。只查带图版，允许在本次检查目录导出卡片 PNG。先核最密的一板，再查同类。列出问题位置和缺测项，不改工程。

有截图就能讨论层级、留白和阅读顺序。要验证真实字号、图层位置和关键帧，需要工程数据。要实际修订，请指定可编辑的工作副本、允许修改的范围和需要保持的内容。脚本负责检查，能操作 AE 的智能体或制作者负责修改。

## 先看怎样算居中

正文左对齐时，保留统一的文字起点。把双行字当作一个整体，取可见字形最上和最下边的中点，与行底框的垂直中点比较。文字层的锚点不能代表这个中点。

![字形居中示意。左侧 Ag 的下缘碰到底框，右侧按整体墨迹高度居中](assets/alignment.png)

先试最长的两行，再让短行沿用同级字号。检查间距时，用下一框上沿减去上一框下沿。行高不同时，中心点等距仍可能使框间空隙不一。末行还要留出半个描边和批准的底边距。

## 离线试一次

下面的命令用 Windows PowerShell。在仓库根目录运行，保留同一个窗口。几何示例只需 Python 3.9+，无需启动 AE。

```powershell
$skill = (Get-Location).Path
$s = Join-Path $skill 'scripts'
python -B -X utf8 "$s\audit_layout.py" "$skill\examples\manifest.json"
```

查看 `status`、`stats`、`issues` 和 `unverified`。原样运行应看到 `pass`，共 1 块板、3 行、2 个间隙，包含 1 个已测宽的双行标签。这个[示例清单](../examples/manifest.json)已经包含量好的数据，只展示几何检查。下面的 AE 采集另需一份 `config.json`。

## 进阶操作 · 从已打开的 AE 工程取证

### 1. 确认图层结构

内置采集器适合这类单列列表。示例名称可以替换。

```text
Info Host                      宿主合成
└─ Card                        板预合成
   ├─ Card BG                  矩形底板形状层
   ├─ Heading                  标题文字层
   ├─ Row 01                   行预合成
   │  ├─ Label                 点文本层
   │  ├─ Shapes                第 1 组是行框，第 2 组是图窗
   │  └─ Product               产品图层
   └─ Row 02                   同样的行结构
```

先选一个能单独核对的宿主。卡片与行等容器用二维平移，无父级、旋转、时间重映射或拉伸。取稳态时容器缩放为 100%，行入场采样期间也须满足。产品图可以缩放。3D、段落文本、复杂嵌套、不同层级或其他动效需另行采集或人工复核。不要为了运行脚本改动原模板。

### 2. 写入检查参数

确认工程已保存为 `.aep` 或 `.aepx` 并在目标 AE 实例打开。准备一个新的可写目录，在其中保存 UTF-8 的 `config.json`。以下数值只作示例。

```json
{
  "hosts": [{"name":"Info Host","time":4,"count":1,"deadline":2.5,"end":8,"group":"top"}],
  "map": {"background":"Card BG","requireTitle":true,"frameGroup":1,"imageGroup":2},
  "expectedRows": 2,
  "policy": {
    "tolerance":1, "gap":6, "minBottom":10, "rightPadding":8,
    "roles":{"product":{"image":true,"align":"left"}},
    "motion":{"order":"topDown","minHold":1.5,"visibleOpacity":5,"requireEase":true}
  }
}
```

- `time` 是所有行落稳且可见的时刻。`deadline` 是最晚到位时刻，`end` 是读得清的最后时间边界。三者都按宿主时间线的绝对秒数填。第 5 秒开始、1.5 秒内出完，截止点填 6.5。
- 按原稿独立清点每个宿主的板数 `count` 与整次检查的行数 `expectedRows`。同名宿主可补合成 `id`。采集器按底板名匹配所有启用的板，不能只靠移动播放头过滤前后段。
- 纯文字版单跑，在 `map` 中写 `"image":false`，去掉角色里的有图要求。静态稿在顶层写 `"motion":false`。多屏另配 `safeBounds`、`seams`、`seamPadding`，先把位置换算到同一交付画幅。详见[采集说明](../references/ae.md)和[几何策略](../references/checks.md)。

### 3. 生成并执行采集任务

AE 需支持 ExtendScript、JSON 与脚本写文件。PNG 检查还需当前 Python 环境有 NumPy 和 Pillow。按提示输入实际路径，不加引号。先核对目标实例和同版本的 `AfterFX.com`。

```powershell
$run = (Resolve-Path -LiteralPath (Read-Host '本次检查目录')).Path
$project = (Resolve-Path -LiteralPath (Read-Host '已打开的工程文件路径')).Path
$exe = (Resolve-Path -LiteralPath (Read-Host 'AfterFX.com 路径')).Path
python -B -X utf8 "$s\prepare_ae.py" collect "$run\config.json" --run $run --project $project --png
```

输入必须直接位于 `$run`。不允许导出定帧时去掉 `--png`。上一步只生成 `collect.jsx`。确认退出码为 0 并检查文件里的目标路径后，运行一次。

```powershell
$job = (Join-Path $run 'collect.jsx').Replace('\','/')
Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList @('-r', ('"' + $job + '"'))
```

等待 `manifest.json` 可完整解析，核对 `hostCounts`、`warnings`、`panels`、`rows`。使用 `--png` 时，确认每块板都有对应的新原尺寸 RGBA 定帧。先在一张代表性卡片上校准行框 Alpha 与文字亮度阈值，再检查同款全部板。脚本依赖可分离的行框与字色，详见[像素复核](../references/pixels.md)。

### 4. 多行时实测合行宽度

没有多行可跳过。以下命令生成一个会在完成后退出专用实例的脚本。**仅在确认能够启动独立、可丢弃的全新 AE 实例时使用。绝不能把这个脚本交给工作实例。** 无法隔离时跳过，保留未测项。

```powershell
python -B -X utf8 "$s\prepare_ae.py" measure "$run\manifest.json" --run $run --isolated
```

确认准备成功、AE 版本相同且独立实例可用，再单独运行。

```powershell
$job = (Join-Path $run 'measure.jsx').Replace('\','/')
Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList @('-m','-noui','-r', ('"' + $job + '"'))
```

等待 `measured.json`。测量脚本在专用空工程中重建点文本，原字形宽高复现误差超过 0.1 px 会记录警告。只用可靠的 `singleWidth` 判断能否回到一行。英文词间空格、型号、作者指定的断句另核原稿。

### 5. 汇总、修正和复检

```powershell
$inputFile = Join-Path $run 'measured.json'
python -B -X utf8 "$s\run_qc.py" $inputFile --png-dir $run --out "$run\report.json"
```

没测宽就把文件名换成 `manifest.json`。没定帧就省略 `--png-dir $run`，像素部分会标为未测。仅静态稿追加 `--still`。报告只新建，不覆盖。

| 退出码 | 下一步 |
| --- | --- |
| 0 | 已运行规则通过。按 `requiresVisualReview` 回看真实画面。 |
| 1 | 从 `reports` 各项的 `issues` 定位板和行，比较实测与预期，同时读 `unverified`。 |
| 2 | 查看 `incomplete` 或 `invalid`，补证据或修正输入、依赖和路径。 |

`layout` 查几何和样式，`pixels` 查透明卡片，`motion` 查采样内的入场顺序、到位时间、重叠与停留。查看 `readingWindows`，再在真实背景上回看入场、切换前中后、末帧和拼缝。位置末键的缓动标记不能证明运动流畅。最终背景的[对比度抽测](../references/contrast.md)需另备同帧无字底片并独立运行。另见[动效规则](../references/motion.md)。

仅在授权副本中修正。重新测量所有受影响的实例，在新目录复检。工程清单、定帧和报告可能包含文案及素材，分享前检查并脱敏。

## 卡住时先查这里

- 没结果时先看 `collect-error.txt` 或 `measure-error.txt`、AE 弹窗、脚本写入权限和工程路径。启动命令返回不代表导出完成，不重复排队。
- 少板或少行时核对底板名、形状组索引、启用状态和稳态时间，不要用漏采的数量改写目标值。
- PNG 分不出行框时核对透明通道、有效行数和样式阈值。完全不透明、纹理干扰或复杂遮罩要看分层定帧和最终总合成，不能靠放宽容差获得通过。
