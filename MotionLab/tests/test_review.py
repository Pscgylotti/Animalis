"""Unit tests for deterministic check-review diagnostics and CLI integration."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import review_core

DUO_REPORT = ROOT.parent / "Duo" / "analysis"
EX_REPORT = ROOT / "example" / "analysis"


def cli(*args, check=True):
    return subprocess.run(
        [sys.executable, str(ROOT / "motion.py"), *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=check,
    )


def _make_actor_files(folder: Path, actor_id: str, x=0.0, y=0.0, yaw=0.0, n=6,
                      shift_x_per_frame=0.0, tail_z=0.5, tail_near_leg=False):
    folder.mkdir(parents=True, exist_ok=True)
    keys = [
        "pelvis", "spine", "neck", "head", "crown",
        "upper.L", "lower.L", "palm.L", "tip.L",
        "upper.R", "lower.R", "palm.R", "tip.R",
        "thigh.L", "shin.L", "boot.L", "toe.L",
        "thigh.R", "shin.R", "boot.R", "toe.R", "nose",
    ]
    base = {
        "pelvis": (0.0, 0.0, 0.90),
        "spine": (0.0, 0.0, 1.10),
        "neck": (0.0, 0.0, 1.32),
        "head": (0.0, 0.0, 1.45),
        "crown": (0.0, 0.0, 1.62),
        "nose": (0.0, -0.10, 1.45),
        "upper.L": (0.16, 0.0, 1.28),
        "lower.L": (0.30, 0.0, 1.05),
        "palm.L": (0.40, 0.0, 0.85),
        "tip.L": (0.45, 0.0, 0.78),
        "upper.R": (-0.16, 0.0, 1.28),
        "lower.R": (-0.30, 0.0, 1.05),
        "palm.R": (-0.40, 0.0, 0.85),
        "tip.R": (-0.45, 0.0, 0.78),
        "thigh.L": (0.09, 0.0, 0.86),
        "shin.L": (0.09, 0.0, 0.45),
        "boot.L": (0.09, 0.0, 0.08),
        "toe.L": (0.09, -0.14, 0.01),
        "thigh.R": (-0.09, 0.0, 0.86),
        "shin.R": (-0.09, 0.0, 0.45),
        "boot.R": (-0.09, 0.0, 0.08),
        "toe.R": (-0.09, -0.14, 0.01),
    }
    xyz_mm = []
    signal = []
    tail_endpoints = []
    for f in range(n):
        dx = shift_x_per_frame * f
        row = []
        for k in keys:
            px, py, pz = base[k]
            row.extend([round((px + dx) * 1000), round(py * 1000), round(pz * 1000)])
        xyz_mm.append(row)
        signal.append([5, 5, 1, 1, 0, 400, 0, 0, 0, 0, 0, 0])
        if tail_near_leg:
            # Root bone starts at pelvis; second bone passes straight through left thigh/shin.
            ep = [
                0, 60, 880, 90, 0, 750,
                90, 0, 750, 90, 0, 450,
            ]
        else:
            ep = [
                0, 60, round(max(tail_z, 0.0) * 1000 + 200), 0, 260, round(tail_z * 1000),
                0, 260, round(tail_z * 1000), 0, 460, round(tail_z * 1000),
            ]
        tail_endpoints.append(ep)

    study = {
        "keys": keys,
        "parents": [-1] * len(keys),
        "tracks": [
            "left_mm", "right_mm", "left_on", "right_on", "speed_cms",
            "spread_mm", "turn_deg_s", "blink", "mouth", "yaw", "left_high", "right_high",
        ],
        "attachments": [
            {
                "id": "Tail",
                "type": "tail",
                "bones": ["ATT.Tail.01", "ATT.Tail.02"],
                "endpoints_mm": tail_endpoints,
            }
        ],
        "signal": signal,
        "finger_curl": [[0] * 10 for _ in range(n)],
        "xyz_mm": xyz_mm,
    }
    motion = {
        "frames": n,
        "events": [{"type": "open", "label": "展开双臂", "first": 1, "last": n, "peak": 1}],
        "shots": [{"id": 1, "first": 1, "last": n, "peak": 1}],
        "qa": {"finite": True},
    }
    (folder / "study.json").write_text(json.dumps(study), encoding="utf8")
    (folder / "motion.json").write_text(json.dumps(motion), encoding="utf8")
    return {
        "id": actor_id,
        "model": "sola",
        "x": x,
        "y": y,
        "yaw": yaw,
        "attachments": [
            {
                "id": "Tail",
                "type": "tail",
                "pattern": "fox",
                "radius_m": 0.12,
                "bones": ["ATT.Tail.01", "ATT.Tail.02"],
            }
        ],
    }


class ReviewCoreTests(unittest.TestCase):
    def test_segment_distance_geometry(self):
        # Skew segments 1 m apart in Z
        d = review_core.segment_distance((0, 0, 0), (1, 0, 0), (0.5, -1, 1), (0.5, 1, 1))
        self.assertAlmostEqual(d, 1.0, places=6)
        # Intersecting segments
        self.assertAlmostEqual(
            review_core.segment_distance((-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0)),
            0.0,
            places=6,
        )
        # Degenerate zero-length segment
        self.assertAlmostEqual(
            review_core.segment_distance((0, 0, 0), (0, 0, 0), (3, 4, 0), (3, 4, 0)),
            5.0,
            places=6,
        )

    def test_synthetic_collision_ground_clip_self_clip_and_skate(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # Two overlapping actors, one with tail below floor, one with tail clipping leg + sliding feet.
            a1 = _make_actor_files(root, "Alpha", x=0.0, tail_z=-0.05)
            a1["report"] = "."
            a2 = _make_actor_files(root / "actors" / "02", "Beta", x=0.10, shift_x_per_frame=0.04, tail_near_leg=True)
            a2["report"] = "actors/02"
            (root / "actors.json").write_text(
                json.dumps({"version": 1, "primary": "Alpha", "frames": 6, "actors": [a1, a2]}),
                encoding="utf8",
            )
            res = review_core.analyze_report(root)
            kinds = {f["kind"] for f in res["findings"]}
            self.assertFalse(res["ok"])
            self.assertIn("actor_collision", kinds)
            self.assertIn("attachment_ground_clip", kinds)
            self.assertIn("attachment_self_clip", kinds)
            self.assertIn("foot_skate", kinds)
            # Every finding has sequential id + inspector telemetry + suggested_fix
            for f in res["findings"]:
                self.assertTrue(f["id"].startswith("F"))
                self.assertIn("inspector", f)
                self.assertEqual(f["inspector"]["frame"], f["frame"])
                self.assertTrue(f["suggested_fix"])

    def test_camera_framing_telemetry_attached(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a1 = _make_actor_files(root, "Solo", x=0.0, tail_z=0.5)
            a1["report"] = "."
            (root / "actors.json").write_text(
                json.dumps({"version": 1, "primary": "Solo", "frames": 6, "actors": [a1]}),
                encoding="utf8",
            )
            cam_frames = {
                fi: {
                    "camera": {"name": "Cam", "type": "PERSP", "location_m": [0, -3, 1.2], "lens_mm": 50.0, "ortho_scale": None},
                    "actors": {
                        "Solo": {
                            "bbox": [0.2, 0.8, 0.1, 1.15] if fi == 2 else [0.2, 0.8, 0.1, 0.9],
                            "primary_outside": ["head"] if fi == 2 else [],
                            "body_outside": [],
                            "max_overshoot": 0.15 if fi == 2 else 0.0,
                        }
                    },
                }
                for fi in range(6)
            }
            res = review_core.analyze_report(root, camera_frames=cam_frames)
            self.assertFalse(res["ok"])
            self.assertEqual(res["counts"]["error"], 1)
            self.assertEqual(res["finding_frames"], [3])
            self.assertEqual(res["findings"][0]["inspector"]["camera"]["name"], "Cam")

    def test_cli_analysis_only_on_bundled_reports(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "duo-review"
            r = cli("check-review", "--report", DUO_REPORT, "--out", out)
            payload = json.loads(r.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["actors"], ["Kuri", "Sola"])
            self.assertTrue((out / "check-review.json").is_file())

            out_ex = Path(td) / "ex-review"
            r2 = cli("check-review", "--report", EX_REPORT, "--out", out_ex, "--every", 20)
            payload2 = json.loads(r2.stdout)
            self.assertEqual(payload2["actors"], ["Sola"])
            self.assertTrue((out_ex / "check-review.json").is_file())


if __name__ == "__main__":
    unittest.main()
