
import bpy
from bpy.props import StringProperty

from ..model.lipsync import read_moho_lipsync_data
from ..importers.lipsync import apply_lipsync


class QUILL_OT_import_lipsync(bpy.types.Operator):
    bl_idname = "quill.import_lipsync"
    bl_label = "Import Lip Sync"
    bl_description = "Apply Moho lip sync animation to this Keymesh object"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(
        name="File Path",
        subtype='FILE_PATH',
    )

    filter_glob: StringProperty(
        default="*.dat",
        options={'HIDDEN'},
    )

    @classmethod
    def poll(cls, context):
        obj = context.object
        return (
            obj is not None
            and obj.type == 'MESH'
            and obj.mode == 'OBJECT'
            and hasattr(obj, "keymesh")
            and len(obj.keymesh.blocks) >= 2
        )

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        obj = context.object

        try:
            with open(self.filepath, "r", encoding="utf-8-sig") as f:
                lipsync_data = read_moho_lipsync_data(f)

            apply_lipsync(obj, lipsync_data)
            
        except (OSError, ValueError) as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        self.report({'INFO'}, "Lip sync animation imported")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(QUILL_OT_import_lipsync)


def unregister():
    bpy.utils.unregister_class(QUILL_OT_import_lipsync)
