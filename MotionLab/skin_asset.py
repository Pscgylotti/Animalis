"""Use a compatible GLB as a replaceable, pre-skinned MotionLab body."""
import math
import re
import bpy
import art


def _match(src, dst):
    # The mesh deforms by posed @ inverse(bind). Joint axes can differ because
    # the mesh is rebound to a fresh rig. Rest pivots and parents must agree.
    for joint in dst.data.bones:
        bone = src.data.bones.get(joint.name)
        if not bone:
            raise ValueError(f"GLB lacks MotionLab joint {joint.name}")
        if (bone.parent.name if bone.parent else None) != (joint.parent.name if joint.parent else None):
            raise ValueError(f"Parent mismatch on GLB joint {joint.name}")
        err = (joint.head_local - bone.head_local).length
        if not math.isfinite(err) or err > .001:
            raise ValueError(f"GLB rest pivot {joint.name} differs by {err*1000:.2f} mm. Check leg and arm lengths")


def _materials(mesh, src, name):
    # Our exports carry optional swatches and ink widths, allowing restoration
    # of the original Blender shaders after a portable, flat-colour round trip.
    for i, mat in enumerate(mesh.materials):
        if not mat:
            continue
        colours = mat.get("ml_colors")
        if isinstance(colours, str) and re.fullmatch(r"[0-9a-fA-F]{6}(,[0-9a-fA-F]{6})?", colours):
            key = "skin." + colours
            art.PAL[key] = tuple(colours.split(","))
            mesh.materials[i] = art.material(key)
        elif mat.use_nodes:
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                colour = bsdf.inputs["Base Color"]
                if not colour.is_linked:
                    mat.diffuse_color = colour.default_value
                else:
                    # Retain a linked colour texture in the editable Blender file.
                    emit = mat.node_tree.nodes.new("ShaderNodeEmission")
                    output = next(n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
                    mat.node_tree.links.new(colour.links[0].from_socket, emit.inputs[0])
                    mat.node_tree.links.new(emit.outputs[0], output.inputs["Surface"])
                    continue
            rgb = mat.diffuse_color[:3]
            key = "".join(f"{round(255*min(1,max(0,1.055*v**(1/2.4)-.055))):02x}" for v in rgb)
            mesh.materials[i] = art.material(key)
    width = src.get("ml_ink", 0)
    if isinstance(width, (int, float)) and 0 < width <= .1:
        src["ml_ink"] = width
        mod = src.modifiers.new("Ink · " + name, "SOLIDIFY")
        mod.thickness = width*art.SCALE
        mod.offset = 1
        mod.use_flip_normals = True
        mod.use_rim = False
        mod.material_offset = len(mesh.materials)
        mesh.materials.append(art.material("line"))


def _rebind(source, target, col, transform):
    names = [g.name for g in source.vertex_groups]
    allowed = set(target.data.bones.keys())
    used = set()
    for v in source.data.vertices:
        weights = [g for g in v.groups if g.weight > 1e-6]
        used.update(names[g.group] for g in weights)
        if not weights or abs(sum(g.weight for g in weights)-1) > .001:
            raise ValueError(f"{source.name} has unnormalised weights at vertex {v.index}")
    if used - allowed:
        raise ValueError(f"{source.name} requires unmapped joints {sorted(used-allowed)}")
    if source.data.shape_keys:
        raise ValueError("Use a baked base mesh without morph targets for the GLB body")
    mesh = source.data.copy()
    mesh.transform(transform)
    mesh.update()
    ob = art.obj(source.name, mesh, col)
    # Vertex group indices are stored in the mesh. Recreate names in that exact order.
    for name in names:
        ob.vertex_groups.new(name=name)
    ob.parent = target
    mod = ob.modifiers.new("Deform", "ARMATURE")
    mod.object = target
    mod.use_deform_preserve_volume = True
    ob["ml_ink"] = source.get("ml_ink", 0.)
    _materials(mesh, ob, target["actor_id"])
    return ob


def make(rig, arm, col, actor, base):
    path = (base / actor["asset"]).resolve()
    window = bpy.context.window
    original = window.scene
    # Import into a temporary scene to keep the project's camera, animation
    # range and existing actors independent of the GLB's scene metadata.
    scratch = bpy.data.scenes.new("MotionLab model import")
    existing = set(bpy.data.objects)
    actions = set(bpy.data.actions)
    collections = set(bpy.data.collections)
    keep = set()
    try:
        window.scene = scratch
        status = bpy.ops.import_scene.gltf(filepath=str(path), bone_heuristic="BLENDER",
                                           disable_bone_shape=True, import_scene_extras=False)
        if "FINISHED" not in status:
            raise RuntimeError("Could not import GLB model")
        objects = set(scratch.objects) - existing
        hosts = [o for o in objects if o.type == "ARMATURE"]
        if len(hosts) != 1:
            raise ValueError("Model assets must have exactly one armature")
        host = hosts[0]
        _match(host, arm)
        for obj in sorted(objects, key=lambda o: o.name):
            if obj.type != "MESH" or obj.get("attachment"):
                continue
            if not any(m.type == "ARMATURE" and m.object == host for m in obj.modifiers):
                raise ValueError(f"Expected a skinned body mesh, found {obj.name}")
            transform = host.matrix_world.inverted() @ obj.matrix_world
            keep.add(_rebind(obj, arm, col, transform))
        if not keep:
            raise ValueError("No skinned body meshes in GLB")
        print(f"Bound {len(keep)} meshes from {path.name} to {arm.name}", flush=True)
    finally:
        window.scene = original
        for obj in set(bpy.data.objects) - existing - keep:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.scenes.remove(scratch)
        for collection in set(bpy.data.collections) - collections:
            bpy.data.collections.remove(collection)
        for action in set(bpy.data.actions) - actions:
            if action.users == 0:
                bpy.data.actions.remove(action)
