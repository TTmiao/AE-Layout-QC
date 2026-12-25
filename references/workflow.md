# 从第一版排版到动态验收

[English](#english) · [安装与升级](install.md) · [排版候选](layout-plan.md) · [动效](text-motion.md) · [标注](callouts.md) · [版本审核](studio.md)

用一台虚构的光谱仪练习。先做无字画面，按底图安排文字，再把参数从 760 nm 改成 865 nm，最后在 AE 中改为 905 nm 并回传。数字均为示例。整个练习在本机进行，使用独立目录和空白 AE 工程。

## 1　用画面决定文字放在哪里

在已安装的 Skill 目录或完整解压目录中运行。Windows 需能使用微软雅黑常规和粗体，Python 依赖见[安装说明](install.md)。按提示输入已获准、位于仓库和正式项目之外的本地父目录，脚本将在其中新建 `instrument-study`。已有同名目录时换新名称。后续操作沿用同一 PowerShell 窗口。

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "已获准的练习父目录 / Approved practice parent folder") -ErrorAction Stop).Path
$run = Join-Path $baseDir "instrument-study"
python -B scripts/studio_walkthrough.py prepare "$run"
```

1. 打开 AE 的「窗口 → Pen AE Layout QC.jsx」。窄面板从「更多」进入各项工具。选「自由画板」，指定练习目录的 `study-00.pen` 和画板 `Studio`，同步到空白工程。先核对仪器外壳、光学镜组、指示灯和两个接口。首次同步会保存并重开 V01。
2. 保留原始无字设计文件。检查 `核验/V01_reopen.png` 画幅是 1920 × 1080，属于这次练习。其他工程的底图需另行制作和确认。
3. 执行第二条命令。若第一版编号不同，按真实的核验图名称调整。

```powershell
python -B scripts/studio_walkthrough.py design "$run" --plate "$run/核验/V01_reopen.png"
```

生成 `study-01` 和 `study-02` 两套 .pen、.html 和 .json。先看 HTML 的灰色保护区、首读顺序和最弱的文字区域。PNG 只用于排版分析和预览，Pen 内仍是分层图形。16 位非交错 RGB/RGBA 底图按 8 位 RGB 估算，透明像素需先合成。最终颜色另看母版。

可选的 `--collection` 接受[已审核的本地案例目录](knowledge.md)。相关案例会出现在本地预览与报告中，请按项目保密要求存放。内置建议和案例均可离线复用。面板的「设计建议」可按「标点」「主体」或「动效」查使用条件、例外与复核方法。面板使用生成时内嵌的条目，已安装的旧面板与当前 [Skill 知识库](knowledge.md)可能不同。案例原文不会加入面板或 Pen。

## 2　从首读顺序生成入场和标注

1. 在同一目录把 `study-01.pen` 同步到 V02。只选 `Reading`、`Headline`、`Subhead`、`Caption` 四个点文本。图层名记录角色、节点 ID 和两位阅读顺序，例如 `metric / Reading / 01`。版面按原数组排布，入场按阅读顺序。改稿要保留 ID。
2. 在 30 fps 练习合成中把播放头放在第 3 帧，点「文字动效」，选「均衡」「内容优先」。试用总帧数 44、层间隔 6、最少停留 60。先看「预览副本」，再回原合成核对选层和起点，点「应用编排」。查看数字滚动、字距收拢和两层渐显，最后一层在第 47 帧到位。真实数据若不能出现中间读数，可把该行换为模糊渐显。
3. 选择光学镜组、状态指示灯、数据接口和供电接口的二维实体层，核对编号。在第 20 帧打开「智能标注」，先试字号 30、入场 23 帧、间隔 10 帧，方向依次为左、右、左、右。先自动选点，确认数据接口从左边缘引出。预览后回原合成创建标注。
4. 可在 `Instrument` 父组上加两枚位置关键帧，为第一、三项文字的 `AEQC | Focus` 加 0 到 100 再回到 0 的高亮。保存 V02。动画和标注的操作均需自己保存。

## 3　改稿、回传与复检

- 同步同一目录的 `study-02.pen`。V03 会新增一条装饰线，数值变成 865 nm。核对四条标注、原位置曲线和手调高亮。
- 在 AE 中把 `Reading` 改成 905 nm，将 `Subhead` 静态右移 2 px。保存，再点「回传到 Pen」。打开回传副本检查两处改动。沿用副本文件名同步一次，首次同步前保留回传字段和原坐标关系。V04 重开后确认副标题只右移 2 px，标注和曲线仍在。此时仍是待审稿。
- 打开原合成，在「动态自检」选择「工作区逐帧」。对 10 秒、30 fps 练习可先设安全边距 43 px、最少停留 45 帧，拼缝留空。检查完再用 `x220 y456` 和 245 帧重试，应能找出跨缝与停留不足。它们只是演练参数。
- 「关键时刻抽查」和「工作区逐帧」会显示进度。点「取消检查」或关闭进度窗会停止本次自检。切换合成、修改工程或手动移动播放头也会中断。看到「未完成」应重新检查。正常结束或取消时恢复原播放头，手动拖动时保留新位置。
- 在结果列表选一行，点「定位该帧」查看首次检出位置。点「对应建议」查适用条件。可导出离线 HTML 和 JSON 到已有本地目录的新文件。报告包括合成与图层名称、标注、采样帧和检出位置，分享前先复核。
- 在「版本与审核」（窄面板显示「版本」）选择待审末版，点「查看差异」核对原稿和需保留的动画。确认内容、视觉主次与实际播放后，再决定是否采用版本。导出报告不会改变确认稿。

## 4　怎样解读动态报告

| 范围 | 能回答的问题 | 需要留意 |
| --- | --- | --- |
| 当前帧 | 播放头所在帧是否越界、跨缝或相交 | 不判断停留时长 |
| 关键时刻抽查 | 哪些入场、变换关键帧和邻帧值得复看 | 另约每半秒取样，快速穿越仍可能漏掉 |
| 工作区逐帧 | 工作区每一帧的二维字框、标注路径和端点是否符合条件 | 单次最多 2400 帧，长合成按阅读组分段 |

帧号从合成首帧 0 起算，工作区末端不计入。竖缝用 x，横缝用 y，坐标是合成像素。最多列出 500 项，横条表示首次和末次检出之间的范围，中间可能有正常帧。次数仅计实际检出。抽查的共同停留上限来自图层时间交集与工具入场到位时刻，已知没测到内容的帧会切断区间，未抽到的帧仍按可能可见计算。逐帧模式取连续测到所有内容的最长帧段。两者都无法证明观众能读完。互斥的多组文案应分段检查。

在「标注避让」中选择检查范围。只有可测的标注与产品同时出现时，才能核对标签或引线是否遮挡产品。

| 选项 | 适用场景 |
| --- | --- |
| 自动检查产品 | 默认检查可用的二维产品层。为排除大背景，会跳过边界框面积超过画面 65% 的非文字图层 |
| 保护所选产品 | 在打开「动态自检」前选中需要保护的二维产品层。适用于大型产品和重点部件。核对报告里的实测层数与未测提示 |
| 仅文字与标注 | 复核旧版检查范围，跳过非文字产品遮挡 |

快速运动或表达式驱动的遮挡请逐帧检查。边界框相交需再看字形，标注端点偏差超过 0.5 px 会报告异常。3D、段落文本、源文本动画、遮罩、手工动画器等存在未测项。请另看嵌套合成、原图内部运动、效果外扩、半透明、遮挡、运动模糊、字号、字体混排、错字和实际观看距离。对比度要用[真实底片和墨迹](contrast.md)另测。已测范围未见风险仍需回放。

## English

Use the two commands above from the installed Skill or an extracted release on Windows with Microsoft YaHei and its bold face. Enter an approved parent folder outside the repository and use a blank AE project. Keep the same PowerShell window for the second command so `$run` points to the new exercise folder. Open **Window → Pen AE Layout QC.jsx**. Use **自由画板** to sync board `Studio` from `study-00.pen`. Check the reopened 1920 × 1080 text-free PNG, then run the design command with that path. Review the two HTML previews. The editable drawings remain native. The optional `--collection` joins reviewed local examples to the HTML and JSON only.

Sync `study-01.pen` in the same folder. At frame 3 select the four point-text layers for Reading, Headline, Subhead and Caption. Open **文字动效**, choose balanced and content order, and try 44 frames with a gap of 6 and a hold of 60. Review a duplicate before applying to the original. At frame 20 use **智能标注** on the lens, indicator, data and power parts. Try a size of 30, an entrance of 23 frames and a gap of 10. Check the targets and directions. Animate the parent position or the Focus control and save.

Sync `study-02.pen`. In the new AE version change 865 nm to 905 nm and move Subhead right by 2 px. Save, use **回传到 Pen**, then sync the returned copy once under its generated name. Keep the returned values and coordinate relationships unchanged until this first sync. Confirm that the subtitle moved by only 2 px and the callouts and keyframes survived reopening.

Open **动态自检** for a still, a sample of key moments or every work-area frame. Try a 43 px margin and a minimum of 45 frames. For a negative control enter seams `x220 y456` and request 245 frames. Split reviews longer than 2400 frames. The timeline is zero-based and the work-area end is exclusive.

**自动检查产品** checks callouts against eligible 2D products. It excludes non-text bounds larger than 65% of the frame. For a large or critical part, select its 2D layer before opening the checker and use **保护所选产品**. Compare the measured and candidate layer counts. **仅文字与标注** checks text and callouts alone. Use every work-area frame for short or expression-driven occlusions.

Sampling and frame-by-frame runs show progress. **取消检查** or closing the progress window stops a run. Switching compositions, editing the project or seeking manually can interrupt it. Rerun incomplete checks. The checker restores the original playhead unless you moved it.

Locate a finding, review related advice and export offline HTML and JSON files. These records contain local layer and composition names. The longest common interval is an upper bound. Check actual type, nested comps, visibility, masks, camera, motion blur, readability and playback. Open **版本与审核** (**版本** on a narrow panel), select the pending branch tip and choose **查看差异**. Exporting the check leaves the confirmed revision unchanged.
