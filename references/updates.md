# 版本记录 · Release notes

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
