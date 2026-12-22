# 复用版本与审核规则

从 Skill 根目录运行下面的示例，只用 Python 标准库和内存，输出 JSON，不会读写工程、启动软件或联网。

```powershell
python -B -S scripts/revision_demo.py
```

海报编辑器保存原稿 draft、分支起点 blue-base 和改色版 blue。预览蓝色版后跨方案采用原稿，工作版保持 blue。重新载入记录后应用旧预览会被拒绝。新对照的基准是 draft，颜色从白变蓝，退回原因为「保留白色背景」。最后确认稿是 draft，待审数为 0。

## 宿主接入顺序

1. 由宿主管理自己的稳定文档 ID、版本 ID、父版本映射和当前工作版。每次操作读取一致的快照，新建一次 `RevisionBook(workflow, parents, current)`。缺少 workflow 的旧历史按 legacy 读取，不自动采用或写回。不要将现有文档的历史合并到另一个工作区。
2. 保存时由宿主生成不可变快照并校验材料。用 `add(key, parent, fork=...)` 创建分支起点，后续同方案修改用 `add(key, parent)`。文件名、像素、关键帧和页面字段由宿主解释。版本规则只接收可序列化的元数据，不依赖文件路径。
3. 用 `summary()` 读当前版、确认稿和待审数。核对 `baseline(key)` 与目标证据，按宿主类型计算差异并说明未覆盖项。用稳定文档 ID 调用 `guard(key, context)`。只有本次对照成功生成后才用 `record_preview(key, context, guard, blocked=...)` 记录凭据。工作副本另有未提交修改时阻止决定。
4. 收到明确决定后重新读取记录、核对目标和基准的材料。将预览时的原凭据交给 `decide(key, action, note, guard, context=document_id)`。Python 接口要求显式提供 context。旧预览过期先重新展示差异。不要为旧决定自动补发凭据。退回必须有原因，采用不会更换工作版。
5. 只在成功后将版本记录、工作版和宿主数据一起发布。失败丢弃本次内存对象。真实宿主仍须实现并发互斥、原子写入、备份及恢复。凭据用于校验状态新旧，访问权限和身份验证由宿主负责。

[排版工具](versions.md) 的工作版、确认稿和审核状态沿用原有格式。接入示例在 `scripts/revision_demo.py`，规则在 `scripts/revision_book.py`，Pen 的证据与文件校验在 `scripts/pen_versions.py`。不需要迁移历史目录。
