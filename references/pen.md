# Pen 画板与 AE 原生图层

适用于从本地 Pen 文档建立产品信息板，在同一组节点上改稿，保留 AE 行动效。实测为 Windows、Pen Desktop 2.0.5、After Effects 27.0。采集调用官方桌面 MCP，本地生成 JSX，用户或有权限的智能体在独立 AE 工程运行。每次明确触发。没有驻留同步服务。

## 选稿和范围

1. 先辨认要改的画板、文案、字体、带图或纯文字、每板行数、刻意断句和目标动效。使用单独的可写工作目录，原稿和相对素材目录一起复制。禁止在公开仓库内试跑客户文件。不要运行别人发来的 JSX。
2. 有一张 A 板或同屏 A、B 两板，每板 1 至 6 行。采用模板中的命名和树结构。画板、面板和行用整数像素尺寸。背景、行框和分隔线使用实色，描边向内。概念图仅解释机制。
3. 当前模板的文字为普通横排点文本，支持 Microsoft YaHei normal/400/bold 与 Noto Sans SC 400，设置显式字号、行高倍数和六位十六进制颜色。不支持文本动画、样式混排、组件实例、任意矢量、玻璃效果或变换嵌套。遇到不兼容属性先检查实际文件，未映射的属性需人工核对。
4. 名称区分大小写。所有节点 ID 保持唯一且稳定。第一层画板只包含各板的 caption 与 panel。每行通过四项 padding 明确右边距，行间距在 list 的 gap 中控制，list 让内容决定高度。

```text
board
├── A.caption                   text
└── A.panel                     frame
    ├── accent                  rectangle
    ├── title                   text
    ├── rule                    rectangle
    └── A.list                  frame / vertical
        ├── A.row.1             frame / horizontal
        │   ├── window          frame / optional
        │   │   └── image       rectangle / image fill
        │   └── product         text
        └── A.row.2 …           consecutive, in reading order
```

第二板把 A 前缀换为 B。图片使用工作目录下的相对 PNG 路径、contain 和六项无旋转变换，完整图用 `[1,0,0,1,0,0]`。采集时登记内容摘要。改稿若替换了图片即使同名也应停止，用旧素材保留原版并在新目录建立新版。

## 运行顺序

以下命令从 Skill 根目录执行。Python 3.9+，安装 Pillow，完整像素复检还需 NumPy。将设计稿复制到已确认的目录中，PowerShell 变量 `$run` 指向该目录。Pen 打开已保存副本。多画板加 `--board` 指定 ID。特殊安装位置可通过 `--server` 指定可信的官方桌面 MCP 程序。

```powershell
python -B scripts/pen_capture.py "$run/board.pen" V01
python -B scripts/pen_bridge.py prepare "$run/核验/V01_layout.json"
```

每步成功再继续。检查 1× 参考和实际布局，遇到缺图、旧缓存或几何冲突先解决。首次在无内容、无文件名的独立 AE 工程运行 `Pen_V01.jsx`，成功后确认 `Pen_V01.aep`、状态、JSON 与 PNG。生成复查脚本。

```powershell
python -B scripts/pen_bridge.py readback "$run/核验/V01_layout.json"
```

关掉已保存的测试工程，重新打开 V01，运行 `Pen_V01_reopen.jsx`。确认重开报告和定帧已经落盘。执行以下命令。

```powershell
python -B scripts/pen_bridge.py check "$run/核验/V01_layout.json"
```

- 对所有 product 先按原字体、字号和字距测合行后的实际字形。可用宽度等于底框宽减正文左侧起点和右内距。相等也合并。文字左侧按墨迹定位，垂直方向按整段字形居中。确实过宽时保留原有合理断点，单行超宽且没有断点的回 Pen 调整分栏或断句。不能只压缩一行。
- 明确的语义换行用 `prepare --keep 文字节点ID`，可重复指定，通过 `--previous` 继承。中英文空格需核原稿，两个相邻英文词或型号可能粘连时停止自动合并。不能将源稿断行直接视为作者批准。
- `check` 读取行框、正文、图窗和动画记录，调用通用排版检查，比较保存与重开后的图层数据及定帧。查看 `merged` 中每条记录，缺实测或未通过不得交付。另看完整入场、图片主体、字形渲染差异、底部描边、拼缝和实际背景。首尾静帧一致不能代替动效复核。
- 可选回写仅生成新副本。通过检查后执行 `python -B scripts/pen_bridge.py repair "$run/核验/V01_layout.json" --file "$run/board.pen"`，只移除核准的软换行。源文件必须仍与采集指纹相符。打开生成的 `board-V01-reflow.pen`，用新修订号再次采集，防止布局变化或裁切。

## 原位改稿与冲突

```powershell
python -B scripts/pen_capture.py "$run/board.pen" V02
python -B scripts/pen_bridge.py prepare "$run/核验/V02_layout.json" --previous V01
```

V01 保存手调动画后再运行 `Pen_V02.jsx`，输出另存 V02，按相同步骤重开验收。更新文案、字号、映射字体和列表间距时，以节点 ID 和图层注释配对。在父级空对象更新排版位置，子层保留名称、位置及透明度关键帧。模板每行错开 9 帧、入场 30 帧，6 行在第 75 帧到位，30 fps，合成 4 秒。改稿对比的是同步前后的实际动画。默认图层名称可能保留首次导入的文字，以可编辑的源文本为准。

增删行、重排、改 ID、改层级、改尺寸、图片冲突或动态源文字均需停止，保留旧版。若 AE 中途报错，不要覆盖前版，撤销该次操作或关闭未保存的测试副本再打开前版。保留错误记录，查清原因后换新修订号再试。采集、程序退出码、几何验收、编排判断和最终预览分别记录。
