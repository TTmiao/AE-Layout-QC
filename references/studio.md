# 自由画板 · Free canvas

[English](#english) · [信息板模板](pen.md) · [同步流程图](../docs/diagrams/studio-zh-cn.svg)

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
6. 点击「回退」可回到上一份已验收工程。Pen 文件保留原样。要从空工程回到当前验收稿，点「打开」。需要在 Pen 侧操作时，在终端运行 `python -B scripts/pen_shortcut.py hotkey "$doc" --mode canvas`，前台保存指定文件后按 **Ctrl+Alt+F9**，结束时用 Ctrl+C。快捷键绑定启动时指定的文档。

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
| 增删 | 老节点按 ID 追踪，删除时停用并隐藏 | 同 ID、同类型同父级可恢复。复制或删后重画的节点视为新对象。 |
| 局限 | 遇到冲突先保留当前版本，再检查具体 ID | 跨组重绑、混排文字、外部脚本和第三方动效不在本次验证内。组透明度按子层继承，叠加处可能不同。 |

生成的合成为 10 秒、30 fps、方形像素。首次建立后不更改用户的原有关键帧时间。脚本检查身份、位置、文字、动效属性及第 3 秒保存前后渲染的一致性。最后请对照 Pen 参考帧检查字形和叠层，并实际播放。可见组控制层负责组动画，隐藏的基准层负责排版。用独立新版本处理冲突。失败时检查当前工程与状态文件，避免保存覆盖上版。

## English

[中文](#快速验证) · [Flowchart](../docs/diagrams/studio-en.svg)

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
5. **回退** opens the prior verified AEP and leaves the Pen document untouched. **打开** opens the current verified AEP from an empty project. Optionally run `python -B scripts/pen_shortcut.py hotkey "$doc" --mode canvas` and press **Ctrl+Alt+F9** after saving the specified Pen file in the foreground. Press Ctrl+C to stop.

### Editing contract

- A folder and board ID identify one history. Use separate folders for unrelated designs. Keep the AEP, the `核验` folder with its media and the Pen assets together. Never share project evidence from a client.
- Change text, layout and images in Pen. Animate the visible AE layer or group controller. Leave the shy layout parent, binding comments, anchor point and opacity inheritance expression intact. Existing layers keep their timing. New nodes start static. Removed nodes are archived. Restore their original IDs and structure to recover animation.
- Supports local PNG and JPEG fills, plain horizontal text, solid rectangles, ellipses and groups. Keep intentional line breaks. Add explicit line breaks in Pen if a fixed width is too small. Match fonts locally. Group opacity is inherited by children, so overlaps can differ.
- Compositions start at 10 seconds and 30 fps with square pixels. The checker compares motion and identity and reopens the saved AEP to compare rendered pixels at 3 seconds. Compare the Pen reference at native size and play the animation. Cross-group moves, rich text, third-party animation and arbitrary expressions need separate review. If an import stops, inspect the active project before saving.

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

~~~powershell
python -B scripts/pen_canvas.py diff "$doc" --board Waveform
python -B scripts/pen_canvas.py sync "$doc" --board Waveform
python -B scripts/pen_canvas.py status "$doc" --board Waveform
python -B scripts/pen_canvas.py rollback "$doc" --board Waveform --target V01
~~~

指定 AE 的实际路径用 `--ae`，指定可信的 Pen 桌面 MCP 用 `--server`。只打开一个 AE 实例。同步和手工改稿不能同时进行。

Use `--ae` to point to the running AE executable or `--server` to point to a trusted Pen Desktop MCP binary. Keep a single AE instance open. Do not edit either project while syncing.
