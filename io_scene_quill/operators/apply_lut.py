import os
import bpy
import traceback

from bpy.props import BoolProperty, StringProperty, PointerProperty
from bpy.types import PropertyGroup, Operator, Panel

from ..model import quill_lut


#-----------------
# Properties
#-----------------

def update_output_dir(self, context):
    """Update the output_dir to add a suffix based on the lut name."""

    # `self` here is the instance of QuillLUTProperties that has just been modified.
    if not self.input_path or not self.lut_path:
        return

    input_dir = os.path.dirname(
        bpy.path.abspath(self.input_path)
    )

    lut_name = os.path.splitext(
        os.path.basename(self.lut_path)
    )[0]

    self.output_dir = input_dir + "-" + lut_name


class QuillLUTProperties(PropertyGroup):

    input_path: StringProperty(
        name="Input Scene",
        description="Quill.json file of the scene to process",
        subtype='FILE_PATH',
        update=update_output_dir,
    )

    lut_path: StringProperty(
        name="LUT File",
        description="Color lookup table (.cube)",
        subtype='FILE_PATH',
        update=update_output_dir,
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

    def invoke(self, context, event):
        props = context.window_manager.quill_lut

        output_dir = bpy.path.abspath(props.output_dir)

        # Check whether the output folder already contains a Quill scene.
        # If any of the Quill scene files exist, ask for confirmation before overwriting.
        scene_exists = (
            os.path.exists(os.path.join(output_dir, "Quill.json"))
            or os.path.exists(os.path.join(output_dir, "Quill.qbin"))
            or os.path.exists(os.path.join(output_dir, "State.json"))
        )

        if scene_exists:
            return context.window_manager.invoke_confirm(
                self,
                event,
                title="Overwrite Quill Scene?",
                message="The destination already contains a Quill scene.",
                confirm_text="Overwrite",
                icon='WARNING',
            )

        return self.execute(context)

    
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
        col.use_property_split = True
        col.use_property_decorate = False
        col.prop(props, "input_path")
        col.prop(props, "lut_path")
        col.prop(props, "output_dir")
        col.prop(props, "include_background")
        col.prop(props, "include_hidden")

        layout.separator()

        layout.operator_context = 'INVOKE_DEFAULT'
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
