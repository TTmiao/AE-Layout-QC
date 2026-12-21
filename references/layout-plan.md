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
- 角色为 title、subtitle、body、metric、label、note。可分别指定 size、weight（400 或 700）、leading（行距倍数）、color、maxLines。角色默认值是起点。需要更换字体时，在 JSON 里指定 family，同时传入匹配的 `--regular` 和 `--bold` 字体文件。请自行确认覆盖字形、授权和宿主中的真实字体名称。
- 批准的换行用 `\n`。一旦有显式换行，整个块原样保留，过宽就拒绝该方案。自动断行保护常见数字单位、型号、组合字符和 `phrases` 指定的完整词。纯中文未知专名要显式提供。双标点只提示检查字偶距，不改原文。
- `prefer` 的 left、right、top、bottom 描述文字区。先少换行，再考虑孤字、偏好和用宽。左右两栏各试安全区宽度的 52%，上下位置各试 82%。右侧也是左对齐文字块。规则是启发式，不代表观众真实的眼动。
- 返回码 0 有候选，1 全部放不下，2 输入或文件异常。JSON 的 options 含每行实测宽度、字阶和位置框。Pillow 的字体度量不等于 Pen 和 AE 的最终像素。确认版必须另验实际图层、字体替换、视觉主次及运动过程。

## English

Run the example above from the Skill directory with fresh output names. Pass a UTF-8 brief and choose a one-based option with `--choice`. The board is an editable free canvas. Use stable IDs when syncing revisions. The first reading target is explicit, while other text blocks retain their input order. The planner measures full strings, preserves explicit line breaks and protects listed phrases, typical model numbers and units. Supply custom family names with matching regular and bold font files. A blocked plan does not emit a Pen file. Verify fonts and actual glyph bounds after sync.
