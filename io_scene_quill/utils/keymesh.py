import bpy
import random
from .fcurves import get_fcurve, ensure_channelbag


# Helper functions for Keymesh objects.
# These only rely on the data structures used by Keymesh and not on its operators.


def new_object_id() -> int:
    """
    Returns random unused number between 1-1000 to be used as Keymesh ID.
    """
    id = random.randint(1, 1000)
    used_ids = {o.keymesh.get("ID") for o in bpy.data.objects if o.keymesh.get("ID") is not None}
    while id in used_ids:
        id = random.randint(1, 1000)

    return id


def keymesh_init(obj):
    """
    Turns `obj` into a Keymesh object.
    """
    if not hasattr(obj, "keymesh"):
        return

    obj.keymesh.active = True
    obj.keymesh["ID"] = new_object_id()
    obj.keymesh.animated = True
    obj.keymesh["Keymesh Data"] = -1
    obj.keymesh.property_overridable_library_set('["Keymesh Data"]', True)


def keymesh_import(parent_obj, drawing_objs):
    """
    Inserts Keymesh blocks for each object in `drawing_objs` and delete the original objects afterwards.
    """
    index = 0
    for obj in drawing_objs:
        # Keymesh properties.
        block = obj.data
        block.keymesh["ID"] = parent_obj.keymesh["ID"]
        block.keymesh["Data"] = index
        block.use_fake_user = True

        # Assign the block to the parent object.
        block_registry = parent_obj.keymesh.blocks.add()
        block_registry.block = block
        block_registry.name = obj.name

        index += 1

    # Delete the individual drawing objects since their data is now in Keymesh blocks.
    for obj in drawing_objs:
        bpy.data.objects.remove(obj)


def keymesh_get_blank(parent_obj):
    """
    Get the index of the blank block, create it if it doesn't exist.
    """

    # Check if the blank block has already been added.
    # It can only be added at the end.
    if len(parent_obj.keymesh.blocks) > 0:
        last_block_registry = parent_obj.keymesh.blocks[-1]
        last_block = last_block_registry.block
        if last_block.quill.drawing_index == -1:
            return len(parent_obj.keymesh.blocks) - 1

    index = len(parent_obj.keymesh.blocks)

    # Create a new mesh object to hold the blank block.
    mesh = bpy.data.meshes.new(name=f"{parent_obj.name}_blank")
    blank_obj = bpy.data.objects.new(mesh.name, mesh)

    # Quill properties.
    blank_obj.quill.active = True
    blank_obj.data.quill.scene_path = parent_obj.quill.scene_path
    blank_obj.data.quill.layer_path = parent_obj.quill.layer_path
    blank_obj.data.quill.drawing_index = -1

    # Keymesh properties.
    block = blank_obj.data
    block.keymesh["ID"] = parent_obj.keymesh["ID"]
    block.keymesh["Data"] = index
    block.use_fake_user = True

    # Assign the block to the parent object.
    block_registry = parent_obj.keymesh.blocks.add()
    block_registry.block = block
    block_registry.name = blank_obj.name

    # Delete the temporary object since its data is now in Keymesh blocks.
    bpy.data.objects.remove(blank_obj)

    return index


def keymesh_keyframe(parent_obj, frame, index):
    """
    Adds a keyframe to show the drawing at `index`.
    """
    # This implements the same logic as the insert_keymesh_keyframe function
    # of the Keymesh add-on.

    # Select the block corresponding to the drawing we want to show.
    # Since we are still in the setup phase we know the block index matches the drawing index.
    # After that drawings can be rearranged in the frame picker.
    parent_obj.keymesh["Keymesh Data"] = int(index)

    # Insert the keyframe.
    data_path = 'keymesh["Keymesh Data"]'
    parent_obj.keyframe_insert(data_path=data_path, frame=frame)

    # Set to constant Interpolation
    # Note: this is necessary for frame-holds so
    # the block doesn't change in the middle of the interval between keyframes.
    fcurve = get_fcurve(parent_obj, data_path)
    if fcurve:
        for kf in fcurve.keyframe_points:
            kf.interpolation = 'CONSTANT'


def keymesh_get_frame_sequence(obj):
    """
    Returns a list of (frame, value) tuples for each keyframe in the Keymesh object `obj`.
    
    Note that the values refers to Keymesh block values, not indices in the block list,
    and they may have been reordered compared to the imported list.
    """

    frame_sequence = []

    data_path = 'keymesh["Keymesh Data"]'
    fcurve = get_fcurve(obj, data_path)
    if fcurve:
        for kf in fcurve.keyframe_points:
            frame = int(kf.co.x)
            value = int(kf.co.y)
            frame_sequence.append((frame, value))

    return frame_sequence


def keymesh_delete_all_keyframes(obj):
    """
    Deletes all keyframes on the Keymesh object `obj`.
    """

    data_path = 'keymesh["Keymesh Data"]'
    fcurve = get_fcurve(obj, data_path)
    if fcurve:
        if bpy.app.version >= (5, 0, 0):
            channelbag = ensure_channelbag(obj)
            if channelbag:
                channelbag.fcurves.remove(fcurve)
        else:
            obj.animation_data.action.fcurves.remove(fcurve)

