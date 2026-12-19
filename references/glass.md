# 玻璃材质与环境光

[English](#english) · [12 个用法](../docs/guide.zh-CN.md#prompts) · [Pen 与 AE](studio.md)

```text
$ae-layout-qc
参考这张图的排版和玻璃质感，
产品用我的素材，背景用这张飞机图。
在 Pen 排好，分层同步到 AE 副本。
```

把参考图、产品和背景一起交给智能体。有现成的 Pen 稿或 AE 工程时告诉它用哪个画板或合成。参考图中的玻璃放在黑色场景里可能很暗。换成有冷光的机库，右侧面板和底部卡片应分别透出墙面与地面的光。保留品牌色、白按钮和选中态。

| 目的 | 路线 | 成果 |
| --- | --- | --- |
| 只想知道哪里发黑 | 检查底图覆盖、遮挡和填充 | 只给诊断。截图无法证明图层关系 |
| 想保留可改的设计稿 | Pen 静态取色，再按自由画板流程同步 | 同目录新稿，每块底板有独立色调和原生背景模糊 |
| 想跟随视频变光 | AE 面板选「材质」 | 当前工程中的预览或应用合成，原合成不动 |

## 先找光从哪里来

1. 在参考图里区分卡片几何、边缘反光、透光程度和场景照明。标出要保留的实色、图标、产品和文字。只选玻璃底板。
2. 暂时隐藏界面核对底片，逐块查看侧边、底部和圆角处。检查图片是否铺满、是否有黑色空区、遮罩、全屏压暗层或实色内框。没有底图的区域应先修背景。底片本来就暗时，核对预期后再调材质。
3. 先试最亮和最暗两处。同一版面可共用圆角、间距和描边规则，每块玻璃按所在位置取色。只调材质时锁定已确认的字号、位置、文案和动画。

## 在 AE 面板操作

1. 保存工作，打开 **Window → Pen AE Layout QC.jsx**。在合成中选择一块或多块底板，点 **材质**。窄面板从 **更多** 进入。
2. 选所有底板下方的可见二维背景。多层布景可先在工程副本里预合成完整底片。取色只看指定层，磨砂会作用于底板下方的实际合成画面。把文字和产品放在玻璃上方。
3. 先试 **环境自适应**。还可选透明、磨砂、深色、浅色或自定义。调透光程度、磨砂半径、环境取色、边缘高光、投影强度和中性底色。保留已有可见描边。勾选 **取色跟随背景** 可让色调随时间变化，关闭则固定当前取色，底下的画面仍会运动。**浅色文字保护** 在亮处增加遮光，仍须实测字下对比。
4. **预检** 只检查选层、结构和参数。**预览副本** 或 **应用副本** 各自新建合成并抽查当前帧中心和四个内侧点的背景透明度。五点之外可能有空洞，其他帧仍需检查。调第二次时回到原合成再做。
5. 副本留在当前工程，手动另存工程。副本脱离 Pen 同步，不把 AE 专属效果回传。后续改稿从保留绑定的源合成同步，再重新预览材质。

适用范围为可见、未锁定、普通混合的二维形状层，每层仅一个矩形、纯色填充和可选描边。保留图层位置关键帧。遇到蒙版、轨道遮罩、复杂形状、材质动画或其他效果时先拆出简单底板。新增调整层会改变下方图层序号。使用 `index`、`thisComp.layer(3)` 等表达式时先在副本核对引用与入场时刻。

## 在 Pen 稿上试色

智能体从保存的本地 JSON 格式 `.pen` 中读取画板和矩形 ID。使用已展开的绝对布局、纯色矩形及同画板尺寸、同位置的无界面背景 PNG（1×、8 位、sRGB、RGB 或 RGBA，无嵌入配置文件）。先核实设计稿里也有真实底图，采样 PNG 只供分析。下面的文件名和 ID 需换成实际值。在 Skill 根目录执行。

```powershell
python -B scripts/pen_glass.py poster.pen --board main --id side --id foot --background clean.png
python -B scripts/pen_glass.py poster.pen --board main --id side --id foot --background clean.png --background bright.png --preset adaptive --out poster-glass.pen
```

第一条只打印计划，第二条从两帧汇总出各自的固定色调，写同目录新文件。重复 `--id` 或 `--background` 可增加底板或样本。可选 `adaptive`、`clear`、`frost`、`dark`、`light` 或 `custom`。自定义至少给一项，`--blur` 为 0–100 像素，`--transmission`、`--tint`、`--highlight`、`--shadow` 为 0–100%。显式传入高光或投影可覆盖已有样式。透明缺口会中止，大片近黑会警告。自适应模式未指定透光值时可根据白字估算降低透光。

核对 JSON 的 `plates`、`warnings` 和 `whiteContrastEstimate`。退出码 0 仅表示计划或写入成功，2 表示输入或写入错误。打开新稿检查实际画面，按[自由画板](studio.md)单独同步。Pen 与 AE 使用各自的模糊算法，参数相同也要看渲染。

## 交付前看什么

对照原稿与副本的相同时码，提供整屏和局部。检查正常、最亮、最暗及过渡帧的边缘、色偏、闪变、字形、主体和选中态。用保留材质的无字帧及对应文字蒙版实测对比，另查图层坐标、关键帧、表达式和可编辑性。缺少底片、工程或帧时列明未测范围。不得把估算、静帧或示意图当作整段通过的证据。

<a id="english"></a>

# Glass and scene lighting

[12 prompts](../docs/guide.en.md#prompts) · [Pen and AE](studio.md#english)

```text
$ae-layout-qc
Match the layout and glass in this reference.
Use my products and this aircraft photo.
Lay it out in Pen and send editable layers
to a copy of my AE project.
```

Attach the reference, products and background. Identify the board or composition if you have one. Glass in a dark reference may look black. Over a lit hangar, let each panel pick up the wall or floor beneath it. Keep brand colors, white buttons and selection states intact.

| Goal | Route | Result |
| --- | --- | --- |
| Explain dark panels | Inspect coverage, occlusion and fills | Read-only findings. Screenshots cannot establish layer order |
| Keep an editable design | Sample in Pen, then use freeform sync | A sibling file with a fixed tint per plate and native backdrop blur |
| Follow changing light | Choose 材质 in AE | A new preview or application comp in the open project |

## Find the light first

Separate geometry, edge reflections, transmission and lighting in the reference. Protect opaque controls, icons, products and text. With the interface hidden, inspect every plate at the sides, bottom and corners. Check for gaps, masks, dark overlays and opaque inner fields. Fix missing coverage first. Test the brightest and darkest areas with the same spacing and radii, sampling each plate locally. Preserve type, layout and animation in a material-only edit.

## Use the AE panel

1. Save your work. Open **Window → Pen AE Layout QC.jsx**. Select one or more backing shapes in a comp. Choose **材质** (Material) or **更多** (More) in a narrow panel.
2. Pick a visible 2D backdrop below all targets. For a layered scene, precompose a clean plate in a project copy. Tint samples the chosen layer. Blur affects the actual composite underneath. Keep foreground content above the glass.
3. Start with **环境自适应** (Adaptive), or choose clear, frosted, dark, light or custom. Adjust transmission, blur radius, color pickup, rim, shadow and neutral level. Visible strokes stay intact. **取色跟随背景** tracks color over time. Turn it off to freeze the tint while the scene continues to move. **浅色文字保护** darkens bright areas for light type. Check the rendered contrast separately.
4. **预检** checks selection, structure and controls without writing. **预览副本** and **应用副本** each create a comp and sample background alpha at the center and four inset points on the current frame. Inspect other areas and times yourself. Return to the original comp for another pass.
5. Save the project separately. The new comp is detached from Pen. AE material effects stay in AE. For later revisions, sync the linked source comp first and preview the material again.

Use visible unlocked 2D shape layers in Normal mode with one rectangle, a solid fill and an optional stroke. Layer position keys remain editable. Separate complex geometry, masks, track mattes, animated materials and other effects from the backing plate first. Inserting adjustment layers can shift layer indices. Check expressions such as `index` and `thisComp.layer(3)` and review entrance timing in the copy.

## Try a tint on a Pen document

Use a saved local JSON `.pen` file with explicit absolute layouts, solid rectangles and known board and node IDs. Export aligned UI-free background PNGs at 1× board size in 8-bit sRGB, RGB or RGBA without an embedded profile. Confirm the actual artwork extends behind each plate. The sampling files supply evidence only. From the Skill root, substitute your paths and IDs.

```powershell
python -B scripts/pen_glass.py poster.pen --board main --id side --id foot --background clean.png
python -B scripts/pen_glass.py poster.pen --board main --id side --id foot --background clean.png --background bright.png --preset adaptive --out poster-glass.pen
```

The first command prints a plan. The second uses both frames to choose one fixed tint per rectangle and writes a new sibling file. Repeat `--id` and `--background` as needed. Presets are `adaptive`, `clear`, `frost`, `dark`, `light` and `custom`. Custom requires at least one setting. Use 0–100 px for `--blur` and 0–100% for `--transmission`, `--tint`, `--highlight` and `--shadow`. Explicit rim or shadow overrides can change existing styles. Transparent gaps stop the run. Large near-black areas trigger a warning. Adaptive mode can lower transmission for estimated white contrast unless you supply a value.

Read `plates`, `warnings` and `whiteContrastEstimate`. Exit 0 means the plan or write succeeded. Exit 2 identifies an input or write error. Open the new design and [sync the freeform board](studio.md#english) separately. Compare the actual renders because blur can differ between hosts.

## Before delivery

Show full frames and details at matching times before and after the edit. Inspect typical, bright, dark and transition frames for clipping, color shifts, flicker, legibility, subject overlap and selected states. Measure contrast with the glass retained in the text-free frame and a matching text mask. Verify coordinates, keys, expressions and editability. Report missing evidence. Estimates, stills and diagrams cannot certify a complete video.
