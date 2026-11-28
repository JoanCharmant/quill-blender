import bpy
from ..utils.keymesh import keymesh_keyframe, keymesh_get_blank, keymesh_delete_all_keyframes


def apply_lipsync(parent_obj, lipsync_data):
    """Animate one keymesh object according to lipsync data."""

    # Lipsync data is a mapping from frame index to mouth shape name.
    # The keymesh object has one sub-mesh per mouth shape, in a standardized order.
    #mouth_shapes = ["AI", "E", "O", "U", "WQ", "L", "FV", "MBP", "etc", "rest"]
    mouth_shapes = ["AI", "O", "E", "U", "etc", "L", "WQ", "MBP", "FV", "rest"]

    if not lipsync_data:
        raise ValueError("No lip sync animation data.")
    
    # Prepare and validate the keyframes.
    keyframes = []
    num_blocks = len(parent_obj.keymesh.blocks)

    for frame_index, mouth_shape in lipsync_data:
        if mouth_shape not in mouth_shapes:
            raise ValueError(f"Unknown mouth shape '{mouth_shape}' at frame {frame_index}.")

        shape_index = mouth_shapes.index(mouth_shape)

        if shape_index >= num_blocks:
            raise ValueError(f"Missing drawing for mouth shape '{mouth_shape}' at frame {frame_index}.")

        # A frame value of -1 means we start at whatever Blender timeline starts.
        if frame_index == -1:
            frame_index = bpy.context.scene.frame_start

        keyframes.append((frame_index, shape_index))

    # Only modify the object once validation is complete.
    keymesh_delete_all_keyframes(parent_obj)

    for frame_index, shape_index in keyframes:
        keymesh_keyframe(parent_obj, frame_index, shape_index)
