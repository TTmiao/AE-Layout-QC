# 用 AE 排版自检检查第一张信息板

[English](guide.en.md) · [返回首页](../README.md) · [在 Pen 排版后导入 AE](#pen-desktop)

初次制作可跟着[光谱仪练习](../references/workflow.md)完成底图分析、文字入场、标注、改稿回传和逐帧检查。已有工程可从「动态自检」直接查看当前合成。「设计建议」支持本机搜索。

**v1.3.0 快速入口**　[安装与升级](../references/install.md) · [同步中断后恢复](#sync-recovery) · [版本与审核](../references/versions.md) · [更新记录](../references/updates.md)

已有 AE 合成时无需连接 Pen。打开「动态自检」，选「关键时刻抽查」快速查看，或用「工作区逐帧」定位短暂遮挡。默认「自动检查产品」会检查标注和引线与产品的相交情况。保护大面积产品时先选中它的二维图层，再选「保护所选产品」。只复核原有检查范围可选「仅文字与标注」。点击「取消检查」后本次标为未完成，需重新开始。

<a id="prompts"></a>

## 12 个可以直接复制的用法

[玻璃与环境光](#ask-glass) · [文字与间距](#ask-layout) · [改稿与动效](#ask-motion)

选一句最接近你需求的，连同代码框里的技能名一起复制给智能体，附上提到的文件。屏数、时长和素材名可以换成自己的。只看截图能给设计建议，实测和改稿需要能读取的源文件。

<a id="ask-glass"></a>

### 玻璃与环境光

[在 Pen 里改还是在 AE 里改](../references/glass.md)

#### 01　把参考图的玻璃放进新场景

```text
$ae-layout-qc
参考这张图的排版和玻璃质感，
产品用我的素材，背景用这张飞机图。
在 Pen 排好，分层同步到 AE 副本。
```

智能体会分析参考图，按每块底板下的环境光调玻璃，避开飞机主体，再分层同步并复查文字和透色。你会看到整屏和同一帧的局部对比。换了背景，也不用再提醒它调整玻璃颜色。

#### 02　玻璃发黑，先找原因

```text
$ae-layout-qc
右侧面板发黑，底下四张卡片也不透光。
先查底图有没有铺满，哪一层把光挡住了。
只给诊断，别动工程。
```

分别核对画面边界、遮罩、渐变和底板填充。只有截图时标出疑点，拿到分层工程才能定位具体图层。

#### 03　只改玻璃，锁定品牌色

```text
$ae-layout-qc
只调右侧面板和底下四张卡片的玻璃。
让机库灯光透进来，保留品牌绿和白色按钮。
字号、位置和动效都别动，另存一版。
```

先圈定可改的底板，分别在各自的位置采样。另存后对照文字、坐标、关键帧与指定实色，列出无法核实的项目。

#### 04　视频经过亮云时看不清字

```text
$ae-layout-qc
背景视频经过白云时型号看不清。
找出最难读的时段，先试调底板，别加粗字。
给我看同一时间点的前后对比。
```

在常态、亮处和暗处抽帧，用保留玻璃的无字底片核对字下对比度。标明抽查范围和时码。缺底片时只报告观察到的风险。

<a id="ask-layout"></a>

### 文字与间距

#### 05　先定三屏主次

```text
$ae-layout-qc
先只给排版建议。中屏放主产品，
左右屏分两组参数，观众站在展台前看。
避开拼缝，缺的信息一次问完，等我确认。
```

给出阅读顺序、对齐线和避缝方案。缺屏幕尺寸或观看距离时，明确哪些判断还需要现场验证。

#### 06　型号能放一行却换行

```text
$ae-layout-qc
这些型号能放一行的都放一行。
别缩字号，双行文字作为整体上下居中。
同类信息板全部检查，列出改了哪些行。
```

用实际字体和可用宽度试排，扣除图标和内边距。保护型号、单位和刻意断句，复测文字与底框中心。

#### 07　末行像被切掉

```text
$ae-layout-qc
最后一行的圆角和描边像被切了。
把同类卡片的间距和底边全查一遍，
允许导出检查帧，先别改工程。
```

逐对测间距，查看末行、预合成边缘、遮罩和最终像素。按合成与图层列出异常位置。

#### 08　同一内容做带图和纯文字两版

```text
$ae-layout-qc
同一份产品清单做带图和纯文字两版。
纯文字版收回图片占的空间，卡片顶部对齐。
只剩一条产品也别放大，下面可以留空。
```

两版分别核对产品数量、顺序、列起点和字号。用最长型号和最少条目的卡片检查留白。

<a id="ask-motion"></a>

### 改稿与动效

#### 09　调整顺序后保留入场动画

```text
$ae-layout-qc
我在 Pen 里加了一行、删了一行，还换了顺序。
把改动同步到 AE，动画要跟着原来的产品走。
先列出增删和匹配关系，有歧义就停。
```

用已保存的画板和上次同步记录比对行 ID。区分新增、移除和换序，回看改稿前后同一产品的关键帧。

#### 10　重画标题后找回原动效

```text
$ae-layout-qc
我在 Pen 里删掉旧标题又重画了一次。
想沿用原来的入场。先列出能接回的文字层，
我选好之前不要同步。
```

在自由画板的「绑定」里核对消失的旧文字和新文字。列出候选与依据，名称相同也不自动配对。

#### 11　把 AE 改稿回传到 Pen

```text
$ae-layout-qc
AE 里我改了标题和静态位置，Pen 也有人改过。
先查冲突，能回传的另存为 Pen 副本。
保留我的原稿和动画。
```

对照上次快照和两端保存稿。同一字段有冲突时停下，列出两边的值。动画和 AE 专属效果留在工程里。

#### 12　检查能否读完再换场

```text
$ae-layout-qc
左右屏每五秒换一组，前一秒半出完包装。
中屏持续显示。检查左右两组最后一行
能看多久，淡出时有没有遮挡。先给报告。
```

从最后一项到位算到遮挡或淡出开始，分两组列出留读窗口。五秒减去一秒半只是上限，还要扣掉提前淡出的部分。

## 先看怎样算居中

正文左对齐时，保留统一的文字起点。把双行字当作一个整体，取可见字形最上和最下边的中点，与行底框的垂直中点比较。文字层的锚点不能代表这个中点。

![字形居中示意。左侧 Ag 的下缘碰到底框，右侧按整体墨迹高度居中](assets/alignment.png)

先试最长的两行，再让短行沿用同级字号。检查间距时，用下一框上沿减去上一框下沿。行高不同时，中心点等距仍可能使框间空隙不一。末行还要留出半个描边和批准的底边距。

## 离线试一次

下面的命令用 Windows PowerShell。在仓库根目录运行，保留同一个窗口。几何示例只需 Python 3.10+，无需启动 AE。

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

## Pen Desktop

**v1.3.0 推荐入口**　先看[完整安装与验收](../references/install.md)。它会安装智能体 Skill、生成面板、识别实际 AE 版本，并按需处理 Pen。完成自动安装后跳过下方手动生成步骤。

### 手动安装常驻面板

将下载包解压到长期保留、可写的目录。安装依赖后，在含 `SKILL.md` 的目录运行以下命令。

```powershell
$panelDir = (Resolve-Path -LiteralPath (Read-Host "仓库外已获准的面板输出目录") -ErrorAction Stop).Path
python -B scripts/pen_shortcut.py panel --mode canvas --out "$panelDir/Pen AE Layout QC.jsx"
```

1. 生成器会把本机 Python 和脚本位置写入 JSX。请保留原目录，勿分享生成的文件。若文件已存在，先备份并换一个空的输出位置。
2. 保存工程，退出 AE。把新文件以 `Pen AE Layout QC.jsx` 为名复制到对应 AE 版本安装目录下的 `Support Files\Scripts\ScriptUI Panels`。已有同名文件先备份到脚本目录外。写入安装目录可能需要管理员权限。
3. 重启 AE，打开 **Window（窗口）→ Pen AE Layout QC.jsx**。向下滚到菜单末尾的脚本列表，跳过 Extensions 子菜单。拖动标签页到侧栏，选择 **Window → Workspace → Save as New Workspace** 保存布局。临时运行脚本只会打开浮窗。
4. 选「自由画板」或「信息板模板」，选择已保存的设计稿和顶层画板。只开一个 AE 实例。单画板首次同步用空工程，点「差异」看预计变更，再点「同步到 AE」。向已有工程追加画板时，使用下方的多画板入口。

窄面板里悬停查看图标提示。极小尺寸下可点「更多」。点击状态区打开「运行详情」。「打开当前版」从空工程打开当前工作稿，「回退」返回上一版。自由画板下的「版本与审核」（窄面板显示「版本」）可查历史、创建方案与审核。更新脚本或迁移 Python 后请重新生成并安装面板。

### 选择工作模式

**先选稿件类型。** 海报、组件和非模板图文用「自由画板」。[跟着轨道海报做一次改稿](../references/studio.md#轨道海报)，练习跨组移动、重连、复用与回传。已有项目先保存所有修改，升级后重新生成面板。为面板和快捷键加 `--mode canvas` 可直达自由画板。

**导入多张画板。** 保存现有 AE 工程或从空工程开始。打开「自由画板 → 选择画板」，默认按画板自身尺寸创建独立合成。点「追加所选」导入一张，或点「全部导入」导入所有顶层画板。要放到同一条时间线，在「导入目标」选择已有合成或新建自定义合成。导入会另存副本，已有画板保留原动效。[查看放置方式和副本位置](../references/studio.md#multi-board)

**列表里有画板，AE 工程仍为空？** 「待导入」表示已读到列表。点「追加所选」或「全部导入」。默认「仅本地」直接读取保存稿或复用本地记录，遇到不支持的节点会停止。只有主动选择「本次 Pen 实测」才会为这次导入连接 Pen，可能消耗额度。[本地读取与 MCP](../references/install.md#pen-local)

| 想做什么 | 在面板怎么操作 |
| --- | --- |
| 保留原动效 | 选择文件与画板 → 差异 → 同步到 AE。重画产生新 ID 时先到「绑定」重连 |
| 回传静态修改 | 保存 AE → 回传到 Pen → 核对副本 → 保留生成的文件名同步一次。首次同步前避免改动回传字段及其坐标关系 |
| 比较画面 | 对照 → 查看对照 → 点选热区。参考图取上次同步的 Pen，AE 优先取第 3 秒，按文字到位与可见时间调整，见报告中的时刻 |
| 审核改稿 | 版本与审核 → 选中方案的待审末版 → 查看差异。核对基准和未覆盖项，播放确认后再采用或填写退回原因。采用只更新确认稿 |
| 切回旧工程 | 版本与审核 → 选中目标版本 → 切换版本。Pen 原稿和确认稿保持不变 |

下列步骤仅针对「信息板模板」。该模式提供行级编排与时间选项，自由画板的绑定、对照、回传按钮会变灰。

**保存 Pen 稿件后，在 AE 点「同步到 AE」，或在 Pen 按 Ctrl+Alt+F9。** 下文先配置面板，再介绍可选的临时快捷键和分步命令。使用 Pen 专用流程时跳过前文的 `config.json` 和 `measure --isolated`。

[离线查看流程图](diagrams/pen-bridge-zh-cn.html) · [打开样例源文件](../examples/pen-demo.pen) · [查看模板结构与限制](../references/pen.md)

### 1. 准备工作副本

本例环境为 Windows、Pen Desktop 2.0.5、After Effects 27.0 和 Python 3.10+。确认两端能用微软雅黑常规和粗体。AE 需要支持 ExtendScript 并允许脚本写文件。先启动 Pen 桌面客户端，**只打开一个 AE 实例**，首次导入使用独立的空白未命名工程。

在仓库外新建一个本地可写的空目录，避开网络盘和目录链接。用 PowerShell 打开仓库根目录，激活自己的 Python 虚拟环境。运行以下命令时输入刚建好的目录路径，不加引号。后面继续用同一窗口。依赖已装好可跳过最后一行。

```powershell
$run = (Resolve-Path -LiteralPath (Read-Host '输入仓库外的空目录路径') -ErrorAction Stop).Path
if (($run + '\').StartsWith(((Get-Location).Path + '\'), [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a folder outside the repository'
}
if (Get-ChildItem -LiteralPath $run -Force -ErrorAction Stop) { throw 'Choose an empty folder' }
Copy-Item -LiteralPath 'examples/pen-demo.pen' -Destination $run -ErrorAction Stop
python -B -m pip install -r requirements.txt
```

### 2. 在 AE 面板中首次同步

在 Pen 打开并保存 `$run` 中的 `pen-demo.pen`。画板“星空导览”的 ID 是 `NightBoard`。从仓库根目录执行一次下列命令。

```powershell
$doc = Join-Path $run 'pen-demo.pen'
python -B scripts/pen_shortcut.py panel --out "$run/PenSync.jsx" --file "$doc" --board NightBoard
```

1. 从「窗口」打开已安装的常驻面板，或用 **文件 → 脚本 → 运行脚本文件** 临时运行刚生成的 `PenSync.jsx`。选「信息板模板」。
2. 核对文档和画板 ID。换稿点文件夹图标，多画板时点叠层图标选目标 ID，单画板可留空。点 **差异**，首次应看到尚未绑定、预计新增 3 行。这里比较已保存的行数据，完整的排版和动效检查在同步时执行。
3. 在「设置」确认 **智能重排** 和 **2.5 秒**，点「应用设置」，再点 **同步到 AE**。等待采集、导入、另存、重开和复检完成，期间不要编辑或切换工程。空目录首次成功会得到 `Pen_V01.aep`。打开第二行预合成，检查原生文字“星光观测站（北区）”在原字号下合为一行，再播放入场。
4. 后续使用当前验收版或全新空工程。先保存 AE 手调，再保存 Pen 改稿。同步成功才更新当前版本。画板、素材和选项均未变时会跳过重复导入。**回退**只切换 AE 工程和当前版本记录，Pen 原稿保留。下次同步前确认 Pen 仍是想要的版本。

`PenSync.jsx` 包含本机路径，请勿分发。移动 Python 或脚本目录后，改用新的输出文件名重新生成。仅使用自己核对过的源稿和脚本。

### 3. 改动行数和顺序

试一次 **3 行 → 2 行 → 3 行**。在 AE 信息板合成里，将第二行动画层改名为 `My entrance` 并保存。在 Pen 把第二行整体移到第一位，删除原第三行，保存后同步。检查改名的动画层跟着原内容移动，旧第三行已停用。再复制一整行，保留 Pen 给副本生成的新 ID，改短文案后保存并同步。检查新行是否按顺序入场。

| 在 Pen 的操作 | 同步结果与限制 |
| --- | --- |
| 调序、改字或改行间隙 | 按行 ID 找到原来的定位层、动画层和行预合成。直接移动原行，保留文字等子节点 ID。不能用改名字来恢复身份。 |
| 增加、删除、恢复 | 每板保留至少一行来自上版的原行。删除会停用并归档。用相同 ID 和原结构恢复时可重新启用。重建的副本有新 ID，会作为新增行处理。 |
| 更换图片 | 旧图留在原处，新 PNG 换一个文件名并在 Pen 更新原图片节点的相对路径。覆盖旧图会使素材检查失败，影响历史稿复验。 |

模板支持 A 板和可选 B 板，每板 1–32 行。行数限额不代表空间足够。先按最大行数留出版面，检查最下面的文字、圆角与边距。保持画板、面板、原行尺寸和层级不变，不跨板移动。**同一目录、同一画板 ID 共用一条版本链**，单改文件名不能隔离项目。独立项目使用不同目录。

| 动效模式 | 已有行 | 新行 |
| --- | --- | --- |
| 智能重排 `smart` | 按新顺序整体平移位置与透明度关键帧，保留曲线 | 按新位置分配入场时间 |
| 锁定时间 `locked` | 保留原入场时刻，调序后可能不再从上到下出现 | 按新位置分配入场时间 |
| 手动控制 `manual` | 保留原入场时刻 | 静止，首次导入也不生成入场动画 |

合成为 4 秒、30 fps。前两种模式下，新行优先参考本板上一版首个保留行的适用入场动画，否则使用 1 秒默认模板。入场窗口为 1–3 秒，默认 2.5 秒，按整帧分配。智能重排会预留 30 帧给单行动画，剩余帧数至少要达到行数减一。例如 8 行至少需要 37 帧。每行时间较长或另有缩放、旋转动画时先试锁定时间，复核实际播放。

### 4. 留在 Pen 用快捷键同步

在 PowerShell 运行以下命令，核对窗口里显示的绑定文档和画板。此窗口需保持打开。

```powershell
python -B scripts/pen_shortcut.py hotkey "$doc" --board NightBoard --mode smart --duration 2.5
```

先保存 AE 工程，再到 Pen 保存绑定的画板，按 **Ctrl+Alt+F9**，结果显示在终端。快捷键只在 Pen 位于前台且窗口标题与绑定文件名一致时临时注册。它始终同步命令指定的文档和画板。窗口标题无法区分不同目录的同名稿件，请核对终端显示的完整路径。回到终端按 **Ctrl+C** 停止，换稿或换模式时重新启动。若窗口标题不匹配或快捷键已被占用，直接使用面板。

### 5. 高级选项

若刚运行过热键，先在终端结束监听。以下命令按需单独运行。先只读查看差异。

```powershell
python -B scripts/pen_sync.py diff "$doc" --board NightBoard
```

核对差异和目标工程，再同步。

```powershell
python -B scripts/pen_sync.py sync "$doc" --board NightBoard --mode smart --duration 2.5
```

已有验收版时，可从空工程打开当前版。

```powershell
python -B scripts/pen_sync.py open "$doc" --board NightBoard
```

- 在 `sync` 命令末尾追加 `--previous V02`，可从同目录、同画板且已验收的手动版本接入。替换为实际版本号，接入后省略此参数。指定断句加 `--keep NightLabel2`，传入文字节点 ID。
- `python -B scripts/pen_sync.py rollback "$doc" --board NightBoard` 回到上一个已验收版本。加 `--target V01` 可选取同一版本链中的已验收版本。保留 `核验` 目录、原始素材和各版工程。
- 非默认安装位置可在 `pen_sync.py` 的同步命令中追加 `--ae` 和 `--server`，分别传入已打开的官方 AfterFX.exe 和 Pen 桌面 MCP 程序的绝对路径。`pen_shortcut.py panel` 和 `hotkey` 不接受这两个参数。需固定 MCP 程序时，按[安装或修复](../references/install.md)记录，再从安装后的 Skill 运行。

#### 手动分步联调

如果要逐步检查采集和回读，重新按第 1 节准备**另一空目录**，使用以下流程。已用面板生成过的版本不能原名重建。手动流程不会自动推进面板的版本记录。

**手动联调流程图**

![从 Pen 采集、字形测宽到 AE 导入、改稿和重开复检的分支流程](diagrams/pen-bridge-zh-cn.svg)

##### A. 采集 V01，生成导入脚本

在 Pen 中打开 **`$run` 里的 `pen-demo.pen`**，确认画板“星空导览”有三行，第二行“星光观测站”和“（北区）”分开显示。保存。采集期间先别改稿。

```powershell
python -B scripts/pen_capture.py "$run/pen-demo.pen" V01 --board NightBoard
if ($LASTEXITCODE -ne 0) { throw 'Pen capture failed' }
python -B scripts/pen_bridge.py prepare "$run/核验/V01_layout.json"
```

- `--board NightBoard` 指定画板 ID。单画板可省略，多画板要指定。若 Pen 安装位置不同，在采集命令末尾追加 `--server` 和本机官方 Pen MCP 可执行文件的完整路径，用引号括起路径。
- 打开 `$run/核验/V01_Pen.png`，核对 1× 参考图。旁边的 `V01_layout.json` 记录节点和实际边界。成功后应在 `$run` 看到 `Pen_V01.jsx`。
- 默认按原样式实测合行后的字形。要保留作者指定的断行，在**首次执行这条 `prepare` 命令时**追加 `--keep NightLabel2`。它指向文字节点，后续使用 `--previous` 同步时，同一文字 ID 会继承指定的断行。下面按默认合行演示。

##### B. 在 AE 中建立可编辑图层

确认 `prepare` 成功，检查本机生成的 JSX 和其中的画板数据。**只运行本机从可信输入生成并核对过的脚本。** 在独立 AE 实例中确认当前工程全新、未命名、无项目项、无未保存修改。选择 **文件 → 脚本 → 运行脚本文件**，选 `$run/Pen_V01.jsx`。

工程自动另存为 `$run/Pen_V01.aep`。等 `核验/V01_status.txt` 出现 `DONE V01`，确认 `V01_AE.json` 和 `V01_AE.png` 都可以完整打开。定帧写入可能稍后完成。

核对三处。打开第二行预合成，查看“产品名称”是原生文字层。按默认设置，“星光观测站（北区）”应合成一行，保持原字号并垂直居中。回到信息板合成，逐行查看入场位移和透明度关键帧。静态定位在父层，入场动画在子层。Pen 原稿保持原断行，两张图在这里允许有差异。

##### C. 重新打开 V01 后验收

先生成复查脚本。

```powershell
python -B scripts/pen_bridge.py readback "$run/核验/V01_layout.json"
```

关闭已保存的测试工程，重新打开 `$run/Pen_V01.aep`，不要改动。用相同菜单运行 `$run/Pen_V01_reopen.jsx`。等 `核验/V01_reopen.json` 和 `V01_reopen.png` 都写完，再运行下条命令。

```powershell
python -B scripts/pen_bridge.py check "$run/核验/V01_layout.json"
```

确认检查通过，再将重开定帧与 AE 初次定帧对照，播放完整入场。命令失败、图像未生成或有缺测时，先查下方的故障表。

##### D. 修改文案，验证动效保留

1. V01 验收通过后，在 AE 信息板合成中选中第二行带位置和透明度关键帧的预合成图层。把**这一层**改名为 `My entrance`，保存 V01。不要改层注释、父级或预合成结构。
2. 在 Pen 的同一工作副本中将第一行“星云巡天台（东区）”改为“星云巡天台（南区）”，保存。也可将 `A.list` 的 `gap` 从 14 改为 16。直接改原节点，避免重建节点导致 ID 变化。
3. 执行以下两条命令，确认输出 `Pen_V02.jsx`。

```powershell
python -B scripts/pen_capture.py "$run/pen-demo.pen" V02 --board NightBoard
if ($LASTEXITCODE -ne 0) { throw 'Pen capture failed' }
python -B scripts/pen_bridge.py prepare "$run/核验/V02_layout.json" --previous V01
```

在 AE 中打开已保存且没有待保存编辑的 **`Pen_V01.aep`**，运行 **`Pen_V02.jsx`**。核对自动另存的新工程 `Pen_V02.aep`，等 `核验/V02_AE.json`、`V02_AE.png` 和成功状态就绪。再生成复查脚本。

```powershell
python -B scripts/pen_bridge.py readback "$run/核验/V02_layout.json"
```

关闭并重新打开 `Pen_V02.aep`，运行 `Pen_V02_reopen.jsx`，等 `核验/V02_reopen.json` 和 `V02_reopen.png` 写完。

```powershell
python -B scripts/pen_bridge.py check "$run/核验/V02_layout.json"
```

看第一行的“南区”是否生效，第二行是否仍叫 `My entrance`。如果只将间隙增加 2 px，第三行的静态位置应下移 4 px。对照两版的局部动画关键帧和实际播放效果，避免把整行位置的合理变化当成动画漂移。

##### 两次实测画面对照

| Pen 原稿 · V01 | AE 改稿重开 · V02 |
| --- | --- |
| ![东区，第二行的北区另起一行](assets/pen-before.png) | ![南区，第二行的北区合回同一行](assets/pen-after.png) |

示例中，第二行合并后的字形宽约 266.39 px，可用宽度为 648 px。字号不变，AE 把“（北区）”接回产品名。第一行的地区变化来自 Pen 改稿。

##### 可选步骤 · 另存修订后的 Pen 稿

默认演示中，若 V02 的 `check` 通过且 `merged` 有记录，保持采集时的原文件不变，执行以下命令。

```powershell
python -B scripts/pen_bridge.py repair "$run/核验/V02_layout.json" --file "$run/pen-demo.pen"
```

打开同目录新生成的 `pen-demo-V02-reflow.pen`。它只移除已验证可合行的换行符。以新文件名采集 V03，使用 `--previous V02` 再走一次导入、重开和检查。原稿已变化时，先重新采集并验收。旧版带图快照若缺少素材摘要，请先重新采集原版。

<a id="sync-recovery"></a>

### 6. Pen 流程故障排查

**等待超时或关窗后，先核对上次操作。** 关闭同步浮窗可能只停止进度查询，AE 仍在处理。

1. 打开面板，点击状态区查看「运行详情」。核对上次操作的稿件、画板和票据，确认 AE 当前工程路径、保存状态与版本记录。可再次点击状态区刷新。保留 `work` 与 `核验`，不要删锁或重复点击同步。
2. 任务开始满 10 分钟仍待核对时，详情中可出现「已核实任务结束」。只有确认任务确已结束并核对工程后才点它。该操作只解除面板等待，不会取消或重发任务。
3. 若提示切回原模式与画板，先保护未保存的修改，再按提示打开已记录的工作版或空工程。看到「本次仅核对，未重发」时，先检查历史里是否已经有目标版本，仍需执行才重新操作。

**同步后有警告时，按提示决定下一步。** 「有新改动」表示源稿或引用素材在采集后改变，本次保留采集版。核对新内容后再同步。「待复核」表示未能重新读取源文件或素材，先查路径和权限。回退失败时以提示和实际打开的工程为准。若恢复失败，先保留当前修改，避免覆盖旧工程。

| 现象 | 处理 |
| --- | --- |
| 采集超时或画板不一致 | 确认 Pen 客户端已打开本次副本，先保存，再核对 MCP 路径、画板 ID 与字体。 |
| 提示断行含义不明或字形放不下 | 对照原稿恢复英文词间空格。指定断行用 `--keep` 和文字 ID。核对字体、字号和右边距，放不下时回 Pen 调整版面。 |
| 找不到工程、缺少定帧或 AE 报错 | 查 `核验` 里的本版 `_status.txt` 或 `_reopen_status.txt`。核对当前 AE 工程、保存状态、字体和写入权限，等 PNG 完成后再检查。 |
| 手动分步联调时输出已存在 | 保留前次输出，使用未占用的版本号重新采集和生成，后续命令同步替换编号。`--previous` 仍指向最近一次通过验收的旧版。 |
| 节点或层级冲突 | 保留前版。检查原行和子节点 ID、定位父层、行预合成及注释。若整组重建或要改行框尺寸，请在另一目录首次导入。 |
| 工程不匹配或同步中断 | 先核对 AE 中打开的文件和未保存改动。若当前是未通过的候选工程，保留日志，检查本次变更后再恢复上次验收版。等待超时时不要连续点击或强行清锁。 |
| 静态行切到智能重排时提示 Static row | 先给提示中的原行添加位置或透明度入场关键帧并保存 AE。希望保持静态可用锁定时间或手动控制。 |
| 提示 Panel transform、Wrong panel source 或 Hidden or retimed panel | 核对总合成里信息板的来源、显示开关、父级、位置、缩放和起止时间。恢复导入时的面板设置。 |
| 额外动效或画面错位 | 先回看原工程的运动曲线。静态位置由父层控制。锁定时间只保留时序，无法解决图层关系冲突。 |

本流程面向模板内的行级位置和透明度动画。保留 AE 层注释、源预合成、父子关系与工作时段。文案和排版请在 Pen 中修改。AE 手改源文字或定位层可能触发冲突检查。表达式、轨道遮罩、源文字动画和复杂插件效果不在保留承诺内。切勿将工作目录中的客户文案、图像或可执行脚本公开。
