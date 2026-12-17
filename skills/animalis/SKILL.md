---
name: animalis
description: Read first for any request to create, edit, remix, cast, inspect, verify, or render 3D character animations with Animalis / MotionLab (declarative JSON recipes rendered deterministically with Blender). Holds the production contract and closed-loop agent workflow.
---

# Animalis · MotionLab Production Contract

Animalis turns declarative JSON recipes (`MotionLab/project.schema.json`) into deterministic, editable Blender scenes, animated GLBs, offline WebGL 2 players, and MP4 videos — with zero Blender add-ons or cloud APIs.

## Prerequisites & Entry Point

- Python 3.10+ (standard library only for CLI queries and validation).
- Blender 4.4 LTS through 5.2 LTS (set `BLENDER` env var if not on `PATH` or default install path).
- Run via `animalis <cmd>` (after `pip install -e .`) or `python MotionLab/motion.py <cmd>`.

## The Deterministic Production Loop

Always follow this closed loop when creating or modifying a 3D motion scene:

1. **Discover available assets**:
   ```sh
   python MotionLab/motion.py catalog
   ```
   Never guess model IDs, palette keys, attachment types, or parameter bounds.
2. **Understand source motion before cutting**:
   - VMD input: `inspect <file.vmd> --tracks --frame <n>`
   - Existing GLB: `scan <file.glb> --list`
   - Existing analysis: `find <query>` and `like <blender_frame>` (avoid loading entire `study.json` trajectories into context).
3. **Author or cut a JSON recipe**:
   - Copy `MotionLab/example/duo.json`, `reuse.json`, or `project.json`, or generate one via `cut <vmd_first> <vmd_last> <out.json>`.
   - Always run `validate <recipe.json>` before launching Blender.
4. **Build into a fresh output directory**:
   ```sh
   python MotionLab/motion.py build <recipe.json> --name Scene --out runs/<run_id> --stills 1 35 70 --percent 50
   ```
   Use a fresh `--out` directory per iteration so previous `.blend` and reports are never clobbered.
5. **Verify math + run `check-review` with `findingFrames`**:
   ```sh
   python MotionLab/motion.py verify runs/<run_id>/Scene.blend --report runs/<run_id>
   python MotionLab/motion.py check-review runs/<run_id>/Scene.blend --report runs/<run_id> --percent 50
   ```
   Read `check-review.json` and inspect any rendered PNGs under `runs/<run_id>/finding_frames/`. Fix `error` findings (head out of frame, actor collisions, attachment ground clipping) before final delivery.
6. **Compare & Deliver**:
   - Quantify motion fidelity vs reference: `compare runs/<run_id> --ref-range <start> <end>` (add `--mirror` when intentionally mirrored).
   - Deliver requested outputs: `render` (`.mp4`), `glb` (`.glb`, optionally `--actor ID` or `--rest`), `viewer` (offline WebGL 2 HTML), `review` (timeline + skeleton HTML), or `extract` (standalone VMD v2).

## Hard Boundaries

- **No MP4-to-3D pose inference**: MotionLab cannot reconstruct 3D skeletons from raw MP4 video.
- **GLB body reuse**: External `"model": "glb"` bodies must match MotionLab's 64 joint names, parents, and rest pivots within 1 mm; non-matching GLBs can only be analyzed via `scan --map`.
- **Attribution**: Preserve credits from `MotionLab/credits.txt`. The bundled WAVEFILE choreography, music, and camera are non-commercial study assets only.

## Related Skills

- `animalis-cli`: Full command catalog, frame-numbering conversions, and troubleshooting.
- `animalis-cast`: Multi-actor casting, `sola`/`kuri`/GLB reuse, `tail`/`ears` attachments, and writing new plugins.
- `animalis-check-review`: Interpreting `check-review.json`, inspector telemetry, and `findingFrames` to iterate fixes.
