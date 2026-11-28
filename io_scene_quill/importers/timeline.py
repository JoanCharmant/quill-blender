import bpy

#------------------------------
# Functions related to the Blender timeline.
#------------------------------


def setup_frame_range(scn):
    """
    Remap the Blender frame range so the Quill timeline starts at frame 0.
    Returns (import_start, import_end). 
    Calling this more than once is harmless.
    """

    #--------------------------------------------------------------
    # Blender frame range vs Quill animation range.
    # We will loop through Blender frames and pull the corresponding Quill data.
    #
    # Heuristic:
    # - if the Blender scene starts before 0, we import from 0 until the end.
    # - if the Blender scene starts at 0, we import from 0 until the end.
    # - if the Blender scene starts at 1 (blender default), we change it to start at 0, then import from 0 to the end.
    # - if the Blender scene starts after 1, we change it to start at 0, import from 0 to how many frames the original range was,
    # and change the end to match the number of frames.
    #
    # We do this to cope with Blender scenes set up between say 1000 and 1249, which is done to create a buffer for simulations.
    # Instead of importing from 0 to 1249 we import from 0 to 249. We don't try to import from 1000 to 1249.
    # Bottom line: if a buffer is needed for simulation, start the frame range in the negative instead of 1000.
    #--------------------------------------------------------------

    if scn.frame_start <= 0:
        return
    
    if scn.frame_start != 1:
        scn.frame_end -= scn.frame_start
        
    scn.frame_start = 0


def get_import_frame_range(scn):
    """Return the frame range used to import Quill animation."""
    return 0, scn.frame_end


# TODO: etxend to quill timeline.
# Find the last visible frame to extend the Blender timeline.
# This is commented out for now since it may result in very long loading times.
# ticks_per_second = 12600
# ticks_per_frame = int(ticks_per_second / quill_scene.sequence.framerate)
# frame_end = quill_utils.find_last_visible_frame(quill_scene.sequence.root_layer, ticks_per_frame)
# if (frame_end > 0 and frame_end > bpy.context.scene.frame_end):
#     logging.info("Extending Blender timeline to frame %d.", frame_end)
#     bpy.context.scene.frame_end = frame_end


