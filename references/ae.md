# AE 取证和一键汇总

## 入口判断

先读适用的宿主和文件规则。核对 AE 版本、工程绝对路径、是否有未保存改动、目标版本和交付合成。优先使用能连接到目标 AE 的工具。没有连接时可用下述本机脚本。不能写工程时仍可只读取证，用户禁导出时不保存定帧。保护原工程、原始素材与现有输出。

内置采集器适合二维、无旋转、稳定时 100% 缩放的嵌套列表。结构为宿主中多个板预合成，每板一个指定名称的矩形底板、可选一个文字标题、多个行预合成。每行含一个文字层、一个形状层及可选产品图。图框与行框各是形状层中的独立矩形组。先读实际图层再配置。形状、文字与图片按类型唯一匹配，也可明确传名称或索引。

若有独立主标题、字幕、矩阵、竖排、3D、段落文本、父子旋转、多级缩放、时间重映射或不同结构，**换采集方法，保留验收规则**。沿父链与预合成逐级换算时间和四角，取实际可见墨迹，分别为每个阅读列建立 [v1 清单](checks.md)。用实际标注的矩形作为行容器，没有行框时只检查适用项。不可识别的内容须记录未测并看定帧。不要为了配合工具改用户图层名称、强制加框或改模板。

## 采集

按项目规范选一个已确认可写的独立运行目录 `$run`，每次复检用新的输出名或目录。`$skill` 指本技能根目录。脚本需要 Python 3.9+，像素步骤还需 NumPy 和 Pillow。AE 需要 ExtendScript、JSON 和脚本文件写入能力。若无权限，说明缺项，不自行改宿主设置。

在本次运行目录生成 `config.json`。以下仅示意，每个数字均按批准的版式、宿主时间、分辨率和交付范围替换。先抽最难的一张，确认底板、形状顺序、层映射和稳态时间，随后跑完整目标清单。

```json
{
  "hosts": [
    {"name":"示例宿主","time":4,"count":3,"deadline":2.5,"end":8,"group":"同组顶线"}
  ],
  "map":{"background":"示例底板","requireTitle":true,"frameGroup":1,"imageGroup":2},
  "expectedRows":12,
  "policy":{
    "tolerance":1,"gap":6,"minBottom":10,"rightPadding":8,
    "safeBounds":[24,24,3816,1056],"seams":[1920],"seamPadding":16,
    "roles":{"product":{"image":true,"align":"left","fontSize":22}},
    "motion":{"minHold":1.5,"visibleOpacity":5,"requireEase":true,"order":"topDown"}
  }
}
```

- `hosts` 写实际承载板的合成，必要时用 `id` 区分重名。`time` 是该宿主内已稳定且可见的时刻。`deadline` 是最晚到位的绝对秒，`end` 是可读区间的绝对终点。卡片开始时间取自身 startTime。若跨屏位置仍受上层变换，先把 `placed` 和标题基线再换算到交付屏幕。分别核上下半段和宿主淡化。`count` 与 `expectedRows` 要用原稿或独立清点数，不能用采集结果回填。
- `map` 可补 `text`、`shape`、`image`、`rowPattern`、`backgroundGroup`、`role`、`panelRole`。行按稳态位置自上而下排序。图文版、纯文字版、不同时间窗口或结构分别跑。纯文字设 `image:false` 且移除要求有图的策略。静态稿设顶层 `motion:false` 并在汇总时加 `--still`。
- 默认同级圆角固定。只有设计明确随尺寸变化，或多种高度的实测结果验证了同一规则时，才写 `policy.roles.product.thumbRadius`，例如 `{"ratio":0.18,"cap":6.2}` 表示图窗高乘系数再取上限。对每个图窗仍逐个校验，不能仅以多数票忽略少数值。描边核对半宽与容器。抠图中心是加法蒙版顶点包围框或源矩形中心，挖孔、透明边和曲线外扩要看真实像素。

## 运行

以下变量均由操作者核实。`$project` 是已打开工程的绝对路径，`$exe` 是同版本 AfterFX.com。准备命令只生成任务文件。实际执行前核对生成的路径和目标实例。Windows 示例按阶段执行，每阶段核对成功后再进入下一步。

```powershell
$s = Join-Path $skill 'scripts'
python -B -X utf8 "$s\prepare_ae.py" collect "$run\config.json" --run $run --project $project --png
```

确认命令退出码为 0，使用已验证的脚本入口运行本次 `collect.jsx`。读取已打开的工程，不打开别的工程，不改层、不保存工程。去掉 `--png` 可只取几何与动效。指定后只写该运行目录的新透明定帧。

```powershell
$job = (Join-Path $run 'collect.jsx').Replace('\','/')
Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList @('-r', ('"' + $job + '"'))
```

等到 `manifest.json` 写完并可解析，核对 `hostCounts`、`warnings`、板数、行数以及 PNG 数量和实际画幅。看是否有 `collect-error.txt`。AfterFX 进程返回不代表任务已完成。无响应先检查窗口、目标工程和脚本权限。可在同一实例通过已验证的 ExtendScript 入口对同一文件执行一次 `$.evalFile(File(绝对路径))`，先确认尚未生成结果，切忌多次排队。

### 原字号合行复测

有多行时用干净的临时 AE 实例重建点文本。需要比较语义断点的行可在其清单里加 `breakCandidates`，例如 `[["夏季自然科学展","家庭互动导览活动"],["夏季","自然科学展家庭互动导览活动"]]`。候选拼回去必须与原文完全一致。英文词间有空格、强制断句、复杂样式或动态文字时单独核原稿，必要时保留 `keepBreak:true`，不用简单去换行推断原文。

```powershell
python -B -X utf8 "$s\prepare_ae.py" measure "$run\manifest.json" --run $run --isolated
```

仅把 `--isolated` 生成的脚本交给**独立新建且可丢弃的无界面实例**。它要求空白、无改动、无文件的工程，在这个实例创建和移除测量合成，随后退出该实例。绝不在用户正在使用的实例运行它。若无法保证实例隔离，省略 `--isolated` 并仅在专用空工程测量，或保留未测。禁止关闭用户实例。

```powershell
$job = (Join-Path $run 'measure.jsx').Replace('\','/')
Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList @('-m','-noui','-r', ('"' + $job + '"'))
```

等到 `measured.json` 写完，排查 `measure-error.txt`。先验证原墨迹宽高误差不超过 0.1 px，复现失败的行视为未测。`singleWidth` 才是实测单行宽。`advanceEstimate` 仅用于排查，不能替代测宽。候选 `breakMetrics` 先看整段高度和最宽行是否超界，再看语义、尾行长短与 `rag` 行长差。

### 汇总

```powershell
python -B -X utf8 "$s\run_qc.py" "$run\measured.json" --png-dir $run --out "$run\report.json"
```

没有测宽步骤则用 `manifest.json`。无 PNG 时省略 `--png-dir`，如实标为缺证据。报告分别给出 `layout`、`pixels` 和 `motion` 的数量、定位、问题和未测。0 表示已跑的规则通过，1 表示有问题，2 表示缺证据或输入输出错误。逐项读报告，整体通过仍要复看成片和拼屏。对比度按 [独立检查](contrast.md) 执行。

## 修正次序

1. 明确只读或制作权限。制作先保护上一版，在可撤销的工作版本上按板、行、文字层 ID 重新确认对象。脚本本身只采集和诊断，实际修改由执行 Skill 的智能体按工程结构完成。
2. 先修文字与图片对应、缺字和图层缩放。统一同级样式后重新测宽，移除不必要的软换行，校正长行断点。保留换行之外的原稿、字距、样式区间和动效。
3. 再算框与间距。下一行框顶等于上一行框底加批准间隙。双行可能高于单行，不能把行中心等距当成框间等距。若最末描边加底边距超过底板，统一调整行高、容器或分栏，再算蒙版和预合成。禁止只把末行往上挤。
4. 把字形墨迹中心与框中心的差值换算回图层父坐标。移动有关键帧的层时保持整个轨迹与时间插值，不能仅改最后一个键。正文左对齐保留原列起点。换行或移图后重新计算图窗与文字安全范围。检查遮罩、父级裁剪和局部玻璃。
5. 最后调整整板顶线、标题基线、拼缝避让和动效窗口。重新采集受影响的全部实例，检查数值、实图和关键时间。保留无法自动确认的项与理由。
