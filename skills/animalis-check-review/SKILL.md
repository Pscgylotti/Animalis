---
name: animalis-check-review
description: Run automated motion, collision, attachment-clipping, foot-skate, and camera-framing diagnostics (`check-review`), read per-finding inspector reports, inspect plain `findingFrames` PNGs, and iterate recipe fixes cleanly.
---

# Animalis Check-Review & FindingFrames Loop

`check-review` complements `verify` (which validates numerical Action round-trip precision) by finding **staging, framing, collision, and motion-quality issues** that otherwise require manual scrubbing.

## Running Check-Review

```sh
# Full check inside Blender: includes live camera framing + saves 1 plain PNG per unique finding frame
python MotionLab/motion.py check-review runs/duo/Duo.blend --report runs/duo --percent 50

# Fast pure-Python geometric check (no Blender launch; skips camera framing and PNG export)
python MotionLab/motion.py check-review --report runs/duo --out runs/duo
```

Use `--strict` in CI or automated agent gates to exit non-zero whenever `counts.error > 0`.

## Finding Types & Deterministic Fixes

| `kind` | Typical `severity` | What it caught | Recipe fix |
| --- | --- | --- | --- |
| `camera_framing` | `error` (head/nose out) / `warning` (edge clip) | Actor leaves active camera view | Widen framing, omit `camera` for full-body mode, or adjust `actors[].x/y` |
| `actor_collision` | `error` (overlap) / `warning` (< 80 mm) | Two actors' body or attachment capsules collide | Increase `actors[].x` / `y` spacing or stagger `source_offset` |
| `attachment_ground_clip` | `error` | Tail or attachment dips below floor (`z < 0`) | Raise `offset_m[2]`, shorten `length_m`, or reduce `follow` |
| `attachment_self_clip` | `error` / `warning` | Tail segments clip legs or torso | Flip/adjust `side`, shift `offset_m`, or trim `length_m` / `radius_m` |
| `foot_skate` | `warning` | Both ankle and toe slide horizontally while grounded | Review `profile.leg`, `edit.bounce`, or source VMD foot IK |
| `pose_discontinuity` | `warning` | Abrupt single-frame joint teleport | Inspect VMD keys, `rate`, or `source_offset` near `frame` |

## Reading Each Finding

Every entry in `check-review.json` includes:
- `id`, `severity`, `kind`, `frame` (1-based peak), `span` (`[first, last]`), `actors`, `metric`, `summary`, and `suggested_fix`.
- `inspector`: frame timestamp, per-actor placement, world bounding box, foot contact flags, active motion events, shot ID, and (when `.blend` is provided) active camera parameters + per-actor NDC bounding box.
- `finding_frame`: relative path (`finding_frames/frame_XXXX.png`) to the plain rendered PNG for visual inspection.

Inspect the `finding_frame` image, apply the targeted JSON edit, rebuild into a new `--out` directory, and re-run `check-review` until `counts.error == 0`.
