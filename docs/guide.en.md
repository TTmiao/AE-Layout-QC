# Check your first After Effects information panel

[简体中文](guide.zh-CN.md) · [Back to the overview](../README.en.md) · [Import from Pen into AE](#pen-desktop)

Start with the [instrument walkthrough](../references/workflow.md#english) for placement, motion, labels, revisions and frame-by-frame checks. To review an existing composition, open **动态自检** in the panel. **设计建议** searches local design guidance.

**v1.2.1**　[Install or upgrade](../references/install.md#english) · [Recover an interrupted sync](#sync-recovery) · [Review versions](../references/studio.md#english) · [Release notes](../references/updates.md)

An existing AE composition needs no Pen connection for **动态自检**. Use **关键时刻抽查** to sample key moments or **工作区逐帧** to catch brief occlusions. **自动检查产品** checks labels and leaders against product bounds. For a large product, select its 2D layer first and choose **保护所选产品**. **仅文字与标注** keeps the earlier text and callout scope. **取消检查** marks the run incomplete. Start a fresh check when ready.

<a id="prompts"></a>

## 12 prompts for everyday work

[Glass and lighting](#ask-glass) · [Type and spacing](#ask-layout) · [Revisions and motion](#ask-motion)

Attach the materials named in a prompt and copy its entire block to your agent. Substitute your own screen count, timings and file names. A screenshot is enough for a visual critique. Measurements and edits need accessible source files.

<a id="ask-glass"></a>

### Glass and lighting

[Which route should I use, Pen or AE?](../references/glass.md#english)

#### 01　Match glass to a new scene

```text
$ae-layout-qc
Match the layout and glass in this reference.
Use my products and this aircraft photo.
Lay it out in Pen and send editable layers
to a copy of my AE project.
```

The agent reads the reference, adapts each glass panel to the light behind it and keeps the aircraft clear. After layered sync it checks text and tint, then shows a full frame and matching detail. When you change the background, it checks the glass again.

#### 02　Find out why the glass looks black

```text
$ae-layout-qc
The side panel and four cards look black.
Check backdrop coverage and look for layers
blocking the light. Report only. No edits.
```

The report separates coverage gaps, masks, gradients and opaque fills. With only a screenshot, it marks likely causes and identifies the layer evidence still needed.

#### 03　Protect the brand colors

```text
$ae-layout-qc
Let the hangar lights show through the side
panel and four cards. Keep the green accent,
white button, type, positions and motion.
Save a separate version.
```

The agent samples each approved plate locally, saves a copy and compares text, coordinates, keyframes and protected fills. It lists any checks it could not verify.

#### 04　Check text over bright clouds

```text
$ae-layout-qc
The labels fade against passing clouds.
Find the hardest parts to read. Try changing
the plate first and keep the type weight.
Compare identical timecodes.
```

The agent samples typical, bright and dark moments. A text-free render that keeps the glass supports a contrast check. The report names sampled times and notes any missing evidence.

<a id="ask-layout"></a>

### Type and spacing

#### 05　Plan three screens before editing

```text
$ae-layout-qc
Propose a layout first. Feature the product
in the center with specs on both sides.
Avoid screen seams. Ask missing questions
together and wait for approval.
```

You get a reading order, shared alignment guides and seam clearances. Unknown screen sizes or viewing distances stay marked for on-site review.

#### 06　Remove unnecessary line breaks

```text
$ae-layout-qc
Keep a model name on one line if it fits.
Keep the type size. Center two-line labels
as a block. Check every matching panel
and list the changed rows.
```

The agent measures with the real font and reserves space for icons and padding. It respects intentional breaks and checks the final text block against its frame.

#### 07　Trace a clipped bottom edge

```text
$ae-layout-qc
The bottom corners and stroke look clipped.
Check every matching card and every gap.
You may render diagnostic frames.
Leave the project unchanged.
```

The review measures adjacent gaps and checks the last row, precomp edges, masks and rendered pixels. Findings point to the affected composition and layer.

#### 08　Build illustrated and text-only variants

```text
$ae-layout-qc
Make illustrated and text-only versions.
Reclaim the image column in the text one.
Align card tops. Keep one-item cards at
the same scale and leave room below.
```

The agent compares product counts, order, column starts and type sizes. The longest label and sparsest card test spacing in both versions.

<a id="ask-motion"></a>

### Revisions and motion

#### 09　Reorder products without losing motion

```text
$ae-layout-qc
I added, removed and reordered rows in Pen.
Keep each animation with its product in AE.
Show the changes and matches first.
Stop if a match is ambiguous.
```

The agent matches saved row IDs against the previous sync, distinguishes inserts, removals and moves, then compares the same product’s keys before and after.

#### 10　Reconnect a redrawn title

```text
$ae-layout-qc
I deleted the old title and drew a new one
in Pen. Show the text layers that could
inherit the entrance. Wait for my choice
before syncing.
```

For a freeform board, the binding review pairs a missing text node with possible replacements of the same type. You choose the match before sync.

#### 11　Return an AE edit to Pen

```text
$ae-layout-qc
I edited the title and its static position
in AE. Someone also edited Pen. Check for
conflicts first. Return supported changes
to a new Pen copy. Keep the originals.
```

The agent compares both saved files with the last snapshot. Conflicting edits to the same field stop the return. Animation and AE-only effects stay in AE.

#### 12　Check reading time before a transition

```text
$ae-layout-qc
Change both side screens every five seconds.
Finish entrances in 1.5 seconds and leave
the center visible. Report how long the last
row stays readable through the transition.
```

The report measures from the final arrival to the first obstruction or fade in each group. The theoretical 3.5 seconds shrinks if the fade starts early.

## Recognize vertical centering

Keep the same left edge for left-aligned labels. Treat both lines as one block. Compare the midpoint between the top and bottom of the visible glyphs with the vertical midpoint of the row frame. The layer anchor alone cannot tell you where the ink sits.

![The descender of the g touches the bottom on the left. On the right, the visible Ag glyphs are centered as a block.](assets/alignment.png)

Start with the longest two-line label and use that type size for shorter labels of the same rank. Measure each gap from the bottom edge of one frame to the top edge of the next. Equal center spacing can produce uneven gaps when row heights vary. Leave room for half the stroke plus the approved bottom padding.

## Try the offline example

Run these Windows PowerShell commands from the repository root. Keep the same shell open. The geometry example only needs Python 3.10+ and runs without AE.

```powershell
$skill = (Get-Location).Path
$s = Join-Path $skill 'scripts'
python -B -X utf8 "$s\audit_layout.py" "$skill\examples\manifest.json"
```

Read `status`, `stats`, `issues`, and `unverified`. Expect `pass` with 1 panel, 3 rows, 2 gaps, and 1 measured multiline label. The [sample manifest](../examples/manifest.json) contains premeasured geometry. The AE collection workflow below takes a separate `config.json`.

## Advanced workflow · Collect evidence from an open AE project

### 1. Check the layer structure

The built-in collector targets single-column lists like this one. Use your actual layer names.

```text
Info Host                      Host composition
└─ Card                        Panel precomp
   ├─ Card BG                  Rectangular background shape layer
   ├─ Heading                  Title text layer
   ├─ Row 01                   Row precomp
   │  ├─ Label                 Point text layer
   │  ├─ Shapes                Group 1 is the row frame, group 2 the thumbnail
   │  └─ Product               Image layer
   └─ Row 02                   Same row structure
```

Start with a host you can inspect independently. Use unparented 2D containers with translation only, no rotation, time remapping, or time stretch. Containers need 100% scale at rest. Sampled row layers also need 100% scale throughout the entrance. Product images may be scaled. For 3D, paragraph text, complex nesting, other structures, or unsupported animation, use a different collector or inspect manually. Keep the original template intact.

### 2. Define the checks

Open the saved `.aep` or `.aepx` in the intended AE instance. Create a fresh writable directory and save a UTF-8 `config.json` directly inside it. Replace these example values with the approved specifications.

```json
{
  "hosts": [{"name":"Info Host","time":4,"count":1,"deadline":2.5,"end":8,"group":"top"}],
  "map": {"background":"Card BG","requireTitle":true,"frameGroup":1,"imageGroup":2},
  "expectedRows": 2,
  "policy": {
    "tolerance":1, "gap":6, "minBottom":10, "rightPadding":8,
    "roles":{"product":{"image":true,"align":"left"}},
    "motion":{"order":"topDown","minHold":1.5,"visibleOpacity":5,"requireEase":true}
  }
}
```

- `time` is when all rows are settled and visible. `deadline` is the latest permitted arrival. `end` is the end of readable time. All three use absolute host seconds. An entrance starting at 5 seconds with 1.5 seconds to finish has a deadline of 6.5.
- Count panels per host (`count`) and total rows per run (`expectedRows`) independently from the approved content. Add the composition `id` for duplicate host names. The collector matches all enabled panels by background layer name. Moving the playhead alone cannot isolate different segments.
- Run text-only variants separately. Set `"image":false` in `map` and remove the image requirement from the role. For still layouts, set top-level `"motion":false`. For multiple displays, configure `safeBounds`, `seams`, and `seamPadding` in the final output coordinate system. See the [AE reference](../references/ae.md) and [geometry rules](../references/checks.md) in Chinese.

### 3. Prepare and run collection

AE needs ExtendScript, JSON support, and script file-write permission. Pixel checks also need NumPy and Pillow in the current Python environment. Enter actual paths without quotes. Confirm the intended AE instance and its matching `AfterFX.com` first.

```powershell
$run = (Resolve-Path -LiteralPath (Read-Host 'Run directory')).Path
$project = (Resolve-Path -LiteralPath (Read-Host 'Open project file')).Path
$exe = (Resolve-Path -LiteralPath (Read-Host 'Path to AfterFX.com')).Path
python -B -X utf8 "$s\prepare_ae.py" collect "$run\config.json" --run $run --project $project --png
```

The input must sit directly inside `$run`. Omit `--png` if frame exports are out of scope. This step only generates `collect.jsx`. Verify exit code 0 and the embedded paths before running the job once.

```powershell
$job = (Join-Path $run 'collect.jsx').Replace('\','/')
Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList @('-r', ('"' + $job + '"'))
```

Wait for a complete, readable `manifest.json`. Check `hostCounts`, `warnings`, `panels`, and `rows`. With `--png`, verify a fresh, native-size RGBA frame for each panel. Calibrate row alpha and ink brightness thresholds on a representative card before checking the whole family. The [pixel check](../references/pixels.md) depends on distinguishable row bands and lettering.

### 4. Measure potential single-line labels

Skip this step if there are no multiline labels. The job below exits its dedicated instance after measurement. **Only use it when you can launch a separate, disposable, fresh AE instance. Never send this job to your working instance.** If isolation is unavailable, skip measurement and keep the affected checks unverified.

```powershell
python -B -X utf8 "$s\prepare_ae.py" measure "$run\manifest.json" --run $run --isolated
```

Confirm successful preparation, matching AE versions, and isolation before launching the following command separately.

```powershell
$job = (Join-Path $run 'measure.jsx').Replace('\','/')
Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList @('-m','-noui','-r', ('"' + $job + '"'))
```

Wait for `measured.json`. The script reconstructs point text in the empty project. It flags a mismatch if the original ink width or height differs by more than 0.1 px. Only use a verified `singleWidth` to decide whether a label fits. Check word spaces, model numbers, and intentional breaks against the original copy.

### 5. Read the report, correct, and rerun

```powershell
$inputFile = Join-Path $run 'measured.json'
python -B -X utf8 "$s\run_qc.py" $inputFile --png-dir $run --out "$run\report.json"
```

Use `manifest.json` if you skipped measurement. Without frames, omit `--png-dir $run` and expect an incomplete pixel check. Add `--still` only for static work. Reports are created without overwriting existing files.

| Exit code | Next step |
| --- | --- |
| 0 | Executed checks passed. Inspect the items in `requiresVisualReview` against the actual frames. |
| 1 | Locate each panel or row via `issues` inside `reports`. Compare actual and expected values and also read `unverified`. |
| 2 | Inspect `incomplete` or `invalid`. Supply evidence or correct the input, dependencies, and paths. |

`layout` covers geometry and styles. `pixels` checks transparent panels. `motion` examines sampled entrances, deadlines, overlaps, and hold time. Read `readingWindows`, then watch the entrance, transition boundaries, last frame, and seams against the final background. A final position keyframe flag cannot establish smooth motion. The separate [contrast check](../references/contrast.md) needs a matching frame with the tested text removed. See the [motion rules](../references/motion.md) for details.

Apply authorized changes on a working copy. Remeasure all affected instances in a fresh directory. Manifests, frames, and reports can contain project copy or imagery. Review and redact them before sharing.

## Troubleshooting

- No result yet? Check `collect-error.txt` or `measure-error.txt`, AE dialogs, write permissions, and the project path. The launcher can return before export finishes. Avoid queuing duplicate jobs.
- Missing panels or rows? Verify background names, shape group indices, enabled layers, and the sample time. Keep independent counts intact.
- Indistinct pixel bands? Check alpha, row count, and calibration. Fully opaque panels, distracting textures, or complex masks may require isolated passes and visual review of the master. Keep approved tolerances unchanged.

## Pen Desktop

**Recommended for v1.2.1**　Use [Install and verify](../references/install.md#english) for the Skill, AE detection, panel and optional Pen setup. After automatic installation, skip the manual generation steps below.

### Install the panel manually

Extract the package to a permanent, writable directory. Install the dependencies and run this command from the directory containing `SKILL.md`.

```powershell
$panelDir = (Resolve-Path -LiteralPath (Read-Host "Approved panel output folder outside the repository") -ErrorAction Stop).Path
python -B scripts/pen_shortcut.py panel --mode canvas --out "$panelDir/Pen AE Layout QC.jsx"
```

1. The generator embeds the local Python and script paths. Keep that directory in place and the generated JSX private. If the output already exists, back it up and choose an unused output path.
2. Save your work and quit AE. Copy the file as `Pen AE Layout QC.jsx` into `Support Files\Scripts\ScriptUI Panels` under the target AE installation. Back up any previous copy outside the script directory first. Installation may require administrator access.
3. Restart AE. Scroll down to the script list in **Window → Pen AE Layout QC.jsx**. Skip the Extensions submenu. Drag the tab into a sidebar and choose **Window → Workspace → Save as New Workspace**. Running the script directly opens a floating window.
4. Choose 自由画板 (free canvas) or 信息板模板 (list template), a saved file and its top-level board. Run one AE instance. For the first single-board sync, start with an empty project. Click 差异 (preview changes), then 同步到 AE (sync). To add boards to an existing project, use the import controls below.

Hover over compact icons for hints. Use 更多 (More) in the smallest layout. Click the status area for 运行详情 (run details). 打开当前版 opens the current working version from an empty project. 回退 restores the previous one. In Free canvas, use 版本与审核 (版本 on a narrow panel) to browse history, create a branch or review changes. Regenerate and reinstall the panel after upgrading scripts or moving Python.

### Choose a mode

**Choose a workflow.** Posters, components and free-form designs use **自由画板** (free canvas). [Follow the Orbit exercise](../references/studio.md#orbit-exercise) to try regrouping, reconnecting, copying animation and returning a revision. Save your work and generate a new panel after upgrading. Add `--mode canvas` to the panel or hotkey command.

**Import multiple artboards.** Save the current AE project or start with an empty one. Open **自由画板 → 选择画板**. Choose **追加所选** for one board or **全部导入** for all top-level boards. By default each gets a separate composition at its original size. For a shared timeline, select an existing or custom composition under **导入目标**. Changes go into a copy, preserving animation on existing boards. [Placement and project location](../references/studio.md#multi-board-en)

**Boards listed but AE still empty?** The **待导入** (Ready to import) status means the panel has read the saved list. Click **追加所选** or **全部导入**, then check the counts of new and reused boards. The panel starts the installed Pen Desktop and checks the connection when it needs to read a new board. If the connection fails, click the status area for **运行详情** (Run details). Check that Pen is open and review **Settings → MCP** before retrying.

| Goal | Panel steps |
| --- | --- |
| Keep animation | Select file and board → 差异 (changes) → 同步到 AE (sync). If a redraw has a new ID, use 绑定 to reconnect it first. |
| Return a static edit | Save AE → 回传到 Pen (return) → check the copy → sync once under its generated name. Keep the returned fields and coordinate relationships intact for that first sync. |
| Inspect a frame | 对照 → 查看对照 → choose a hotspot. Compare the last synced Pen snapshot with AE at the reported time. The default 3 s sample follows visible text and its intro timing. |
| Review a revision | 版本与审核 → select the latest pending revision at the branch tip → 查看差异. Check the baseline, coverage and playback. 采用版本 pins the approved revision. 退回修改 requires a reason. |
| Restore a project | 版本与审核 → choose a version → 切换版本 (switch). The Pen source and the approved revision stay unchanged. |

The instructions below cover **信息板模板** (list template) only. This mode provides row timing options. Free-canvas bindings, frame comparison and return buttons are disabled.

**Save the Pen document, then click 同步到 AE in AE or press Ctrl+Alt+F9 in Pen.** Set up the panel first. The optional shortcut and manual commands follow. Skip the earlier `config.json` and `measure --isolated` steps for this workflow.

[Offline flowchart](diagrams/pen-bridge-en.html) · [Sample board](../examples/pen-demo.pen) · [Template details in Chinese](../references/pen.md)

### 1. Prepare a working copy

The example targets Windows, Pen Desktop 2.0.5, After Effects 27.0 and Python 3.10+. Check that both apps have Microsoft YaHei Regular and Bold. AE needs ExtendScript and permission to write files. Start Pen Desktop. **Open only one AE instance**, with a dedicated, untitled, empty project for the first import.

Create an empty, writable local folder outside the repository. Avoid network paths and linked folders. Open PowerShell in the repository root and activate your Python virtual environment. At the prompt, enter the new folder path without quotes. Keep this shell open. Skip the last line if NumPy and Pillow are already installed.

```powershell
$run = (Resolve-Path -LiteralPath (Read-Host 'Empty local folder outside the repository') -ErrorAction Stop).Path
if (($run + '\').StartsWith(((Get-Location).Path + '\'), [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a folder outside the repository'
}
if (Get-ChildItem -LiteralPath $run -Force -ErrorAction Stop) { throw 'Choose an empty folder' }
Copy-Item -LiteralPath 'examples/pen-demo.pen' -Destination $run -ErrorAction Stop
python -B -m pip install -r requirements.txt
```

### 2. Sync from the AE panel

Open and save the copy of `pen-demo.pen` in `$run` in Pen. The board 星空导览 has ID `NightBoard`. Generate the local panel once from the repository root.

```powershell
$doc = Join-Path $run 'pen-demo.pen'
python -B scripts/pen_shortcut.py panel --out "$run/PenSync.jsx" --file "$doc" --board NightBoard
```

1. Open the installed panel from **Window**, or use **File → Scripts → Run Script File** to run the generated `PenSync.jsx` temporarily. Select 信息板模板 (list template).
2. Check the document and board ID. Use the folder icon to change files and the stacked layers icon to select a board. Leave it blank for a single frame. Choose **差异** (changes). Expect an unbound board and three new rows. This compares saved row data. Full layout and motion checks run during sync.
3. In 设置 (settings), confirm **智能重排** (smart) and **2.5 seconds**. Click 应用设置 (apply), then **同步到 AE** (sync to AE). Wait through capture, import, save, reopen and verification without editing or switching projects. The first successful import in an empty folder produces `Pen_V01.aep`. Open the second row precomp. Verify the native text 星光观测站（北区） fits on one line at its original size and play the entrance.
4. For later edits, keep the current verified project open or use a new empty project. Save AE adjustments first, then save the Pen changes. The current version advances only after verification. Unchanged board data, assets and options skip a duplicate import. **回退** (roll back) switches the AE project and version record only. Check the unchanged Pen source before syncing again.

Keep `PenSync.jsx` local. It contains installation paths. Regenerate it under a new filename if Python or the scripts move. Use only trusted documents and scripts you have checked.

### 3. Add, remove and reorder rows

Try **3 rows → 2 rows → 3 rows**. In the AE panel comp, rename the second row's motion layer to `My entrance` and save. In Pen, move the entire second row to the top, remove the original third row, save and sync. Check that the renamed layer follows the same content and the old third row is disabled. Now duplicate a complete row, keep the new IDs assigned by Pen, edit the short label, save and sync. Watch the new row enter in sequence.

| Pen edit | Result and constraints |
| --- | --- |
| Move a row, edit text or change the gap | Row IDs identify the original placement layer, motion layer and row precomp. Move the original row with its child IDs intact. Renaming cannot recover identity. |
| Add, delete or restore | Keep at least one original row from the last revision on each panel. Removed rows are disabled and archived. Restore the original IDs and structure to reactivate a row. Rebuilt copies with new IDs count as additions. |
| Replace a picture | Keep the old asset in place. Give the new PNG a different filename and change the relative path on the original image node. Overwriting the old image breaks asset verification for earlier versions. |

The template accepts panel A and optional panel B with 1–32 rows each. Allow enough room for the largest list and inspect the last label, corners and padding. Keep the board, panels, existing row dimensions and hierarchy intact. Keep rows within their original panel. **The same directory and board ID share a version history**, even across filenames. Give independent projects separate directories.

| Mode | Existing rows | New rows |
| --- | --- | --- |
| 智能重排 · `smart` | Shift position and opacity keys together in the new reading order, preserving the curves | Timed by new position |
| 锁定时间 · `locked` | Keep original times. Playback after a reorder may no longer run top to bottom | Timed by new position |
| 手动控制 · `manual` | Keep original times | Static, including the first import |

Comps last four seconds at 30 fps. In the first two modes, new rows use a compatible entrance from the first retained row in the previous panel order, falling back to the one-second template. Choose a 1–3 second entrance window, default 2.5 seconds, rounded to frames. Smart timing reserves 30 frames for the row animation and needs at least one additional frame per gap. Eight rows need at least 37 frames. For longer custom moves or animated scale or rotation, try locked timing and check playback.

### 4. Sync while working in Pen

Run the following command in PowerShell. Check the bound file and board shown in the terminal and leave it open.

```powershell
python -B scripts/pen_shortcut.py hotkey "$doc" --board NightBoard --mode smart --duration 2.5
```

Save AE first. In Pen, save the bound design and press **Ctrl+Alt+F9**. Read the result in the terminal. The shortcut registers only while Pen is in the foreground and its window title matches the bound filename. It always targets the file and board named in the command. Window titles cannot distinguish identical filenames in different folders, so check the full path in the terminal. Press **Ctrl+C** in the terminal to stop. Restart the command for a different file or mode. Use the panel if the title differs or the shortcut is already taken.

### 5. Advanced options

Stop the shortcut listener first. Run individual commands as needed. Start with a read-only diff.

```powershell
python -B scripts/pen_sync.py diff "$doc" --board NightBoard
```

After checking the diff and target project, sync.

```powershell
python -B scripts/pen_sync.py sync "$doc" --board NightBoard --mode smart --duration 2.5
```

To open the current verified project, start from an empty AE project.

```powershell
python -B scripts/pen_sync.py open "$doc" --board NightBoard
```

- Append `--previous V02` to `sync` to start from a verified manual revision of the same board in this folder. Substitute the actual ID, then omit this option on subsequent syncs. Add `--keep NightLabel2` for a deliberate break, using the text node ID.
- Use `python -B scripts/pen_sync.py rollback "$doc" --board NightBoard` to return to the previous verified revision. Append `--target V01` to select a verified revision in the same history. Keep the `核验` folder, original assets and versioned projects.
- For custom installations append `--ae` and `--server` to the `pen_sync.py` sync command with the absolute paths of the running official AfterFX.exe and Pen desktop MCP executable, respectively. Neither `pen_shortcut.py panel` nor `hotkey` accepts these options. For a custom MCP path, record it during [installation or repair](../references/install.md#english) and run shortcuts from the installed Skill.

#### Manual walkthrough

To inspect each capture and readback, repeat step 1 in **another empty folder** and follow the steps below. Avoid collisions with panel-generated files. The manual workflow leaves the panel version pointer unchanged.

**Manual import and verification flow**

![Decide whether to join lines, match AE layers by ID, then reopen to verify layout and animation](diagrams/pen-bridge-en.svg)

##### A. Capture V01 and prepare the import

Open **the copy of `pen-demo.pen` inside `$run`** in Pen. Check that the board named 星空导览 contains three rows. The second label splits 星光观测站 and （北区） across two lines. Save the document and leave it unchanged while capturing.

```powershell
python -B scripts/pen_capture.py "$run/pen-demo.pen" V01 --board NightBoard
if ($LASTEXITCODE -ne 0) { throw 'Pen capture failed' }
python -B scripts/pen_bridge.py prepare "$run/核验/V01_layout.json"
```

- `--board NightBoard` selects a frame by ID. Omit this for a single frame. Specify the ID when there are multiple frames. For a custom Pen installation, append `--server` followed by the quoted, full path of the trusted Pen MCP executable to the capture command.
- Inspect the 1× reference image at `$run/核验/V01_Pen.png`. The adjacent `V01_layout.json` contains the nodes and resolved bounds. Look for `Pen_V01.jsx` directly under `$run`.
- By default AE measures the joined label using the original style. To preserve an intentional break instead, append `--keep NightLabel2` **when first running `prepare`**. This is a text node ID. Updates with `--previous` inherit the choice for the same text ID. The walkthrough uses the default behavior.

##### B. Build editable AE layers

Check that `prepare` succeeded. Inspect the locally generated JSX and the embedded board data. **Run only reviewed scripts you generated locally from trusted input.** In the separate AE instance, start with an untitled, empty project with no unsaved edits. Choose **File → Scripts → Run Script File** and select `$run/Pen_V01.jsx`.

AE automatically saves `$run/Pen_V01.aep`. Wait for `DONE V01` in `核验/V01_status.txt`. Check that `V01_AE.json` and `V01_AE.png` in the same folder open completely. The PNG may finish writing later.

Open the second row precomp and inspect the native text layer named 产品名称. With the default settings, 星光观测站（北区） should fit on one line, vertically centered at the original type size. In the panel comp, check position and opacity keys for each entrance. The parent controls static placement and its child carries the keys. Pen keeps the original break, so the reference and the AE frame may differ here.

##### C. Reopen V01 and check the saved result

Prepare the readback script.

```powershell
python -B scripts/pen_bridge.py readback "$run/核验/V01_layout.json"
```

Close the saved test project. Reopen `$run/Pen_V01.aep` without making edits. Use the same AE menu to run `$run/Pen_V01_reopen.jsx`. Wait for both `核验/V01_reopen.json` and `V01_reopen.png` to finish writing before continuing.

```powershell
python -B scripts/pen_bridge.py check "$run/核验/V01_layout.json"
```

Confirm that the check passes. Compare the reopened still with the first AE still and play the full entrance. If a check fails or evidence is missing, use the troubleshooting table below.

##### D. Change the copy and verify motion

1. After V01 passes, open the AE panel comp. Select the second row precomp layer with position and opacity keys. Rename **that layer** to `My entrance` and save V01. Leave the layer comment, parenting and precomp structure intact.
2. In the same Pen working file, edit the first label from 星云巡天台（东区） to 星云巡天台（南区） and save. Optionally change the `gap` of `A.list` from 14 to 16. Edit the existing nodes to retain their IDs.
3. Prepare the update and confirm that it produced `Pen_V02.jsx`.

```powershell
python -B scripts/pen_capture.py "$run/pen-demo.pen" V02 --board NightBoard
if ($LASTEXITCODE -ne 0) { throw 'Pen capture failed' }
python -B scripts/pen_bridge.py prepare "$run/核验/V02_layout.json" --previous V01
```

In AE, open **`Pen_V01.aep`** with all edits saved. Run **`Pen_V02.jsx`**. Confirm the new project was saved as `Pen_V02.aep`. Wait for the success status, `核验/V02_AE.json` and `V02_AE.png`. Prepare the second readback.

```powershell
python -B scripts/pen_bridge.py readback "$run/核验/V02_layout.json"
```

Close and reopen `Pen_V02.aep`, run `Pen_V02_reopen.jsx`, and wait until AE finishes writing `核验/V02_reopen.json` and `V02_reopen.png`.

```powershell
python -B scripts/pen_bridge.py check "$run/核验/V02_layout.json"
```

Check that the first row now shows 南区 and the second row layer is still called `My entrance`. Increasing only the gap by 2 px should move the third row down by 4 px. Compare local animation keys and playback across both projects, allowing for the intended change in static placement.

##### Compare the two captured frames

| Pen source · V01 | Reopened AE revision · V02 |
| --- | --- |
| ![East district with the north qualifier on a separate line in row two](assets/pen-before.png) | ![South district with row two on one line](assets/pen-after.png) |

Row two measured about 266.39 px on one line within 648 px of available width. AE joined the qualifier at the same type size. The district change in row one came from the Pen edit.

##### Optional · Save a corrected Pen copy

In the default walkthrough, run the following command if V02 passes `check` and `merged` has entries. Leave the captured source unchanged.

```powershell
python -B scripts/pen_bridge.py repair "$run/核验/V02_layout.json" --file "$run/pen-demo.pen"
```

Open the new sibling file `pen-demo-V02-reflow.pen`. It removes only the breaks verified as unnecessary. Capture the new file as V03, prepare with `--previous V02`, then repeat the import, reopen and check steps. If the source has changed, capture and verify it again. For image snapshots captured before asset hashes were recorded, recapture the original version first.

<a id="sync-recovery"></a>

### 6. Troubleshoot the Pen workflow

**After a timeout or a closed panel, check the last operation first.** Closing the floating panel can stop progress updates while AE continues working.

1. Reopen the panel and click the status area for **运行详情**. Match the design, board and ticket with the operation, then check the active AEP, unsaved edits and version history. Click the status area again to refresh. Keep `work` and `核验`. Leave locks intact and avoid repeated sync requests.
2. If a request is still unresolved ten minutes after it started, **已核实任务结束** may appear. Use it only after confirming the task has ended and checking the project. It clears the panel wait without canceling or replaying the operation.
3. If prompted, return to the original mode and board, preserve unsaved edits and switch to the recorded working version or an empty project. **本次仅核对，未重发** means the check ran without replaying your request. Check for an existing revision before trying again.

**Read warnings after sync.** **有新改动** means the source or assets changed after capture. The revision keeps the captured content. Check the newer edits before syncing again. **待复核** means the source or assets could not be rechecked. Verify paths and access. After a failed rollback, check the reported result against the active project. Preserve unsaved work and avoid overwriting earlier files if recovery failed.

| Symptom | Next action |
| --- | --- |
| Capture times out or returns a different board | Open and save the correct copy in Pen Desktop. Verify the MCP executable, frame ID and fonts. |
| Ambiguous break or text does not fit | Restore any missing word spaces from the source. Use `--keep` with the text ID for deliberate breaks. Check font, size and right padding. Adjust the layout in Pen if needed. |
| AE reports an error, or a frame is missing | Read the revision's `_status.txt` or `_reopen_status.txt` in `核验`. Check the active project, save state, fonts and write permission. Wait for complete PNGs before checking. |
| Existing output in the manual workflow | Preserve the evidence and capture under an unused revision. Substitute that ID in subsequent commands. Keep `--previous` on the last verified version. |
| Node or hierarchy conflict | Keep the prior project. Inspect original row and child IDs, placement parents, row precomps and comments. If an entire panel was rebuilt or row dimensions changed, import into a different folder. |
| Wrong project or interrupted sync | Inspect the open file and unsaved edits in AE. For a failed candidate, preserve the logs and check the changes before returning to the previous verified project. After a timeout, avoid repeated requests or forcibly clearing a lock. |
| Static row when switching to smart timing | Add position or opacity entrance keys to the indicated row and save AE. To keep it static, use locked or manual mode. |
| Panel transform, Wrong panel source, or Hidden or retimed panel | Check the source, visibility, parent, position, scale and timing of the panel in the master composition. Restore its imported settings. |
| Extra animation or placement issue | Play the original curves. The parent controls static placement. Locked timing preserves times but cannot resolve broken layer relationships. |

This workflow targets the template's row-level position and opacity animation. Preserve AE comments, source precomps, parenting and in/out points. Edit copy and layout in Pen, as AE edits to source text or placement controls can trigger conflicts. Expressions, track mattes, animated Source Text and complex plug-in effects fall outside the preservation guarantee. Keep client copy, imagery and generated scripts private.
