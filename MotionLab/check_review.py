"""Blender-side check-review: live camera framing, inspector telemetry, and plain findingFrames."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

import review_core


def _overshoot(u, v, z):
    if z <= 0.0:
        return 1.0
    return max(0.0, -u, u - 1.0, -v, v - 1.0)


def collect_camera_frames(scene, cast, sample_indices, margin=0.01):
    """Evaluate active camera NDC projections for all actors across `sample_indices`."""
    cam = scene.camera
    if not cam:
        return {}
    out = {}
    for fi in sample_indices:
        scene.frame_set(fi + 1)
        cam_loc = [round(float(v), 4) for v in cam.matrix_world.translation]
        cam_meta = {
            "name": cam.name,
            "type": cam.data.type,
            "location_m": cam_loc,
            "lens_mm": round(float(cam.data.lens), 2) if cam.data.type == "PERSP" else None,
            "ortho_scale": round(float(cam.data.ortho_scale), 3) if cam.data.type == "ORTHO" else None,
        }
        actors_ndc = {}
        for actor in cast:
            pts = actor["world"][fi]
            primary_out = []
            body_out = []
            us, vs = [], []
            max_over = 0.0

            def probe(label, pt, primary=False, allow_bottom_crop=False):
                nonlocal max_over
                co = world_to_camera_view(scene, cam, Vector(pt))
                u, v, z = float(co.x), float(co.y), float(co.z)
                us.append(u)
                vs.append(v)
                bottom_ok = allow_bottom_crop and cam.data.type == "PERSP"
                over = _overshoot(u, max(v, 0.0) if bottom_ok else v, z)
                if over > max_over:
                    max_over = over
                outside = (
                    z <= 0.0
                    or u < -margin
                    or u > 1.0 + margin
                    or v > 1.0 + margin
                    or (not bottom_ok and v < -margin)
                )
                if outside:
                    (primary_out if primary else body_out).append(label)

            for key in review_core.FRAMING_PRIMARY:
                if key in pts:
                    probe(key, pts[key], primary=True)
            for key in review_core.FRAMING_BODY:
                if key in pts:
                    probe(key, pts[key], primary=False, allow_bottom_crop=key.startswith(("boot.", "toe.", "pelvis")))
            for part in actor["attachments"]:
                segs = part["frames"][fi]
                if segs:
                    tip_name, _, tip_pt, _ = segs[-1]
                    probe(f"{part['id']}:{tip_name}", tip_pt, primary=False, allow_bottom_crop=True)

            actors_ndc[actor["id"]] = {
                "bbox": [round(min(us), 4), round(max(us), 4), round(min(vs), 4), round(max(vs), 4)],
                "primary_outside": primary_out,
                "body_outside": body_out,
                "max_overshoot": round(max_over, 4),
            }
        out[fi] = {"camera": cam_meta, "actors": actors_ndc}
    return out


def render_finding_frames(scene, frames, out_dir, percent):
    """Save one plain PNG frame per unique finding time (HyperFrames-style findingFrames)."""
    frames_dir = out_dir / "finding_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_percentage = percent
    rendered = {}
    for frame_1 in frames:
        scene.frame_set(frame_1)
        dest = frames_dir / f"frame_{frame_1:04d}.png"
        scene.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        rendered[frame_1] = f"finding_frames/{dest.name}"
    return rendered


def main():
    p = argparse.ArgumentParser()
    p.add_argument("report", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--every", type=int, default=1)
    p.add_argument("--percent", type=int, default=50)
    p.add_argument("--max-frames", type=int, default=12)
    p.add_argument("--no-frames", action="store_true")
    p.add_argument("--strict", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

    scene = bpy.context.scene
    report_dir = args.report.resolve()
    out_dir = (args.out or report_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    cast = review_core.load_cast(report_dir)
    n_frames = len(cast[0]["world"])
    sample_indices = sorted(set(range(0, n_frames, args.every)) | {n_frames - 1})
    camera_frames = collect_camera_frames(scene, cast, sample_indices)
    result = review_core.analyze_report(report_dir, every=args.every, camera_frames=camera_frames)
    result["file"] = Path(bpy.data.filepath).name
    result["blender"] = bpy.app.version_string

    frames_to_render = result["finding_frames"][:max(0, args.max_frames)]
    rendered = {}
    if not args.no_frames and frames_to_render:
        rendered = render_finding_frames(scene, frames_to_render, out_dir, args.percent)
    result["rendered_frames"] = rendered
    for finding in result["findings"]:
        finding["finding_frame"] = rendered.get(finding["frame"])

    dest = out_dir / "check-review.json"
    text = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    dest.write_text(text, encoding="utf8")
    print(text)
    if args.strict and not result["ok"]:
        raise RuntimeError(f"check-review failed with {result['counts']['error']} error(s)")


if __name__ == "__main__":
    main()
