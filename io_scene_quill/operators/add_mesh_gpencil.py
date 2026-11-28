
import bpy


class QUILL_OT_add_mesh_gpencil(bpy.types.Operator):
    
    bl_idname = "quill.add_mesh_gpencil"
    bl_label = "Add Grease Pencil for Mesh"
    bl_description = "Create a Grease Pencil object configured to draw on this mesh and use its surface normals for Quill export"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        return (
            obj is not None
            and obj.type == 'MESH'
            and obj.mode == 'OBJECT'
        )

    def execute(self, context):
        mesh_obj = context.object
        name = f"{mesh_obj.name}_GP"

        # Create Grease Pencil data.
        # Blender 5.0 renamed the datablock collection.
        if bpy.app.version >= (5, 0, 0):
            gp_data = bpy.data.grease_pencils.new(name)
        else:
            gp_data = bpy.data.grease_pencils_v3.new(name)

        gp_obj = bpy.data.objects.new(name, gp_data)

        # Put it in the same collection as the reference mesh.
        collection = (
            mesh_obj.users_collection[0]
            if mesh_obj.users_collection
            else context.collection
        )
        collection.objects.link(gp_obj)

        # Keep the Quill hierarchy.
        gp_obj.parent = mesh_obj.parent

        # Create the drawing layer and initial frame.
        layer = gp_data.layers.new("Details", set_active=True)
        layer.frames.new(context.scene.frame_start)

        # Create a valid Grease Pencil material.
        material = bpy.data.materials.new(
            name=f"{name} Material"
        )
        bpy.data.materials.create_gpencil_data(material)
        gp_data.materials.append(material)

        # Configure Quill export.
        gp_obj.quill.gp_brush_type = 'RIBBON'
        gp_obj.quill.gp_stroke_orientation = 'SURFACE'
        gp_obj.quill.gp_orientation_mesh = mesh_obj
        gp_obj.quill.gp_match_round_caps = True

        # Configure drawing tools.
        ts = context.scene.tool_settings
        ts.gpencil_paint.color_mode = 'VERTEXCOLOR'
        ts.gpencil_stroke_placement_view3d = 'SURFACE'

        # Draw 5 mm away from the surface picked up by Grease Pencil
        # (not necessarily the same as the reference mesh).
        unit_scale = context.scene.unit_settings.scale_length
        ts.gpencil_surface_offset = 0.005 / unit_scale

        # Select the new object.
        for obj in context.selected_objects:
            obj.select_set(False)

        gp_obj.select_set(True)
        context.view_layer.objects.active = gp_obj

        # Enter Draw Mode.
        try:
            bpy.ops.object.mode_set(mode='PAINT_GREASE_PENCIL')
        except RuntimeError:
            self.report(
                {'WARNING'},
                "Detail layer created; enter Draw Mode manually"
            )

        return {'FINISHED'}


def register():
    bpy.utils.register_class(QUILL_OT_add_mesh_gpencil)


def unregister():
    bpy.utils.unregister_class(QUILL_OT_add_mesh_gpencil)