# 自由画板 · Free canvas

[完整练习与动态自检 · Walkthrough](workflow.md)串起底图、排版、动效、引线、改稿和回传。面板「设计建议」可查本机规则，「动态自检」能定位当前合成中的问题并导出报告。

选中 AE 点文本后，可从面板进入[文字动效 · Native text motion](text-motion.md)，在副本试播，再回原合成应用。

选中产品的二维实体层后，可用[智能标注 · Linked callouts](callouts.md)生成编号与跟随引线。改稿后复核产品对应关系和动态遮挡。

[English](#english) · [完整安装](install.md) · [信息板模板](pen.md) · [同步流程图](../docs/diagrams/studio-zh-cn.svg)

> **v1.3.0** · 已安装常驻面板时，可从「窗口 → Pen AE Layout QC.jsx」打开，跳过下文临时运行浮窗的步骤。选「自由画板」，指定练习文件与画板。面板太小时从「更多」进入。[玻璃材质与环境光](glass.md)介绍底板选层、预检、预览和副本限制。

单画板首次同步前请保存工作，另建空工程，不添加合成。选择稿件和画板，点击「同步到 AE」。缺少字体时，核对原字体和替代字体后再决定。取消可先安装原字体。替换只影响 AE，文字仍可编辑，字宽和换行需复核。组件、变量或缺少可用替代时请安装原字体。非标准字重会映射至最近的标准档位，距离相同时取较细一档。要让铺满画板的子图层保留圆角，请在 Pen 开启画板裁切。

**带描边的渐变画板**　顶层画板需要单独导出背景时，插件将渐变和描边保存为一张透明 PNG，按合成边界裁切，文字和子图层分开同步。转移项目时请保留同目录的 `核验/media`。如果提示内部图层的描边可能被裁掉，请按图层 ID 找到该图层，核对后改用内描边。

<a id="multi-board"></a>
## 追加画板或全部导入

1. 保存 Pen 稿。只打开一个 AE 主窗口，使用空工程或已保存的工程。PR 可以保持打开。若已导入第一张画板，保留该工程打开，保存所有修改。
2. 在「自由画板」选文件，打开「选择画板」。按下表选「导入目标」。
3. 选中下一张，点「追加所选」。要导入稿件中的所有顶层画板，点「全部导入」。这两个按钮直接导入。「仅选择」或双击只选中单张画板，供后续同步使用。

**读取方式**　「待导入」表示已读到画板列表。默认的「仅本地」优先复用匹配的记录，否则直接解析保存稿。稿件需为 JSON 格式的 .pen，引用图片也要保存在本机。支持自动布局、同文件组件、变量及常用效果。外部组件、脚本节点或缺失素材可能阻止导入。可先在源文件副本里简化相关节点，再保存重试。

**核对结果**　查看新增、复用、直读数量，检查字体替换后的换行、局部 PNG 和玻璃效果。没有 Pen 参考帧时，重开核验只检查 AE 保存结果。需要官方参考时，在「读取方式」单独选择「本次 Pen 实测」，这可能消耗 Pen 额度。只有此时才需要排查 Pen 桌面端及「设置 → MCP」。

| 导入目标 | 导入结果 |
| --- | --- |
| 按画板自身尺寸（默认） | 每张画板各有一个可编辑合成，宽高取自画板。 |
| 放入已有合成 | 从普通合成中选择，同名时核对 ID。带有 `PenQC.` 画板标记的合成不能作为目标。 |
| 新建自定义合成 | 输入名称，宽高各填 4 至 30000 的整数，帧率为 1 至 99，时长从 1 帧到 10800 秒。 |

后两种方式会把每张画板作为独立的预合成图层从第 0 秒开始叠放，默认「原尺寸居中」。图层时长取画板合成和目标合成中较短的一个。画板大于目标时可选「等比适配并居中」。多层重叠时，在时间线上调整位置或入点。

导入按当前工程中的画板 ID 复用已有合成，保留原动效，不刷新内容。同一目标里已放置的画板会跳过。若工程里有同一画板 ID 的多个合成，先在副本中核对重复项。

有改动时，插件在 Pen 稿旁另存组合副本，例如 `Pen_Import_001/Pen_Import_001.aep`，再重开核验。继续追加时保持该副本打开。转移工程时请保留整个目录和先前工程所依赖的素材。

组合副本与单画板版本记录分开。要同步改稿、回传到 Pen 或审核单画板版本，请打开对应的单画板工作工程。

## 版本历史、方案分支与修改审核

主面板的状态行显示方案、当前工作版、确认稿和待审数。待审数只统计各未归档方案中仍可审核的末版。假设同一方案从 V07 改到 V08，选中 V07 时点「查看 V08」只会定位列表，不切换工程。只查历史时看列表即可。[版本与审核](versions.md)说明哪些操作会写入记录。

1. 保存 Pen 和 AE，在「自由画板」同步。点击「版本与审核」（窄面板显示「版本」）可按方案筛选，查看缩略图、来源版本、说明、修改来源、日期和状态。「编辑说明」可写明改动和原因。新同步版初始为「待审核」，通过重开检查不会自动获得人工确认。旧记录保留为「历史版本」，首次查看差异后会补缩略图。
2. 选中一个版本，点「新建方案」并命名。工具从当时的 Pen 快照派生同目录的独立设计文件，另存引用图片和 AE 工程，保留原稿、确认稿与原方案。编辑面板指向的副本，保存后同步。首个副本标为「起始副本」，有新改动后再审核。切勿改名或混用方案文件。旧版没有独立 AE 快照时，只能沿用当时留存的工作工程。
3. 选择方案的待审末版，点「查看差异」。本地报告优先对比确认稿，没有确认稿时对比来源版本。首版没有基准时只显示单幅。拖动分割线，按图层名、ID 或属性筛选。列表里的「对上版」始终相对直接来源。先核对两边的取样时刻，再看「已收录」「未覆盖」「采集异常」及「人工复核」。新记录可比较 AE 自建层的时段、变换与缓动，以及可读取的效果参数。即使静帧相同，曲线也可能变了。旧记录缺少数据时，另查原工程、遮罩、嵌套合成和实际播放。
4. 回到「版本与审核」点「采用版本」或「退回修改」。退回需填写原因，原确认稿保持不变。采用会更新唯一的确认稿标记，保留先前的决定，不自动切换当前工程，也不合并单独图层。改过说明、工程或对照基准后需重新查看差异。保存了 AE 动画时先同步成新版本，可回传的静态改动先回传到 Pen 副本。退回后继续编辑并同步即可重新送审。
5. 「切换版本」打开对应 AE 工作文件，跨方案还会切换 Pen 路径。不会改写 Pen 内容。同方案试排旧稿请用「新建方案」。「当前」表示打开的工作版，「确认稿」表示最后一次人工采用的同步快照。重开工具后可用「打开当前版」找回路径。「归档方案」保留文件，可以再派生。仅可归档不含当前版或确认稿的方案，须选中该方案末版。

**存储与兼容。** 每次同步保留一份额外的 AE 快照。分支复制引用图片。项目转移时保留同目录的全部方案、素材、工程、`work` 与 `核验`。不要用旧版本工具写入升级后的项目。离线报告内含真实画面，仅在本机审阅。原有 V01–V99 编号范围适用于同目录的全部方案，达到上限请另建目录开展新一轮工作。

**其他工具接入。** 用[独立海报样例](revision-adapter.md)在纯 Python 中验证分支、对照、过期预览和审核决定。文件校验和失败恢复由接入工具负责。

## 轨道海报

**想试一次保留动效的改稿，先做这组练习。** 在 Windows 打开 Pen Desktop 和一个空白的 AE 工程。保存所有正在编辑的内容。用已安装依赖的 Python，在 Skill 根目录运行以下 PowerShell 命令。按提示输入仓库外已获准的本地父目录，脚本将在其中新建练习目录。若已存在同名目录，换一个未用名称。下文每组练习都遵循这个约定。本例使用微软雅黑与 Arial。

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "已获准的练习父目录") -ErrorAction Stop).Path
$run = Join-Path $baseDir "Pen-Orbit-06"
python -B scripts/pen_roundtrip_demo.py "$run"
if ($LASTEXITCODE -eq 0) {
    $doc = Join-Path $run "orbit-0.pen"
    python -B scripts/pen_shortcut.py panel --file "$doc" --board Orbit --mode canvas --out "$run/PenSync.jsx"
}
```

1. **首次分层。** 用 Pen 打开并保存 `orbit-0.pen`。在 AE 选择「文件 → 脚本 → 运行脚本文件」，运行练习目录里的 `PenSync.jsx`。「自由画板」模式下，文件夹图标选文档，叠层图标选顶层画板。选 `Orbit`，点「差异」再点「同步到 AE」。首次应生成 `Pen_V01.aep`，包含 61 个设计节点。一个节点可以由多个 AE 图层协作，时间线的层数会更多。
2. **给第一版加动画。** 在这个工程中运行同目录的 `OrbitMotion.jsx`。它只在指定的初版练习工程里加关键帧，停在 0.4 秒，可一次撤销。拖动时间线，看看标题、读数和 36 条路径。手动保存 AEP。练习脚本不需要在正式项目中运行。
3. **保留原层并复用动效。** 面板点文件夹，换到同目录的 `orbit-1.pen`，保持 `Orbit`。点「差异」，再点「绑定」。左栏是新增目标，右栏是来源。两个搜索框都可按名称或 ID 筛选，清空就能恢复列表。按下表各点一次「加入列表」。最后点「用于本次同步」，再点「同步到 AE」。普通同 ID 改稿直接同步即可。修改文档、画板或稿件内容后重新检查配对。

| 绑定模式 | 先选新目标 | 再选原来源 | 预期 |
| --- | --- | --- | --- |
| 重连重画对象 | `TitleNew` | `Title` | 新组里的标题仍用原层，字号从 106 改到 96，保留 0.8 秒入场 |
| 复用已有关键帧 | `Counter` | `Value` | 原读数仍在，新读数获得相同的局部变换关键帧 |

4. **实测。** 新版应有 64 个设计节点，旧说明归档。看第 0、12、24 帧的标题、轨道和读数。点「对照」→「查看对照」，选 1∶1 检查文字。点「版本与审核」可切换回 V01，再选 V02，Pen 稿不随之回退。失败过的同步可能跳号，以面板标为「当前」的记录为准。
5. **从 AE 带回修改。** 在最新 AE 验收稿里改 `Caption` 的文字，保存，再点「回传到 Pen」。在 Pen 检查同目录下新开的 `Pen-from-AE-Vnn-xxxxxxxx.pen`。如未自动打开，手动打开提示里的副本。原 Pen 稿保留。先用**这个文件名**、同一画板和同一 AE 版本同步一次。确认只移动了一次、原动画还在，然后继续改稿。不要先另存、重命名或删去 `核验`。

要复测极端插值，可在另一个空目录按相同步骤运行生成命令并加 `--stress`。该脚本为 `Value` 设置游移位置、保持透明度与先缓动后保持的旋转。复用后对比两层 0.4 秒的旋转入速度 −5、影响 55% 和游移帧。动效按合成时间复制，图层起始、入出点和拉伸不复制。

### 命令行复现

做完第 2 步后，也可直接运行下面的命令代替第 3 步，使用同一个练习目录。输出中的 `report` 指向离线网页。

```powershell
$next = Join-Path $run "orbit-1.pen"
python -B scripts/pen_canvas.py boards "$next"
python -B scripts/pen_canvas.py diff "$next" --board Orbit
python -B scripts/pen_canvas.py mapping "$next" --board Orbit
```

确认差异和上述两组配对后，单独运行下方同步命令。同步成功后才能对照。

```powershell
python -B scripts/pen_canvas.py sync "$next" --board Orbit --bind Title=TitleNew --reuse Value=Counter
if ($LASTEXITCODE -eq 0) {
    python -B scripts/pen_canvas.py compare "$next" --board Orbit
}
python -B scripts/pen_canvas.py status "$next" --board Orbit
```

### 如何选择与复核

- **重连与复用。** 重连要求旧对象已从新稿消失，新节点类型相同。名称、尺寸和位置只提供候选。复用要求来源仍在，目标是新节点。只复制位置、缩放、旋转和不透明度已有的关键帧。预合成逻辑、插件、表达式、父组动画、静态值和 AE 自建层不会被复制到新对象。一个源可以供多个新对象复用。
- **跨组。** 同一画板内同 ID 换组会重新连接定位父层。换组或复用时，两边继承的动画不同时默认停下。接受局部曲线跟随新父组后，勾选「跟随新组的动画」或加 `--follow`。这会改变屏幕轨迹或叠加后的透明度。涉及分离维度、轨道遮罩、自定义表达式或 3D 层时，先隔离并检查。复杂未支持的关系会中止。
- **回传范围。** 可逆字段包括普通文字、字号、水平对齐、简单实色、字距、显式行距、部分实例的文字覆盖、简单矩形和椭圆的尺寸、圆角矩形的半径，以及自由定位层的静态位移和旋转。字体家族、字重、图像、复杂路径、自动布局内的顺序和几何关系在 Pen 修改。缩放、透明度、已动画化的通道、AE 自建层和效果留在 AE。回传不按播放头烘焙动画。命令为 `python -B scripts/pen_canvas.py pull "$next" --board Orbit --open-copy`。
- **对照口径。** 同步要求 AE 在同一时刻保存与重开像素一致。优先取第 3 秒，按可见受管文字的时间范围和最晚入场到位帧调整。没有共同停留帧时需要分段验收。对照页另比较上次同步时的 Pen 参考帧和 AE 取样帧，黑底白底各算一次，任一颜色通道差值大于 20/255 即标记差异。橙色热区显示局部差异密度，支持拖动、原尺寸与 Esc 取消定位。字体、材质近似和还在运动的物体都会产生差异。对照百分比不能替代播放与交付验收。
- **回传与冲突。** 双方把同一字段改成不同结果时，先核对节点和字段。在一端解决冲突后再回传。首次同步保留生成的副本名，勿改动回传字段或其所在的坐标关系。若已改过，先保留这些编辑。提示回传字段变化、旧回执无法校验或 AE 版本变化时，从已保存的 AE 工程重新回传。首次同步成功后核对位移只应用一次。
- **中断与恢复。** 新稿或素材在采集后变化时，本次保留采集版。超时先点状态区查「运行详情」，按[中断恢复步骤](../docs/guide.zh-CN.md#sync-recovery)核实票据和工程。不要覆盖上版。旧工程缺少原生对齐记录时，首次同步会另存新版本复检。
- **版本和隐私。** 同目录同画板 ID 对应一段历史。保留整个项目目录、`work`、`核验`、本地素材和原始工程。只在可信的本机目录使用。对照页内嵌实际画面，生成的面板记录本机解释器及脚本路径。不要将项目目录或生成的面板上传到公开仓库。

## 快速验证

1. 确认 Windows 上有 Pen Desktop、After Effects、Python 和所需字体。实测版本分别为 2.0.5、27.0、3.13，示例使用 Microsoft YaHei。首次运行前保存所有工作，单独打开一个干净的 AE 空工程。AE 需要允许脚本写文件。仅在自己信任的本地文档和全新目录中运行。
2. 在已装依赖的仓库根目录运行以下命令。按提示指定仓库外的本地练习父目录，已存在同名子目录时换新名称。示例文件含独立 PNG，无须联网生成素材。

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "已获准的练习父目录") -ErrorAction Stop).Path
$posterDir = Join-Path $baseDir "PenStudio-Demo"
python -B scripts/pen_studio_demo.py "$posterDir"
if ($LASTEXITCODE -eq 0) {
    $doc = Join-Path $posterDir "poster-0.pen"
    python -B scripts/pen_shortcut.py panel --out "$posterDir/PenSync.jsx" --file "$doc" --mode canvas
}
```

3. 在 Pen 打开 `poster-0.pen`，保存。AE 菜单选择「文件 → 脚本 → 运行脚本文件」，打开刚生成的 `PenSync.jsx`。确认是「自由画板」，点「差异」，再点「同步到 AE」。单画板的 ID 可留空。多画板填顶层 Frame ID。等待面板显示完成。
4. 在 AE 的「波形」文字层设置一段入场动画。从第 0 帧到第 24 帧，位置从 (0,80) 到 (0,0)，缩放从 95% 到 100%，不透明度从 0 到 100%。设自己喜欢的缓动，保存 AEP。
5. 在 Pen 打开并保存同目录下的 `poster-1.pen`。面板点文件夹选择它，先看差异再同步。标题移到右侧，变为「波形图谱」，字号从 80 到 96。核对文字仍可编辑，关键帧时刻、缓动曲线和入场距离不变。检查图片替换、橙色短线的归档与新建、层序及自己添加的 AE 图层。
6. 从「版本与审核」选择先前同步的工程。Pen 文件保留原样。从空工程回到当前工作稿时，点「打开当前版」。

### 可选的临时快捷键

换稿前，若已在监听旧稿，回到原终端按 **Ctrl+C** 停止。面板选稿不会更新快捷键。在刚才的 PowerShell 窗口重新绑定新稿。

```powershell
$doc = Join-Path $posterDir "poster-1.pen"
python -B scripts/pen_shortcut.py hotkey "$doc" --mode canvas
```

核对终端打印的完整路径。保存 AE，再在 Pen 前台保存 `poster-1.pen`，按 **Ctrl+Alt+F9** 同步。切回 `poster-0.pen` 时此绑定不触发。窗口标题无法区分不同目录下的同名稿，请勿同时打开。结束或再次换稿时按 **Ctrl+C**，换稿后更新路径并重启监听。

## 复杂外观与局部图片

指定仓库外的练习父目录，用下列命令在新目录生成两份频谱练习稿。数据和波形都是合成的。文件还包含一个可复用组件，所以要指定画板 ID `Spectrum`。

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "已获准的练习父目录") -ErrorAction Stop).Path
$run = Join-Path $baseDir "Pen-Spectrum-Lab"
python -B scripts/pen_lab_demo.py "$run"
if ($LASTEXITCODE -eq 0) {
    $doc = Join-Path $run "spectrum-0.pen"
    python -B scripts/pen_shortcut.py panel --file "$doc" --board Spectrum --mode canvas --out "$run/PenSync.jsx"
}
```

1. 在 Pen 保存第一份稿件。用空白 AE 工程运行面板，先点「差异」。这里会列出预计要转图片的节点。组件内的覆盖和变量在实测时展开，具体清单以同步结果为准。
2. 点「同步到 AE」。本例有两个组件实例。它们使用各自的文字和颜色，展开后共 38 个节点。试着单独修改标题的入场动效、移动“采样窗口”，保存。主曲线是可编辑路径，玻璃背景仍会模糊下方的曲线。只把 `Volume` 的多色填充导成局部透明图。
3. 从面板选择同目录的 `spectrum-1.pen`，保持画板 ID。检查标题变化、曲线、换图、圆角遮罩和两个读数。复核旧层的入场运动，播放验证裁切边缘。再选第一份稿同步，检查同一 ID 的归档层是否恢复。

| Pen 内容 | AE 结果 | 检查重点 |
| --- | --- | --- |
| 本地组件与覆盖 | 按实例路径拆出子层，普通文字独立可编 | 删除重建的内部节点可能获得新身份。不要靠同名猜测。 |
| 路径与渐变 | SVG 直线、弧线、二次与三次曲线转贝塞尔。简单竖向双实色渐变转 Ramp | 复杂渐变、组合填色、图标、部分描边只导出该节点的外观。透明图的颜色回 Pen 改。 |
| 圆角图片、裁切框 | 图像蒙版。子层用表达式把裁切框转换到自己的坐标系 | 保留父子链，查看运动中有无穿边。任意矢量蒙版需另行处理。 |
| 投影、背景模糊、玻璃 | AE 投影和受形状约束的调整层 | 按样例近似，折射、边缘高光、透明叠色和两端字体渲染会有差异。组投影取底形。 |
| 高风险内容 | 外部引用、可执行节点、浏览器、非普通混合、富文本或不支持的组合会中止 | 拆开该节点再同步。不会自动把一整组文字合成图片。 |

脚本从已保存的本地文件复制出独立测量稿，在 Pen 打开测量稿，导出后关闭该副本。请先保存原文档。历史工程依赖 `核验/media`，随工程一起保留 `核验` 与 `work`。核验记录里的 `appearance` 列出实例、独立图片和近似效果。手动调整应该放在动画层。不要改写以 `Pen.` 开头的受管效果、蒙版和图形组。

## 改稿约定

| 对象 | 该改哪里 | 边界 |
| --- | --- | --- |
| 版式与内容 | 在 Pen 改正文、字号、位置、图像、颜色或层序 | 同目录和画板 ID 共享一段历史。独立项目分开存放。不要把整个核验目录当作可删缓存。 |
| 动画 | 在 AE 动画层或组控制层调位置、缩放、旋转、不透明度 | 保持定位父层、锚点、绑定注释及继承透明度表达式。旧层保持原时间，新建节点默认静止。 |
| 文字 | 普通横排文字，匹配本机字体。显式分行保留 | 不自动重写海报断句。固定宽度超限时回 Pen 明确断行。字体和行框渲染可能有差异，必须同尺寸对照。 |
| 图形与图片 | 支持实色矩形、圆角、椭圆、分组和相对路径 PNG、JPEG | 图片按 cover、contain 或 stretch 放入独立层。同步保存内容指纹副本，便于还原旧稿。 |
| 增删 | 老节点按 ID 追踪，删除时停用并隐藏 | 原 ID、同类型可恢复。重画后新 ID 默认视为新增，可显式重连。 |
| 局限 | 遇到冲突先保留当前版本，再检查具体 ID | 富文本、外部脚本和第三方动效不保证兼容。组透明度按子层继承，叠加处可能不同。 |

生成的合成为 10 秒、30 fps、方形像素。首次建立后不更改用户的原有关键帧时间。脚本检查身份、位置、文字、动效属性及取样帧保存前后渲染的一致性。最后请对照 Pen 参考帧检查字形和叠层，并实际播放。可见组控制层负责组动画，隐藏的基准层负责排版。用独立新版本处理冲突。失败时检查当前工程与状态文件，避免保存覆盖上版。

## English

**History and review.** In Free canvas, the status line shows the branch, current project, confirmed revision and pending count. Only pending tips of unarchived branches count. Open **版本与审核** (**版本** on a narrow panel). Choosing **查看 V08** from an older row focuses the newer entry without switching projects. **新建方案** forks the selected Pen snapshot with independent assets and a working project. Edit the new Pen file and sync before requesting approval.

Choose **查看差异** on the pending tip. The local report compares against the confirmed revision when available, otherwise the parent. Check the sample times and coverage. New records can include timing and transforms for AE-only layers, keyframe easing and readable effect parameters. Identical stills can hide curve edits. Check missing or unreadable data, masks, nested compositions and playback in AE. If the working AEP differs from the snapshot, sync a new revision. Refresh the comparison after changes to the notes or baseline.

**采用版本** pins the reviewed revision. **退回修改** records a required reason and keeps the previous confirmed revision. Neither switches the active project. **切换版本** opens the working AEP and can change the selected Pen path without rewriting the design. Keep all project files, including `work` and `核验`. Legacy records may lack frozen AEPs. Use the upgraded tool for subsequent writes. All branches in one directory share V01–V99. Start a new directory after V99.

> **v1.3.0** · If installed, use **Window → Pen AE Layout QC.jsx** in place of the floating script below. Choose 自由画板, then select the exercise file and board. Use 更多 (More) in the smallest layout. See [glass and lighting](glass.md#english) for selection, preview and copy limits.

For the first single-board sync, save your work and start with a blank project without a composition. Choose a saved document and artboard, then sync. Review the proposed fonts or cancel to install the originals. Replacements affect editable AE text only. Recheck widths and line breaks. Install original fonts for unresolved instances, variables or unavailable substitutes. Intermediate weights use the nearest standard style, preferring the lighter one on ties. Enable clipping in Pen to keep full-bleed children inside rounded artboards.

**Gradient artboards with strokes**　When the artboard needs a separate background image, the importer saves its gradient and stroke together as a transparent PNG clipped to the composition bounds. Text and child layers stay separate. Keep the `核验/media` folder with the project. For an internal layer flagged for possible cropping, check the layer ID and use an inner stroke.

<a id="multi-board-en"></a>
### Add one board or import all

1. Save the Pen document. Open one AE desktop window with an empty or saved project. Premiere Pro can stay open. If you already imported a board, keep that project open and save your edits.
2. Choose the file in **自由画板** (Free canvas). Open **选择画板** (Select artboard) and choose **导入目标** (Destination) below.
3. Select the next board and click **追加所选** (Add selected), or click **全部导入** (Import all) for all top-level boards. Both actions start the import immediately. **仅选择** (Select only) or a double-click selects one board for a later sync.

**Reading mode**　**待导入** means the saved board list is ready. **仅本地** (Local only) reuses matching records or reads the JSON .pen file and local images directly. It supports auto layout, same-file components, variables and common effects. Missing assets, external components or executable nodes can stop the import. Simplify the affected nodes in a copy before retrying.

**Check the result**　Review the new, reused and directly read counts. Check line breaks after font substitution, raster layers and glass effects. Without a Pen reference frame, reopening verifies only the AE result. For a Pen reference, explicitly choose **本次 Pen 实测** for that operation. This can use Pen quota. Check Pen Desktop and **Settings → MCP** if that connection fails.

| Destination | Result |
| --- | --- |
| 按画板自身尺寸 (default) | Each board gets an editable composition at its original width and height. |
| 放入已有合成 | Pick an existing composition by ID if names match. Compositions tagged with `PenQC.` are excluded as destinations. |
| 新建自定义合成 | Enter a name, integer width and height (4–30000 px each), frame rate (1–99 fps) and duration in seconds (one frame to 10800 seconds). |

The last two options place each board as a separate precomp layer starting at zero. Each layer ends when the shorter of the two compositions ends. Choose **原尺寸居中** to center at original size (default) or **等比适配并居中** to fit proportionally. Adjust layer positions or in points to separate overlapping boards.

Existing compositions in the open project are reused by board ID, keeping their content and animation. A board already in the destination is skipped. If multiple compositions have the same board ID, check the duplicates in a copy first.

If anything changes, the importer saves a separate project beside the Pen document, for example `Pen_Import_001/Pen_Import_001.aep`, then reopens it for verification. Keep this copy open to add more boards. When moving it, keep the entire folder and the media referenced by earlier projects.

The combined project has a separate workflow. Open the original single-board working project to sync a revision, return changes to Pen or review its version history.

[中文](#快速验证) · [Flowchart](../docs/diagrams/studio-en.svg)

### Orbit exercise

Try two real revisions on Windows with Pen Desktop, one empty AE project, Microsoft YaHei and Arial. Save existing work. Run PowerShell from the skill root with the dependencies installed. For each exercise enter an approved local parent folder outside the repository. The generator creates a fresh subfolder there. Choose another name if it already exists.

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "Approved practice parent folder") -ErrorAction Stop).Path
$run = Join-Path $baseDir "Pen-Orbit-06"
python -B scripts/pen_roundtrip_demo.py "$run"
if ($LASTEXITCODE -eq 0) {
    $doc = Join-Path $run "orbit-0.pen"
    python -B scripts/pen_shortcut.py panel --file "$doc" --board Orbit --mode canvas --out "$run/PenSync.jsx"
}
```

1. **Build the layers.** Open and save `orbit-0.pen` in Pen. In AE choose **File → Scripts → Run Script File** and run the generated `PenSync.jsx`. Choose **自由画板** (free canvas). The folder icon selects a file. The stack icon selects a top-level board. Select `Orbit`, click **差异** (changes) and **同步到 AE** (sync). Expect `Pen_V01.aep` with 61 design nodes. A node can use more than one AE layer.
2. **Add motion.** Run `OrbitMotion.jsx` from the same directory. It applies a single undo group to the fresh exercise project and stops at 0.4 seconds. Scrub the title, readout and 36 orbital paths. Save the AEP yourself. This script is only for the demo.
3. **Revise.** Choose `orbit-1.pen` in the same directory and keep `Orbit`. Click **差异** and **绑定** (bindings). Select a target on the left and a source on the right. Search by name or ID in either column. Clear a field to restore its list. Click **加入列表** (add) for each row below. Click **用于本次同步** (apply once), then **同步到 AE**. Ordinary same-ID edits only need sync. Review the pairs again if you change the file, board or design.

| Mode | New target | Source | Expected result |
| --- | --- | --- | --- |
| 重连重画对象 · reconnect | `TitleNew` | `Title` | The same AE layer in a new group. Type changes from 106 to 96 and keeps the 0.8 s entrance. |
| 复用已有关键帧 · copy keys | `Counter` | `Value` | Keep the original readout. Copy its local transform keys to the new one. |

4. **Review.** Expect 64 nodes with one archived legend. Inspect frames 0, 12 and 24. Use **对照 → 查看对照** (compare → view) and **1∶1** to inspect type. Use **版本与审核** (versions and review) to switch to V01 and back to V02. Pen stays unchanged. Failed attempts can leave gaps in version numbers. **当前** marks the current revision.
5. **Take an edit back.** Edit the text on `Caption` in the latest verified AE project, save, then click **回传到 Pen** (return). Check the new `Pen-from-AE-Vnn-xxxxxxxx.pen` in Pen. Open it manually if needed. Sync the copy once **under its generated name** with the same board and AE revision. Check that static offsets apply only once and the original animation remains. Keep the `核验` folder. The original design remains available.

To test mixed interpolation, start the exercise in a new directory and append `--stress` to the generator command. The sample applies roving position, hold opacity and an ease-in/hold-out rotation to `Value`. After copying keys, check both layers for the roving key and the rotation key at 0.4 s with incoming speed −5 and 55% influence. The copy uses composition time and keeps the new layer's own start, in/out points and stretch.

#### Reproduce from the command line

After step 2, run these commands instead of step 3 in the same PowerShell session. The returned `report` path leads to an offline comparison.

```powershell
$next = Join-Path $run "orbit-1.pen"
python -B scripts/pen_canvas.py boards "$next"
python -B scripts/pen_canvas.py diff "$next" --board Orbit
python -B scripts/pen_canvas.py mapping "$next" --board Orbit
```

Check the diff and both mappings above before syncing. Compare the frames only after a successful sync.

```powershell
python -B scripts/pen_canvas.py sync "$next" --board Orbit --bind Title=TitleNew --reuse Value=Counter
if ($LASTEXITCODE -eq 0) {
    python -B scripts/pen_canvas.py compare "$next" --board Orbit
}
python -B scripts/pen_canvas.py status "$next" --board Orbit
```

#### Checks and limits

- **Reconnect or copy.** Reconnect a missing ID to a new one of the same type. Names and sizes inform suggestions only. To copy, keep the source active and select a new target. Only keyed position, scale, rotation and opacity transfer. Static channels, layer timing, third-party effects, expressions, parent motion and AE-only layers stay on the source. One source can supply several targets.
- **Reparent.** Within a board, stable IDs reconnect the layout parent. If the two sides inherit different animations, review the result before enabling **跟随新组的动画** or `--follow`. Local curves remain intact, but the screen path and inherited opacity can change. Inspect separated dimensions, mattes, custom expressions and 3D layers separately. Unsupported dependencies can stop a sync.
- **Return fields.** The bridge can merge plain text, type size, horizontal alignment, solid color, tracking, explicit leading, supported instance text overrides, simple rectangle and ellipse size, corner radius and static position or rotation on freely positioned layers. Change font family, weight, images, complex paths and auto-layout geometry in Pen. Scale, opacity, keyed channels, custom layers and effects stay in AE. The playhead never supplies an animation sample for the return. The equivalent command is `python -B scripts/pen_canvas.py pull "$next" --board Orbit --open-copy`.
- **Compare.** Reopening the candidate must reproduce the saved AE pixels at the recorded time. The default 3 s sample is adjusted to the shared text interval after managed intros. Check disjoint intervals separately. The separate visual report compares the last Pen snapshot with AE at that time over black and white. A pixel counts if any channel differs by more than 20/255. Inspect dense regions using the wipe and actual-size view. Esc clears a selection. Motion, typography and material approximations contribute to differences. Review playback separately.
- **Return conflicts.** Different edits to the same field stop the return. Resolve the reported field in one app first. For the first sync, keep the generated filename, returned values and their coordinate context intact. If a field changed, a legacy receipt cannot verify your edits or the source revision changed, preserve your edits and generate a fresh return copy from the saved AEP. Check that the offset applied once.
- **Recover.** A source or asset change detected after capture leaves the captured revision in place. After a timeout, click the status area for **运行详情** and follow the [recovery steps](../docs/guide.en.md#sync-recovery). Preserve the previous project. A first sync from a revision without native alignment evidence creates a new version to verify it.
- **Private files.** A directory and board ID identify a history. Retain the full trusted project directory including `work`, `核验`, source images and AEPs. The offline viewer embeds actual artwork. The generated panel contains local tool paths. Keep both private.

### Try a real revision

1. The tested environment uses Windows, Pen Desktop 2.0.5, AE 27.0, Python 3.13 and Microsoft YaHei. Save your work. Use a trusted local directory and one empty AE project. AE needs permission to write scripts' output files. Run the following commands from the repository root. Enter an approved parent folder outside the repository and use a fresh subfolder each time.

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "Approved practice parent folder") -ErrorAction Stop).Path
$posterDir = Join-Path $baseDir "PenStudio-Demo"
python -B scripts/pen_studio_demo.py "$posterDir"
if ($LASTEXITCODE -eq 0) {
    $doc = Join-Path $posterDir "poster-0.pen"
    python -B scripts/pen_shortcut.py panel --out "$posterDir/PenSync.jsx" --file "$doc" --mode canvas
}
```

2. Open and save `poster-0.pen` in Pen. In AE, use **File → Scripts → Run Script File** to open the generated `PenSync.jsx`. Select **自由画板** (Free canvas). A single top-level frame needs no ID. For several frames, enter the frame ID. Click **差异** (diff), then **同步到 AE** (sync).
3. Animate the native title layer from frame 0 to 24. Move from (0,80) to (0,0), scale from 95% to 100% and fade from 0 to 100%. Adjust the easing and save the AEP.
4. Open and save `poster-1.pen` in Pen, then use the folder button to choose it. Review the diff and sync. The title moves to the right, grows from 80 to 96 and changes its wording. Verify its editable text, layer identity, animation timing and easing. Check the new image and changed stacking order.
5. **版本与审核** lets you select a saved AEP and leaves the Pen document untouched. **打开当前版** opens the current working version from an empty project.

### Optional temporary shortcut

If a listener is running, press **Ctrl+C** in its terminal before changing files. Switching files in the panel leaves the shortcut bound to its original path. In the same PowerShell window, restart the listener for the new file.

```powershell
$doc = Join-Path $posterDir "poster-1.pen"
python -B scripts/pen_shortcut.py hotkey "$doc" --mode canvas
```

Check the full path printed in the terminal. Save the AEP, then save `poster-1.pen` in the foreground in Pen and press **Ctrl+Alt+F9** to sync. This binding stays inactive on `poster-0.pen`. Window titles cannot distinguish files with identical names in different directories. Keep only one open. Press **Ctrl+C** to stop, update the path and restart the listener whenever you change documents.

### Editing contract

- A folder and board ID identify one history. Use separate folders for unrelated designs. Keep the AEP, the `核验` folder with its media and the Pen assets together. Never share project evidence from a client.
- Change text, layout and images in Pen. Animate the visible AE layer or group controller. Leave the shy layout parent, binding comments, anchor point and opacity inheritance expression intact. Existing layers keep their timing. New nodes start static. Removed nodes are archived. Restore their original IDs and structure to recover animation.
- Supports local PNG and JPEG fills, plain horizontal text, solid rectangles, ellipses and groups. Keep intentional line breaks. Add explicit line breaks in Pen if a fixed width is too small. Match fonts locally. Group opacity is inherited by children, so overlaps can differ.
- Compositions start at 10 seconds and 30 fps with square pixels. The checker compares motion and identity and reopens the saved AEP to compare rendered pixels at the chosen time. Compare the Pen reference at native size and play the animation. Rich text, third-party animation and arbitrary expressions need separate review. If an import stops, inspect the active project before saving.

### Materials and isolated artwork

The spectrum lab contains two local revisions with synthetic readings, rounded clips and a translucent overlay. Specify `Spectrum` because a reusable component is also present.

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "Approved practice parent folder") -ErrorAction Stop).Path
$run = Join-Path $baseDir "Pen-Spectrum-Lab"
python -B scripts/pen_lab_demo.py "$run"
if ($LASTEXITCODE -eq 0) {
    $doc = Join-Path $run "spectrum-0.pen"
    python -B scripts/pen_shortcut.py panel --file "$doc" --board Spectrum --mode canvas --out "$run/PenSync.jsx"
}
```

1. Save the first document and open the panel in an empty AE project. **差异** previews the local file. Variables and instance overrides are resolved during sync. Check the final `appearance` list.
2. Click **同步到 AE**. Two instances expand into distinct layers, giving 38 nodes on this board. Add an entrance to the title and the floating window. Scrub to see the waveform move through the blur. Save in AE.
3. Select `spectrum-1.pen` in the same directory, keeping the board ID. Check the two readings, editable curve, image, mask and changed text. Sync the first document again to test restoration.

| Pen | After Effects | What to inspect |
| --- | --- | --- |
| Local instances | Children keyed by instance path | Overrides stay independent. Recreated children may have new IDs. |
| SVG and gradients | Editable cubic contours from lines, quadratics, curves and arcs. Vertical opaque two-stop fills use Ramp | Multi-stop fills, icons and some strokes use isolated PNGs. Only the `Volume` paint is a PNG in this exercise. Edit that paint in Pen. |
| Rounded crops and clipped frames | Image masks and parent-relative mask expressions | Keep the parent chain intact. Scrub across the edges. Arbitrary vector masks require a separate workflow. |
| Glass, blur and shadow | Masked adjustment layers and drop shadows | Approximate effects. Check refraction, highlights, typography and overlap. A container's shadow uses its background. |

Save before syncing. Pen measures a private snapshot, which closes after export. Keep `核验` and `work` alongside the AEP, including the frozen images under `核验/media`. Reserve the `Pen.` effects, masks and geometry for sync. External imports, scripts, browser nodes, unsupported blending, rich text and unsupported combinations stop before the import. Split those elements and retry.

## CLI

下例沿用快速验证中的 `$posterDir`，先停止快捷键监听。先查基础海报的新稿差异与状态。

Use the starter poster’s `$posterDir` in the same terminal. Stop the shortcut listener, then inspect changes and status.

```powershell
$doc = Join-Path $posterDir "poster-1.pen"
python -B scripts/pen_canvas.py diff "$doc" --board Waveform
python -B scripts/pen_canvas.py status "$doc" --board Waveform
```

确认差异后，需要导入新稿时单独运行同步。

After checking the diff, run sync only to import the revision.

```powershell
python -B scripts/pen_canvas.py sync "$doc" --board Waveform
```

仅在确定切回 V01 时运行回退。先保存 AE。这会切换工作工程，保留 Pen 原稿与确认稿。

Save the AEP first. Only run rollback to switch the working project to V01. The source design and confirmed version remain unchanged.

```powershell
python -B scripts/pen_canvas.py rollback "$doc" --board Waveform --target V01
```

直接同步时，给 `pen_canvas.py sync` 或信息板的 `pen_sync.py sync` 追加 `--ae` 指定已打开的 AE，追加 `--server` 指定可信 Pen 桌面 MCP 程序，均用绝对路径。分步采集的 `pen_capture.py` 也支持 `--server`。`pen_shortcut.py panel` 和 `hotkey` 不接受这些参数。若需为面板或快捷键固定 MCP 路径，用[安装或修复命令](install.md)记录，再从安装后的 Skill 运行。只打开一个 AE 实例，同步时暂停手工改稿。

For direct sync, `pen_canvas.py sync` and `pen_sync.py sync` accept `--ae` for the running AE executable and `--server` for a trusted Pen Desktop MCP binary. Use absolute paths. `pen_capture.py` also accepts `--server`. Neither `pen_shortcut.py panel` nor `hotkey` accepts these options. For a custom MCP path, record it during [installation or repair](install.md#english) and run shortcuts from the installed Skill. Keep a single AE instance open. Pause manual edits while syncing.
