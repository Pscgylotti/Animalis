"""Pack an animated MotionLab GLB and its recipe in a self-contained WebGL 2 player."""
import base64
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def make(file, output, report, frame=1):
    if output.suffix.lower() != ".html" or file.suffix.lower() != ".glb":
        raise ValueError("Use an animated GLB and an .html destination")
    if output.exists():
        raise FileExistsError(output)
    meta = json.loads((report/"actors.json").read_text(encoding="utf8"))
    recipe = json.loads((report/"source_project.json").read_text(encoding="utf8"))
    if not 1 <= frame <= meta["frames"]:
        raise ValueError("Frame outside the motion")
    raw = file.read_bytes()
    if len(raw) < 28:
        raise ValueError("Expected a complete GLB")
    magic, version, total, length, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, total, kind) != (b"glTF", 2, len(raw), b"JSON") or length > total-28:
        raise ValueError("Invalid GLB header")
    doc = json.loads(raw[20:20+length])
    size, typ = struct.unpack_from("<I4s", raw, 20+length)
    if size+length+28 != total or typ != b"BIN\0":
        raise ValueError("Expected one GLB binary chunk")
    if len(doc.get("animations", [])) != 1 or not doc.get("skins"):
        raise ValueError("Use an animated MotionLab GLB from glb without --rest")
    if any("byteStride" in v for v in doc["bufferViews"]) or any("sparse" in a for a in doc["accessors"]):
        raise ValueError("Viewer expects dense MotionLab buffers")
    # Each skeleton root points to the actor's armature node. Index by id
    # because Blender may reorder scene roots independently of the recipe.
    parents = {child: i for i, node in enumerate(doc["nodes"]) for child in node.get("children", [])}
    actors = []
    for skin in doc["skins"]:
        root = skin["joints"][0]
        seen = set()
        while root in parents:
            if root in seen:
                raise ValueError("Cyclic GLB hierarchy")
            seen.add(root)
            root = parents[root]
        extra = doc["nodes"][root].get("extras", {})
        row = next((a for a in meta["actors"] if a["id"] == extra.get("actor_id")), None)
        if not row or len(skin["joints"]) != row["joints"]:
            raise ValueError("Wrong actor or joint count. Check --report")
        index = len(actors)
        visible = {n.get("extras", {}).get("attachment") for n in doc["nodes"] if n.get("skin") == index}
        if (visible - {None}) != {p["id"] for p in row["attachments"]} or row["model"] != extra.get("model"):
            raise ValueError("GLB meshes do not match actor attachments in --report")
        if extra.get("solo_export"):
            row.update(x=0, y=0, yaw=0)
        actors.append(row)
    anim = doc["animations"][0]
    end = max(doc["accessors"][s["input"]]["max"][0] for s in anim["samplers"])
    if abs(end*30 - (meta["frames"]-1)) > .01:
        raise ValueError("Motion and report frame counts differ")
    if any(s.get("interpolation", "LINEAR") not in ("STEP","LINEAR") for s in anim["samplers"]):
        raise ValueError("Unsupported interpolation")
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            if "indices" not in prim or not {"POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"} <= set(prim["attributes"]):
                raise ValueError("Expected indexed MotionLab skin primitives")
    data = dict(actors=actors, recipe=recipe, frames=meta["frames"], frame=frame,
                doc=doc, binary=base64.b64encode(raw[28+length:]).decode("ascii"))
    js = (ROOT/"player.js").read_text(encoding="utf8")
    template = (ROOT/"viewer.html").read_text(encoding="utf8")
    content = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    page = template.replace("/* PLAYER */", js).replace("__PAYLOAD__", content)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as out:
        out.write(page)
    return {"viewer": str(output), "actors": [r["id"] for r in actors], "frames": meta["frames"]}
