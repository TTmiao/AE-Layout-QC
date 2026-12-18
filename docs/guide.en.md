# Check your first After Effects information panel

[简体中文](guide.zh-CN.md) · [Back to the overview](../README.en.md)

## Start with a plain-language brief

After installation, type `$ae-layout-qc` in a Codex conversation that can access the skill. Include an approved reference, the delivery composition name, or the existing project location. Try either request.

> $ae-layout-qc Propose a layout first. Visitors should notice the product before reading its specs. Look at my three-screen screenshot and recommend a layout that avoids the seams. Explain the trade-off, ask any essential questions together, and wait for approval.

> $ae-layout-qc Review the Info Host composition in my open project. Check the illustrated version only. You may export panel PNGs to the check folder. Start with the densest panel, then inspect the rest of that family. List issues by location and flag missing evidence. Leave the project unchanged.

A screenshot supports a discussion about hierarchy, spacing, and reading order. Verifying actual type sizes, layer positions, and keyframes requires project data. For edits, identify a working copy, the permitted changes, and what must stay intact. The scripts diagnose problems. An agent with AE access or a human editor applies corrections.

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
