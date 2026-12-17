"""Blender-side tools for attachment authors. Work in armature-local metres."""
import bpy
from solver import Z


def host_transforms(scene, arm, parent):
    """Return posed-to-rest deltas, one per frame of the host Action."""
    if not arm.animation_data or not arm.animation_data.action:
        raise ValueError("Bake the host first")
    inv = arm.data.bones[parent].matrix_local.inverted()
    deltas = []
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        deltas.append(arm.pose.bones[parent].matrix @ inv)
    scene.frame_set(scene.frame_start)
    return deltas


def add_bones(arm, name, definitions):
    """Definitions are (key, parent, head, tip, connected) in parent-first order."""
    keys = [d[0] for d in definitions]
    if len(set(keys)) != len(keys) or any(key in arm.data.bones for key in keys):
        raise ValueError(f"Duplicate bone for attachment {name}")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bones = arm.data.edit_bones
        for key, parent, head, tip, connected in definitions:
            bone = bones.new(key)
            bone.parent = bones[parent]
            bone.head = head
            bone.tail = tip
            bone.align_roll(Z)
            bone.use_connect = connected
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
        arm.select_set(False)
    collection = arm.data.collections.new("Accessory / " + name)
    for key in keys:
        collection.assign(arm.data.bones[key])
