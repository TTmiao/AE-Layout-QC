# 自由画板 · Free canvas

[完整练习与动态自检 · Walkthrough](workflow.md)串起底图、排版、动效、引线、改稿和回传。面板「设计建议」可查本机规则，「动态自检」能定位当前合成中的问题并导出报告。

选中 AE 点文本后，可从面板进入[文字动效 · Native text motion](text-motion.md)，在副本试播，再回原合成应用。

选中产品的二维实体层后，可用[智能标注 · Linked callouts](callouts.md)生成编号与跟随引线。改稿后复核产品对应关系和动态遮挡。

[English](#english) · [完整安装](install.md) · [信息板模板](pen.md) · [同步流程图](../docs/diagrams/studio-zh-cn.svg)

> **v1.0.0** · 已安装常驻面板时，可从「窗口 → Pen AE Layout QC.jsx」打开，跳过下文临时运行浮窗的步骤。选「自由画板」，指定练习文件与画板。面板太小时从「更多」进入。[玻璃材质与环境光](glass.md)介绍底板选层、预检、预览和副本限制。

## 版本历史、方案分支与修改审核

1. 保存 Pen 和 AE，在「自由画板」同步。点击「历史」可按方案筛选，查看缩略图、来源版本、说明、修改来源、日期和状态。「编辑说明」可写明改动和原因。新同步版初始为「待审核」，通过重开检查不会自动获得人工确认。旧记录保留为「历史版本」，首次查看差异后会补缩略图。
2. 选中一个版本，点「新建方案」并命名。工具从当时的 Pen 快照派生同目录的独立设计文件，另存引用图片和 AE 工程，保留原稿、确认稿与原方案。编辑面板指向的副本，保存后同步。首个副本标为「起始副本」，有新改动后再审核。切勿改名或混用方案文件。旧版没有独立 AE 快照时，只能沿用当时留存的工作工程。
3. 选择待审末版，点「查看差异」。审核页默认对比确认稿，没有确认稿时对比来源版本。首版只显示单幅。拖动分割线，按图层名、ID 或属性筛选。列表里的「对上版」始终相对直接来源。报告对比的是两个版本同步时各自记录的 AE 画面，另列受管图层的排版和动效记录。复杂效果、AE 自建层和完整播放请另查。
4. 回到「历史」点「采用版本」或「退回修改」。退回需填写原因，原确认稿保持不变。采用会更新唯一的确认稿标记，保留先前的决定，不自动切换当前工程，也不合并单独图层。改过说明、工程或对照基准后需重新查看差异。保存了 AE 动画时先同步成新版本，可回传的静态改动先回传到 Pen 副本。退回后继续编辑并同步即可重新送审。
5. 「切换版本」打开对应 AE 工作文件，跨方案还会切换 Pen 路径。不会改写 Pen 内容。同方案试排旧稿请用「新建方案」。「当前」表示打开的工作版，「确认稿」表示最后一次人工采用的同步快照。重开工具后可用「打开当前版」找回路径。「归档方案」保留文件，可以再派生。仅可归档不含当前版或确认稿的方案，须选中该方案末版。

**存储与兼容。** 每次同步保留一份额外的 AE 快照。分支复制引用图片。项目转移时保留同目录的全部方案、素材、工程、`work` 与 `核验`。不要用旧版本工具写入升级后的项目。离线报告内含真实画面，仅在本机审阅。原有 V01–V99 编号范围适用于同目录的全部方案，达到上限请另建目录开展新一轮工作。

**其他工具接入。** `scripts/revision_book.py` 是不依赖 AE 或 Pen 的 Python 标准库模块。每次在项目锁内，按版本与父版本的映射、当前指针和保存的数据加载 `RevisionBook`。由宿主实现独立快照、预览、文件指纹检查和恢复。预览成功后记录该版本的 guard，决定前用 check 重新核对并检查候选文件，再调用 decide。将 book.data 与宿主的历史索引和当前版本一起原子写入。失败时丢弃本次内存改动。可参考 `pen_versions.py` 与 `test_pen_versions.py`。

## 轨道海报

**想试一次保留动效的改稿，先做这组练习。** 在 Windows 打开 Pen Desktop 和一个空白的 AE 工程。保存所有正在编辑的内容。用已安装依赖的 Python，在 Skill 根目录运行以下 PowerShell 命令。目录必须是新的，本例使用微软雅黑与 Arial。

~~~powershell
python -m pip install -r requirements.txt
$run = Join-Path $HOME "Pen-Orbit-06"
python -B scripts/pen_roundtrip_demo.py "$run"
$doc = Join-Path $run "orbit-0.pen"
python -B scripts/pen_shortcut.py panel --file "$doc" --board Orbit --mode canvas --out "$run/PenSync.jsx"
~~~

1. **首次分层。** 用 Pen 打开并保存 `orbit-0.pen`。在 AE 选择「文件 → 脚本 → 运行脚本文件」，运行练习目录里的 `PenSync.jsx`。「自由画板」模式下，文件夹图标选文档，叠层图标选顶层画板。选 `Orbit`，点「差异」再点「同步到 AE」。首次应生成 `Pen_V01.aep`，包含 61 个设计节点。一个节点可以由多个 AE 图层协作，时间线的层数会更多。
2. **给第一版加动画。** 在这个工程中运行同目录的 `OrbitMotion.jsx`。它只在指定的初版练习工程里加关键帧，停在 0.4 秒，可一次撤销。拖动时间线，看看标题、读数和 36 条路径。手动保存 AEP。练习脚本不需要在正式项目中运行。
3. **保留原层并复用动效。** 面板点文件夹，换到同目录的 `orbit-1.pen`，保持 `Orbit`。点「差异」，再点「绑定」。左栏是新增目标，右栏是来源。两个搜索框都可按名称或 ID 筛选，清空就能恢复列表。按下表各点一次「加入列表」。最后点「用于本次同步」，再点「同步到 AE」。普通同 ID 改稿直接同步即可。修改文档、画板或稿件内容后重新检查配对。

| 绑定模式 | 先选新目标 | 再选原来源 | 预期 |
| --- | --- | --- | --- |
| 重连重画对象 | `TitleNew` | `Title` | 新组里的标题仍用原层，字号从 106 改到 96，保留 0.8 秒入场 |
| 复用已有关键帧 | `Counter` | `Value` | 原读数仍在，新读数获得相同的局部变换关键帧 |

4. **实测。** 新版应有 64 个设计节点，旧说明归档。看第 0、12、24 帧的标题、轨道和读数。点「对照」→「查看对照」，选 1∶1 检查文字。点「历史」可切换回 V01，再选 V02，Pen 稿不随之回退。失败过的同步可能跳号，以面板标为「当前」的记录为准。
5. **从 AE 带回修改。** 在最新 AE 验收稿里改 `Caption` 的文字，保存，再点「回传到 Pen」。在 Pen 检查同目录下新开的 `Pen-from-AE-Vnn-xxxxxxxx.pen`。如未自动打开，手动打开提示里的副本。原 Pen 稿保留。先用**这个文件名**、同一画板和同一 AE 版本同步一次。确认只移动了一次、原动画还在，然后继续改稿。不要先另存、重命名或删去 `核验`。

要复测极端插值，可在另一个空目录按相同步骤运行生成命令并加 `--stress`。该脚本为 `Value` 设置游移位置、保持透明度与先缓动后保持的旋转。复用后对比两层 0.4 秒的旋转入速度 −5、影响 55% 和游移帧。动效按合成时间复制，图层起始、入出点和拉伸不复制。

### 命令行复现

做完第 2 步后，也可直接运行下面的命令代替第 3 步，使用同一个练习目录。输出中的 `report` 指向离线网页。

~~~powershell
$next = Join-Path $run "orbit-1.pen"
python -B scripts/pen_canvas.py boards "$next"
python -B scripts/pen_canvas.py diff "$next" --board Orbit
python -B scripts/pen_canvas.py mapping "$next" --board Orbit
python -B scripts/pen_canvas.py sync "$next" --board Orbit --bind Title=TitleNew --reuse Value=Counter
python -B scripts/pen_canvas.py compare "$next" --board Orbit
python -B scripts/pen_canvas.py status "$next" --board Orbit
~~~

### 如何选择与复核

- **重连与复用。** 重连要求旧对象已从新稿消失，新节点类型相同。名称、尺寸和位置只提供候选。复用要求来源仍在，目标是新节点。只复制位置、缩放、旋转和不透明度已有的关键帧。预合成逻辑、插件、表达式、父组动画、静态值和 AE 自建层不会被复制到新对象。一个源可以供多个新对象复用。
- **跨组。** 同一画板内同 ID 换组会重新连接定位父层。换组或复用时，两边继承的动画不同时默认停下。接受局部曲线跟随新父组后，勾选「跟随新组的动画」或加 `--follow`。这会改变屏幕轨迹或叠加后的透明度。涉及分离维度、轨道遮罩、自定义表达式或 3D 层时，先隔离并检查。复杂未支持的关系会中止。
- **回传范围。** 可逆字段包括普通文字、字号、水平对齐、简单实色、字距、显式行距、部分实例的文字覆盖、简单矩形和椭圆的尺寸、圆角矩形的半径，以及自由定位层的静态位移和旋转。字体家族、字重、图像、复杂路径、自动布局内的顺序和几何关系在 Pen 修改。缩放、透明度、已动画化的通道、AE 自建层和效果留在 AE。回传不按播放头烘焙动画。命令为 `python -B scripts/pen_canvas.py pull "$next" --board Orbit --open-copy`。
- **对照口径。** 同步要求 AE 在同一时刻保存与重开像素一致。优先取第 3 秒，按可见受管文字的时间范围和最晚入场到位帧调整。没有共同停留帧时需要分段验收。对照页另比较上次同步时的 Pen 参考帧和 AE 取样帧，黑底白底各算一次，任一颜色通道差值大于 20/255 即标记差异。橙色热区显示局部差异密度，支持拖动、原尺寸与 Esc 取消定位。字体、材质近似和还在运动的物体都会产生差异。对照百分比不能替代播放与交付验收。
- **恢复。** 双方改了同一字段且结果不同时，先查提示的节点与字段，在一端修正再重试。回传后又换了工程版本或改变待接收的 AE 属性时，重新生成回传副本。保存异常时不要覆盖旧工程，确认当前原稿与候选稿，撤销本次改动或从空工程点「打开当前版」。超时先核对宿主是否还在运行。旧版工程第一次升级会另存一份以复检文字对齐。
- **版本和隐私。** 同目录同画板 ID 对应一段历史。保留整个项目目录、`work`、`核验`、本地素材和原始工程。只在可信的本机目录使用。对照页内嵌实际画面，生成的面板记录本机解释器及脚本路径。不要将项目目录或生成的面板上传到公开仓库。

## 快速验证

1. 确认 Windows 上有 Pen Desktop、After Effects、Python 和所需字体。实测版本分别为 2.0.5、27.0、3.13，示例使用 Microsoft YaHei。首次运行前保存所有工作，单独打开一个干净的 AE 空工程。AE 需要允许脚本写文件。仅在自己信任的本地文档和全新目录中运行。
2. 在仓库根目录运行以下命令。已存在同名目录时改用新的目录。示例文件含独立 PNG，无须联网生成素材。

~~~powershell
python -m pip install -r requirements.txt
$run = Join-Path $HOME "PenStudio-Demo"
python -B scripts/pen_studio_demo.py "$run"
$doc = Join-Path $run "poster-0.pen"
python -B scripts/pen_shortcut.py panel --out "$run/PenSync.jsx" --file "$doc" --mode canvas
~~~

3. 在 Pen 打开 `poster-0.pen`，保存。AE 菜单选择「文件 → 脚本 → 运行脚本文件」，打开刚生成的 `PenSync.jsx`。确认是「自由画板」，点「差异」，再点「同步到 AE」。单画板的 ID 可留空。多画板填顶层 Frame ID。等待面板显示完成。
4. 在 AE 的「波形」文字层设置一段入场动画。从第 0 帧到第 24 帧，位置从 (0,80) 到 (0,0)，缩放从 95% 到 100%，不透明度从 0 到 100%。设自己喜欢的缓动，保存 AEP。
5. 在 Pen 打开同目录下的 `poster-1.pen`。面板点文件夹选择它，先看差异再同步。标题移到右侧，变为「波形图谱」，字号从 80 到 96。核对文字仍可编辑，关键帧时刻、缓动曲线和入场距离不变。检查图片替换、橙色短线的归档与新建、层序及自己添加的 AE 图层。
6. 点击「历史」可选择上一份已同步工程。Pen 文件保留原样。要从空工程回到当前工作稿，点「打开当前版」。需要在 Pen 侧操作时，在终端运行 `python -B scripts/pen_shortcut.py hotkey "$doc" --mode canvas`，前台保存指定文件后按 **Ctrl+Alt+F9**，结束时用 Ctrl+C。快捷键绑定启动时指定的文档。

## 复杂外观与局部图片

用下列命令在新目录生成两份频谱练习稿。数据和波形都是合成的。文件还包含一个可复用组件，所以要指定画板 ID `Spectrum`。

~~~powershell
$run = Join-Path $HOME "Pen-Spectrum-Lab"
python -B scripts/pen_lab_demo.py "$run"
$doc = Join-Path $run "spectrum-0.pen"
python -B scripts/pen_shortcut.py panel --file "$doc" --board Spectrum --mode canvas --out "$run/PenSync.jsx"
~~~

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

**History and review.** In Free canvas, use 历史 to browse saved versions and 新建方案 to fork a saved design with its own assets and working project. Save your edits in the new Pen file, sync, then choose 查看差异. Check the two AE snapshots, layer changes and actual playback. 采用版本 pins the reviewed snapshot. 退回修改 records the reason and keeps the last confirmed version. Neither changes the active project. 切换版本 opens a working AEP without rewinding Pen. Keep all project files, including work and verification directories. Legacy records lack separate frozen AEPs. Only use the upgraded tool to write to upgraded histories.

> **v1.0.0** · If installed, use **Window → Pen AE Layout QC.jsx** in place of the floating script below. Choose 自由画板, then select the exercise file and board. Use 更多 (More) in the smallest layout. See [glass and lighting](glass.md#english) for selection, preview and copy limits.

[中文](#快速验证) · [Flowchart](../docs/diagrams/studio-en.svg)

### Orbit exercise

Try two real revisions on Windows with Pen Desktop, one empty AE project, Microsoft YaHei and Arial. Save existing work. Run PowerShell from the skill root and use a new directory for the exercise.

~~~powershell
python -m pip install -r requirements.txt
$run = Join-Path $HOME "Pen-Orbit-06"
python -B scripts/pen_roundtrip_demo.py "$run"
$doc = Join-Path $run "orbit-0.pen"
python -B scripts/pen_shortcut.py panel --file "$doc" --board Orbit --mode canvas --out "$run/PenSync.jsx"
~~~

1. **Build the layers.** Open and save `orbit-0.pen` in Pen. In AE choose **File → Scripts → Run Script File** and run the generated `PenSync.jsx`. Choose **自由画板** (free canvas). The folder icon selects a file. The stack icon selects a top-level board. Select `Orbit`, click **差异** (changes) and **同步到 AE** (sync). Expect `Pen_V01.aep` with 61 design nodes. A node can use more than one AE layer.
2. **Add motion.** Run `OrbitMotion.jsx` from the same directory. It applies a single undo group to the fresh exercise project and stops at 0.4 seconds. Scrub the title, readout and 36 orbital paths. Save the AEP yourself. This script is only for the demo.
3. **Revise.** Choose `orbit-1.pen` in the same directory and keep `Orbit`. Click **差异** and **绑定** (bindings). Select a target on the left and a source on the right. Search by name or ID in either column. Clear a field to restore its list. Click **加入列表** (add) for each row below. Click **用于本次同步** (apply once), then **同步到 AE**. Ordinary same-ID edits only need sync. Review the pairs again if you change the file, board or design.

| Mode | New target | Source | Expected result |
| --- | --- | --- | --- |
| 重连重画对象 · reconnect | `TitleNew` | `Title` | The same AE layer in a new group. Type changes from 106 to 96 and keeps the 0.8 s entrance. |
| 复用已有关键帧 · copy keys | `Counter` | `Value` | Keep the original readout. Copy its local transform keys to the new one. |

4. **Review.** Expect 64 nodes with one archived legend. Inspect frames 0, 12 and 24. Use **对照 → 查看对照** (compare → view) and **1∶1** to inspect type. Use **历史** (history) to switch to V01 and back to V02. Pen stays unchanged. Failed attempts can leave gaps in version numbers. **当前** marks the current revision.
5. **Take an edit back.** Edit the text on `Caption` in the latest verified AE project, save, then click **回传到 Pen** (return). Check the new `Pen-from-AE-Vnn-xxxxxxxx.pen` in Pen. Open it manually if needed. Sync the copy once **under its generated name** with the same board and AE revision. Check that static offsets apply only once and the original animation remains. Keep the `核验` folder. The original design remains available.

To test mixed interpolation, start the exercise in a new directory and append `--stress` to the generator command. The sample applies roving position, hold opacity and an ease-in/hold-out rotation to `Value`. After copying keys, check both layers for the roving key and the rotation key at 0.4 s with incoming speed −5 and 55% influence. The copy uses composition time and keeps the new layer's own start, in/out points and stretch.

#### Reproduce from the command line

After step 2, run these commands instead of step 3 in the same PowerShell session. The returned `report` path leads to an offline comparison.

~~~powershell
$next = Join-Path $run "orbit-1.pen"
python -B scripts/pen_canvas.py boards "$next"
python -B scripts/pen_canvas.py diff "$next" --board Orbit
python -B scripts/pen_canvas.py mapping "$next" --board Orbit
python -B scripts/pen_canvas.py sync "$next" --board Orbit --bind Title=TitleNew --reuse Value=Counter
python -B scripts/pen_canvas.py compare "$next" --board Orbit
python -B scripts/pen_canvas.py status "$next" --board Orbit
~~~

#### Checks and limits

- **Reconnect or copy.** Reconnect a missing ID to a new one of the same type. Names and sizes inform suggestions only. To copy, keep the source active and select a new target. Only keyed position, scale, rotation and opacity transfer. Static channels, layer timing, third-party effects, expressions, parent motion and AE-only layers stay on the source. One source can supply several targets.
- **Reparent.** Within a board, stable IDs reconnect the layout parent. If the two sides inherit different animations, review the result before enabling **跟随新组的动画** or `--follow`. Local curves remain intact, but the screen path and inherited opacity can change. Inspect separated dimensions, mattes, custom expressions and 3D layers separately. Unsupported dependencies can stop a sync.
- **Return fields.** The bridge can merge plain text, type size, horizontal alignment, solid color, tracking, explicit leading, supported instance text overrides, simple rectangle and ellipse size, corner radius and static position or rotation on freely positioned layers. Change font family, weight, images, complex paths and auto-layout geometry in Pen. Scale, opacity, keyed channels, custom layers and effects stay in AE. The playhead never supplies an animation sample for the return. The equivalent command is `python -B scripts/pen_canvas.py pull "$next" --board Orbit --open-copy`.
- **Compare.** Reopening the candidate must reproduce the saved AE pixels at the recorded time. The default 3 s sample is adjusted to the shared text interval after managed intros. Check disjoint intervals separately. The separate visual report compares the last Pen snapshot with AE at that time over black and white. A pixel counts if any channel differs by more than 20/255. Inspect dense regions using the wipe and actual-size view. Esc clears a selection. Motion, typography and material approximations contribute to differences. Review playback separately.
- **Recover.** Different edits to the same field stop the return. Resolve the specified field in one app first. Make a fresh copy if the AE revision or returned properties changed. If a save fails, identify the candidate, protect your original, undo the import or open an empty project and choose **打开**. After a timeout check the host before retrying. The first sync from a previous version makes a new revision to verify native alignment.
- **Private files.** A directory and board ID identify a history. Retain the full trusted project directory including `work`, `核验`, source images and AEPs. The offline viewer embeds actual artwork. The generated panel contains local tool paths. Keep both private.

### Try a real revision

1. The tested environment uses Windows, Pen Desktop 2.0.5, AE 27.0, Python 3.13 and Microsoft YaHei. Save your work. Use a trusted local directory and one empty AE project. AE needs permission to write scripts' output files. Run the following commands from the repository root. Use a fresh demo directory each time.

~~~powershell
python -m pip install -r requirements.txt
$run = Join-Path $HOME "PenStudio-Demo"
python -B scripts/pen_studio_demo.py "$run"
$doc = Join-Path $run "poster-0.pen"
python -B scripts/pen_shortcut.py panel --out "$run/PenSync.jsx" --file "$doc" --mode canvas
~~~

2. Open and save `poster-0.pen` in Pen. In AE, use **File → Scripts → Run Script File** to open the generated `PenSync.jsx`. Select **自由画板** (Free canvas). A single top-level frame needs no ID. For several frames, enter the frame ID. Click **差异** (diff), then **同步到 AE** (sync).
3. Animate the native title layer from frame 0 to 24. Move from (0,80) to (0,0), scale from 95% to 100% and fade from 0 to 100%. Adjust the easing and save the AEP.
4. Use the folder button to choose `poster-1.pen`. Review the diff and sync. The title moves to the right, grows from 80 to 96 and changes its wording. Verify its editable text, layer identity, animation timing and easing. Check the new image and changed stacking order.
5. **历史** lets you select a verified AEP and leaves the Pen document untouched. **打开** opens the current verified AEP from an empty project. Optionally run `python -B scripts/pen_shortcut.py hotkey "$doc" --mode canvas` and press **Ctrl+Alt+F9** after saving the specified Pen file in the foreground. Press Ctrl+C to stop.

### Editing contract

- A folder and board ID identify one history. Use separate folders for unrelated designs. Keep the AEP, the `核验` folder with its media and the Pen assets together. Never share project evidence from a client.
- Change text, layout and images in Pen. Animate the visible AE layer or group controller. Leave the shy layout parent, binding comments, anchor point and opacity inheritance expression intact. Existing layers keep their timing. New nodes start static. Removed nodes are archived. Restore their original IDs and structure to recover animation.
- Supports local PNG and JPEG fills, plain horizontal text, solid rectangles, ellipses and groups. Keep intentional line breaks. Add explicit line breaks in Pen if a fixed width is too small. Match fonts locally. Group opacity is inherited by children, so overlaps can differ.
- Compositions start at 10 seconds and 30 fps with square pixels. The checker compares motion and identity and reopens the saved AEP to compare rendered pixels at the chosen time. Compare the Pen reference at native size and play the animation. Rich text, third-party animation and arbitrary expressions need separate review. If an import stops, inspect the active project before saving.

### Materials and isolated artwork

The spectrum lab contains two local revisions with synthetic readings, rounded clips and a translucent overlay. Specify `Spectrum` because a reusable component is also present.

~~~powershell
$run = Join-Path $HOME "Pen-Spectrum-Lab"
python -B scripts/pen_lab_demo.py "$run"
$doc = Join-Path $run "spectrum-0.pen"
python -B scripts/pen_shortcut.py panel --file "$doc" --board Spectrum --mode canvas --out "$run/PenSync.jsx"
~~~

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

下例仅用于上面的基础海报，先把 `$doc` 指向 `poster-1.pen`。The following commands use the starter poster. Set `$doc` to `poster-1.pen` first.

~~~powershell
python -B scripts/pen_canvas.py diff "$doc" --board Waveform
python -B scripts/pen_canvas.py sync "$doc" --board Waveform
python -B scripts/pen_canvas.py status "$doc" --board Waveform
python -B scripts/pen_canvas.py rollback "$doc" --board Waveform --target V01
~~~

指定 AE 的实际路径用 `--ae`，指定可信的 Pen 桌面 MCP 用 `--server`。只打开一个 AE 实例。同步和手工改稿不能同时进行。

Use `--ae` to point to the running AE executable or `--server` to point to a trusted Pen Desktop MCP binary. Keep a single AE instance open. Do not edit either project while syncing.
