"""Deterministic motion & staging diagnostics for `motion.py check-review`.

Pure Python 3.10+ standard library so CI, unit tests, and agents can run fast
geometric reviews directly on an analysis directory, and Blender can augment the
same findings with live camera-framing inspection and plain `findingFrames`.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from cast_config import reports
from vmd import FPS

BODY_SEGMENTS = (
    ("pelvis", "spine", 0.10),
    ("spine", "head", 0.10),
    ("upper.L", "lower.L", 0.042),
    ("lower.L", "palm.L", 0.036),
    ("upper.R", "lower.R", 0.042),
    ("lower.R", "palm.R", 0.036),
    ("thigh.L", "shin.L", 0.052),
    ("shin.L", "boot.L", 0.044),
    ("thigh.R", "shin.R", 0.052),
    ("shin.R", "boot.R", 0.044),
)

SELF_CLIP_SEGMENTS = (
    ("thigh.L", "shin.L", 0.048),
    ("shin.L", "boot.L", 0.042),
    ("thigh.R", "shin.R", 0.048),
    ("shin.R", "boot.R", 0.042),
    ("spine", "head", 0.085),
)

FRAMING_PRIMARY = ("head", "nose")
FRAMING_BODY = ("crown", "pelvis", "palm.L", "palm.R", "boot.L", "boot.R", "toe.L", "toe.R")


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(v):
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def segment_distance(p0, p1, q0, q1):
    """Exact minimum Euclidean distance between 3D segments [p0, p1] and [q0, q1]."""
    u = _sub(p1, p0)
    v = _sub(q1, q0)
    w = _sub(p0, q0)
    a = _dot(u, u)
    b = _dot(u, v)
    c = _dot(v, v)
    d = _dot(u, w)
    e = _dot(v, w)
    eps = 1e-12
    denom = a * c - b * b

    if a <= eps and c <= eps:
        return _norm(w)
    if a <= eps:
        s = 0.0
        t = max(0.0, min(1.0, e / c))
    elif c <= eps:
        t = 0.0
        s = max(0.0, min(1.0, -d / a))
    else:
        s_num = b * e - c * d
        t_num = a * e - b * d
        if denom > eps:
            s = max(0.0, min(1.0, s_num / denom))
        else:
            s = 0.0
        t_num = b * s + e
        if t_num < 0.0:
            t = 0.0
            s = max(0.0, min(1.0, -d / a))
        elif t_num > c:
            t = 1.0
            s = max(0.0, min(1.0, (b - d) / a))
        else:
            t = t_num / c

    dx = w[0] + s * u[0] - t * v[0]
    dy = w[1] + s * u[1] - t * v[1]
    dz = w[2] + s * u[2] - t * v[2]
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def local_to_world(pt, x, y, yaw_deg):
    """Apply MotionLab actor placement: translate(x, y, 0) @ rotate_z(yaw) @ local."""
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    lx, ly, lz = pt
    return (c * lx - s * ly + x, s * lx + c * ly + y, lz)


def tail_segment_radius(pattern, u, radius_m):
    """Match the analytical radius envelope used by `tail.py`."""
    if pattern == "fox":
        scale = 0.20 * (1.0 - u) + 0.93 * (max(0.0, math.sin(math.pi * (u ** 1.43))) ** 0.70)
    else:
        scale = 0.29 * (1.0 - u) + 0.87 * (max(0.0, math.sin(math.pi * (u ** 1.24))) ** 0.52)
    return max(0.004, scale * radius_m)


def _group_spans(indices, scores, max_gap=4, min_len=1):
    """Merge sorted 0-based frame indices into contiguous spans with peak frame."""
    if not indices:
        return []
    spans = []
    start = prev = indices[0]
    best = indices[0]
    best_score = scores[indices[0]]
    count = 1
    for idx in indices[1:]:
        if idx - prev <= max_gap:
            prev = idx
            count += 1
            if scores[idx] > best_score:
                best = idx
                best_score = scores[idx]
        else:
            if count >= min_len:
                spans.append((start, prev, best, best_score))
            start = prev = best = idx
            best_score = scores[idx]
            count = 1
    if count >= min_len:
        spans.append((start, prev, best, best_score))
    return spans


def load_cast(report_dir):
    """Load world-space body landmarks, attachment segments, and signals per actor."""
    report_dir = Path(report_dir)
    rows = reports(report_dir)
    cast = []
    for row in rows:
        folder = report_dir / row["report"]
        study = json.loads((folder / "study.json").read_text(encoding="utf8"))
        motion = json.loads((folder / "motion.json").read_text(encoding="utf8"))
        keys = study["keys"]
        index = {k: i for i, k in enumerate(keys)}
        x = float(row.get("x", 0.0))
        y = float(row.get("y", 0.0))
        yaw = float(row.get("yaw", 0.0))
        world_pts = []
        for flat in study["xyz_mm"]:
            frame_pts = {}
            for k, i in index.items():
                pt = (flat[3 * i] * 0.001, flat[3 * i + 1] * 0.001, flat[3 * i + 2] * 0.001)
                frame_pts[k] = local_to_world(pt, x, y, yaw)
            world_pts.append(frame_pts)

        att_meta = {p["id"]: p for p in row.get("attachments", [])}
        attachments = []
        for part in study.get("attachments", []):
            spec = att_meta.get(part["id"], {})
            bones = part["bones"]
            n_bones = len(bones)
            radius_m = float(spec.get("radius_m", 0.04 if part.get("type") == "ears" else 0.10))
            pattern = spec.get("pattern", "fox")
            frames_segs = []
            for flat in part["endpoints_mm"]:
                segs = []
                for j, bname in enumerate(bones):
                    o = 6 * j
                    a = local_to_world((flat[o] * 0.001, flat[o + 1] * 0.001, flat[o + 2] * 0.001), x, y, yaw)
                    b = local_to_world((flat[o + 3] * 0.001, flat[o + 4] * 0.001, flat[o + 5] * 0.001), x, y, yaw)
                    u = (j + 0.5) / max(1, n_bones)
                    rad = tail_segment_radius(pattern, u, radius_m) if part.get("type") == "tail" else 0.035
                    segs.append((bname, a, b, rad))
                frames_segs.append(segs)
            attachments.append({
                "id": part["id"],
                "type": part.get("type", "attachment"),
                "spec": spec,
                "frames": frames_segs,
            })

        cast.append({
            "id": row["id"],
            "row": row,
            "folder": folder,
            "study": study,
            "motion": motion,
            "world": world_pts,
            "attachments": attachments,
            "signal": study.get("signal", []),
            "tracks": study.get("tracks", []),
        })
    return cast


def inspector_snapshot(cast, frame_idx, camera_info=None):
    """Build a compact structured inspector report attached to a finding at `frame_idx`."""
    frame_1 = frame_idx + 1
    actors_info = []
    for actor in cast:
        pts = actor["world"][frame_idx]
        xs = [p[0] for p in pts.values()]
        ys = [p[1] for p in pts.values()]
        zs = [p[2] for p in pts.values()]
        sig = actor["signal"][frame_idx] if frame_idx < len(actor["signal"]) else []
        tr = {name: sig[i] for i, name in enumerate(actor["tracks"]) if i < len(sig)}
        events = [
            e["type"] for e in actor["motion"].get("events", [])
            if e["first"] <= frame_1 <= e["last"]
        ]
        shot = next(
            (s["id"] for s in actor["motion"].get("shots", []) if s["first"] <= frame_1 <= s["last"]),
            None,
        )
        info = {
            "id": actor["id"],
            "placement": {
                "x": actor["row"].get("x", 0.0),
                "y": actor["row"].get("y", 0.0),
                "yaw": actor["row"].get("yaw", 0.0),
            },
            "world_bbox_m": {
                "min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
                "max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
            },
            "feet_contact": {
                "left": bool(tr.get("left_on", 0)),
                "right": bool(tr.get("right_on", 0)),
            },
            "active_events": events,
            "shot_id": shot,
        }
        if camera_info and actor["id"] in camera_info.get("actors", {}):
            info["camera_ndc"] = camera_info["actors"][actor["id"]]
        actors_info.append(info)

    report = {
        "frame": frame_1,
        "time_s": round(frame_idx / FPS, 4),
        "actors": actors_info,
    }
    if camera_info:
        report["camera"] = camera_info.get("camera")
    return report


def analyze_report(report_dir, every=1, camera_frames=None):
    """Run all deterministic staging & motion checks over a MotionLab analysis directory.

    Parameters
    ----------
    report_dir: Path | str
        Directory containing `actors.json` (or single-actor `motion.json`/`study.json`).
    every: int
        Frame stride (>= 1). The last frame is always included.
    camera_frames: dict[int, dict] | None
        Optional per-frame (0-based) camera telemetry computed inside Blender.
    """
    if every < 1:
        raise ValueError("Use a positive --every stride")
    cast = load_cast(report_dir)
    n_frames = len(cast[0]["world"])
    if any(len(a["world"]) != n_frames for a in cast):
        raise ValueError("Actors have inconsistent frame counts")
    sample_indices = sorted(set(range(0, n_frames, every)) | {n_frames - 1})
    findings = []

    def add_finding(severity, kind, span_first, span_last, peak_idx, actors, metric, summary, suggested_fix):
        findings.append({
            "severity": severity,
            "kind": kind,
            "frame": peak_idx + 1,
            "span": [span_first + 1, span_last + 1],
            "actors": actors,
            "metric": metric,
            "summary": summary,
            "suggested_fix": suggested_fix,
        })

    # 1. Multi-actor collision / proximity check.
    if len(cast) >= 2:
        for i in range(len(cast)):
            for j in range(i + 1, len(cast)):
                a, b = cast[i], cast[j]
                hits = []
                scores = {}
                details = {}
                for fi in sample_indices:
                    segs_a = [(f"{u}->{v}", a["world"][fi][u], a["world"][fi][v], r)
                              for u, v, r in BODY_SEGMENTS]
                    for part in a["attachments"]:
                        for bname, p0, p1, r in part["frames"][fi]:
                            segs_a.append((bname, p0, p1, r * 0.75))
                    segs_b = [(f"{u}->{v}", b["world"][fi][u], b["world"][fi][v], r)
                              for u, v, r in BODY_SEGMENTS]
                    for part in b["attachments"]:
                        for bname, p0, p1, r in part["frames"][fi]:
                            segs_b.append((bname, p0, p1, r * 0.75))
                    best_clear = math.inf
                    best_pair = None
                    for na, p0, p1, ra in segs_a:
                        for nb, q0, q1, rb in segs_b:
                            clear = segment_distance(p0, p1, q0, q1) - (ra + rb)
                            if clear < best_clear:
                                best_clear = clear
                                best_pair = (na, nb)
                    if best_clear < 0.08:
                        hits.append(fi)
                        scores[fi] = -best_clear
                        details[fi] = (best_clear, best_pair)
                for s0, s1, peak, _ in _group_spans(hits, scores, max_gap=max(4, every * 2)):
                    clear_m, pair = details[peak]
                    sev = "error" if clear_m < 0.0 else "warning"
                    add_finding(
                        sev,
                        "actor_collision",
                        s0,
                        s1,
                        peak,
                        [a["id"], b["id"]],
                        {"clearance_mm": round(clear_m * 1000.0, 2), "segments": list(pair)},
                        (f"{a['id']} ({pair[0]}) and {b['id']} ({pair[1]}) "
                         f"{'overlap' if clear_m < 0 else 'pass closely'} "
                         f"with {clear_m * 1000.0:.1f} mm clearance at frame {peak + 1}."),
                        f"Increase spacing between {a['id']} and {b['id']} via actors[].x / actors[].y or adjust source_offset.",
                    )

    # 2. Attachment ground penetration & tail self-clipping.
    for actor in cast:
        for part in actor["attachments"]:
            # 2a. Ground penetration
            g_hits, g_scores, g_info = [], {}, {}
            for fi in sample_indices:
                worst = math.inf
                worst_bone = None
                for bname, p0, p1, rad in part["frames"][fi]:
                    clear = min(p0[2], p1[2]) - rad * 0.65
                    if clear < worst:
                        worst = clear
                        worst_bone = bname
                if worst < -0.008:
                    g_hits.append(fi)
                    g_scores[fi] = -worst
                    g_info[fi] = (worst, worst_bone)
            for s0, s1, peak, _ in _group_spans(g_hits, g_scores, max_gap=max(4, every * 2)):
                clear_m, bname = g_info[peak]
                add_finding(
                    "error",
                    "attachment_ground_clip",
                    s0,
                    s1,
                    peak,
                    [actor["id"]],
                    {"attachment": part["id"], "bone": bname, "clearance_mm": round(clear_m * 1000.0, 2)},
                    (f"{actor['id']} attachment {part['id']} ({bname}) dips "
                     f"{abs(clear_m) * 1000.0:.1f} mm below the floor at frame {peak + 1}."),
                    f"Raise {actor['id']} {part['id']} offset_m[2], shorten length_m, or reduce follow.",
                )

            # 2b. Tail-vs-body self clipping (skip root bone attached to pelvis)
            if part["type"] == "tail":
                c_hits, c_scores, c_info = [], {}, {}
                for fi in sample_indices:
                    pts = actor["world"][fi]
                    body_segs = [(f"{u}->{v}", pts[u], pts[v], r) for u, v, r in SELF_CLIP_SEGMENTS]
                    worst = math.inf
                    worst_pair = None
                    for bname, p0, p1, rad in part["frames"][fi][1:]:
                        for bseg, q0, q1, br in body_segs:
                            clear = segment_distance(p0, p1, q0, q1) - (rad * 0.70 + br)
                            if clear < worst:
                                worst = clear
                                worst_pair = (bname, bseg)
                    if worst < -0.015:
                        c_hits.append(fi)
                        c_scores[fi] = -worst
                        c_info[fi] = (worst, worst_pair)
                for s0, s1, peak, _ in _group_spans(c_hits, c_scores, max_gap=max(4, every * 2), min_len=2):
                    clear_m, pair = c_info[peak]
                    sev = "error" if clear_m < -0.045 else "warning"
                    add_finding(
                        sev,
                        "attachment_self_clip",
                        s0,
                        s1,
                        peak,
                        [actor["id"]],
                        {"attachment": part["id"], "bone": pair[0], "body_segment": pair[1],
                         "clearance_mm": round(clear_m * 1000.0, 2)},
                        (f"{actor['id']} {part['id']} ({pair[0]}) clips {pair[1]} "
                         f"by {abs(clear_m) * 1000.0:.1f} mm at frame {peak + 1}."),
                        f"Adjust {actor['id']} {part['id']} side, offset_m, length_m, or radius_m.",
                    )

    # 3. Grounded foot skate check (ignores pure heel/toe pivots by taking min(boot, toe) XY speed).
    for actor in cast:
        sig = actor["signal"]
        tracks = actor["tracks"]
        if "left_on" not in tracks or "right_on" not in tracks:
            continue
        li, ri = tracks.index("left_on"), tracks.index("right_on")
        for side, col, boot_k, toe_k in (("L", li, "boot.L", "toe.L"), ("R", ri, "boot.R", "toe.R")):
            hits, scores, speeds = [], {}, {}
            for k in range(1, len(sample_indices)):
                f0, f1 = sample_indices[k - 1], sample_indices[k]
                dt = (f1 - f0) / FPS
                if dt <= 0 or f1 >= len(sig):
                    continue
                if sig[f0][col] and sig[f1][col]:
                    b0, b1 = actor["world"][f0][boot_k], actor["world"][f1][boot_k]
                    t0, t1 = actor["world"][f0][toe_k], actor["world"][f1][toe_k]
                    v_boot = math.hypot(b1[0] - b0[0], b1[1] - b0[1]) / dt
                    v_toe = math.hypot(t1[0] - t0[0], t1[1] - t0[1]) / dt
                    v_min = min(v_boot, v_toe)
                    if v_min > 0.55:
                        hits.append(f1)
                        scores[f1] = v_min
                        speeds[f1] = v_min
            for s0, s1, peak, _ in _group_spans(hits, scores, max_gap=max(2, every * 2), min_len=3):
                v = speeds[peak]
                add_finding(
                    "warning",
                    "foot_skate",
                    s0,
                    s1,
                    peak,
                    [actor["id"]],
                    {"foot": side, "min_slide_speed_m_s": round(v, 3)},
                    (f"{actor['id']} {side} foot slides horizontally at {v:.2f} m/s "
                     f"while grounded around frame {peak + 1}."),
                    f"Check {actor['id']} profile.leg, edit.bounce, or source VMD foot IK around frame {peak + 1}.",
                )

    # 4. Pose discontinuity check (unexpected frame-to-frame teleportation).
    for actor in cast:
        hits, scores, info = [], {}, {}
        for k in range(1, len(sample_indices)):
            f0, f1 = sample_indices[k - 1], sample_indices[k]
            step = f1 - f0
            if step <= 0:
                continue
            p0, p1 = actor["world"][f0], actor["world"][f1]
            pelvis_step = _norm(_sub(p1["pelvis"], p0["pelvis"])) / step
            max_ext = 0.0
            max_joint = "pelvis"
            for jname in ("head", "palm.L", "palm.R", "boot.L", "boot.R"):
                d = _norm(_sub(p1[jname], p0[jname])) / step
                if d > max_ext:
                    max_ext = d
                    max_joint = jname
            if pelvis_step > 0.32 or max_ext > 0.65:
                hits.append(f1)
                score = max(pelvis_step * 2.0, max_ext)
                scores[f1] = score
                info[f1] = (pelvis_step, max_joint, max_ext)
        for s0, s1, peak, _ in _group_spans(hits, scores, max_gap=max(2, every * 2)):
            p_step, jname, ext_step = info[peak]
            add_finding(
                "warning",
                "pose_discontinuity",
                s0,
                s1,
                peak,
                [actor["id"]],
                {"pelvis_step_m": round(p_step, 4), "worst_joint": jname, "worst_step_m": round(ext_step, 4)},
                (f"{actor['id']} has an abrupt jump ({jname}: {ext_step:.3f} m/frame) "
                 f"at frame {peak + 1}."),
                f"Inspect source VMD keys or rate/source_offset for {actor['id']} near frame {peak + 1}.",
            )

    # 5. Live Blender camera-framing check (when camera_frames telemetry is provided).
    if camera_frames:
        for actor in cast:
            aid = actor["id"]
            head_hits, head_scores, head_info = [], {}, {}
            body_hits, body_scores, body_info = [], {}, {}
            for fi in sample_indices:
                cam = camera_frames.get(fi)
                if not cam or aid not in cam.get("actors", {}):
                    continue
                ndc = cam["actors"][aid]
                if ndc["primary_outside"]:
                    head_hits.append(fi)
                    head_scores[fi] = max(ndc["max_overshoot"], 0.01)
                    head_info[fi] = ndc
                elif ndc["body_outside"]:
                    body_hits.append(fi)
                    body_scores[fi] = max(ndc["max_overshoot"], 0.01)
                    body_info[fi] = ndc

            for s0, s1, peak, _ in _group_spans(head_hits, head_scores, max_gap=max(4, every * 2)):
                ndc = head_info[peak]
                add_finding(
                    "error",
                    "camera_framing",
                    s0,
                    s1,
                    peak,
                    [aid],
                    {"outside_landmarks": ndc["primary_outside"], "ndc_bbox": ndc["bbox"]},
                    (f"{aid} head/face leaves camera view ({', '.join(ndc['primary_outside'])}) "
                     f"around frame {peak + 1}."),
                    f"Widen framing, omit camera for full-body mode, or adjust {aid} placement (x/y) around frame {peak + 1}.",
                )
            for s0, s1, peak, _ in _group_spans(body_hits, body_scores, max_gap=max(4, every * 2), min_len=2):
                ndc = body_info[peak]
                add_finding(
                    "warning",
                    "camera_framing",
                    s0,
                    s1,
                    peak,
                    [aid],
                    {"outside_landmarks": ndc["body_outside"], "ndc_bbox": ndc["bbox"]},
                    (f"{aid} extremities or attachments clip camera edge ({', '.join(ndc['body_outside'][:4])}) "
                     f"around frame {peak + 1}."),
                    f"Check framing or widen camera / adjust {aid} placement near frame {peak + 1}.",
                )

    # Sort deterministically by severity (error first), then frame, then kind.
    order = {"error": 0, "warning": 1}
    findings.sort(key=lambda f: (order.get(f["severity"], 9), f["frame"], f["kind"], f["actors"]))

    # Attach sequential IDs and per-finding inspector snapshots.
    for idx, finding in enumerate(findings, 1):
        finding["id"] = f"F{idx:03d}"
        fi = finding["frame"] - 1
        finding["inspector"] = inspector_snapshot(cast, fi, camera_frames.get(fi) if camera_frames else None)

    unique_frames = sorted({f["frame"] for f in findings})
    counts = {
        "error": sum(1 for f in findings if f["severity"] == "error"),
        "warning": sum(1 for f in findings if f["severity"] == "warning"),
    }
    return {
        "version": 1,
        "frames": n_frames,
        "evaluated": len(sample_indices),
        "actors": [a["id"] for a in cast],
        "camera_checked": bool(camera_frames),
        "ok": counts["error"] == 0,
        "counts": counts,
        "finding_frames": unique_frames,
        "findings": findings,
    }
