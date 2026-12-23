[English](README.en.md) · **简体中文** · [使用手册](docs/guide.zh-CN.md) · [12 个用法](docs/guide.zh-CN.md#prompts) · [Pen ↔ AE](references/studio.md) · [样例](examples/README.md)

![AE Layout QC · 图文、尺寸、行框和网格四层分解示意](docs/assets/cover.svg)

# AE 排版设计与自检

在 Pen 里排版，在 After Effects 里做动效。改稿时按图层身份更新位置与文案，保留可编辑文字和已有动画。交付前，逐行检查字号、间距、裁切和入场节奏。

**v1.2.1 · 多画板导入**　追加或全部导入时，若有新画板需要读取，面板会自动启动已安装的 Pen 并检查连接。重新打开画板列表仍可查看上次导入失败的提示。[查看更新](references/updates.md)

[跟做光谱仪示例](references/workflow.md) · [看 AE 实机演示](https://github.com/TTmiao/ae-layout-qc/releases/download/v1.2.1/demo.gif) · [查设计建议](references/knowledge.md)

## 交给智能体安装

**Windows · v1.2.1**　复制下面整段，发给能在本机执行命令的智能体。它会同时安装 **排版 Skill** 和 **AE 常驻面板**，并检查 Pen 桌面端。

```text
请安装 AE Layout QC 完整 Skill 和 AE 常驻面板。
下载并解压此仓库最新版正式发布的 ZIP
https://github.com/TTmiao/ae-layout-qc
先读 references/install.md。
识别当前智能体，准备稳定的 Python 3.10+。
在解压目录运行以下脚本，依次追加参数
python -B scripts/pen_install.py
先 plan，再 install，最后 verify。
每步用 --agent 指定宿主，仅安装时加
--with-pen --launch-pen
查找 AE 和 ScriptUI Panels，多版本不明再问我。
复用 Pen，缺失时从官网下载，验签后安装。
其余组件就绪后，如需登录请提示我在 Pen 操作。
仅在独立空白 AE 工程中给 verify 加
--smoke-dir 和全新目录，运行双向联测。
逐项报告 Skill 加载、面板、MCP、文字编辑、
动效保留与回传。别关闭我的工程或强行覆盖文件。
如实列出未测项。
```

**已有安装**　把新版解压到单独目录，保存工程，备份原安装。依次运行 `plan`、`repair`、`verify`。遇到文件冲突先对照本机修改。[升级步骤](references/install.md) · [下载 v1.2.1 ZIP](https://github.com/TTmiao/ae-layout-qc/releases/download/v1.2.1/ae-layout-qc-v1.2.1.zip) · [操作流程图](https://github.com/TTmiao/ae-layout-qc/releases/download/v1.2.1/workflow.png)

保存工程并重启 AE，打开 **Window → Pen AE Layout QC.jsx**。拖动标签停靠，保存工作区。Pen 需要登录时，请在官方客户端完成。多版本选择、权限提示和账号验证可能需要本人操作。

## 你可以这样说

复制一段发给智能体，附上提到的参考图、素材或工程。主体和时长可以换成自己的。

### 把参考图的玻璃放进新场景

```text
$ae-layout-qc
参考这张图的排版和玻璃质感，
产品用我的素材，背景用这张飞机图。
在 Pen 排好，分层同步到 AE 副本。
```

智能体会分析参考图，按每块底板下的环境光调玻璃，避开飞机主体，再分层同步并复查文字和透色。你会看到整屏和同一帧的局部对比。换了背景，也不用再提醒它调整玻璃颜色。

### 型号能放一行却换行

```text
$ae-layout-qc
这些型号能放一行的都放一行。
别缩字号，双行文字作为整体上下居中。
同类信息板全部检查，列出改了哪些行。
```

用实际字体和可用宽度试排，扣除图标和内边距。保护型号、单位和刻意断句，复测文字与底框中心。

### 调整顺序后保留入场动画

```text
$ae-layout-qc
我在 Pen 里加了一行、删了一行，还换了顺序。
把改动同步到 AE，动画要跟着原来的产品走。
先列出增删和匹配关系，有歧义就停。
```

用已保存的画板和上次同步记录比对行 ID。区分新增、移除和换序，回看改稿前后同一产品的关键帧。

[全部 12 个用法](docs/guide.zh-CN.md#prompts) · [玻璃发黑怎么查](docs/guide.zh-CN.md#ask-glass) · [材质面板操作](references/glass.md)

![四个阶段依次是确认观看条件、试排难例、对照定帧、回看换场](docs/diagrams/workflow-zh-cn.svg)

### 离线检查

**不用 AE 也能试。** 在仓库根目录用 Python 3.10 或更高版本运行以下命令。第一条故意返回退出码 1，第二条应通过。

```sh
python -B scripts/audit_layout.py examples/manifest-faults.json
python -B scripts/audit_layout.py examples/manifest.json
```

几何、动效检查只用 Python 标准库。像素、对比度检查和全部测试还需要 NumPy 和 Pillow。建议在自己的虚拟环境中运行 `python -m pip install -r requirements.txt`。

## 改稿时选哪个入口

| 你想做什么 | 面板操作 | 需要留意 |
| --- | --- | --- |
| 看设计稿改了什么 | **差异** | 预检已保存的 Pen 稿相对工作版的变化。同步超时先到「运行详情」核对结果 |
| 看两个版本改了什么 | **版本与审核 → 查看差异** | 核对基准、采样帧和未测项。仅待审末版能决定，采用不会切换工作工程 |
| 看 Pen 和 AE 的画面差异 | **对照** | 在原尺寸下复核文字、材质和裁切，另看运动过程 |
| 找到一闪而过的遮挡 | **动态自检 → 工作区逐帧** | 默认自动检查产品。需要重点保护某个产品时先选图层，再选「保护所选产品」。取消后结果标为未完成 |

[同步中断后恢复](docs/guide.zh-CN.md#sync-recovery) · [版本操作说明](references/versions.md) · [动态检查练习](references/workflow.md) · [其他工具如何复用版本规则](references/revision-adapter.md)

## Pen ↔ After Effects

### 停靠面板

在 **窗口** 菜单底部的脚本列表找到面板。窄栏里悬停查看图标提示，面板很矮时从「更多」进入工具。[查看手动安装与面板用法](docs/guide.zh-CN.md#pen-desktop)。

### 自由画板

保存 AE 工程，在「选择画板」里选好[导入目标](references/studio.md#multi-board)，点「追加所选」或「全部导入」。插件会复用工程中已有的画板合成，另存组合副本。需要同步改稿或回传时，请回到原单画板工程。

在 Pen 把标题移进新组，换了图、重画了文字，也可以接着用 AE 的入场动画。点 **差异** 预览变更，**绑定** 把新对象连回原图层，或把已有的变换关键帧复制给新对象。面板会给出候选和理由，由你选定配对。

在 AE 改文案、文字样式或静态位置后，保存工程，点 **回传到 Pen**。支持的字段会合并到独立的 Pen 副本。双方改动同一字段且结果不同时会停下，保留原稿。点 **对照**，拖动分割线，看原尺寸、差异分布与报告中的取样时刻。用 **版本与审核**（窄面板显示 **版本**）切换工作工程、另建方案或[审核改稿](references/studio.md#版本历史方案分支与修改审核)。采用版本只更新确认稿标记。

[轨道海报练习与双向同步](references/studio.md#轨道海报) · [版本与演示](https://github.com/TTmiao/ae-layout-qc/releases/tag/v1.2.1) · [离线流程图](docs/diagrams/studio-zh-cn.html)

![Pen 改稿、绑定、AE 复检与静态修改回传](docs/diagrams/studio-zh-cn.svg)

Windows 实测。单画板首次同步使用空工程。文字、路径和分组可独立编辑，复杂填充按节点拆成透明图。跨动画组保留局部曲线，屏幕轨迹可能变化。动画、第三方效果和 AE 自建层留在 AE。

### 信息板模板

保存 Pen 稿件，在 AE 面板点 **同步到 AE**，或启动临时快捷键后在 Pen 按 **Ctrl+Alt+F9**。试试[三行星图样例](examples/pen-demo.pen)，移走一行、调换两行，再恢复原行。文字仍能编辑，入场曲线跟着对应的产品走。

![概念示意图。左侧为 Pen 画板，中间拆分文字与底框，右侧为 AE 动画关键帧](docs/assets/pen-bridge.svg)

支持 **Windows 上的 A/B 信息板模板**。保留原行 ID，按需增删、改序、换图。智能重排默认用 2.5 秒从上到下入场，卡音乐时用锁定时间。删除行会停用并归档。同步后另存工程，重开复检，可回退。复杂表达式、跨板移动和重建原行需要单独处理。

[按步骤完成导入和改稿](docs/guide.zh-CN.md#pen-desktop) · [查看分支流程图](docs/diagrams/pen-bridge-zh-cn.svg) · [模板与限制](references/pen.md)

## 交付前查什么

| 检查层 | 依据 | 能发现的问题 |
| --- | --- | --- |
| [版式与字形](references/checks.md) | 同级文字样式、真实墨迹框、单行测宽、底框和图窗 | 字号漂移、短词错断、双行偏心、图片变形、末行被裁 |
| [渲染像素](references/pixels.md) | 同一时刻的原尺寸透明 PNG | 实际字形偏移、行间隙异常、底描边缺失 |
| [入场与停留](references/motion.md) | 每帧位置和透明度、关键帧、换场边界 | 顺序错误、遮挡、到位超时、完整阅读窗口过短 |
| [对比度抽测](references/contrast.md) | 同帧无字底片和指定文字颜色 | 文字经过亮暗背景时局部难读，单独运行 |

![检查决策图。证据不足时补采或标明缺测，发现异常时修正、复测，再交付。](docs/diagrams/validation-zh-cn.svg)

### 在真实工程中使用

检查既有工程时，按[从图层映射到复检的操作手册](docs/guide.zh-CN.md)准备独立目录。通用采集器面向二维的「宿主 → 信息板 → 行 → 点文本与矩形框」。复杂父级、3D、段落文本和时间重映射需要另行取证。采集器只做诊断。由 Pen 导入并带定位父层的样例请走 [Pen 专用复检](docs/guide.zh-CN.md#pen-desktop)。

> [!IMPORTANT]
> `measure --isolated` 生成的脚本只交给新建、可丢弃的独立 AE 实例，测完会退出该实例。请勿在工作实例运行。生成的 JSX、JSON、定帧和报告可能包含工程路径与客户内容，放在公开仓库以外。

## 维护与迭代

交付时，Skill 会对照[复盘记录](references/lessons.md)区分通用问题和客户特例。已授权并在本机配置维护的使用者，可把新问题整理为匿名样例和回归测试，验证后更新本机版。公开推送每次单独确认。未配置时只给建议，详见[维护流程](references/iteration.md)。

- [SKILL.md](SKILL.md) 决定首轮沟通、执行边界与验收步骤。[设计方法](references/design.md) 和 [参考资料](references/sources.md) 说明取舍依据。
- 调整检查规则时，在 [scripts](scripts) 补一个能复现问题的测试，运行 `python -B -m unittest discover -s scripts -p "test_*.py"`。
- 发布前运行 `python -B tools/check_homepage.py`，核对两种语言的版本、矢量图几何、流程图源文件和本地链接。再按桌面与手机宽度检查实际画面。
