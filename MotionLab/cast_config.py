"""Resolve a project's character roster without starting Blender. Python 3.10+."""
from __future__ import annotations
from pathlib import Path
import copy
import hashlib
import json
import math
import re
import struct

from palettes import BASE, KURI
from vmd import Clip, sample_grid

SCHEMA = json.loads(Path(__file__).with_name("project.schema.json").read_text(encoding="utf8"))
DEFS = SCHEMA["$defs"]
MODELS = {
    "sola": {"name": "Sola", "profile": {"arm": 1, "leg": 1, "headset": True}},
    "glb": {"name": "Guest", "profile": {"arm": 1, "leg": 1, "headset": False},
            "requires": "asset, single skin with MotionLab rest joints and weights"},
    "kuri": {"name": "Kuri", "profile": {"arm": .88, "leg": .79, "headset": False}},
}
PARTS = tuple(s["$ref"].split("/")[-1] for s in SCHEMA["properties"]["attachments"]["items"]["oneOf"])
SOLO = ("asset", "model", "id", "profile", "edit", "mirror", "attachments")


def catalog():
    return {
        "rig": "MotionLab biped v1",
        "models": {name: {**info, "palette": [] if name == "glb" else sorted(BASE.keys() | (KURI.keys() if name == "kuri" else set()))}
                   for name, info in MODELS.items()},
        "attachments": {name: DEFS[name]["properties"] for name in PARTS},
        "schema": "project.schema.json",
        "examples": ["example/project.json", "example/duo.json", "example/swap.json"],
    }


def _check(value, spec, path):
    """Only the field rules used by project.schema.json. Cross-field rules follow in resolve()."""
    if "$ref" in spec:
        return _check(value, DEFS[spec["$ref"].split("/")[-1]], path)
    if "oneOf" in spec:
        kind = value.get("type") if isinstance(value, dict) else None
        if kind not in PARTS:
            raise ValueError(f"{path}.type must be one of {PARTS}")
        return _check(value, DEFS[kind], path)
    want = spec["type"]
    if want == "number":
        ok = type(value) in (int, float)
    else:
        ok = type(value) is {"boolean": bool, "integer": int, "object": dict,
                             "array": list, "string": str}[want]
    if not ok:
        raise ValueError(f"{path} expects {want}")
    if "enum" in spec and value not in spec["enum"]:
        raise ValueError(f"{path} must be one of {spec['enum']}")
    if want == "object":
        props = spec.get("properties", {})
        for key in spec.get("required", ()):
            if key not in value:
                raise ValueError(f"Missing {path}.{key}")
        for key, item in value.items():
            rule = props.get(key, spec.get("additionalProperties", False))
            if rule is False:
                raise ValueError(f"Unknown field {path}.{key}")
            _check(item, rule, f"{path}.{key}")
    elif want == "array":
        if not spec.get("minItems", 0) <= len(value) <= spec.get("maxItems", math.inf):
            raise ValueError(f"{path} has the wrong number of entries")
        for i, item in enumerate(value):
            _check(item, spec["items"], f"{path}[{i}]")
    elif want == "string":
        if len(value.strip()) < spec.get("minLength", 0) or ("pattern" in spec and not re.fullmatch(spec["pattern"], value)):
            raise ValueError(f"Invalid {path} value {value!r}")
    elif want in ("number", "integer"):
        lo, hi = spec.get("minimum", -math.inf), spec.get("maximum", math.inf)
        if not lo <= value <= hi or not math.isfinite(value):
            raise ValueError(f"{path} expects a finite value in {lo}..{hi}")


def skin_info(path):
    """Inspect single-file GLB metadata before handing this asset to Blender."""
    if path.suffix.lower() != ".glb":
        raise ValueError("Expected a self-contained .glb model")
    with path.open("rb") as stream:
        header = stream.read(20)
        if len(header) != 20:
            raise ValueError(f"Short GLB header in {path.name}")
        magic, version, total, length, kind = struct.unpack("<4sIII4s", header)
        if (magic, version, kind) != (b"glTF", 2, b"JSON") or total != path.stat().st_size or length > total-20:
            raise ValueError(f"Invalid GLB header in {path.name}")
        doc = json.loads(stream.read(length))
    if len(doc.get("skins", [])) != 1:
        raise ValueError("Expected one GLB skin. Export the selected character with glb --actor ID")
    if any("uri" in item for field in ("images", "buffers") for item in doc.get(field, [])):
        raise ValueError("Use a GLB with all resources inside its binary chunk")
    nodes = doc.get("nodes", [])
    joints = doc["skins"][0].get("joints", [])
    if any(type(i) is not int or not 0 <= i < len(nodes) for i in joints):
        raise ValueError("Malformed GLB joint list")
    required = {"root", "center", "pelvis", "chest", "head", "palm.L", "palm.R", "boot.L", "boot.R"}
    if len(joints) < 64 or not required.issubset({nodes[i].get("name") for i in joints}):
        raise ValueError("This GLB does not have the MotionLab biped joints. Use scan with a mapping for analysis")
    profiles = [n["extras"] for n in doc.get("nodes", []) if "ml_arm" in n.get("extras", {})]
    if len(profiles) != 1:
        return {}
    props = profiles[0]
    result = {"leg": props["ml_leg"], "arm": props["ml_arm"]}
    _check(result, DEFS["profile"], "asset.profile")
    return result


def resolve(cfg, base=None):
    _check(cfg, SCHEMA, "project")
    if "actors" in cfg and any(k in cfg for k in SOLO):
        raise ValueError("With actors[], put model, id, mirror, profile, edit and attachments on the individual actors")
    delivery = cfg.get("delivery", {})
    if delivery.get("width", 1920) * 9 != delivery.get("height", 1080) * 16:
        raise ValueError("Expected a 16:9 delivery size")
    items = cfg.get("actors", [{k: cfg[k] for k in SOLO if k in cfg}])
    result = []
    seen = set()
    for i, item in enumerate(items):
        model = item.get("model", "sola")
        info = MODELS[model]
        key = item.get("id", info["name"])
        if key.casefold() in seen:
            raise ValueError(f"Duplicate actor id {key}")
        seen.add(key.casefold())
        profile = {**info["profile"], **item.get("profile", {})}
        if model == "glb":
            if not item.get("asset"):
                raise ValueError(f"{key} requires asset pointing to a rigged GLB")
            if profile.get("headset") or profile.get("palette"):
                raise ValueError(f"{key} uses the appearance stored in its GLB")
            if base is not None:
                for k, value in skin_info((base / item["asset"]).resolve()).items():
                    if k in item.get("profile", {}) and abs(value-profile[k]) > 1e-5:
                        raise ValueError(f"{key} profile.{k} must match GLB rest rig ({value:.5f})")
                    profile[k] = value
        elif "asset" in item:
            raise ValueError(f"{key} asset is only valid for model glb")
        unknown = set(profile.get("palette", {})) - set(BASE) - (set(KURI) if model == "kuri" else set())
        if unknown:
            raise ValueError(f"{key} unknown palette keys {sorted(unknown)}")
        if model == "kuri" and profile["headset"]:
            raise ValueError("Kuri uses a different head shape. Remove profile.headset or set it to false")
        parts = []
        names = set()
        for value in item.get("attachments", []):
            kind = value["type"]
            defaults = {k: copy.deepcopy(s["default"]) for k, s in DEFS[kind]["properties"].items() if "default" in s}
            part = {**defaults, **value}
            if part["id"].casefold() in names:
                raise ValueError(f"{key} duplicate attachment id {part['id']}")
            names.add(part["id"].casefold())
            parts.append(part)
        offset = item.get("source_offset", 0)
        if cfg.get("in", 0) + offset < 0:
            raise ValueError(f"{key} source_offset precedes frame 0")
        result.append(dict(id=key, model=model, profile=profile, attachments=parts,
                           x=item.get("x", round(1.96 * (i - (len(items)-1)/2), 5)),
                           y=item.get("y", 0), yaw=item.get("yaw", 0),
                           mirror=item.get("mirror", False), edit=item.get("edit", {}),
                           motion=item.get("motion", cfg["motion"]), source_offset=offset))
        if model == "glb":
            result[-1]["asset"] = item["asset"]
    return result


def select(items, key=None):
    if key is None:
        return items[0]
    for item in items:
        if item["id"].casefold() == key.casefold():
            return item
    raise ValueError(f"Unknown actor {key!r}. Available ids {[i['id'] for i in items]}")


def reports(folder):
    """Legacy reports predate actors.json and contain just one subject."""
    index = folder / "actors.json"
    if not index.exists():
        return [{"id": "Sola", "object": "Sola | motion", "report": ".", "attachments": []}]
    rows = json.loads(index.read_text(encoding="utf8"))["actors"]
    for row in rows:
        _check(row["id"], SCHEMA["properties"]["id"], "actor id")
        if not (folder / row["report"]).resolve().is_relative_to(folder.resolve()):
            raise ValueError("Actor report must be inside the analysis folder")
    return rows


def report_path(folder, key=None):
    return folder / select(reports(folder), key)["report"]


def uses_example(path, cfg, actors):
    if cfg.get("example_credit"):
        return True
    # Keep the attribution when a cut or an exported recipe moves the example.
    for source in {path.parent / item["motion"] for item in actors}:
        if source.stat().st_size == 1601247 and hashlib.sha256(source.read_bytes()).hexdigest() == (
            "9cf9264ccbefcc2c4c10175bbc66270b1de2a392a08d11bd0b3d233b6b737cbf"
        ):
            return True
    return False


def read_body(path):
    clip = Clip(path)
    if not any(b in clip.bones for b in ("左腕", "右腕", "センター", "上半身")):
        raise ValueError(f"No standard MMD body tracks in {path.name}")
    return clip


def validate(path):
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    actors = resolve(cfg, path.parent)
    sources = {}
    for item in [cfg, *actors]:
        source = (path.parent / item["motion"]).resolve()
        if source not in sources:
            sources[source] = read_body(source).last
    frames, rate = sample_grid(cfg, sources[(path.parent / cfg["motion"]).resolve()])
    if cfg.get("camera"):
        cam = Clip(path.parent / cfg["camera"])
        if not cam.camera or cam.ortho:
            raise ValueError("Expected a perspective camera track")
    return {"ok": True, "frames": len(frames), "fps": 30, "rate": rate, "actors": actors,
            "stage": cfg.get("stage", "studio" if len(actors) > 1 else "island"),
            "audio_available": bool(cfg.get("audio") and (path.parent / cfg["audio"]).is_file())}
