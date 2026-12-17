---
name: animalis-cast
description: Casting multiple actors (`sola`, `kuri`, reusable 64-joint `glb`), attaching procedural animated `tail` and `ears`, choosing stages, and authoring new model or attachment plugins in Animalis / MotionLab.
---

# Animalis Casting, Attachments & Plugins

See `MotionLab/CAST.md` and `MotionLab/project.schema.json` for full schema details.

## Built-in Models & Reusable GLBs

| `model` | Defaults | Notes |
| --- | --- | --- |
| `sola` | `arm=1.0`, `leg=1.0`, `headset=true` | Original short-hair character; supports `headset` and `palette` overrides |
| `kuri` | `arm=0.88`, `leg=0.79` | Original red-panda character; native round ears retract when `ears` attachment is added |
| `glb` | `asset` path relative to recipe JSON | Rebinds a pre-skinned 64-joint GLB (create via `glb --actor ID --rest`) |

## Multi-Actor Recipe Rules

- `actors` supports **1 to 8** entries, each with a unique case-insensitive `id` (`^[A-Za-z][A-Za-z0-9_-]{0,23}$`).
- Top-level `motion`, `in`, `out`, `rate` define the shared timeline. Individual actors may override `motion` and `source_offset`.
- `x`, `y` (metres) and `yaw` (degrees around `+Z`) set stage placement; default spacing is `1.96 m` centred along X.
- When `actors` is present, place `mirror`, `profile`, `edit`, `attachments`, and `asset` inside each actor object — not at top level.
- Default stage is `island` for solo and `studio` for multi-actor.

## Procedural Attachments

- **`tail`** (mounts to `pelvis`): `pattern` (`fox` | `rings`), `segments` (`4–16`), `length_m` (`0.12–1.4`), `radius_m` (`0.008–0.28`), `side` (`-1` | `1`), `follow` (`0–3`), `offset_m` (`[x, y, z]` metres, front is `-Y`).
- **`ears`** (mounts to `head`): `pattern` (`fox` | `snow` | `night`), `size` (`0.6–1.5`), `spread_deg` (`-15–30`), `follow` (`0–3`), `offset_m`.
- Multiple tails on one actor are allowed if each has a distinct `id` (e.g. `TailL`, `TailR`).

## Authoring a New Model or Attachment Plugin

1. Declare schema defaults and bounds in `MotionLab/project.schema.json` under `$defs` and link in both solo and `actors[].attachments.items.oneOf`.
2. Implement `install(scene, arm, col, cfg)` using `mounts.host_transforms` and `mounts.add_bones`, naming new joints `ATT.<id>.<part>`. Bake quaternion F-curves into the host Action via `bake.multichannel`.
3. Register the factory in `MotionLab/characters.py` (`PARTS` / `MODELS`) and `MotionLab/cast_config.py`.
4. Verify with `python -m unittest discover -s tests -v` and `python tests/blender_smoke.py`.
