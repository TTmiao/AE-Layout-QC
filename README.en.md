**English**　·　[简体中文](README.md)　·　[User guide](docs/guide.en.md)　·　[Pen ↔ AE](references/studio.md#english)　·　[Offline examples](examples/README.md)

![AE Layout QC, an exploded view of content, measurements, row frames and a grid](docs/assets/cover.png)

# AE Layout QC

**Get a layout recommendation before you build. Check every row before you deliver.** This Codex skill helps with After Effects product panels, multi-screen installations and mixed Chinese and Latin typography. Start with a screenshot for design feedback or compare AE measurements with rendered PNGs and frame-by-frame motion samples.

A three-row panel can have gaps of **16 px and 8 px**. The average is exactly 12 px. If the design calls for 12 px between every pair, both gaps need attention. The [faulty example](examples/manifest-faults.json) reproduces this case.

## Try it in Codex

If the skill is already installed, attach a screenshot or identify an accessible project and composition.

> $ae-layout-qc The side screens change every five seconds. Start with the densest panel. Recommend a layout that keeps model numbers readable and clear of screen seams. Ask for missing details together and wait for my approval.

For a read-only review of an existing design, try this request.

> $ae-layout-qc Check the illustrated version. Measure which labels fit on one line. Check vertical centering, adjacent gaps, the bottom stroke and the reading window. You may export diagnostic PNGs. List any checks you could not perform. Leave the project unchanged.

![Four stages from viewing conditions and a dense prototype to render checks and transition review](docs/diagrams/workflow-en.svg)

## Install and update

Clone the repository into the [Codex user skills directory](https://developers.openai.com/codex/skills/). If you already have a skill with this name, locate it and preserve your edits before installing another copy.

```sh
git clone https://github.com/TTmiao/ae-layout-qc.git "$HOME/.agents/skills/ae-layout-qc"
cd "$HOME/.agents/skills/ae-layout-qc"
```

Type `$ae-layout-qc` in a new conversation. Restart Codex if the skill list has not refreshed. To update a Git installation, check `git status --short` in the repository and run `git pull --ff-only` when the working tree is clean.

**Try the checks without AE.** From the repository root, use Python 3.9 or later. The first command deliberately exits with code 1. The second should pass.

```sh
python -B scripts/audit_layout.py examples/manifest-faults.json
python -B scripts/audit_layout.py examples/manifest.json
```

Geometry and motion checks use the Python standard library. Pixel analysis, contrast checks and the full test suite need NumPy and Pillow. Run `python -m pip install -r requirements.txt` in a virtual environment.

## Pen ↔ After Effects

### Dockable panel · v0.6.1

[Generate and install the panel](docs/guide.en.md#pen-desktop), restart AE and choose **Window → Pen AE Layout QC.jsx** in the script list. Dock the tab in a sidebar and save the workspace. Hover over compact icons for tooltips. In the smallest layout, use **更多** (More) for additional tools.

### Free canvas

Move a headline into a new group, replace an image or redraw a title in Pen. **差异** previews the changes. Use **绑定** to reconnect the original AE layer or copy existing transform keys to a new layer. The panel suggests candidates and explains why. You choose the pairs.

Edit copy, text styles or a static position in AE. Save the project and click **回传到 Pen** to merge supported fields into a separate Pen document. Conflicting edits to the same field stop the merge. **对照** compares the last Pen snapshot to the AE frame at 3 seconds with a wipe, an actual-size view and a heatmap. Use **历史** to switch verified AE versions.

[Orbit exercise and round trip](references/studio.md#orbit-exercise) · [Download and demo](https://github.com/TTmiao/ae-layout-qc/releases/tag/v0.6.1) · [Offline diagram](docs/diagrams/studio-en.html)

![Pen revision, layer matching, AE verification and a separate return copy](docs/diagrams/studio-en.svg)

Tested on Windows. Start with an empty AE project. Edit type, groups and paths separately. Complex fills may use isolated PNGs. A different animated parent can change screen motion even when the local curves match. Animation, third-party effects and AE-only layers stay in AE.

### Information panel template

Save your Pen document. Click **同步到 AE** in the AE panel or start the temporary shortcut and press **Ctrl+Alt+F9** in Pen. With the [three-row stargazing example](examples/pen-demo.pen), remove a row, swap the others and restore the original. Text stays editable and each entrance curve follows its row.

![Concept illustration of a Pen board, separate text and frame layers, and an AE timeline with keyframes](docs/assets/pen-bridge.png)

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
- The [general workflow](tools/build_diagrams.py) and [Pen workflow](tools/build_pen_diagrams.py) generators produce bilingual [SVG and standalone HTML files](docs/diagrams). Run the relevant generator after editing. Verify with `python -B tools/build_diagrams.py --check` and `python -B tools/build_pen_diagrams.py --check`. The cover, alignment and Pen artwork are generated illustrations. Use actual renders and project data for acceptance.
