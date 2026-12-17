---
name: animalis-cli
description: Command-by-command reference for the Animalis / MotionLab CLI (`animalis` or `python MotionLab/motion.py`), including frame-numbering conventions, JSON outputs, and error recovery.
---

# Animalis CLI Reference

All CLI commands emit structured JSON to `stdout` and `{"error": "..."}` to `stderr` with exit code `1` on failure.

## Frame Numbering Rules (Read Carefully)

| Surface | Origin | Formula |
| --- | --- | --- |
| VMD source (`inspect --frame`, `cut`, `in`, `out`, `audio_at`) | **0-based**, inclusive | `source = in + (blender_frame - 1) * rate + source_offset` |
| Blender & reports (`find`, `like`, `compare`, `verify`, `check-review`, `--stills`, `render --range`) | **1-based**, inclusive | `count = floor((out - in) / rate) + 1` |
| Exported GLB animation timestamps | **0.0 s** (`frame 0`) | `(blender_frame - 1) / 30` seconds |

## Commands by Job

### Discovery & Preflight (Pure Python, No Blender)
- `catalog` — Machine-readable list of models, palette keys, mount points, and attachment bounds.
- `validate <recipe.json>` — Validates JSON schema, VMD tracks, perspective camera, and GLB headers.
- `inspect [file.vmd] [--tracks] [--frame N]` — Summarizes VMD bone/morph/camera keys and SHA-256.
- `init <dance.vmd> <out.json> [--camera ...] [--audio ...] [--audio-at N]` — Scaffolds a portable starter recipe.

### Motion Search & Comparison (Pure Python)
- `find <query> [--report DIR] [--actor ID] [--min-frames N] [--limit N]` — Finds action spans (`air`, `clasp`, `open`, `reach`, `one`, `turn`, `wink`, `closed`, `low` or Chinese labels).
- `like <frame> [--report DIR] [--actor ID] [--limit N] [--gap N]` — Finds similar postures in horizontal pelvis basis.
- `compare <candidate_dir> [--reference DIR] [--actor ID] [--reference-actor ID] [--range A B] [--ref-range A B] [--mirror]` — Cross-speed DTW bone-direction & foot-contact comparison.

### Clip Authoring
- `cut <vmd_first> <vmd_last> <out.json> [--recipe FILE] [--actor ID] [--rate R] [--front] [--mirror] [--leg L] [--arm A] [--bounce B] [--follow F]` — Creates a remix recipe with rewritten relative paths.
- `extract <recipe.json> <out.vmd> [--actor ID] [--mirror]` — Writes a sampled standalone VMD 2.0 character clip.

### Build, Verify, Check-Review & Export (Requires Blender 4.4–5.2 LTS)
- `build <recipe.json> --name NAME --out DIR [--stills F ...] [--percent P] [--study] [--plain] [--mute] [--no-analysis]`
- `verify <file.blend|file.glb> --report DIR [--every N]` — Reopens saved file in a fresh Blender process and checks sub-millimetre joint/attachment/ground accuracy.
- `check-review [scene.blend] --report DIR [--out DIR] [--every N] [--percent P] [--max-frames N] [--no-frames] [--strict]` — Detects collisions, attachment clipping, foot skate, pose jumps, and (with `.blend`) camera framing errors; attaches inspector telemetry and saves one plain PNG per finding time.
- `scan <file.glb> --list | --out DIR [--map sola-map.json] [--armature NAME] [--action NAME] [--range A B]`
- `glb <scene.blend> <out.glb> [--actor ID] [--rest]` — Exports animated ensemble, centred solo actor, or reusable 64-joint rest model.
- `viewer <anim.glb> <out.html> --report DIR [--frame N]` — Packs a self-contained offline WebGL 2 3D player.
- `review <out.html> --report DIR [--actor ID] [--movie FILE] [--embed]` — Builds the interactive timeline + skeleton study page.
- `render <scene.blend> <out.mp4> [--percent 25|50|75|100] [--range A B]` — Renders H.264 MP4 via Blender FFmpeg.

## Common Error Recovery

- **`Set BLENDER to the full Blender executable path`**: Export `BLENDER=/path/to/blender` (macOS: `/Applications/Blender.app/Contents/MacOS/Blender`).
- **`Use 16:9 for this stage`**: Ensure `delivery.width * 9 == delivery.height * 16` (e.g. `1280x720`, `1920x1080`).
- **`Negative source frame`**: Ensure `in + source_offset >= 0` for every actor.
- **Multi-actor `cut` / `extract` error**: Pass `--actor <ID>` explicitly whenever `actors[]` has more than one character.
