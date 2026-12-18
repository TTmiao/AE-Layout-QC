# AE 工程几何与文字检查

用 Python 3.9+ 标准库运行。清单用 UTF-8，可带 BOM。两个命令都不会启动或修改 AE。

```powershell
python -B -X utf8 "$skill\scripts\audit_layout.py" "$run\manifest.json"
python -B -X utf8 "$skill\scripts\test_layout.py"
```

先确认 `$skill` 是本技能根目录，`$run` 是本次允许的检查目录。首条命令默认向终端输出 JSON。追加 `--out "$run\geometry.json"` 只新建报告，不覆盖同名文件。第二条命令用内存样例回归测试。

## 怎样准备清单

- 顶层放 `version: 1`、`panels` 数组、`rows` 数组、`policy` 对象、`warnings` 数组。每个漏映射、跳过的合成或无法精确换算的变换都写进 `warnings`，否则检查器看不到漏项。对照工程核对板数和行数。
- 坐标采用连续像素边界 `[左, 上, 右, 下]`，右、下不减一。按入场结束且内容可见的同一时刻映射。各行坐标都换算到卡片本地，包含父级变换、锚点和预合成位移。屏幕坐标另记。
- 每块板填唯一 `id`、本地可见底板 `bounds`、同一底板在交付屏上的 `placed`、宿主 `screen`、顶部对齐组 `group`、同级视觉属性 `style`。同一组跨屏比顶部，同一宿主组内按横排查重叠。有意错位、不同时间段的卡片分组。可用 `baseline` 传屏上标题基线 Y。用 `panel.role` 区分不同模板。
- 每行填 `id`、所属 `panel`、排版角色 `role`、自 1 起的连续阅读序号 `index`、保留换行的 `text`、整段字形的实际墨迹框 `textBox`、行底框路径 `frame`、行预合成的裁剪边界 `cell`。多列先分成独立纵列，各列各自编号。文字框不能用段落容器或图层锚点替代。
- 字体给 PostScript 名 `font`、本地实际 `fontSize`、`tracking`、`leading`、`color`，可补 `weight`。把要求同级一致的圆角、填色、透明度、描边等放入 `style`，行框描边全宽用 `style.strokeWidth`。预先统一精度和单位，别放图层名、产品内容或坐标。不同样式段、字体替换和未取到的属性要显式记入 `warnings`。
- 有图行提供图窗 `imageBox`、图中内容中心 `imageCenter` 和两轴实际缩放 `imageScale`。按图窗内裁切后的可见范围确定中心。若只取得锚点，记录局限并看实际像素。无图行省略这三项。
- 多行提供 `singleWidth`。用原字号、字重、字距和缩放实测合成一行后的字形宽度。没有可靠值就写 `null`。左对齐默认可用宽度为底框右边减正文起点和预留右边距。居中、右对齐或特殊避让区域要传 `availableWidth`。批准的语义硬换行单独标 `keepBreak: true`。不能用字符数推算，也不要为了通过检查缩小一处字号。

## 策略与判读

默认偏差 `tolerance` 为 1 px，越界与描边另按 0.01 px 浮点误差检查。默认 `rightPadding`、`minBottom` 和 `seamPadding` 为 0。下面是示例配置，按当前批准的版式和屏幕改写，数值并非通用规格。

```json
{
  "tolerance": 1,
  "gap": 6,
  "minBottom": 10,
  "rightPadding": 8,
  "safeBounds": [30, 20, 3810, 1060],
  "seams": [1920],
  "seamPadding": 16,
  "roles": {
    "product": {"align": "left", "fontSize": 22, "image": true},
    "caption": {"align": "center"}
  }
}
```

| 报告项 | 处理 |
| --- | --- |
| `different.*`、`target.*`、`font.displaySize` | 按角色对照字体和样式。可在 `policy.roles` 里指定目标值。未指定时众数只供定位，数量相同取首次出现值。最终字号按屏上底板高度比换算。 |
| `text.*`、`frame.*` | 对照整段字形中心和底框中心，检查首行起点、边距、描边和预合成裁切。角色 `align` 可取 left、right、center。`anchor` 分别表示左内距、右内距、相对框中心的水平偏移，单位像素。 |
| `wrap.*` | 查看不必要断行、空行、部分标点或单位错断。型号完整性、词义和断句仍需核原稿。 |
| `image.*` | 查图窗宽度、同高行的图窗高度、居中、非等比和图文碰撞。再看真实产品轮廓和边缘。 |
| `rows.*`、`panel.bottom` | 按相邻底框路径边界逐对量间隔，核同模板最大最小差。指定 `gap` 后同时逐对比目标。底部余量含半个描边。 |
| `panels.*`、`screen.*` | 查卡片顶部、已给基线、同排重叠、安全区和竖向拼缝。只有同排所有间隔都应相等时才设 `panelGap`。 |

退出码 0 表示已覆盖的几何规则通过。1 表示有问题，同时查看 `issues` 和 `unverified`。2 表示缺测或输入输出无效。用 `at` 定位板和行，`actual` 和 `expected` 表示实测与参考。单样本无法推断一致性，缺省的目标、样式字段或安全区没有参与比较。另查实际渲染、运动过程和内容准确性。
