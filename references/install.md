# AE Layout QC · Windows 安装与验收

[English](#english)　·　[中文首页](../README.md)　·　[画板练习](studio.md)　·　[排版自检](../docs/guide.zh-CN.md)

<a id="pen-local"></a>
## 仅本地导入与可选 MCP

在解压目录先运行下方的 `plan`，再执行 `python -B scripts/pen_install.py install --agent codex`。升级时用 `repair` 替代 `install`，宿主按实际情况指定。省略下载和启动 Pen 的参数。检查安装结果中 `filesStatus` 为 `installed` 或 `unchanged`，且 `skill`、`panelFile` 均为 `verified`。安装器的 `verify` 还会检查官方 Pen 连接。未连接时总状态可能是 `pending`，请核对具体字段。保存工作并重启 AE，在「自由画板 → 选择画板 → 仅本地」用空工程试导入。PR 可保持打开。

**可选的本地 MCP** 供智能体调用。只使用 AE 面板可以跳过。以下示例在解压目录用 PowerShell 和 Python 3.13 运行。先选定允许访问的本机项目目录，将其绝对路径替换到命令中。保留解压目录和此 Python 环境。

1. 创建独立环境 `python -m venv .venv-pen-local`
2. 安装依赖 `& .\.venv-pen-local\Scripts\python.exe -m pip install -r requirements.txt "mcp==1.30.0"`
3. 先检查同名服务 `codex mcp get pen-local`
4. 仅在尚未注册时添加 `codex mcp add pen-local -- (Resolve-Path .\.venv-pen-local\Scripts\python.exe).Path -I -B -X utf8 (Resolve-Path .\scripts\pen_mcp.py).Path --root "<项目目录绝对路径>"`

若已有同名服务，请核对启动参数，保留原配置。重新加载客户端后，用 `pen_boards` 列出已保存文件的画板，`pen_inspect` 检查图层，`pen_changes` 检查文件或图片变化。写入前重新获取 `revision`。用 `pen_edit_copy` 另存修改，用 `ae_import_boards` 导入，或用 `ae_sync_board` 同步单板、`ae_return_copy` 回传副本。

## 从一台新电脑开始

下列命令从官方仓库 [TTmiao/ae-layout-qc](https://github.com/TTmiao/ae-layout-qc/releases/latest) 的正式版解压目录运行。安装源和目标目录分开。请保留源文件，方便日后修复或卸载。安装器支持 Windows，自动获取 Pen 适用于 Windows x64。AE 由使用者自行安装并授权。旧版 AE 可能缺少字体、文字或图层接口，找到目录后仍要实测。

1. 在 PowerShell 运行 `python --version`。需要 Python 3.10 或更新版本，含 pip 与 venv。缺少时可由已获授权的智能体从 [Python 官方](https://www.python.org/downloads/windows/) 安装后重试。安装器优先复用满足条件的 Python，缺依赖时在用户本地应用数据目录建立专用环境，按 `requirements.txt` 安装二进制包。请保留 Python 和专用环境。
2. 先运行下方的只读计划，看目标 Skill 目录、AE 路径和冲突。这里以 Codex 为例，Claude Code 使用 `--agent claude`，Cursor 使用 `--agent cursor`。其他兼容宿主用 `--skills-dir` 指定绝对路径，指向放置各个技能的**父目录**。不传宿主时，有歧义会停止。
3. 安装时保留配置。已装 Pen 会复用。缺少时，`--with-pen` 允许从 [pen.dev](https://www.pen.dev/downloads) 下载并验证签发者，再启动官方安装器。仅在出现 Windows 权限或安装界面时按提示操作。任何签名或来源异常都应停止。已有 Pen 时可省略此参数。不要发送账号密码、验证码或登录文件。

```powershell
python -B scripts/pen_install.py plan --agent codex
```

核对计划后，仅在已确认安装并允许下载缺失的 Pen 时运行下面一条。已装 Pen 可去掉 `--with-pen`。

```powershell
python -B scripts/pen_install.py install --agent codex --with-pen --launch-pen
```

### 选择 AE 和 Pen

- 安装器先查运行中的 AE，再查注册表、程序目录和本地磁盘常见安装位置。失效记录会被排除。多个候选时复制报告内选定的 `AfterFX.exe` 路径，作为 `--ae` 参数。自定义安装也支持这个入口。面板安装在该程序旁的 `Scripts\ScriptUI Panels`。若 AE 缺失，可先装 Skill，安装 AE 后再运行 `repair`。
- 已安装多份 Pen 时，给 `pen_install.py` 的安装或修复命令追加 `--server` 和目标桌面端已签名 MCP 程序的绝对路径。安装时记录显式选择。移动后执行 `repair` 重新发现，或再次指定。面板里的样稿、脚本和程序路径均属于本机，生成的 JSX 请留在本地。
- 智能体检查 Skill 目录中的 `SKILL.md`、`agents`、`references`、`scripts` 和示例，按需新开会话确认技能列表可见。保存当前工程后自行重启 AE，点 **Window → Pen AE Layout QC.jsx**，拖到侧栏。AE 如提示脚本文件写入权限，请阅读提示后自行决定。安装器不改 AE 偏好、不关闭应用。

## 登录后继续

Pen 如要求登录，请在桌面端完成。已登录就继续。账号状态未知时可在 **Settings → Account** 确认。按[官方说明](https://docs.pen.dev/getting-started/installation)在 **Settings → MCP** 启用所用客户端，按需重载智能体并确认 `pencil` 可用。智能体端用 `get_app_state` 检查响应即可，无需输出文档名称。命令行登录与桌面账号分开，见[登录文档](https://docs.pen.dev/getting-started/authentication)。自动检查只记录桌面桥响应，登录状态保持未知，账号由本人确认。

```powershell
python -B scripts/pen_install.py verify --agent codex --launch-pen
```

| 报告字段 | 如何判断 |
| --- | --- |
| `skill`、`panelFile` | `verified` 表示文件一致。还要在宿主中确认 Skill 和菜单。 |
| `aeSession` | `target` 表示仅有选定的一个 AE 进程。联测还要求当前为空工程。 |
| `pen.mcp` | `connected` 表示 Pen 桌面桥响应。仅握手、客户端未启用、账号未确认和同步未测要分开记录。 |
| `sync` | 只有用下面的独立样稿走完全程才会报告通过。未做实测显示 `not-tested`。 |

### 第一次双向联测

在已获准存放测试文件的位置选择**尚不存在**的子目录。只开一个 AE，使用干净、未命名、没有素材的空工程。样例先检查 AE 字体接口和 Arial Regular，缺少时会在写入工程前停止。脚本会在指定目录新建两个设计稿、AE 工程及核验记录。先导入原生文字，给它加两帧位置动画，再修改排版并核对关键帧，再将 AE 改字回传到新的 Pen 副本。最后按回传副本的原文件名同步为 V03，重开检查可编辑文字、两帧位置关键帧和排版横坐标，同时复核原设计未被改写。完成后保留测试工程，不会自动关闭应用。不要拿客户工程做联测。

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "已获准的联测父目录") -ErrorAction Stop).Path
$check = Join-Path $baseDir "AE-QC-Check-01"
python -B scripts/pen_install.py verify --agent codex --smoke-dir "$check"
```

若返回 2，查看 `next`、`pen.next` 和 `reason`，处理待办后继续验证；请换新目录再次联测。返回 1 表示执行错误。返回 0 的 `plan` 仅表示完成探测。联测完成的标志为 `roundtrip-verified`。

## 更新与修复

- 升级至 v1.3.0 时，先保存工程并备份完整项目目录，连同 `work`、`核验`、素材和各方案的 Pen 文件一起保留。将新版解压到独立目录，按首次安装的步骤先用 `plan` 确认目标，再在新版目录运行 `repair`。沿用原宿主、目标与 Python 版本。面板已拆成多个源文件，请使用完整安装包。
- 检测到手动改动时先比对，处理冲突后再继续。只有明确同意备份并替换列出的文件时才加 `--replace`。替换和卸载前的文件在报告的 `backup` 目录，位于 Windows 本地应用数据的 `AELayoutQC/backups`。如需恢复，先保存工作，按备份内的 `skill` 和 `panel` 相对位置还原对应文件。安装程序不会自动提升权限。
- 已通过 Git 安装的 Skill 需先保存本地改动并用 Git 更新。不覆盖有差异的仓库。从匹配版本运行安装器可单独装面板。

```powershell
python -B scripts/pen_install.py repair --agent codex
```

核对 `filesStatus` 为 `installed` 或 `unchanged`，再按上文执行 `verify` 检查文件和连接。保存工作并重启 AE 后，从「窗口」打开面板，确认显示 v1.3.0。旧项目可先在副本上查阅历史，无须迁移记录。若本轮只要求修复，到此停止。

## 仅在明确要求卸载时执行

从与安装版本匹配的独立解压目录执行。卸载只移除安装器管理且未被修改的文件。多套 AE 共用一个 Skill 时，按版本指定 `--ae` 依次移除。建议先卸面板再迁移 AE。若旧版 AE 已移除且卸载提示无法选择目标，请先备份 Skill 目录，在其 `.ae-layout-qc-install.json` 的 `panels` 中核对旧路径。确认旧面板文件已不存在后，只移除该路径对应的一项，保留其他记录，再重试卸载。个人配置、客户工程、Pen 本体和共享依赖不参与卸载。

```powershell
python -B scripts/pen_install.py uninstall --agent codex
```

核对 `status` 为 `removed`。查看 `preserved` 和 `panelFile`，确认保留了哪些文件。若 `skill` 为 `shared`，其他 AE 版本仍共用此 Skill。

## English

[English home](../README.en.md) · [Panel and examples](../docs/guide.en.md#pen-desktop) · [Round trip](studio.md#english)

<a id="pen-local-en"></a>
### Local import and optional MCP

Run `plan`, then `python -B scripts/pen_install.py install --agent codex` from the extracted directory. Substitute your client and use `repair` for upgrades. Omit the Pen download and launch flags. Look for `installed` or `unchanged` in `filesStatus` and `verified` in both `skill` and `panelFile`. The installer’s `verify` also checks the official Pen connection, so the overall status can remain `pending` without it. Save your work, restart AE and test **自由画板 → 选择画板 → 仅本地** with a blank project. Premiere Pro can stay open.

The panel works without the optional local MCP. For agent access, run these PowerShell commands from the extracted folder with Python 3.13. Replace the placeholder with an absolute project folder path. Keep the folder and environment available.

1. Create an isolated environment `python -m venv .venv-pen-local`
2. Install dependencies `& .\.venv-pen-local\Scripts\python.exe -m pip install -r requirements.txt "mcp==1.30.0"`
3. Check for an existing registration `codex mcp get pen-local`
4. Register only if missing `codex mcp add pen-local -- (Resolve-Path .\.venv-pen-local\Scripts\python.exe).Path -I -B -X utf8 (Resolve-Path .\scripts\pen_mcp.py).Path --root "<absolute project path>"`

Reload your client and start with `pen_boards`, `pen_inspect` and `pen_changes`. Use the latest `revision` for `pen_edit_copy`, `ae_import_boards`, `ae_sync_board` and `ae_return_copy`. Edits and return operations write separate copies.

### Install the Skill and panel together

Extract the [latest release](https://github.com/TTmiao/ae-layout-qc/releases/latest) to a separate directory and run these commands there. Keep it for maintenance. Use Windows, licensed After Effects and [Python 3.10+](https://www.python.org/downloads/windows/) with pip and venv. If required packages are missing, setup creates a per-user environment and installs wheels from the requirements file. Keep that Python installation available.

```powershell
python -B scripts/pen_install.py plan --agent codex
```

Check the plan first. Only proceed after approving the installation and any Pen download. Omit `--with-pen` if Pen is already installed.

```powershell
python -B scripts/pen_install.py install --agent codex --with-pen --launch-pen
```

- Use `--agent claude` for Claude Code or `--agent cursor` for Cursor. For other compatible clients, `--skills-dir` takes the absolute path to the **parent** of the skill. Review the selected directories and any conflicts before installing.
- A running AE takes priority. Setup also checks Windows registry entries and common installation locations on local drives. For multiple installations or custom paths, pass `--ae` with the absolute path to the signed AfterFX.exe. Setup can install the Skill first and add the panel later with `repair`. Discovery does not guarantee support for every version of the AE scripting API.
- Existing Pen installations are reused. On Windows x64, `--with-pen` allows setup to retrieve the [official installer](https://www.pen.dev/downloads), check the publisher and start installation. Complete any installer and Windows permission prompts yourself. Stop if verification fails. For a specific desktop installation, append `--server` and the full path of its signed MCP executable to `pen_install.py install` or `repair`. Run `repair` to rediscover it after a move.
- Verify the Skill in your client. Refresh the session if needed. Save your project and restart AE. Open **Window → Pen AE Layout QC.jsx** and dock the tab. Review any script file access prompts yourself. Keep the generated panel private. It contains local paths.

### Resume after login

Sign in **only in Pen Desktop** if prompted. Check **Settings → Account** when uncertain. Enable your client under **Settings → MCP**, refresh it and check for `pencil`. Request `get_app_state` without displaying document names. See [MCP setup](https://docs.pen.dev/getting-started/installation) and [authentication](https://docs.pen.dev/getting-started/authentication). The CLI has a separate session. The installer never reads credentials. It reports desktop account status as unknown.

```powershell
python -B scripts/pen_install.py verify --agent codex --launch-pen
```

Check `skill` and `panelFile` for file integrity, `aeSession` for the running target and `pen.mcp` for the desktop response. Confirm menu and agent loading separately. Use **one empty, untitled AE project** and a new directory in an approved test location for the optional write test. It creates two local designs, imports editable text, adds two position keys, revises the layout, reopens both AE versions, checks the animation and returns a text edit to a separate Pen copy. The copy is synced again under its generated name. A third reopen checks the edited text, both keys and the layout origin against the unchanged original design. The sample checks the AE font API and Arial Regular before importing. It leaves the sample project open.

```powershell
$baseDir = (Resolve-Path -LiteralPath (Read-Host "Approved test parent folder") -ErrorAction Stop).Path
$check = Join-Path $baseDir "AE-QC-Check-01"
python -B scripts/pen_install.py verify --agent codex --smoke-dir "$check"
```

Only `roundtrip-verified` confirms this test. Exit 2 indicates pending steps or conflicts. Check `next`, `pen.next` and `reason`, then retry with a new folder. Exit 1 means execution failed. A successful plan runs no installation.

### Update or repair

Before upgrading to v1.3.0, save your work and back up the full project folder, including `work`, `核验`, assets and all Pen branches. Extract the full release to a separate directory. The panel now depends on several source files. Use the same client, Python version and AE selection. Check the targets with `plan`, then run `repair` from the new directory. Review conflicts before consenting to `--replace`. Backups are listed under `backup` in the report. To restore, copy the matching skill and panel files back from those folders. Setup never elevates itself. Update existing Git checkouts with Git after preserving edits.

```powershell
python -B scripts/pen_install.py repair --agent codex
```

Check that `filesStatus` is `installed` or `unchanged`. Run `verify` as described above to check files and the connection. Save your work, restart AE and reopen the panel from Window. Confirm it shows v1.3.0. Try reading the history in a copy of an older project. No migration is required. Stop here after a repair.

### Remove only on explicit request

Run this command from a separate extracted copy of the matching release. Removal only touches unchanged files owned by the installer. Specify each AE target separately if sharing one Skill. Pen, shared packages, personal settings and projects remain in place.

Remove the panel before moving AE. If AE was already removed and you cannot select the old target, back up the Skill folder. Check `panels` in `.ae-layout-qc-install.json` against the old location. Only if that panel file is gone, remove that single stale entry and retry uninstall.

```powershell
python -B scripts/pen_install.py uninstall --agent codex
```

Check for `status` set to `removed`. Inspect `preserved` and `panelFile` for retained files. If `skill` is `shared`, other AE versions still use this Skill.
