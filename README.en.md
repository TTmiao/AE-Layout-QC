**English** · [简体中文](README.md) · [Guide](docs/guide.en.md) · [12 prompts](docs/guide.en.md#prompts) · [Pen ↔ AE](references/studio.md#english) · [Examples](examples/README.md)

![AE Layout QC, an exploded view of content, measurements, row frames and a grid](docs/assets/cover.svg)

# AE Layout QC

Design in Pen and animate in After Effects. Keep text editable and preserve existing motion as the layout changes. Check type, spacing, clipping and entrance timing before delivery.

**v1.2.1 · Multiple artboards**　When you add one board or import all, the panel starts the installed Pen Desktop and checks the connection if it needs to read a new board. Reopening the list keeps the last import error visible. [Release notes](references/updates.md)

[Build the instrument study](references/workflow.md#english) · [Watch the AE render](https://github.com/TTmiao/ae-layout-qc/releases/download/v1.2.1/demo.gif) · [Find design guidance](references/knowledge.md)

## Install with your agent

**Windows · v1.2.1**　Copy this entire prompt into an agent that can run local commands. It installs both the **layout Skill** and the **dockable AE panel**, then checks Pen Desktop.

```text
Install the AE Layout QC Skill and AE panel.
Extract the latest stable release ZIP from
https://github.com/TTmiao/ae-layout-qc
Read references/install.md.
Use a stable Python 3.10+ installation.
From the extracted folder, run
python -B scripts/pen_install.py
with plan, install, then verify in order.
Use --agent for my client at each step.
Only for install, add these flags
--with-pen --launch-pen
Find AE and ScriptUI Panels. Ask me if
the target is ambiguous. Reuse Pen or
verify and install its official download.
Prompt for sign-in after setup if needed.
Use verify --smoke-dir with a new folder
and a separate blank AE project only.
Report Skill loading, the panel, MCP,
editable text, motion and the return copy.
Flag untested steps. Never close my work
or overwrite conflicting files.
```

**Already installed?** Save your projects, back up the installation and extract the new ZIP separately. Run `plan`, `repair` and `verify` in order. Inspect local edits before resolving conflicts. [Upgrade instructions](references/install.md#english) · [Download v1.2.1 ZIP](https://github.com/TTmiao/ae-layout-qc/releases/download/v1.2.1/ae-layout-qc-v1.2.1.zip) · [Workflow diagram](https://github.com/TTmiao/ae-layout-qc/releases/download/v1.2.1/workflow.png)

Save your work and restart AE. Choose **Window → Pen AE Layout QC.jsx**, dock the tab and save your workspace. Complete any account, permission or version selection prompts yourself.

## What to ask your agent

Copy one block and attach the files it mentions. Change the subject or timing to fit your project.

### Match glass to a new scene

```text
$ae-layout-qc
Match the layout and glass in this reference.
Use my products and this aircraft photo.
Lay it out in Pen and send editable layers
to a copy of my AE project.
```

The agent reads the reference, adapts each glass panel to the light behind it and keeps the aircraft clear. After layered sync it checks text and tint, then shows a full frame and matching detail. When you change the background, it checks the glass again.

### Remove unnecessary line breaks

```text
$ae-layout-qc
Keep a model name on one line if it fits.
Keep the type size. Center two-line labels
as a block. Check every matching panel
and list the changed rows.
```

The agent measures with the real font and reserves space for icons and padding. It respects intentional breaks and checks the final text block against its frame.

### Reorder products without losing motion

```text
$ae-layout-qc
I added, removed and reordered rows in Pen.
Keep each animation with its product in AE.
Show the changes and matches first.
Stop if a match is ambiguous.
```

The agent matches saved row IDs against the previous sync, distinguishes inserts, removals and moves, then compares the same product’s keys before and after.

[All 12 prompts](docs/guide.en.md#prompts) · [Troubleshoot dark glass](docs/guide.en.md#ask-glass) · [Glass controls](references/glass.md#english)

![Four stages from viewing conditions and a dense prototype to render checks and transition review](docs/diagrams/workflow-en.svg)

### Run the offline checks

**Try the checks without AE.** From the repository root, use Python 3.10 or later. The first command deliberately exits with code 1. The second should pass.

```sh
python -B scripts/audit_layout.py examples/manifest-faults.json
python -B scripts/audit_layout.py examples/manifest.json
```

Geometry and motion checks use the Python standard library. Pixel analysis, contrast checks and the full test suite need NumPy and Pillow. Run `python -m pip install -r requirements.txt` in a virtual environment.

## Choose the right check

| Goal | Panel control | What to verify |
| --- | --- | --- |
| Inspect the saved Pen edits | **差异 · Diff** | Check against the working revision. After a timeout, inspect the last job in 运行详情 before retrying |
| Compare revisions | **版本与审核 → 查看差异 · Review** | Check the baseline, sample frames and missing evidence. Only pending branch tips are actionable. Approval leaves the working project open |
| Compare Pen and AE frames | **对照 · Compare** | Inspect text, materials and clipping at full resolution, then review motion separately |
| Locate brief occlusions | **动态自检 → 工作区逐帧 · Every frame** | Automatic product checks are on by default. Select the layers and choose 保护所选产品 to protect specific products. Cancelling leaves the scan incomplete |

[Recover an interrupted sync](docs/guide.en.md#sync-recovery) · [Review revisions](references/studio.md#english) · [Try a motion check](references/workflow.md#english) · [Standalone Python example](scripts/revision_demo.py)

## Pen ↔ After Effects

### Dock the panel

[Generate and install the panel](docs/guide.en.md#pen-desktop), restart AE and choose **Window → Pen AE Layout QC.jsx** in the script list. Dock the tab in a sidebar and save the workspace. Hover over compact icons for tooltips. In the smallest layout, use **更多** (More) for additional tools.

### Free canvas

Save the AE project. In **选择画板** (Select artboard), [choose a destination](references/studio.md#multi-board-en) and click **追加所选** (Add selected) or **全部导入** (Import all). The importer reuses existing artboard compositions and saves changes in a separate project. Return to the original single-board project for sync and round trips.

Move a headline into a new group, replace an image or redraw a title in Pen. **差异** previews the changes. Use **绑定** to reconnect the original AE layer or copy existing transform keys to a new layer. The panel suggests candidates and explains why. You choose the pairs.

Edit copy, text styles or a static position in AE. Save the project and click **回传到 Pen** to merge supported fields into a separate Pen document. Conflicting edits to the same field stop the merge. **对照** compares the last Pen snapshot to the AE frame at the reported sample time with a wipe, an actual-size view and a heatmap. Use **版本与审核** (版本 on a narrow panel) to switch projects, branch or [review changes](references/studio.md#english). Approving a version updates the confirmed snapshot without switching projects.

[Orbit exercise and round trip](references/studio.md#orbit-exercise) · [Download and demo](https://github.com/TTmiao/ae-layout-qc/releases/tag/v1.2.1) · [Offline diagram](docs/diagrams/studio-en.html)

![Pen revision, layer matching, AE verification and a separate return copy](docs/diagrams/studio-en.svg)

Tested on Windows. Start the first single-board sync in an empty AE project. Edit type, groups and paths separately. Complex fills may use isolated PNGs. A different animated parent can change screen motion even when the local curves match. Animation, third-party effects and AE-only layers stay in AE.

### Information panel template

Save your Pen document. Click **同步到 AE** in the AE panel or start the temporary shortcut and press **Ctrl+Alt+F9** in Pen. With the [three-row stargazing example](examples/pen-demo.pen), remove a row, swap the others and restore the original. Text stays editable and each entrance curve follows its row.

![Concept illustration of a Pen board, separate text and frame layers, and an AE timeline with keyframes](docs/assets/pen-bridge.svg)

The **Windows A/B panel template** supports adding, removing and reordering rows and replacing images. Keep the original row IDs. Smart mode schedules entrances from top to bottom over 2.5 seconds by default. Lock timing for music cues. Removed rows are disabled and archived. The bridge saves a separate project, reopens it and checks the result. Rollback is available. Complex expressions, moves between panels and rebuilt rows need separate handling.

[Set up the panel and try a revision](docs/guide.en.md#pen-desktop) · [Follow the decision chart](docs/diagrams/pen-bridge-en.svg) · [Template limits in Chinese](references/pen.md)

## What gets checked

| Check | Evidence | Typical findings |
| --- | --- | --- |
| [Layout and typography](scripts/audit_layout.py) | Peer styles, visible glyph bounds, single-line widths, frames and image wells | Size drift, avoidable wrapping, off-center text, stretched images, clipped rows |
| [Rendered pixels](scripts/check_pixels.py) | Full-size transparent card PNGs captured at rest | Visible offsets, uneven gaps and a missing bottom stroke |
| [Motion and reading time](scripts/check_motion.py) | Per-frame positions and opacity, keyframes and cut points | Order changes, overlaps, late arrivals and a short reading window |
| [Contrast spot check](scripts/check_contrast.py) | Matched text-free background plates and a known foreground color | Local legibility risks over changing backgrounds. Run separately. |

![Collect missing evidence or report it as unverified. Fix defects and repeat the checks before delivery.](docs/diagrams/validation-en.svg)

### Use an AE project

For an existing project, the [step-by-step guide](docs/guide.en.md) covers layer mapping, job preparation and report review. The general collector expects a 2D host containing panel precomps, row precomps, point text and rectangular frames. It only collects evidence. Complex parenting, 3D, paragraph text and time remapping need a separate measurement approach. For imported Pen panels with layout parents, use the [Pen readback workflow](docs/guide.en.md#pen-desktop).

> [!IMPORTANT]
> Run the JSX produced by `measure --isolated` only in a fresh, disposable AE instance. It quits that instance when finished. Keep it away from your working session. Save generated JSX, JSON, frames and reports outside public repositories because they may contain client copy or project paths.

## Maintain this skill

At handoff, the skill checks [prior cases](references/lessons.md) to distinguish reusable fixes from project-specific preferences. With local maintenance configured and authorized, it turns new issues into synthetic examples and regression tests, then updates the installed copy after verification. Each public push requires separate approval. Without a local binding, it only suggests changes. See the [maintenance workflow](references/iteration.md) in Chinese.

- [SKILL.md](SKILL.md) defines the design conversation, editing boundaries and review steps. The [design notes](references/design.md) and [source index](references/sources.md) are in Chinese. The English guide covers the operating procedure.
- When changing a rule, add a regression case in [scripts](scripts) and run `python -B -m unittest discover -s scripts -p "test_*.py"`.
- Run `python -B tools/check_homepage.py` to verify both editions, artwork geometry, diagram sources and local links. Inspect desktop and mobile previews before publishing.
