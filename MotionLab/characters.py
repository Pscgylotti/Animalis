"""Trusted Blender factories. A project selects ids and never imports arbitrary code."""
from contextlib import contextmanager
from math import radians
import art
import bake
import cast_config
import dancer
import ears
import kuri
import tail
import skin_asset
from palettes import KURI


@contextmanager
def palette(overrides=None):
    # Keep created materials on meshes, but isolate the name->material cache.
    old, cache = dict(art.PAL), dict(art.MATS)
    art.MATS.clear()
    try:
        art.PAL.update(overrides or {})
        yield
    finally:
        art.PAL.clear()
        art.PAL.update(old)
        art.MATS.clear()
        art.MATS.update(cache)


def make_sola(rig, arm, col, actor, base):
    crest = not any(p["type"] == "ears" for p in actor["attachments"])
    dancer.make(rig, arm, col, actor["profile"]["headset"], crest=crest)


def make_kuri(rig, arm, col, actor, base):
    native = not any(p["type"] == "ears" for p in actor["attachments"])
    kuri.make(rig, arm, col, with_ears=native)


MODELS = {"glb": (skin_asset.make, {}), "sola": (make_sola, {}), "kuri": (make_kuri, KURI)}
PARTS = {"tail": tail.install, "ears": ears.install}
assert set(MODELS) == set(cast_config.MODELS) and set(PARTS) == set(cast_config.PARTS)


def body(rig, col, actor, base):
    key, model = actor["id"], actor["model"]
    factory, colours = MODELS[model]
    edits = set(actor["edit"].get("rotation_deg", {})) - set(rig.head)
    if edits:
        raise ValueError(f"{key} unknown rig joints {sorted(edits)}")
    arm = bake.armature(rig, col, key)
    arm["actor_id"] = key
    arm["model"] = model
    arm["ml_leg"] = rig.leg
    arm["ml_arm"] = rig.arm
    arm["body_joint_count"] = len(arm.data.bones)
    arm.location = (actor["x"], actor["y"], 0)
    arm.rotation_euler.z = radians(actor["yaw"])
    with palette(colours):
        for name, values in actor["profile"].get("palette", {}).items():
            art.PAL[name] = tuple(v.removeprefix("#") for v in values)
        factory(rig, arm, col, actor, base)
    return arm


def attach(scene, arm, col, actor):
    parts = []
    for spec in actor["attachments"]:
        before = set(arm.data.bones.keys())
        with palette():
            mesh = PARTS[spec["type"]](scene, arm, col, spec)
        joints = [b.name for b in arm.data.bones if b.name not in before]
        if not joints or mesh.parent != arm or not before.issubset(arm.data.bones.keys()):
            raise ValueError(f"{spec['id']} must add rig joints and return a child mesh")
        mesh["attachment"] = spec["id"]
        mesh["attachment_type"] = spec["type"]
        mesh["parent_bone"] = spec["parent"]
        parts.append({**spec, "mesh": mesh.name, "bones": joints})
    return parts
