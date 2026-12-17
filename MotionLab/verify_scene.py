"""Shared checks for saved Actions and a clean re-import of a portable GLB."""
from pathlib import Path
import argparse
import json
import math
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

from cast_config import reports, select
import blender_compat as compat


class ActorCheck:
    def __init__(self, rig, row, folder, portable, solo):
        self.rig = rig
        self.row = row
        self.portable = portable
        self.meta = json.loads((folder/"motion.json").read_text(encoding="utf8"))
        self.name = row["id"]
        if rig.get("model", "sola") != row.get("model", "sola"):
            raise ValueError(f"{self.name} model does not match analysis")
        self.transform = Matrix.Identity(4) if solo else (
            Matrix.Translation((row.get("x", 0), row.get("y", 0), 0)) @
            Matrix.Rotation(math.radians(row.get("yaw", 0)), 4, "Z"))
        body = rig.data.bones
        with np.load(folder/"curves.npz", allow_pickle=False) as ref:
            names = list(ref["landmarks"])
            self.keys = [str(k) for k in names if k in body]
            if len(self.keys) != 16:
                raise ValueError(f"{self.name} landmark set mismatch")
            self.target = ref["xyz_m"][:, [names.index(k) for k in self.keys]]
            expected = set(ref["bones"])
        self.count = len(self.target)
        self.bounds = list(rig.animation_data.action.frame_range)
        self.errors = []
        self.part_errors = []
        self.extra = []
        self.rest = []
        self.root_errors = []
        self.length_errors = []
        self.gaps = []
        self.minimum = [math.inf, math.inf]
        self.boots = []
        if not portable:
            for side in ("L", "R"):
                obj = next((o for o in rig.children if "High tops "+side in o.name), None)
                if obj is None and row.get("model") == "glb":
                    self.boots.clear()
                    break
                if obj is None:
                    raise ValueError(f"{self.name} missing shoe mesh on {side}")
                k = "boot."+side
                self.boots.append((k, body[k].matrix_local.inverted(),
                                   np.array([(*v.co, 1) for v in obj.data.vertices], dtype="f")))
        for part in row["attachments"]:
            self.extra.extend(part["bones"])
            meshes = [o for o in rig.children if o.type == "MESH" and o.get("attachment") == part["id"]]
            if len(meshes) != 1 or not any(m.type == "ARMATURE" and m.object == rig for m in meshes[0].modifiers):
                raise ValueError(f"{self.name} missing skinned mesh for {part['id']}")
            groups = {g.name for g in meshes[0].vertex_groups}
            if not set(part["bones"]).issubset(groups):
                raise ValueError(f"{self.name} missing skin weights for {part['id']}")
        if expected | set(self.extra) != set(body.keys()):
            raise ValueError(f"{self.name} body or attachment bones do not match analysis")
        if self.extra:
            with np.load(folder/"attachments.npz", allow_pickle=False) as ref:
                self.probes = ref["probes_m"]
                self.rest = [[Vector(p) for p in triad] for triad in ref["rest_m"]]
                if list(ref["bones"]) != self.extra or len(self.probes) != self.count:
                    raise ValueError(f"{self.name} attachment sample mismatch")
                for k, parent in zip(self.extra, ref["parents"]):
                    if not body[k].parent or body[k].parent.name != parent:
                        raise ValueError(f"{self.name} wrong parent on {k}")
        self.inv = {k: body[k].matrix_local.inverted() for k in self.extra}

    def sample(self, i):
        pose = self.rig.pose.bones
        root = self.rig.matrix_world
        self.root_errors.append(float(np.abs(np.asarray(root)-np.asarray(self.transform)).max()))
        actual = np.asarray([root @ pose[k].head for k in self.keys])
        ref = np.asarray([self.transform @ Vector(v) for v in self.target[i]])
        self.errors.append(np.linalg.norm(actual-ref, axis=1)*1000)
        for side, (key, inv, vertices) in enumerate(self.boots):
            z = np.array((root @ pose[key].matrix @ inv)[2], dtype="f")
            self.minimum[side] = min(self.minimum[side], float((vertices @ z).min()))
        if self.extra:
            # glTF stores joint transforms, not terminal bone lengths. Evaluate
            # the original head, tip and transverse point through the bind pose.
            current = {}
            for key, triad in zip(self.extra, self.rest):
                delta = pose[key].matrix @ self.inv[key]
                a, b, c = current[key] = [delta @ v for v in triad]
                self.length_errors.append(abs((b-a).length - (triad[1]-triad[0]).length)*1000)
                parent = pose[key].parent.name
                if parent in current:
                    self.gaps.append((a-current[parent][1]).length*1000)
                else:
                    expected_anchor = pose[parent].matrix @ pose[parent].bone.matrix_local.inverted() @ triad[0]
                    self.gaps.append((a-expected_anchor).length*1000)
            positions = np.array([current[k] for k in self.extra])
            self.part_errors.append(np.linalg.norm(positions-self.probes[i], axis=2)*1000)

    def summary(self, frames):
        errors = np.array(self.errors)
        fi, ji = np.unravel_index(np.argmax(errors), errors.shape)
        start = 0 if self.portable else 1
        timed = abs(self.bounds[0]-start) < .01 and abs(self.bounds[1]-(self.count-1+start)) < .01
        part_err = float(np.max(self.part_errors)) if self.extra else 0.
        gap, length = max(self.gaps, default=0.), max(self.length_errors, default=0.)
        high = float(errors.max())
        root = max(self.root_errors)
        ok = (timed and self.meta["qa"]["finite"] and np.isfinite(errors).all() and
              max(high, part_err, gap, length) < .1 and math.isfinite(part_err) and
              root < .0001 and min(self.minimum) > -.001)
        obj = dict(id=self.name, model=self.row.get("model", "sola"), bones=len(self.rig.data.bones),
                   checked_joints=len(self.keys), joint_checks=int(errors.size), action_frames=self.bounds,
                   joint_max_error_mm=high, joint_median_error_mm=float(np.median(errors)),
                   joint_worst_frame=frames[fi]+1, worst_bone=self.keys[ji],
                   root_matrix_max_error=root, attachment_bones=len(self.extra),
                   attachment_probe_checks=len(self.extra)*3*len(frames), attachment_max_error_mm=part_err,
                   attachment_gap_mm=gap, attachment_length_error_mm=length, ok=bool(ok))
        if self.portable:
            obj.update(start_end_zero_based=self.bounds, worst_blender_source_frame=frames[fi]+1)
        else:
            obj["minimum_shoe_mesh_z_mm"] = [round(z*1000, 4) for z in self.minimum] if self.boots else None
        return obj


def run(portable):
    p = argparse.ArgumentParser()
    if portable:
        p.add_argument("path", type=Path)
    p.add_argument("report", type=Path)
    p.add_argument("--every", type=int, default=1)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.every < 1:
        p.error("Use a positive stride")
    if portable:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        bpy.context.scene.render.fps_base = 1.
        status = bpy.ops.import_scene.gltf(filepath=str(args.path.resolve()), bone_heuristic="BLENDER")
        if "FINISHED" not in status:
            raise RuntimeError("glTF import failed")
    scene = bpy.context.scene
    path = args.path if portable else Path(bpy.data.filepath)
    rows = reports(args.report)
    rigs = [o for o in scene.objects if o.type == "ARMATURE"]
    solo = portable and len(rigs) == 1 and bool(rigs[0].get("solo_export", False))
    if solo:
        rows = [select(rows, rigs[0]["actor_id"])]
    if len(rigs) != len(rows):
        raise ValueError("Actor count does not match analysis")
    checks = []
    for row in rows:
        matches = [r for r in rigs if r.get("actor_id", "Sola") == row["id"]]
        if len(matches) != 1:
            raise ValueError(f"Missing or duplicate actor {row['id']}")
        checks.append(ActorCheck(matches[0], row, args.report/row["report"], portable, solo))
    n = checks[0].count
    if any(c.count != n for c in checks):
        raise ValueError("Inconsistent reference time grid")
    frames = sorted(set(range(0, n, args.every)) | {n-1})
    result = dict(file=path.name, blender=bpy.app.version_string, evaluated=len(frames))
    if not portable:
        if (scene.frame_start,scene.frame_end) != (1,n) or scene.render.fps/scene.render.fps_base != 30:
            raise ValueError("Wrong frame range or fps")
        result.update(markers=len(scene.timeline_markers), audio_bytes=0)
        if checks[0].meta["sound_packed"]:
            strip = next(x for x in compat.sequence_strips(scene.sequence_editor) if x.type == "SOUND")
            if not strip.sound.packed_file or strip.sound.packed_file.size < 1:
                raise ValueError("Unpacked sound")
            result["audio_bytes"] = strip.sound.packed_file.size
    eyes = []
    for i in frames:
        scene.frame_set(i if portable else i+1)
        for test in checks:
            test.sample(i)
        if not portable:
            eyes.append(scene.camera.location.copy())
    if eyes:
        result["camera_bounds_diagonal_m"] = float(np.linalg.norm(np.ptp(np.asarray(eyes), axis=0)))
    subjects = [c.summary(frames) for c in checks]
    if len(subjects) == 1:
        result.update(subjects[0])
    else:
        result.update(actors=subjects, ok=all(x["ok"] for x in subjects))
    text = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    print(text)
    target = "glb-reimport" + ("-"+subjects[0]["id"] if solo else "") if portable else "reopen"
    (args.report/(target+".json")).write_text(text, encoding="utf8")
    if not result["ok"]:
        raise RuntimeError("Actor timing, joint, attachment, transform or ground check failed")
