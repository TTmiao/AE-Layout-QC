# Check your first After Effects information panel

[简体中文](guide.zh-CN.md) · [Back to the overview](../README.en.md) · [Import from Pen into AE](#pen-desktop)

## Start with a plain-language brief

After installation, type `$ae-layout-qc` in a Codex conversation that can access the skill. Include an approved reference, the delivery composition name, or the existing project location. Try either request.

> $ae-layout-qc Propose a layout first. Visitors should notice the product before reading its specs. Look at my three-screen screenshot and recommend a layout that avoids the seams. Explain the trade-off, ask any essential questions together, and wait for approval.

> $ae-layout-qc Review the Info Host composition in my open project. Check the illustrated version only. You may export panel PNGs to the check folder. Start with the densest panel, then inspect the rest of that family. List issues by location and flag missing evidence. Leave the project unchanged.

A screenshot supports a discussion about hierarchy, spacing, and reading order. Verifying actual type sizes, layer positions, and keyframes requires project data. For edits, identify a working copy, the permitted changes, and what must stay intact. The general collector only gathers evidence. To create layers and revise their layout from Pen, go to [Pen Desktop](#pen-desktop).

## Recognize vertical centering

Keep the same left edge for left-aligned labels. Treat both lines as one block. Compare the midpoint between the top and bottom of the visible glyphs with the vertical midpoint of the row frame. The layer anchor alone cannot tell you where the ink sits.

![The descender of the g touches the bottom on the left. On the right, the visible Ag glyphs are centered as a block.](assets/alignment.png)

Start with the longest two-line label and use that type size for shorter labels of the same rank. Measure each gap from the bottom edge of one frame to the top edge of the next. Equal center spacing can produce uneven gaps when row heights vary. Leave room for half the stroke plus the approved bottom padding.

## Try the offline example

Run these Windows PowerShell commands from the repository root. Keep the same shell open. The geometry example only needs Python 3.9+ and runs without AE.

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

**Import a three-row stargazing board, then revise it.** The first pass checks whether a short label fits on one line. The second checks whether an AE layer keeps its custom name and keyframes. This workflow uses the Pen scripts. Skip the earlier `config.json` and `measure --isolated` steps.

![Decide whether to join lines, match AE layers by ID, then reopen to verify layout and animation](diagrams/pen-bridge-en.svg)

[Offline flowchart](diagrams/pen-bridge-en.html) · [Sample board](../examples/pen-demo.pen) · [Template details in Chinese](../references/pen.md)

### 1. Prepare a working copy

The example targets Windows, Pen Desktop 2.0.5, After Effects 27.0 and Python 3.9+. Check that both apps have Microsoft YaHei Regular and Bold. AE needs ExtendScript and permission to write files. Start Pen Desktop and prepare a separate AE instance with a clean, blank project.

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

### 2. Capture V01 and prepare the import

Open **the copy of `pen-demo.pen` inside `$run`** in Pen. Check that the board named 星空导览 contains three rows. The second label splits 星光观测站 and （北区） across two lines. Save the document and leave it unchanged while capturing.

```powershell
python -B scripts/pen_capture.py "$run/pen-demo.pen" V01 --board NightBoard
if ($LASTEXITCODE -ne 0) { throw 'Pen capture failed' }
python -B scripts/pen_bridge.py prepare "$run/核验/V01_layout.json"
```

- `--board NightBoard` selects a frame by ID. Omit this for a single frame. Specify the ID when there are multiple frames. For a custom Pen installation, append `--server` followed by the quoted, full path of the trusted Pen MCP executable to the capture command.
- Inspect the 1× reference image at `$run/核验/V01_Pen.png`. The adjacent `V01_layout.json` contains the nodes and resolved bounds. Look for `Pen_V01.jsx` directly under `$run`.
- By default AE measures the joined label using the original style. To preserve an intentional break instead, append `--keep NightLabel2` **when first running `prepare`**. This is a text node ID. Updates with `--previous` inherit the choice for the same text ID. The walkthrough uses the default behavior.

### 3. Build editable AE layers

Check that `prepare` succeeded. Inspect the locally generated JSX and the embedded board data. **Run only reviewed scripts you generated locally from trusted input.** In the separate AE instance, start with an untitled, empty project with no unsaved edits. Choose **File → Scripts → Run Script File** and select `$run/Pen_V01.jsx`.

AE automatically saves `$run/Pen_V01.aep`. Wait for `DONE V01` in `核验/V01_status.txt`. Check that `V01_AE.json` and `V01_AE.png` in the same folder open completely. The PNG may finish writing later.

Open the second row precomp and inspect the native text layer named 产品名称. With the default settings, 星光观测站（北区） should fit on one line, vertically centered at the original type size. In the panel comp, check position and opacity keys for each entrance. The parent controls static placement and its child carries the keys. Pen keeps the original break, so the reference and the AE frame may differ here.

### 4. Reopen V01 and check the saved result

Prepare the readback script.

```powershell
python -B scripts/pen_bridge.py readback "$run/核验/V01_layout.json"
```

Close the saved test project. Reopen `$run/Pen_V01.aep` without making edits. Use the same AE menu to run `$run/Pen_V01_reopen.jsx`. Wait for both `核验/V01_reopen.json` and `V01_reopen.png` to finish writing before continuing.

```powershell
python -B scripts/pen_bridge.py check "$run/核验/V01_layout.json"
```

Confirm that the check passes. Compare the reopened still with the first AE still and play the full entrance. If a check fails or evidence is missing, use the troubleshooting table below.

### 5. Change the copy and verify motion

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

#### Compare the two captured frames

| Pen source · V01 | Reopened AE revision · V02 |
| --- | --- |
| ![East district with the north qualifier on a separate line in row two](assets/pen-before.png) | ![South district with row two on one line](assets/pen-after.png) |

Row two measured about 266.39 px on one line within 648 px of available width. AE joined the qualifier at the same type size. The district change in row one came from the Pen edit.

#### Optional · Save a corrected Pen copy

In the default walkthrough, run the following command if V02 passes `check` and `merged` has entries. Leave the captured source unchanged.

```powershell
python -B scripts/pen_bridge.py repair "$run/核验/V02_layout.json" --file "$run/pen-demo.pen"
```

Open the new sibling file `pen-demo-V02-reflow.pen`. It removes only the breaks verified as unnecessary. Capture the new file as V03, prepare with `--previous V02`, then repeat the import, reopen and check steps. If the source has changed, capture and verify it again. For image snapshots captured before asset hashes were recorded, recapture the original version first. Replacing image content triggers a conflict even under the same name. Keep the old assets in place and start a separate working directory for the new set. If the update is interrupted, discard unsaved changes to the test copy and reopen the last verified project.

### 6. Troubleshoot the Pen workflow

| Symptom | Next action |
| --- | --- |
| Capture times out or returns a different board | Open and save the correct copy in Pen Desktop. Verify the MCP executable, frame ID and fonts. |
| Ambiguous break or text does not fit | Restore any missing word spaces from the source. Use `--keep` with the text ID for deliberate breaks. Check font, size and right padding. Adjust the layout in Pen if needed. |
| AE reports an error, or a frame is missing | Read the revision's `_status.txt` or `_reopen_status.txt` in `核验`. Check the active project, save state, fonts and write permission. Wait for complete PNGs before checking. |
| Existing output or interrupted run | Preserve the evidence and capture under an unused revision. Substitute that ID in subsequent commands. Keep `--previous` on the last verified version. |
| Node or hierarchy conflict | Stop and keep the old project. Restore the same IDs, order and hierarchy, or import afresh in another directory and handle animation separately. |

The template supports panel A and optional panel B with one to six rows per panel. This example is text-only. Illustrated panels need local PNGs arranged as specified in the template. You trigger each revision manually. Live background sync, arbitrary AE projects, row insertion, deletion or reordering, and animated Source Text are outside this workflow. Keep the working directory private because it contains copy, images and executable scripts.
