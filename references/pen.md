# Pen 信息板与 AE 原生图层

自由布局、海报、不同形状的卡片请先读 [自由画板](studio.md)。下面只说明信息板模式。

适用于从本地 Pen 文档建立产品信息板，增删或重排行，保留原行的 AE 入场动效。实测为 Windows、Pen Desktop 2.0.5、After Effects 27.0。采集调用官方桌面 MCP，本地生成 JSX，用户或有权限的智能体在独立 AE 工程运行。可用 AE 面板、Pen 前台临时快捷键或命令行触发。不会监听保存事件。

## 选稿和范围

1. 先辨认要改的画板、文案、字体、带图或纯文字、每板行数、刻意断句和目标动效。使用单独的可写工作目录，原稿和相对素材目录一起复制。禁止在公开仓库内试跑客户文件。不要运行别人发来的 JSX。
2. 有一张 A 板或同屏 A、B 两板，每板 1 至 32 行，须在首次导入前为最大行数留够实际空间。采用模板中的命名和树结构。画板、面板和行用整数像素尺寸。背景、行框和分隔线使用实色，描边向内。概念图仅解释机制。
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
        └── A.row.2 …           order follows list children, IDs stay stable
```

第二板把 A 前缀换为 B。图片使用工作目录下的相对 PNG 路径、contain 和六项无旋转变换，完整图用 `[1,0,0,1,0,0]`。采集时登记内容摘要。换图时保留原图片节点，换用新文件名或新相对路径。历史工程仍需原 PNG，勿同名覆盖。

## 一键同步

以下命令从 Skill 根目录执行。Python 3.10+，安装 Pillow，完整像素复检还需 NumPy。将设计稿和所需素材复制到已确认的仓库外本地目录中。本例的设计稿为 `board.pen`，在 Pen 打开并保存副本。按提示输入该目录，后续命令在同一 PowerShell 窗口运行。多画板加 `--board` 指定 ID。

同一工作目录与画板 ID 共享版本记录。换文件名仍会更新该画板。独立项目分目录。先保存 Pen 和 AE，仅保留一个 AE 实例。首次用干净的空工程，后续使用当前验收版或空工程。查看差异，再触发同步。不要在处理过程中编辑或切换工程。

```powershell
$run = (Resolve-Path -LiteralPath (Read-Host "含 board.pen 的工作目录") -ErrorAction Stop).Path
python -B scripts/pen_shortcut.py panel --out "$run/PenSync.jsx" --file "$run/board.pen"
```

在 AE 选择「文件 → 脚本 → 运行脚本文件」，打开本机生成的 `PenSync.jsx`。也可以从「窗口 → Pen AE Layout QC.jsx」打开已安装的常驻面板。选「信息板模板」，在「设置」核对入场方式和时间，点「应用设置」。文件夹图标切换稿件，叠层图标选择画板 ID。点「差异」「同步到 AE」。需要自由构图、改稿重连、对照或回传时，另见[自由画板](studio.md)。面板依赖生成时的本机 Python 与 Skill 安装目录，迁移后重新生成。在 Pen 操作时也可单独启动下方命令，保存后按 **Ctrl+Alt+F9**。只有 Pen 在前台且窗口标题与文件名一致时响应，始终读取指定路径。不要同时打开不同目录下的同名稿。终端按 Ctrl+C 结束。换稿后更新命令路径并重启监听。

```powershell
python -B scripts/pen_shortcut.py hotkey "$run/board.pen"
```

特殊安装位置可给下方 `pen_sync.py sync` 或分步采集的 `pen_capture.py` 加 `--server`，指定可信 Pen 桌面 MCP 程序的绝对路径。`pen_shortcut.py panel` 和 `hotkey` 不接受这个参数。需固定面板和快捷键的路径时，通过[安装或修复](install.md)记录，再从安装后的 Skill 运行。

先查看差异。

```powershell
python -B scripts/pen_sync.py diff "$run/board.pen"
```

确认差异并准备好目标工程后再同步。

```powershell
python -B scripts/pen_sync.py sync "$run/board.pen" --mode smart --duration 2.5
```

从空工程打开当前验收版时单独执行。

```powershell
python -B scripts/pen_sync.py open "$run/board.pen"
```

仅需切回上一版时执行 `python -B scripts/pen_sync.py rollback "$run/board.pen"`，也可加 `--target V02` 选择已验收的版本。接续同目录、同画板的已验收分步工程，首次同步加 `--previous V02`，替换为实际版本。版本以工程另存、重开、数据与像素复检均通过为准。相同的画板、图片和选项会跳过重复导入。

同步结束后若看到「有新改动」，请检查采集后改过的源稿或素材。AE 保留本次采集版，核对后再同步。「待复核」表示无法重新读取稿件或素材，先查文件位置与权限。回退失败时核对实际打开的工程和版本记录。超时或关窗后先点状态区查看「运行详情」，按[中断恢复步骤](../docs/guide.zh-CN.md#sync-recovery)核对上次票据，避免重复提交。

- 直接移动列表中的原行。保留节点 ID 与层级，排序取列表子节点顺序。每板至少保留上一版一行。新增行用新 ID。移除行会停用并归档，同 ID、同结构恢复时复用原图层。删掉重画会获得新 ID。
- 智能重排 `smart` 按新顺序平移位置和透明度关键帧，默认 2.5 秒，支持 1 至 3 秒。每板可用帧数至少为 30 加行数减一。已有静态行应先补入场关键帧，或改用锁定时间。卡音乐、较长入场或额外变换动效用 `locked` 保持原行时间。两者新增行优先参考本板首个保留行的适用动画。手动控制 `manual` 保持原行时间，新行静止。
- 复查图层身份、旧行曲线、底框、换行、归档与新增行。位置偏移由定位父层承担。不要改总合成面板宿主、定位父层、绑定注释、子层关系或动态源文本。跨板移动、重建整板、改尺寸和复杂表达式需单独评估。

## 分步联调

在另一个空目录按需逐步执行，不与自动同步共用修订号。以下示例使用单画板。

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

保存 V01 手调动画后运行 `Pen_V02.jsx`，另存 V02，再按上面的步骤重开验收。默认合成 4 秒、30 fps。使用默认 1 秒模板时，六行首帧相差 9 帧，第 75 帧完成入场。图层名称可保留首次导入的文字，正文以可编辑的源文本为准。

分步操作遇到冲突或超时时，先检查 AE 当前工程、保存状态和错误记录。保留未保存的改动和前版工程，核实上次操作结束后再用新编号重试。
