import bpy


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
    active: bpy.props.BoolProperty(
        name = "Quill Object",
        options = set(),
        default = False,
    )

    # True for objects created from Quill paint layers.
    paint_layer: bpy.props.BoolProperty(
        name = "Paint Layer",
        options = set(),
        default = False,
    )

    # File system path to the Quill scene project folder this layer comes from.
    scene_path: bpy.props.StringProperty(
        name = "Path to Quill Scene",
        subtype = 'FILE_PATH',
        options = path_options(),
    )

    # Internal path to the layer this object was imported from.
    layer_path: bpy.props.StringProperty(
        name = "Path to Layer",
    )

    # Export options for specific objects.
    
    # Grease Pencil.
    
    # Orientation reference for Stroke converted.
    # This is used to determine the normals of the Stroke.
    gp_stroke_orientation: bpy.props.EnumProperty(
        name="Stroke Orientation",
        items=[
            ('PLANE', "Plane", "Detect the stroke plane"),
            ('SURFACE', "Surface", "Use the closest normal from the reference mesh"),
            ('CAMERA', "Camera", "Orient the flat face towards the camera"),
        ],
        default='PLANE',
    )

    # Reference mesh to sample normals from..
    gp_orientation_mesh: bpy.props.PointerProperty(
        name="Reference Mesh",
        description="Mesh used to determine Stroke normals. Only used if Stroke Orientation is set to Surface.",
        type=bpy.types.Object,
        poll=is_mesh,
    )


class DATA_PG_quill(bpy.types.PropertyGroup):

    # DATA-level PROPERTIES
    # We maintain these properties at both the object and mesh level, 
    # because the meshes can end up as sub-meshes of Keymesh objects.

    # File system path to the Quill scene project folder this drawing comes from.
    scene_path: bpy.props.StringProperty(
        name = "Path to Quill Scene",
        subtype = 'FILE_PATH',
        options = path_options(),
    )

    # Internal path to the layer containing the drawing this mesh was imported from.
    layer_path: bpy.props.StringProperty(
        name = "Path to Layer",
    )

    # Index of the drawing this mesh was imported from.
    drawing_index: bpy.props.IntProperty(
        name = "Drawing Index",
        options = set(),
        default = 0,
    )


class QUILL_PT_gpencil_export(bpy.types.Panel):

    # Panel located in Grease Pencil objects properties.
    # Export options specific to this GP object.
    
    bl_label = "Quill Export"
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
        settings = context.object.quill

        layout.prop(settings, "gp_stroke_orientation")
        layout.prop(settings, "gp_orientation_mesh")


classes = (
    OBJECT_PG_quill,
    DATA_PG_quill,
    QUILL_PT_gpencil_export,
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