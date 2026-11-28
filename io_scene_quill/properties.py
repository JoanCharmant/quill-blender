import bpy
from bpy.props import StringProperty, BoolProperty, FloatProperty, IntProperty, EnumProperty, PointerProperty


def path_options():
    if bpy.app.version >= (4, 5, 0):
        return {'PATH_SUPPORTS_BLEND_RELATIVE'}
    else:
        return set()


def is_mesh(self, obj):
    return obj.type == 'MESH'


class OBJECT_PG_quill(bpy.types.PropertyGroup):

    # OBJECT-level PROPERTIES

    # True if the object was created from a Quill layer of any type.
    active: BoolProperty(
        name = "Quill Object",
        options = set(),
        default = False,
    )

    # True for objects created from Quill paint layers.
    paint_layer: BoolProperty(
        name = "Paint Layer",
        options = set(),
        default = False,
    )

    # File system path to the Quill scene project folder this layer comes from.
    scene_path: StringProperty(
        name = "Path to Quill Scene",
        subtype = 'FILE_PATH',
        options = path_options(),
    )

    # Internal path to the layer this object was imported from.
    layer_path: StringProperty(
        name = "Path to Layer",
    )

    # Export options for specific objects.
    
    # Grease Pencil.
    
    # Brush type.
    gp_brush_type: EnumProperty(
        name="Brush type",
        items=(("CYLINDER", "Cylinder", ""),
                ("ELLIPSE", "Ellipse", ""),
                ("CUBE", "Cube", ""),
                ("RIBBON", "Ribbon", "")),
        description="Quill brush type used when exporting Grease Pencil drawings.",
        default="CYLINDER",
    )
    
    # Orientation reference for Stroke converted.
    # This is used to determine the normals of the Stroke.
    gp_stroke_orientation: EnumProperty(
        name="Stroke Orientation",
        items=[
            ('PLANE', "Stroke Plane", "Assume each stroke is drawn on a plane and use the plane normal to align the Quill stroke."),
            ('SURFACE', "Mesh Surface", "Use the nearest face normal from the reference mesh."),
            ('CAMERA', "Camera Facing", "Orient stroke normals towards the scene camera."),
        ],
        default='PLANE',
    )

    # Reference mesh to sample normals from for Surface mode.
    gp_orientation_mesh: PointerProperty(
        name="Reference Mesh",
        description="Mesh used to determine stroke normals. Only used if Stroke Orientation is set to Mesh Surface.",
        type=bpy.types.Object,
        poll=is_mesh,
    )

    gp_match_round_caps: BoolProperty(
        name="Match Round Caps",
        description="Add extra vertices to the end of strokes to match Blender caps. This is only used if the strokes were created with Round caps in Blender.",
        default=True,
    )

    gp_round_caps_vertices: IntProperty(
        name="Round Cap Resolution",
        description="Number of intermediate vertices per round cap. Higher values produce smoother caps but increase the number of vertices in the exported strokes.",
        default=4,
        min=1,
    )

    gp_fill_outline_width: FloatProperty(
        name="Fill Outline Width",
        description="Fills are converted to a ribbon stroke of their outline. This setting defines the width of that stroke.",
        default=0.1,
        min=0.001,
        subtype='DISTANCE',
    )


class DATA_PG_quill(bpy.types.PropertyGroup):

    # DATA-level PROPERTIES
    # We maintain these properties at both the object and mesh level, 
    # because the meshes can end up as sub-meshes of Keymesh objects.

    # File system path to the Quill scene project folder this drawing comes from.
    scene_path: StringProperty(
        name = "Path to Quill Scene",
        subtype = 'FILE_PATH',
        options = path_options(),
    )

    # Internal path to the layer containing the drawing this mesh was imported from.
    layer_path: StringProperty(
        name = "Path to Layer",
    )

    # Index of the drawing this mesh was imported from.
    drawing_index: IntProperty(
        name = "Drawing Index",
        options = set(),
        default = 0,
    )


class QUILL_PT_mesh(bpy.types.Panel):

    # Panel located in Mesh objects properties.
    # Export options specific to this Mesh object.
    
    bl_label = "Quill"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'object'
    bl_order = 100

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj is not None and obj.type == 'MESH'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.object.quill

        # TODO: Add wireframe options here.
        #layout.separator()
        
        layout.operator("quill.add_mesh_gpencil", text="Add Grease Pencil", icon='OUTLINER_OB_GREASEPENCIL')
        layout.operator("quill.import_lipsync", text="Import Lip Sync", icon='FILEBROWSER')
        

class QUILL_PT_gpencil(bpy.types.Panel):

    # Panel located in Grease Pencil objects properties.
    # Export options specific to this GP object.
    
    bl_label = "Quill"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'object'
    bl_order = 100

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj is not None and obj.type == 'GREASEPENCIL'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        settings = context.object.quill

        layout.prop(settings, "gp_brush_type")
        layout.prop(settings, "gp_stroke_orientation")
        layout.prop(settings, "gp_orientation_mesh")
        layout.prop(settings, "gp_match_round_caps")
        layout.prop(settings, "gp_round_caps_vertices")
        layout.prop(settings, "gp_fill_outline_width")
        

classes = (
    OBJECT_PG_quill,
    DATA_PG_quill,
    QUILL_PT_mesh,
    QUILL_PT_gpencil,
)


def register():
    
    for cls in classes:
        bpy.utils.register_class(cls)
        
    bpy.types.Object.quill = bpy.props.PointerProperty(type=OBJECT_PG_quill, name="Quill")
    bpy.types.Mesh.quill = bpy.props.PointerProperty(type=DATA_PG_quill, name="Quill")
    


def unregister():
    del bpy.types.Mesh.quill
    del bpy.types.Object.quill
    
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)