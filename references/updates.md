# 版本记录 · Release notes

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
