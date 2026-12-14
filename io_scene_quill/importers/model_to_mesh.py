import bpy
import logging
import mathutils
import os

from math import radians

#------------------------------------------------------------------
# What the Quill importer allows:
# - Import FBX or OBJ single mesh as a Model layer.
# - Import FBX scene as several Model layers in a Group.
# - Import FBX scene as a single, merged Model layer.
# - Delete sub-meshes in the imported FBX scene hierarchy.
# - Add other layers of any type inside the Group.
# - Move a sub-mesh out of the Group.
#
# The Group representing the imported FBX scene has the "is_model_top_layer" flag set to True,
# but since we can change and remove its child layers it's really just a normal group.
#------------------------------------------------------------------


class ModelMesh:

    def __init__(self, name, data, matrix):
        self.name = name
        self.data = data
        self.matrix = matrix


class ModelAssetCache:

    def __init__(self):
        self.assets = {}

    def load(self, file_path):

        # Load the FBX or OBJ from the path and store the mesh data blocks in the cache.
        # Returns an empty list on failure.
        # TODO: handle model data in Qbin if the original file is not available.

        # Normalize the path to avoid loading the same asset twice
        # in case of differences in path formatting.
        cache_key = os.path.normcase(os.path.abspath(file_path))

        if cache_key in self.assets:
            logging.info("Model cache hit: %s", file_path)
            return self.assets[cache_key]

        meshes = []

        if not os.path.isfile(file_path):
            logging.warning("Model file not found: %s", file_path)
            self.assets[cache_key] = meshes
            return meshes

        ext = os.path.splitext(file_path)[1].lower()

        if ext not in (".fbx", ".obj"):
            logging.warning("Unsupported model file format: %s", ext)
            self.assets[cache_key] = meshes
            return meshes

        logging.info("Loading model asset: %s", file_path)

        # Remember the current objects in the Blender scene so we can later identify
        # the newly created ones after loading the file.
        existing_objects = set(bpy.data.objects)

        rotation_correction = mathutils.Matrix.Identity(4)

        # Remember the current scene FPS as the FBX importer may override it.
        scene = bpy.context.scene
        fps = scene.render.fps
        fps_base = scene.render.fps_base

        try:

            if ext == ".fbx":

                # Try to preserve the original FBX asset coordinate space.
                # Quill already accounts for the unit conversion in the Model layer transform,
                # and the coordinate system rotation is applied to the root object.
                # Assume FBX files use centimeters and Blender uses its default scene units.
                # We need to pre-compensate for the Blender conversions doing the same as
                # what we already do.

                # Complication: there are two FBX importers in Blender.
                # The old one can fail on some files, including files exported by recent Blender,
                # so we prefer the new one.
                # But the new one doesn't expose the manual orientation option that we use
                # to counter the automatic rotation.

                if bpy.app.version >= (4, 5, 0):
                    # New operator, only cancel scale during load.
                    # Orientation is handled by `rotation_correction`.
                    result = bpy.ops.wm.fbx_import(
                        filepath=file_path,
                        global_scale=100.0,
                        use_anim=False)

                    rotation_correction = mathutils.Matrix.Rotation(
                        radians(-90.0), 4, 'X')

                else:
                    # Old operator, cancel both scale and orientation during load.
                    result = bpy.ops.import_scene.fbx(
                        filepath=file_path,
                        global_scale=100.0,
                        use_manual_orientation=True,
                        axis_forward='Y',
                        axis_up='Z',
                        use_anim=False)

            elif ext == ".obj":
                result = bpy.ops.wm.obj_import(filepath=file_path)

            if 'FINISHED' not in result:
                raise RuntimeError("Model import did not finish.")

            bpy.context.view_layer.update()

            # Extract the mesh data and transforms before deleting the imported objects.
            for obj in bpy.data.objects:
                if obj not in existing_objects and obj.type == 'MESH':
                    matrix = rotation_correction @ obj.matrix_world
                    mesh = ModelMesh(obj.name, obj.data, matrix)
                    meshes.append(mesh)

        except RuntimeError as e:
            logging.warning("Failed to import model file %s: %s", file_path, e)
            meshes.clear()

        finally:

            # Restore Quill scene FPS.
            scene.render.fps = fps
            scene.render.fps_base = fps_base

            # Delete the objects created by the load operation.
            # The cache retains the Mesh datablocks.
            imported_objects = []
            for obj in bpy.data.objects:
                if obj not in existing_objects:
                    imported_objects.append(obj)

            for obj in imported_objects:
                bpy.data.objects.remove(obj, do_unlink=True)

        # Cache the loaded meshes for future use.
        self.assets[cache_key] = meshes
        return meshes

    def clear(self):
        # Clean up the cache and remove unused mesh data.
        # This runs at the end of the import process.

        # Multiple entries may reference the same Mesh datablock.
        mesh_data = set()

        for asset in self.assets.values():
            for mesh in asset:
                mesh_data.add(mesh.data)

        self.assets.clear()

        # Remove cached geometry not used by any object.
        for data in mesh_data:
            if data.users == 0:
                bpy.data.meshes.remove(data)


def convert(layer, cache):

    #-------------------------------------------------------------
    # Converts one Quill Model layer to one or more Blender objects.
    #
    # This function returns a tuple: root, [meshes].
    # Unlike other layer types a single model layer can be represented by multiple Blender objects
    # when merging in Quill by checking "Single layer" checkbox on a scene FBX during import.
    #
    # For a multi-mesh merged layer, returns the empty object representing the group,
    # and the list of individual children mesh objects.
    #
    # For a single mesh Model layer or an individual mesh from a split FBX,
    # returns the mesh object and itself again in the list.
    #
    # In case of failure returns None, [].
    #-------------------------------------------------------------

    if layer.type != "Model":
        raise ValueError("Expected a Model layer.")

    file_path = layer.implementation.import_file_path

    if not file_path:
        return None, []

    meshes = cache.load(file_path)
    ext = os.path.splitext(file_path)[1].lower()

    # Find the individual mesh represented by this Model layer.
    if ext == ".fbx" and not layer.is_model_top_layer:
        # A Model layer that is not marked as a top layer is an individual sub-mesh in the FBX.
        matching_mesh = None

        # Two possible issues with this matching by name:
        # 1. Blender will rename imported meshes in case of naming conflict (ex: Sphere.001),
        # this could happen if we load the same Quill scene twice.
        # 2. Quill allows the renaming of the individual Model layers inside the FBX group.
        # In this case we no longer have any link to the original sub-mesh.

        for mesh in meshes:
            if mesh.name == layer.name:
                matching_mesh = mesh
                break

        if matching_mesh is not None:
            meshes = [matching_mesh]
        else:
            meshes = []
            logging.warning("Mesh %s not found in model file: %s", layer.name, file_path)

    if not meshes:
        return None, []

    # Note that in the two branches below we create copies of the mesh data block
    # so each Blender mesh object is independent, even if the same mesh appears
    # in multiple Quill layers.

    if len(meshes) == 1:
        # Exactly one mesh.
        # This is when a single-mesh file was imported to its own Quill layer,
        # or it is one mesh among multiple meshes in the file, imported as
        # separate Model layers in a group.
        mesh = meshes[0]
        obj = bpy.data.objects.new(layer.name, mesh.data.copy())
        return obj, [obj]

    # Multiple meshes.
    # This is when the user merged all the meshes of an FBX to a single model layer.
    # Create an Empty to represent that layer and add the individual mesh as children.
    group_obj = bpy.data.objects.new(layer.name, None)
    mesh_objects = []

    for mesh in meshes:
        # Create a Blender object for each mesh and parent it to the group object.
        obj = bpy.data.objects.new(mesh.name, mesh.data.copy())
        bpy.context.collection.objects.link(obj)

        obj.parent = group_obj
        obj.matrix_local = mesh.matrix

        mesh_objects.append(obj)

    return group_obj, mesh_objects