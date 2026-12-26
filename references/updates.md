# 版本记录 · Release notes

## v1.3.0 · 本地读取与 MCP / Local import and MCP

- 自由画板默认读取已保存的 .pen 和本地图片。稿件、素材与替代字体设置一致时，可复用已核验的本地记录。无法解析的节点会报错，只有主动选「本次 Pen 实测」才会为本次导入连接 Pen。
- 支持自动布局、同文件组件与覆盖、主题变量、渐变、裁剪和阴影。部分效果使用局部 PNG，玻璃为近似效果。PR 可以保持打开，插件会区分 AE 主窗口和已验证的 Dynamic Link 后台进程。
- 可选的 [本地 MCP](install.md#pen-local) 提供 7 个工具，支持读稿、检查变化、另存修改、导入、同步和回传副本。[多画板导入](studio.md#multi-board)

- Free canvas reads saved .pen files and local assets by default. Matching files, assets and font choices can reuse verified local records. Unsupported nodes stop the import. Only an explicit Pen measurement connects to Pen for that import.
- The importer handles auto layout, same-file component overrides, theme variables, gradients, clipping and shadows. Some effects use local PNG layers. Glass is approximate. Premiere Pro can stay open alongside one desktop AE window.
- The optional [local MCP](install.md#pen-local-en) adds seven tools for inspection, change detection, copy editing, AE import, sync and return copies. [Import multiple boards](studio.md#multi-board-en)

## v1.2.2 · 文字细排 / Typography guidance

- 「设计建议」新增中英混排、光学居中和版面灰度，共 19 个主题。试搜「光学居中」，对比固定片头与轮换读数的对齐方法。
- 调整断行时连同前后行一起看。检查混排字面、字体替换和行距时，区分视觉建议与实际越界。自检判定保持不变。[文字细排](design.md#文字细排) · [升级](install.md)

- Search the 19 guidance topics for `mixed`, `optical` or `density`. Compare visible glyph heights, check punctuation in centered titles and keep changing numbers anchored.
- Recheck neighboring lines after a break moves. The new guidance leaves automated QC decisions unchanged. [Offline library](knowledge.md#english) · [Upgrade](install.md#english)

## v1.2.1 · 导入时启动 Pen / Start Pen during import

- 在「自由画板」点「追加所选」或「全部导入」时，如果有新画板，插件会启动已安装且签名匹配的 Pen 桌面端并检查连接。仅选画板或复用已有合成不会启动 Pen。导入不自动安装或登录。
- 读到画板列表后，面板显示「待导入」。连接失败后，重新打开列表仍能看到错误提示。点状态区查看「运行详情」，确认 Pen 已打开并检查「设置 → MCP」。[升级](install.md) · [导入步骤](studio.md#multi-board)

- In **自由画板** (Free canvas), Add selected and Import all start the verified local Pen Desktop and check its connection only when a new board needs to be read. Selecting a board or reusing existing compositions skips startup. Import never installs software or signs you in.
- The panel shows **待导入** (Ready to import) after listing the boards. Reopening the list keeps the last import error visible. Click the status area for run details, check that Pen is open and review **Settings → MCP**. [Upgrade](install.md#english) · [Import steps](studio.md#multi-board-en)

## v1.2.0 · 多画板与自定义合成 / Multiple artboards and custom compositions

- 在「自由画板 → 选择画板」中追加所选画板，或一次导入全部顶层画板。每张画板保留自身尺寸，可独立编辑，也可作为预合成放入已有合成或自定义新合成。
- 从空工程或已保存的工程开始。导入复用已有画板，另存组合副本并重开核验。原单画板工程继续用于同步、回传和版本审核。[升级](install.md) · [导入步骤](studio.md#multi-board)

- Use **自由画板 → 选择画板** to add one artboard or import all top-level boards. Each board keeps its original size and editable layers. Place them as precomps in an existing or custom composition if desired.
- Start from an empty or saved project. The importer reuses existing boards, saves changes to a copy and reopens it for verification. Keep the original single-board project for sync, round trips and review. [Upgrade](install.md#english) · [Import steps](studio.md#multi-board-en)

## v1.1.2 · 渐变画板描边 / Strokes on gradient artboards

- 修复顶层画板带渐变和居中描边时出现的 “Use an inner stroke for isolated art” 报错。背景按画板边界裁切，保留原有描边位置、圆角和独立文字层。内部图层可能丢失外侧描边时仍会提示检查。
- [升级](install.md)并重启 AE 后，重新选择原稿和画板即可，无需修改原稿。首次同步每张画板时请使用空工程。

- Fixed a failure when importing a gradient artboard with a centered stroke. The isolated background uses the composition bounds and keeps the stroke position and rounded corners. Child layers remain separate. The importer still flags internal strokes that could be cropped.
- [Upgrade](install.md#english), restart AE and reselect the original artboard. Start with an empty project for the first sync of each artboard.

## v1.1.1 · 自由画板导入 / Free canvas import

- 解决顶层居中描边使导出图比画板多出一圈的问题。仅修正可由纯色、等宽描边解释的对称外扩。启用裁切的圆角画板会约束子图层，已有工程下次同步时另存修正版。
- 字重取最接近的标准档位，距离相同时取较细一档。面板在同步前核对常规文字字体，缺字时可确认替代或取消。组件和变量展开后再核对一次，无法匹配时在写入 AE 前停止。
- 修正首次同步的工程状态提示。升级后重启 AE，确认面板版本为 v1.1.1。[升级步骤](install.md)

- The importer accounts for symmetric overflow from a solid, uniform frame stroke. Rounded frames with clipping enabled now mask their children at the artboard level. Affected existing projects get a fresh revision on the next sync.
- Numeric weights map to the nearest standard weight, with ties going to the lighter one. Review available substitutes for missing static text fonts in the panel, or cancel. Resolved components and variables are checked again before AE edits.
- First sync now explains how to start from an empty project. Restart AE after the [upgrade](install.md#english) and check for v1.1.1 in the panel.

## v1.1.0 · 同步、审核与逐帧自检 / Sync, approval and frame checks

### 改稿时怎么用

1. **同步与回传**　从 AE 回传后，保留生成的 Pen 副本文件名再同步。工具会核对回传字段、图层身份和坐标关系。若这些内容又有修改，请保留新稿并重新回传。切换工作版时会核对工程与合成，失败后尝试恢复原工程。等待超时先点「运行详情」核对上次任务，避免重复提交。
2. **版本与审核**　主面板和版本窗口显示当前版、确认稿、方案和待审数。每个未归档方案只有待审末版可决定。点击「查看差异」，核对基准、采样时间、关键帧、缓动和可读的效果参数。缺少记录会单列。采用只更新确认稿，退回须填写原因。旧预览失效后重新对照。
3. **预览与自检**　连续输入编排参数时复用有效测量，应用前再校验。动态自检分批运行，可取消，部分结果标为未完成。默认「自动检查产品」，可改为「保护所选产品」或「仅文字与标注」。快速运动或表达式驱动的遮挡建议选「工作区逐帧」。重复图片在单次扫描内复用校验结果，像素对照仍按原尺寸计算。
4. **使用与复用**　Skill 按任务加载说明。安装、修复与卸载命令分开，练习先指定目录，切稿后重新绑定快捷键。面板拆为 8 个功能模块，安装仍生成一个 JSX 文件。新版附带[独立海报审核示例](revision-adapter.md)，可在没有 AE 和 Pen 的环境下验证版本、分支和审核。

**升级**　先保存工程并备份现有安装。在新目录解压，按[安装与验证](install.md)运行 `plan`、`repair`、`verify`，保存工作后重启 AE。首次安装用 `install`。现有历史和工程目录沿用原格式，读取旧历史不会自动设定确认稿。直接接入 Python 模块的开发者调用 `RevisionBook.decide` 时需传入关键字参数 `context`，使用与预览相同的文档 ID。

**实测范围**　Windows 上的 AE 2027 光谱仪样例有 131 层、300 帧。第三轮优化前后，在同一进程各预热一次后计时三次。从确认参数到结果窗口出现，文字和标注逐帧检查中位数由 11.11 秒降至 4.68 秒，结果逐项一致。新版加上自动产品检查为 7.19 秒。该对比以第二轮结束时的开发版为基准，只反映这份样例。二维边界框不能代替实际播放复核。

[同步与练习](studio.md) · [审核边界](versions.md) · [动态自检](workflow.md) · [接入说明](revision-adapter.md)

### Using this release

1. **Sync and recovery.** Keep the generated Pen copy's filename for the first sync back. The tool verifies returned fields, layer identity and coordinate relationships. If these change, keep your edits and repeat the return from AE. A failed switch attempts to restore the previous project. If a job times out, check its receipt in 运行详情 before retrying.
2. **Version review.** Both views show the working revision, confirmed revision, branch and pending count. Only the pending tip of an active branch is actionable. Inspect the baseline, sample times, keyframes, easing, readable effect settings and gaps in coverage. Approval leaves the working project open. Rejection requires a reason. Refresh stale comparisons.
3. **Preview and inspection.** Text sequencing reuses measurements between edits and validates again before applying. Cancel a scan between batches and the report stays incomplete. Product checks default to automatic detection. Select specific products or limit the scan to text and callouts. Use every frame for brief or expression-driven occlusions. Repeated images are verified once per scan. Pixel comparisons keep the input resolution.
4. **Guides and reuse.** The Skill loads instructions by task. Setup, repair and removal have separate commands. Choose a practice directory and restart the shortcut listener when switching files. Eight panel modules still build a single JSX file. A standalone poster example exercises the ledger without AE or Pen.

**Upgrade.** Save your work and back up the existing installation. Extract to a new folder. Follow [setup](install.md#english) to run `plan`, `repair` and `verify`, then restart AE. Use `install` for a first installation. Existing project folders and history remain readable. No approval is inferred for legacy records. Direct Python integrations must pass the same document ID used for preview as the `context` keyword to `RevisionBook.decide`.

**Measured scope.** In the 131-layer, 300-frame instrument study on AE 2027 for Windows, the median time from confirming scan options to opening results fell from 11.11 s to 4.68 s for the same text and callout checks. With automatic product checks enabled it was 7.19 s. Each run used one warm-up and three timed trials in the same process. The baseline was the development build immediately before the third optimization pass. Review the actual footage as well as the 2D bounds.

[Free canvas](studio.md#english) · [Motion review](workflow.md#english) · [Install and verify](install.md#english)

## v1.0.0 · 从排版到动态自检 / From layout to motion review

面板新增「设计建议」和「动态自检」。从 16 条内置规则查适用条件与例外。排版时可在本地关联已审核案例，读取不透明的 16 位 PNG 并按 8 位 RGB 估算风险。文字动效沿用首读顺序。支持当前帧、关键时刻抽查和工作区逐帧检查，可定位问题并导出离线 HTML 与 JSON。

随包的光谱仪练习涵盖无字底图、两次排版、文字入场、四条引线和 AE 回传。演示使用 AE 实际渲染。单次检查上限为 2400 个采样帧。边界框和停留上限仍需结合字形、遮挡、对比度与真实播放复核。

Search 16 built-in rules and carry reading priorities into native text animation. Join reviewed cases locally and estimate placement risk on opaque 16-bit plates at 8-bit RGB precision. Inspect one frame, sample key moments or check the work area frame by frame. Locate issues and save offline HTML or JSON. The editable instrument exercise covers layout, motion, four linked callouts and a return trip to Pen. The preview is rendered in After Effects. Split long scans into runs of at most 2400 samples. Check glyphs, contrast, occlusion and playback separately.

[操作说明 · Guide](workflow.md) · [升级与验证 · Upgrade](install.md)

## v0.9.2 · 产品标注与动态引线 / Product labels and animated leaders

新增「智能标注」。从实际图层边界选点、分配编号、安排左右位置，检测采样时刻的重叠和交叉。用原生形状与图层控制器跟随目标，保留进度键和手工调节。附两版可编辑仪器练习稿生成器。动图来自 AE 实际渲染，展示目标移动、引线延伸与关联高亮。

Create numbered labels with native shape layers, automatic or explicit attachment points and linked focus. The planner samples obstacles and crossings, while layer controls follow 2D targets. Run the bundled generator for two editable instrument boards. The GIF shows a real AE render. Review movement between the sampled times.

[操作说明 · Guide](callouts.md) · [升级与验证 · Upgrade](install.md)

## v0.9.1 · 文字编排与改稿适配 / Text sequencing and revisions

多选点文本后进入「文字编排」。四种风格按角色、字号与内容给出推荐，支持逐行改选、层序优先、最少停留和副本预览。换稿保留既有时间与可读的手工动画属性。长文案可沿主体保护区收窄断行。对照页报告真实取帧时间，文字没有共同停留帧时提示分段复核。

Select multiple point-text layers for role-based timing, four styles, per-layer choices and minimum hold. Revisions retain manual animation records and can rewrap against explicit protected regions. Comparison captures the actual settled time when possible and flags disjoint intervals. The GIF is a synthetic example rendered in After Effects.

[操作说明 · Guide](text-motion.md) · [升级与验证 · Upgrade](install.md)

## v0.9.0 · 八种原生文字入场动效 / Eight native text intros

新增「文字动效」入口。支持模糊渐显、逐字上浮、字距收拢、色块揭示、色块标记、数字滚动、字符解码与字符重组。保留源文本、用户变换与可编辑性。自由画板改稿时核对进度关键帧、选择器与色块归属。下方为 AE 实际渲染的八种入场。

Preview and apply native blur, rise, tracking, block reveal, marker, rolling digits, decode and shuffle. Source Text stays editable. The sync checks intro timing, selectors and ownership of shape helpers. The GIF shows an actual render from After Effects.

[操作说明 · Guide](text-motion.md) · [升级与验证 · Upgrade](install.md)

## v0.8.2 · 背景分析与主体避让 / Background-aware placement

排版候选支持 `protect` 保护区与多张 `--plate` 无字 PNG。按文字框计算对比度、边缘密度、明暗跨度与帧间变化，记录采样图的像素校验值。显著区域通过边界色差估计，默认只提示。可显式引用第一张底图，文字层保持独立。候选排序不能代替实际墨迹检验和完整回看。

Supply protected rectangles and ordered text-free PNGs. The planner reports rectangular contrast, texture and temporal risks, frame identities and unverified regions. Color-based proposals are advisory by default. Link one adjacent background only with --place-plate. Check the actual glyphs and playback separately.

[操作说明 · Guide](layout-plan.md) · [升级与验证 · Upgrade](install.md)

## v0.8.1 · 构图候选与中文断行 / Measured type and layout options

用 `python -B scripts/layout_plan.py --example` 试排。输入角色、安全区和重点词后可导出对照页、JSON 与可编辑的 Pen 画板。保留指定换行，保护常见单位、型号和专名，提示相邻标点与层级冲突。实际字体、图层和最终效果仍需在 Pen 与 AE 复核。

Run `python -B scripts/layout_plan.py --example`. Specify the reading focus, safe area and protected phrases to generate a comparison page, JSON and an editable Pen canvas. Manual line breaks are preserved. The planner flags punctuation and hierarchy risks. Verify final typography in both hosts.

[操作说明 · Guide](layout-plan.md) · [升级与验证 · Upgrade](install.md)

## v0.8.0 · 本地设计知识库 / Offline design library

用 `python -B scripts/layout_knowledge.py find "标点 换行"` 查询。内置 16 个设计主题，返回适用条件、处理建议、例外和复检方法。支持本地字幕筛选、定点回看、可选 FFmpeg 抽帧去重和私有案例索引。新资料先进入候选，复核后再入库。工具不自动下载、训练或上传素材。

Run `python -B scripts/layout_knowledge.py find wrap` to explore 16 design topics. Rank local caption excerpts, inspect specific times, sample frames with optional FFmpeg and index reviewed cases. Unreviewed text cannot install rules. No media download, upload or model training is included.

[操作说明 · Guide](knowledge.md) · [升级与验证 · Upgrade](install.md)

## v0.7.1 · 方案审核与双向复检 / Version review and round trips

从自由画板的「历史」查看快照、分支和审核决定。同步后的修改先进入待审核，退回时保留原确认稿。安装联测现已覆盖回传副本再同步，第三次重开后检查可编辑文字、静态位置和两帧位置动画。对照图取同步时的第 3 秒，完整播放仍需另查。

Open 历史 in the canvas panel to compare snapshots, fork a proposal or record a decision. A new sync stays pending until approved. The smoke test now resyncs the returned Pen copy and checks editable text, layout position and both animation keys after the third reopen. The comparison uses a frame at three seconds. Review playback separately.

[操作说明 · Guide](studio.md) · [升级与验证 · Upgrade](install.md)
