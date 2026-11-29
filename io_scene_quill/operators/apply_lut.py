import os
import bpy
import traceback

from bpy.props import BoolProperty, StringProperty, PointerProperty
from bpy.types import PropertyGroup, Operator, Panel

from ..model import quill_lut


#-----------------
# Properties
#-----------------

class QuillLUTProperties(PropertyGroup):

    input_path: StringProperty(
        name="Input Scene",
        description="Quill.json file of the scene to process",
        subtype='FILE_PATH',
    )

    lut_path: StringProperty(
        name="LUT File",
        description="Color lookup table (.cube)",
        subtype='FILE_PATH',
    )

    output_dir: StringProperty(
        name="Output Folder",
        description="Destination folder for the processed Quill scene",
        subtype='DIR_PATH',
    )

    include_background: BoolProperty(
        name="Include Background",
        description="Apply the LUT to the background color",
        default=True,
    )

    include_hidden: BoolProperty(
        name="Include Hidden Layers",
        description="Also apply the LUT to hidden layers and groups",
        default=False,
    )


#------------------
# Operator
#------------------

class QUILL_OT_apply_lut(Operator):

    bl_idname = "quill.apply_lut"
    bl_label = "Apply LUT"
    bl_description = (
        "Apply a color lookup table to a Quill scene "
        "and save the result to a new folder"
    )

    @classmethod
    def poll(cls, context):
        props = context.window_manager.quill_lut

        return bool(
            props.input_path
            and props.lut_path
            and props.output_dir
        )

    def execute(self, context):
        props = context.window_manager.quill_lut

        input_path = bpy.path.abspath(props.input_path)
        lut_path = bpy.path.abspath(props.lut_path)
        output_dir = bpy.path.abspath(props.output_dir)

        input_dir = os.path.dirname(input_path)

        if os.path.basename(input_path) != "Quill.json":
            self.report({'ERROR'}, "Select a Quill.json file.")
            return {'CANCELLED'}

        try:
            context.window.cursor_set('WAIT')

            quill_lut.process_scene(
                input_dir,
                lut_path,
                output_dir,
                props.include_background,
                props.include_hidden,
            )

        except Exception as e:
            traceback.print_exc()
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        finally:
            context.window.cursor_set('DEFAULT')

        self.report({'INFO'}, "Quill scene processed successfully.")

        return {'FINISHED'}


#-----------------
# Panel
#-----------------

class QUILL_PT_apply_lut(Panel):

    bl_label = "Apply LUT"
    bl_idname = "QUILL_PT_apply_lut"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Quill"

    def draw(self, context):
        layout = self.layout
        props = context.window_manager.quill_lut

        col = layout.column(align=True)
        col.prop(props, "input_path")
        col.prop(props, "lut_path")
        col.prop(props, "output_dir")
        col.prop(props, "include_background")
        col.prop(props, "include_hidden")

        layout.separator()

        layout.operator("quill.apply_lut")

classes = (
    QuillLUTProperties,
    QUILL_OT_apply_lut,
    QUILL_PT_apply_lut,
)

def register():
    
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.WindowManager.quill_lut = PointerProperty(
        type=QuillLUTProperties,
        name="Quill LUT Properties",
    )

def unregister():
    
    del bpy.types.WindowManager.quill_lut
    
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
