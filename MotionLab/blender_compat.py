"""Compatibility helpers across Blender 4.4 LTS and Blender 5.x."""


def eevee_engine(scene):
    """Return the EEVEE render engine identifier supported by this Blender build."""
    items = scene.render.bl_rna.properties["engine"].enum_items
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if name in items:
            return name
    raise RuntimeError(f"No EEVEE render engine found in {list(items.keys())}")


def new_fcurve(action, path, index, group):
    """Create an F-Curve on either Blender 4.x legacy actions or Blender 5.x layered actions."""
    if hasattr(action, "fcurves"):
        return action.fcurves.new(path, index=index, action_group=group)
    if not action.slots:
        raise ValueError(f"Action {action.name!r} has no slot for Blender 5.x channelbag")
    slot = action.slots[0]
    layer = action.layers[0] if action.layers else action.layers.new("Layer")
    strip = layer.strips[0] if layer.strips else layer.strips.new(type="KEYFRAME")
    bag = strip.channelbag(slot, ensure=True)
    return bag.fcurves.new(path, index=index, group_name=group)


def set_video_output(scene):
    """Configure FFmpeg video output on both Blender 4.x and Blender 5.x."""
    settings = scene.render.image_settings
    if hasattr(settings, "media_type"):
        settings.media_type = "VIDEO"
    else:
        settings.file_format = "FFMPEG"


def ensure_nodes(datablock):
    """Enable node trees without triggering Blender 5.x deprecation warnings."""
    if getattr(datablock, "node_tree", None) is None:
        datablock.use_nodes = True
    return datablock.node_tree


def sequence_strips(seq):
    """Return the sequence editor strip collection across Blender versions."""
    return seq.strips if hasattr(seq, "strips") else seq.sequences
