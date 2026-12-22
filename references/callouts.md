# 智能标注 · Linked callouts

[English](#english) · [安装](install.md) · [自由画板](studio.md) · [文字动效](text-motion.md)

为选中的二维部件生成可编辑的编号、说明、引线和端点。工具根据图层关系关联产品。编号和名称由操作者核对，无法从产品照片中辨认出零件型号。

## 十分钟练习

在 Skill 目录用 PowerShell 运行下方命令，指定已获准的仓库外本地父目录。脚本将在其中新建 `instrument-lab`。如有同名目录，改用新名称。

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "已获准的练习父目录 / Approved practice parent folder") -ErrorAction Stop).Path
$run = Join-Path $baseDir "instrument-lab"
python -B scripts/callout_demo.py "$run"
```

1. 用自由画板把 `instrument-1.pen` 的 `Studio` 同步到空白 AE 工程。打开合成，播放头放在起点。练习稿是原创概念图，型号仅作演示。
2. 选择「光学镜组」「状态指示灯」「数据接口」「供电接口」四个实体图层。打开面板下方的「智能标注」，小面板点「更多」。列表按 AE 给出的选层次序编号，先检查哪一个目标对应哪一行。
3. 可以为每行修改名称、左右方向与锚点。建议先用自动选点。手动锚点按源图层矩形百分比计算，左上 0、0，中心 50、50。数据接口的中心附近有触点，左边缘 0、50 适合向左引出。
4. 在 1080p、30 fps 样稿可试字号 30、入场 26 帧、间隔 9 帧。「预览副本」在独立合成试播。回到原合成，重新核对选层和参数后点「创建标注」。不自动保存。一次 AE 撤销可退回这批操作。
5. 选中目标、文字或引线，再点「智能标注 → 关联高亮」。端点光环、引线和说明框会一起响应。用「取消高亮」复原。也可以在文字层为 `AEQC | Focus` 加 0 到 100 的关键帧。已有高亮动画时面板不会改写。
6. 给 `Instrument` 父组加一小段位移动画，保存，再同步同目录的 `instrument-2.pen`。第二稿将仪器向右移 45 像素，变更型号并增加一个设计节点。检查成对的图层、四个编号、位置动画与高亮，重开后逐帧核实跟随关系。静态画面对照会包含 AE 新增的标注差异。

## 使用边界

- 每批 1–16 个启用的常规 2D 实体层。Pen 图片控制层可解析到对应可见外观。空对象、3D、单独的调整层、引导层、遮罩源、独显和锁定层需另行处理。共用预合成只定位到图层边界。锚点不会跟踪素材内部的运动物体。
- 自动选点先试中心，遇阻再试四条边的中点。按实际字号测量标签，检查内缩 4% 的安全区、常规文字框、局部图形、已有标注和引线交叉。自动模式跳过边界框面积超过画面 65% 的非文字图层。若主体也被跳过，先选中它的二维图层，再用「动态自检 → 标注避让 → 保护所选产品」复检。此检查只提示风险，不会重新布置标注。锚点所在外壳允许穿出。由多个对象叠成的产品、透明区和非矩形对象仍需看画面。
- 用入场起点、最后到位、各自停留中段和末帧安排初始位置。目标和父层的关键帧、快速运动区间也会增加采样。用完 6000 次试排仍有候选时，减少本组选层重试。若已检查的候选均冲突，缩短名称、换方向或指定锚点。检查快速移动和遮挡时，用「动态自检」逐帧检查并回放。
- 文字和引线各一层，前后相邻。标签位置值是相对端点的偏移，微调后复查。保留编号及后面的两个空格、图层注释、链接控制器与 `AEQC | Trace` 两枚进度键。源文字改长度时底板宽度跟随。请勿改变辅助层的父级、缩放或旋转。
- 链接由 AE 图层控制器和持久图层 ID 双重确认。改名或调整图层次序不改变已有编号。同步时记录进度、强调、偏移、锚点和目标。目标若归档或不再可见，标注随之隐藏。若重画后换了 ID，先核对[显式重连流程](studio.md)。复制对象后自行改编号或删掉一半图层会触发冲突。

## English

In PowerShell, enter an approved parent folder outside the repository. The command above creates a fresh `instrument-lab` directory there. Sync the first Studio board. Select the Lens, Pilot, Channel and Power layers. Open **智能标注** (Linked callouts) in the AE panel. Review the per-target names, side and attachment point, then preview a duplicate and create the annotations in the original. Try **关联高亮** and **取消高亮** on a target or a generated layer. Animate the Instrument parent, save and sync the second file. Verify every target association after reopening.

Each label and leader form an adjacent pair. Retain their number prefix, comments, controls and timing keys. Position values offset a label from its moving anchor. The solver samples target and parent motion. If 6000 trials leave options untested, select fewer parts. If all tested positions conflict, try another anchor, direction or font size.

Automatic checks skip non-text bounds covering more than 65% of the frame. For a large product, select its 2D layer, open **动态自检** and choose **保护所选产品**. The check flags possible overlap without moving labels. Review actual playback and use every work-area frame for fast motion. The solver cannot track features inside footage or validate product identity.
