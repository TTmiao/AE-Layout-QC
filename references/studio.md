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

## 改稿约定

| 对象 | 该改哪里 | 边界 |
| --- | --- | --- |
| 版式与内容 | 在 Pen 改正文、字号、位置、图像、颜色或层序 | 同目录和画板 ID 共享一段历史。独立项目分开存放。不要把整个核验目录当作可删缓存。 |
| 动画 | 在 AE 动画层或组控制层调位置、缩放、旋转、不透明度 | 保持定位父层、锚点、绑定注释及继承透明度表达式。旧层保持原时间，新建节点默认静止。 |
| 文字 | 普通横排文字，匹配本机字体。显式分行保留 | 不自动重写海报断句。固定宽度超限时回 Pen 明确断行。字体和行框渲染可能有差异，必须同尺寸对照。 |
| 图形与图片 | 支持实色矩形、圆角、椭圆、分组和相对路径 PNG、JPEG | 图片按 cover、contain 或 stretch 放入独立层。同步保存内容指纹副本，便于还原旧稿。 |
| 增删 | 老节点按 ID 追踪，删除时停用并隐藏 | 同 ID、同类型同父级可恢复。复制或删后重画的节点视为新对象。 |
| 局限 | 遇到冲突先保留当前版本，再检查具体 ID | 复杂外观、跨组重绑、混排文字、外部脚本和第三方动效不在本次验证内。组透明度按子层继承，叠加处可能不同。 |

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
- Compositions start at 10 seconds and 30 fps with square pixels. The checker compares motion and identity and reopens the saved AEP to compare rendered pixels at 3 seconds. Compare the Pen reference at native size and play the animation. Complex effects, cross-group moves, rich text, third-party animation and arbitrary expressions need separate review. If an import stops, inspect the active project before saving.

## CLI

~~~powershell
python -B scripts/pen_canvas.py diff "$doc" --board Waveform
python -B scripts/pen_canvas.py sync "$doc" --board Waveform
python -B scripts/pen_canvas.py status "$doc" --board Waveform
python -B scripts/pen_canvas.py rollback "$doc" --board Waveform --target V01
~~~

指定 AE 的实际路径用 `--ae`，指定可信的 Pen 桌面 MCP 用 `--server`。只打开一个 AE 实例。同步和手工改稿不能同时进行。

Use `--ae` to point to the running AE executable or `--server` to point to a trusted Pen Desktop MCP binary. Keep a single AE instance open. Do not edit either project while syncing.
