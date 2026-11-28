import bpy
from . import timeline
from .drawing_animation import get_local_time
from .transform_animation import ease
from ..utils import fcurves


# Import Quill layer opacity, including inherited and animated opacity.
# Opacity keys are evaluated in their parent's timeline. Blender doesn't inherit
# object or Grease Pencil layer opacity from its parents, so the combined opacity
# is applied directly to the objects/data blocks that render each supported layer.


def evaluate_scalar(keys, time):
    """Evaluate Quill opacity keys at a local time, expressed in Quill ticks."""
    if time <= keys[0].time:
        return float(keys[0].value)

    for i in range(len(keys) - 1):
        a = keys[i]
        b = keys[i + 1]
        if a.time <= time < b.time:
            u = (time - a.time) / (b.time - a.time)
            u = ease(a.interpolation, u)
            return float(a.value) + (float(b.value) - float(a.value)) * u

    return float(keys[-1].value)


def set_target_opacity(struct, prop, index, value):
    """Set a scalar RNA property or a component of an RNA array property."""
    
    # This function accommodates for the two types of opacity targets:
    # - obj.color[3] = value
    # - gpencil_layer.opacity = value
    
    if index < 0:
        setattr(struct, prop, value)
    else:
        getattr(struct, prop)[index] = value


def setup(layer, targets, enabled=True):
    """Apply the effective Quill opacity to Blender rendering targets.

    `targets` is a list of (RNA struct, property name, array index, owner ID).
    A negative index denotes a scalar property. The owner ID supplies the
    animation action (e.g. an object or a Grease Pencil datablock).

    Returns True if the sampled layer is ever partially transparent. This is
    useful for selecting a material in a later, separate import feature.
    """
    if not enabled or not targets:
        return False

    # Evaluate from the root down, including all inherited opacity values.
    lineage = []
    current_layer = layer
    while current_layer is not None:
        lineage.append(current_layer)
        current_layer = current_layer.parent
    lineage.reverse()

    # With no opacity keys, the value is constant; avoid creating an action.
    if not any(node.animation.keys.opacity for node in lineage):
        value = 1.0
        for node in lineage:
            value *= float(node.opacity)
        if value < 1.0:
            for struct, prop, index, _owner in targets:
                set_target_opacity(struct, prop, index, value)
        return value < 1.0

    scene = bpy.context.scene
    import_start, import_end = timeline.get_import_frame_range(scene)
    ticks_per_frame = int(12600 / scene.render.fps)

    # Every opacity key lives in its parent's timeline, so resolve ancestor
    # clips, offsets and loops before evaluating it. If a parent is invisible,
    # hold the previous sample, as in the transform animation baking path.
    samples = []
    current_value = None
    for frame in range(import_start, import_end + 1):
        global_time = frame * ticks_per_frame
        value = 1.0
        visible = True

        for i, node in enumerate(lineage):
            keys = node.animation.keys.opacity
            if not keys:
                value *= float(node.opacity)
                continue

            ancestors = list(reversed(lineage[:i]))
            level_visible, local_time = get_local_time(
                ancestors, global_time, ticks_per_frame)
            visible = visible and level_visible
            value *= evaluate_scalar(keys, local_time)

        if visible or current_value is None:
            current_value = value
        samples.append((frame, current_value))

    # Collapse flat sections without losing the frames immediately before and
    # after a change. Linear interpolation cannot introduce Bezier overshoot.
    last = len(samples) - 1
    for i, (frame, value) in enumerate(samples):
        if 0 < i < last:
            previous = samples[i - 1][1]
            following = samples[i + 1][1]
            if abs(previous - value) < 1e-5 and abs(value - following) < 1e-5:
                continue

        for struct, prop, index, _owner in targets:
            set_target_opacity(struct, prop, index, value)
            struct.keyframe_insert(data_path=prop, index=index, frame=frame)

    # Change only the F-curves for our targets, not other opacity/color curves
    # that might already exist in the same action. RNA paths for GP layers are
    # nested (e.g. layers["Paint"].opacity), unlike object.color.
    paths_by_owner = {}
    for struct, prop, index, owner in targets:
        path = struct.path_from_id(prop)
        paths_by_owner.setdefault(owner, set()).add((path, max(0, index)))

    for owner, paths in paths_by_owner.items():
        for fcurve in fcurves.get_fcurves(owner):
            if (fcurve.data_path, fcurve.array_index) in paths:
                for key in fcurve.keyframe_points:
                    key.interpolation = 'LINEAR'

    scene.frame_set(import_start)
    return any(value < 1.0 - 1e-5 for _frame, value in samples)
