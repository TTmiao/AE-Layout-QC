# 从文案到 Pen 候选 · Layout planner

[设计方法](design.md) · [自由画板](studio.md) · [English](#english)

先明确第一眼看谁、下一步读什么。输入文案、角色和观看约束，比较四个文字区的位置，再选一个同步到 AE。结果是可编辑的自由画板候选。没有可用位置时不偷偷改文案、压扁字形或缩小字号。

## 先试内置样稿

在 Skill 目录执行。输出路径换成自己的独立目录，文件必须尚不存在。默认用 Windows 微软雅黑常规和粗体，本机需要 Pillow。

```powershell
python -B scripts/layout_plan.py --example --out options.json --preview options.html
python -B scripts/layout_plan.py --example --choice 1 --pen sky.pen
```

浏览器对照页按建议顺序编号。选择后在 Pen 打开，检查字体和断行，保存。在 AE 常驻面板选择自由画板，指定该稿件和画板 ID `Studio`。不要直接将浏览器截图作为交付。改稿时另存文件，保持画板和文字 ID 不变，在同一工作目录同步。

图层名中附有内容角色、节点 ID 与阅读顺序。多选点文本，在「文字动效」选「内容优先」读取该顺序。可给排版命令加 `--collection` 和已有的[本地案例目录](knowledge.md)，匹配的已审核记录仅进入 HTML 和 JSON。参见[整套练习](workflow.md)。

## 输入自己的内容

```json
{
  "board": "Studio",
  "size": [1920, 1080],
  "safe": [96, 84, 1824, 996],
  "focus": "Headline",
  "prefer": "left",
  "gap": 32,
  "background": "#111E2A",
  "items": [
    {"id":"Headline","role":"title","text":"向海洋深处提问","phrases":["海洋深处"]},
    {"id":"Deck","role":"body","text":"深海观测站 AX-32","size":36,"maxLines":2},
    {"id":"Depth","role":"metric","text":"2,100 m","color":"#FFBC86"}
  ]
}
```

```powershell
python -B scripts/layout_plan.py --brief brief.json --out plan.json --preview preview.html --pen ocean.pen
```

- `size` 是画布宽高，`safe` 按左、上、右、下给出像素坐标。`gap` 是相邻行块之间的间隔。示例数字可按项目调整。
- 1–20 个文字块按数组顺序自上而下排布。`focus` 指向首读文字，其余按数组顺序阅读。若另一个角色同样醒目，报告提示复核层级，不自动改变字重。
- 角色为 title、subtitle、body、metric、label、note、product、emphasis。可分别指定 size、weight（400 或 700）、leading（行距倍数）、color、maxLines。角色默认值是起点。需要更换字体时，在 JSON 里指定 family，同时传入匹配的 `--regular` 和 `--bold` 字体文件。请自行确认覆盖字形、授权和宿主中的真实字体名称。
- 批准的换行用 `\n`。一旦有显式换行，整个块原样保留，过宽就拒绝该方案。自动断行保护常见数字单位、型号、组合字符和 `phrases` 指定的完整词。纯中文未知专名要显式提供。双标点只提示检查字偶距，不改原文。
- `prefer` 的 left、right、top、bottom 描述文字区。先少换行，再考虑孤字、偏好和用宽。左右两栏各试安全区宽度的 52%，上下位置各试 82%。右侧也是左对齐文字块。规则是启发式，不代表观众真实的眼动。
- 返回码 0 有候选，1 全部放不下，2 输入或文件异常。JSON 的 options 含每行实测宽度、字阶和位置框。Pillow 的字体度量不等于 Pen 和 AE 的最终像素。确认版必须另验实际图层、字体替换、视觉主次及运动过程。

## 背景和主体保护

输入文件里可加 `"protect": [[1040,80,1800,990]]`、`"minContrast": 4.5`。坐标是画布像素，保护区可包含多个时刻的主体外框、拼缝和必须留白的位置。与任一文字框相交的候选会被排除。边缘相接仍允许。先按动效最大范围扩充保护区。4.5 是演示用对比阈值，交付按项目约定。

```powershell
python -B scripts/layout_plan.py --brief brief.json --plate dark.png --plate light.png --out risks.json --preview compare.html --place-plate --pen scene.pen
```

1. 按时间顺序给 1 至 24 张同画幅、同调色的 sRGB 不透明无字 PNG。支持 8 位底片和非交错 16 位 RGB/RGBA 底片。16 位输入核对透明通道后按 8 位 RGB 估算，报告记录原文件摘要、输入和分析位深。高位深母版要另查。保留本来会显示的材质、底板和遮挡。第一张用作可选参考画面。仅获授权加入底图时使用 `--place-plate`，此时输出的 Pen 和 HTML 都必须与第一张图同目录，且引用同名文件，移动时请一起带走。其他帧只参与分析。省略开关时，输出不会引用图片。
2. `proposals` 通过边界颜色和连通区域估算醒目区域，可能把灯光、墙面识别成主体。先看框再填写 `protect`。只有显式设置 `"avoidInferred": true` 才避开推测区域，若所有位置被挡则换版或核对框选。空结果不表示画面没有主体。
3. `risk.worst` 定位风险最高的底图片号（从 1 开始）和文字 ID。按矩形统计对比度第 5 百分位、低于阈值的面积占比、亮度边缘密度、明暗跨度和相邻样帧变化。按风险重新排序，数值是候选比较提示。时序变化按相邻样片亮度差计算，不能推导运动速度或连续闪烁。无合适背景就先改位置，再试[局部底板和玻璃](glass.md)。
4. 文字框不是实际墨迹。选版后用[墨迹对比度抽测](contrast.md)和[动态检查](motion.md)复核，另看真实播放。预览只显示第一张底图，最差时刻请依据报告打开对应原帧。

### 改稿时的侧栏

文案变长并进入手工保护区时，左右两侧候选会按剩余可用宽度重新断行。出现多块保护区时逐步收窄，记录 `reflow` 和原栏宽。保留字号、专名、数量单位与原来的手动断行。仅推测出的区域不参与这一步。换行算法不能判断所有中文词义，请把重要词组列在 `phrases` 中，并查看实测图。

## English

Run the example above from the Skill directory with fresh output names. Pass a UTF-8 brief and choose a one-based option with `--choice`. The board is an editable free canvas. Use stable IDs when syncing revisions. The first reading target is explicit, while other text blocks retain their input order. The planner measures full strings, preserves explicit line breaks and protects listed phrases, typical model numbers and units. Supply custom family names with matching regular and bold font files. A blocked plan does not emit a Pen file. Verify fonts and actual glyph bounds after sync.

Generated layer names contain the role, stable ID and reading order used by the panel. The optional `--collection` joins reviewed cases to local JSON and HTML reports. Non-interlaced opaque 16-bit RGB/RGBA plates are analyzed at 8-bit RGB for planning only.

Supply `protect` rectangles in left, top, right, bottom pixels. Repeat `--plate` with aligned, opaque, text-free sRGB PNGs in chronological order. The planner ranks placements by contrast, texture, luminance spread and changes between samples. Suggested subject boxes are color-based estimates. They are only enforced with `avoidInferred: true`. Only `--place-plate` links the first plate into adjacent preview and Pen files. The rectangular risk estimate is no substitute for actual glyph inspection or playback.
