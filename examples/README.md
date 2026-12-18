# 今日活动 · Today's events

先试着找出活动导览牌上的四处问题。下面的清单是手工构造的几何样例，所有尺寸均为示例值。使用 Python 标准库即可离线检查，无需 AE、字体或图片。

Find four defects in a three-row event guide. These synthetic geometry fixtures use illustrative dimensions, with no measurements from AE. Only the Python standard library is required.

在仓库根目录运行 / Run from the repository root

```sh
python -B scripts/audit_layout.py examples/manifest-faults.json
python -B scripts/audit_layout.py examples/manifest.json
```

[问题版](manifest-faults.json) 返回 `issues`，退出码 1。四处问题触发六条诊断。[修正版](manifest.json) 返回 `pass`，退出码 0。

The [faulty guide](manifest-faults.json) intentionally exits 1 with six findings. The [corrected guide](manifest.json) exits 0.

| 定位 / Finding | 修复 / Fix |
| --- | --- |
| `tour` · `text.centerY` | 文字上移 5 px，中心从 83 回到 78。Move the text up 5 px to match the row center. |
| `sound` · `wrap.unnecessary` | 120 px 能放进 224 px，保持字号并合为一行。Keep the type size and remove the forced break. |
| `sound` · `rows.gap` × 2 + `rows.gapSpread` | 16 和 8 的平均值恰好是 12。第二行整体上移 4 px，两处间隙才都为 12。Move the entire middle row up 4 px to equalize both gaps. |
| `talk` · `frame.clipCell` | 将行预合成底边从 250 延至 254，容纳底框及描边。Extend the cell to y = 254 to clear the frame and its stroke. |

末行单排需 280 px，只有 224 px 可用。保留双行，整段居中。

The last title needs 280 px on one line. Keep both lines centered vertically as one block in the 224 px column.
