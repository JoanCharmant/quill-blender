import bpy
import logging
import mathutils
from math import radians
import os

from .importers import (
    materials,
    opacity,
    model_to_mesh, paint_to_curve, paint_to_gpencil, paint_to_mesh, picture_to_image, sound_to_strip,
    timeline, transform_animation, transforms)

from .model import quill_utils

# These are arbitrary sections for the progress indicator.
PROGRESS_FILE_LOADED = 20
PROGRESS_LAYERS_IMPORTED = 95

class QuillImporter:

    def __init__(self, path, kwargs, operator):
        self.path = os.path.dirname(path)
        self.config = kwargs

        self.material = None
        self.model_cache = model_to_mesh.ModelAssetCache()
        self.next_empty_channel = -1

        # Progress management
        self.total_layers = 0
        self.imported_layers = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.model_cache.clear()

    def import_scene(self):

        # Import the Quill scene to memory, including scene graph and drawing data.
        quill_scene = quill_utils.import_scene(self.path, self.config["layer_types"], self.config["only_visible"], self.config["only_non_empty"])


        root_layer = quill_scene.sequence.root_layer
        self.total_layers = self.count_layers(root_layer)
        self.imported_layers = 0
        bpy.context.window_manager.progress_update(PROGRESS_FILE_LOADED)

        # Deselect everything.
        for obj in bpy.context.view_layer.objects:
            obj.select_set(False)

        # Set the Blender frame rate and frame range before importing layers.
        scn = bpy.context.scene
        framerate = quill_scene.sequence.framerate
        if framerate:
            scn.render.fps = int(framerate)
            scn.render.fps_base = 1.0

        timeline.setup_frame_range(scn)

        # Create the shared material.
        self.material = None
        if self.config["convert_paint"] == "MESH":
            self.material = materials.create_principled("vertex.colors")

        # Import/convert layers to Blender objects.

        self.import_layer(root_layer, 0)

        bpy.context.window_manager.progress_update(PROGRESS_LAYERS_IMPORTED)

        bpy.context.view_layer.update()

        # Configure 3D viewport solid shading to match Quill.
        self.configure_viewport_shading(quill_scene)

        # Import the color palette and make it active for Grease Pencil.
        if self.config["import_palette"]:
            quill_state = quill_utils.import_state(self.path)
            if quill_state is not None:
                palette = self.create_quill_palette(quill_state.quill.color_palette)
                bpy.context.scene.tool_settings.gpencil_paint.palette = palette

    def count_layers(self, layer):
        """Count the number of layers in the Quill scene (recursive)."""
        count = 1

        if layer.type == "Group":
            for child in layer.implementation.children:
                count += self.count_layers(child)

        return count

    def import_layer(self, layer, offset, parent_layer=None, parent_obj=None, layer_path=""):

        # Report progress.
        logging.info("Importing Quill layer: %s (%s).", layer.name, layer.type)
        self.imported_layers += 1
        progress = (
            PROGRESS_FILE_LOADED
            + (PROGRESS_LAYERS_IMPORTED - PROGRESS_FILE_LOADED)
            * (self.imported_layers / self.total_layers)
        )

        bpy.context.window_manager.progress_update(progress)

        # Import the layer based on its type.
        if layer.type == "Group":

            # Group layers are converted to empty objects.
            # Note: no special case for Groups created from importing a multi-mesh FBX.
            # These groups can be further modified and the meshes removed/replaced,
            # in the end there is nothing differentiating them from normal groups.
            obj = bpy.data.objects.new(layer.name, None)
            self.setup_obj(obj, layer, parent_obj, layer_path)

            # Rotate the root object by 90° to match the Blender coordinate system.
            # If the root is animated the rotation is baked into its key frames.
            correction = None
            if parent_layer is None:
                correction = mathutils.Matrix.Rotation(radians(90.0), 4, 'X')
            animated = self.setup_animation(obj, layer, offset, correction=correction)

            # If we are a sequence the times of children are relative to our start point.
            if layer.animation.timeline:
                kkvv = layer.animation.keys.visibility
                if kkvv and len(kkvv) > 0:
                    offset += kkvv[0].time

            for child in layer.implementation.children:
                child_layer_path = layer_path + "/" + layer.name
                self.import_layer(child, offset, layer, obj, child_layer_path)

            if correction is not None and not animated:
                obj.matrix_local = correction @ obj.matrix_local

        elif layer.type == "Paint":

            # Quill paint layers are converted to Mesh, Grease Pencil or Curves.

            if self.config["convert_paint"] == "MESH":

                use_keymesh = hasattr(parent_obj, "keymesh")

                # For Keymesh, create a mesh object that will become the Keymesh mesh.
                # Otherwise create an Empty that will become the parent of the individual drawings.
                data = None
                if use_keymesh:
                    data = bpy.data.meshes.new(layer.name)

                obj = bpy.data.objects.new(layer.name, data)
                self.setup_obj(obj, layer, parent_obj, layer_path)
                self.setup_animation(obj, layer, offset)

                # Import the drawings and animate them.
                paint_to_mesh.convert(self.config, obj, layer, self.material, use_keymesh)

                # The Keymesh object owns the alpha, otherwise each drawing does.
                targets = [obj] if use_keymesh else list(obj.children)
                opacity.setup(
                    layer, [(target, "color", 3, target) for target in targets])

            elif self.config["convert_paint"] == "GPENCIL" or self.config["convert_paint"] == "GREASEPENCIL":

                data = None
                if bpy.app.version < (5, 0, 0):
                    data = bpy.data.grease_pencils_v3.new(layer.name)
                else:
                    data = bpy.data.grease_pencils.new(layer.name)

                obj = bpy.data.objects.new(layer.name, data)
                self.setup_obj(obj, layer, parent_obj, layer_path)
                self.setup_animation(obj, layer, offset)

                paint_to_gpencil.convert(obj, layer)

                if len(data.layers) > 0:
                    gpencil_layer = data.layers[len(data.layers) - 1]
                    opacity.setup(layer, [(gpencil_layer, "opacity", -1, data)])

            elif self.config["convert_paint"] == "CURVE":

                data = bpy.data.curves.new(layer.name, type='CURVE')
                obj = bpy.data.objects.new(layer.name, data)
                self.setup_obj(obj, layer, parent_obj, layer_path)
                self.setup_animation(obj, layer, offset)

                paint_to_curve.convert(obj, layer)

        elif layer.type == "Viewpoint":

            layer.transform.scale = 1.0

            data = bpy.data.cameras.new(name=layer.name)
            obj = bpy.data.objects.new(layer.name, data)
            self.setup_obj(obj, layer, parent_obj, layer_path)
            self.setup_animation(obj, layer, offset, False)

            # There is no FOV info in viewpoint layers as they are for VR viewing.
            # Set the FOV to a relatively large value to simulate a wide angle lens.
            data.lens_unit = 'FOV'
            data.angle = radians(90.0)

        elif layer.type == "Camera":

            layer.transform.scale = 1.0

            data = bpy.data.cameras.new(name=layer.name)
            obj = bpy.data.objects.new(layer.name, data)
            self.setup_obj(obj, layer, parent_obj, layer_path)
            self.setup_animation(obj, layer, offset, False)

            data.type = 'PERSP'
            data.sensor_fit = 'VERTICAL'
            data.lens_unit = 'FOV'
            data.angle = radians(layer.implementation.fov)

        elif layer.type == "Sound":


            # TODO: handle hidden sound layers properly.
            # TODO: handle scaling in a way that reproduce the Quill gizmo size.
            # TODO: link sound strip to speaker object.
            #layer.transform.scale = 1.0

            # For now it's not clear if it's possible to link the sound strip to the speaker object.
            # The speaker object lets us see where the sound is in space and how it is animated.
            # The sound strip lets us start the sound at the correct time.
            # For this first implementation we favor the sound strip to work on lip sync.

            # Create the speaker object.
            data = bpy.data.speakers.new(name=layer.name)
            obj = bpy.data.objects.new(layer.name, data)
            self.setup_obj(obj, layer, parent_obj, layer_path)
            self.setup_animation(obj, layer, offset, False)

            # Quill stores both the data in Qbin and the file path in JSON.
            # If we don't find the file on disk try to extract it from the QBin data.
            file_path = layer.implementation.import_file_path

            if not os.path.exists(file_path):
                # Look for the .wav file in the Quill project folder
                # in case we extracted it earlier.
                file_name = os.path.basename(layer.implementation.import_file_path)
                file_name = os.path.splitext(file_name)[0] + ".wav"
                file_path = os.path.join(self.path, file_name)

            if not os.path.exists(file_path):
                # Still not found, extract the data from the Qbin.
                if layer.implementation.data:
                    quill_utils.export_sound_data(layer.implementation.data, file_path)

            if not os.path.exists(file_path):
                # Still not found, bail out.
                logging.warning("Audio file not found: %s", file_path)
                obj.show_name = True
                return

            # We don't actually set the sound on the speaker data.
            # Everything is handled through the sound strip in the Video Sequence Editor.
            # The speaker object is just a visual representation in 3D space.
            #sound = bpy.data.sounds.load(filepath, check_existing=False)
            #obj.data.sound = sound

            # Create a sound strip in the Video Sequence Editor on a new channel.
            # Find the next empty channel.
            sequencer_scene = None
            strips = None
            if bpy.app.version < (5, 0, 0):
                sequencer_scene = bpy.context.scene
                strips = sequencer_scene.sequence_editor.sequences_all
            else:
                if bpy.context.workspace.sequencer_scene is None:
                    bpy.context.workspace.sequencer_scene = bpy.context.scene

                sequencer_scene = bpy.context.workspace.sequencer_scene
                strips = sequencer_scene.sequence_editor.strips_all

            if len(strips) == 0:
                self.next_empty_channel = 1
            elif self.next_empty_channel == -1:
                max_channel = max((strip.channel for strip in strips))
                self.next_empty_channel = max_channel + 1
            else:
                self.next_empty_channel += 1

            sound_strips = sound_to_strip.convert(layer, file_path, sequencer_scene, self.next_empty_channel)
            targets = [
                (sound_strip, "volume", -1, sequencer_scene) for sound_strip in sound_strips
            ]
            opacity.setup(layer, targets)

        elif layer.type == "Model":

            obj, mesh_objects = model_to_mesh.convert(layer, self.model_cache)

            if obj is None:
                self.import_model_layer_fallback(layer, offset, parent_obj, layer_path)
                return

            self.setup_obj(obj, layer, parent_obj, layer_path)
            self.setup_animation(obj, layer, offset)

            targets = []
            for mesh_obj in mesh_objects:
                targets.append((mesh_obj, "color", 3, mesh_obj))

            opacity.setup(layer, targets)

        elif layer.type == "Picture":

            # Start by creating an empty, we'll load image data into it if possible.
            obj = bpy.data.objects.new(layer.name, None)
            obj.empty_display_type = 'IMAGE'
            self.setup_obj(obj, layer, parent_obj, layer_path)
            self.setup_animation(obj, layer, offset, False)

            # Prefer the original file, but fall back to the pixels in Qbin.
            file_path = layer.implementation.import_file_path or ""
            image_data = None

            if file_path and os.path.isfile(file_path):
                try:
                    image_data = bpy.data.images.load(file_path, check_existing=False)
                except (OSError, RuntimeError) as e:
                    logging.warning("Cannot load picture %s from disk: %s", file_path, e)

            # Bail out if loading from disk succeeded with a zero-sized image buffer.
            if image_data is not None and (image_data.size[0] == 0 or image_data.size[1] == 0):
                bpy.data.images.remove(image_data)
                image_data = None

            # If the original file is not available, try to recover the picture from the Qbin data.
            if image_data is None and layer.implementation.data is not None:
                try:
                    image_data = picture_to_image.convert(layer.name, layer.implementation.data)
                except (ValueError, RuntimeError, TypeError, MemoryError) as e:
                    logging.warning("Cannot decode Qbin picture %s: %s", layer.name, e)

            if image_data is None:
                logging.warning("Picture unavailable: %s (original: %s)", layer.name, file_path)
                obj.show_name = True
                return

            obj.data = image_data

            # Image empties read opacity from their object color alpha.
            obj.use_empty_image_alpha = True
            opacity.setup(layer, [(obj, "color", 3, obj)])

            # To get the correct size we need to do some shenanigans.
            # This was found by trial and error with images of various aspect ratio.
            # The correct size is twice the aspect ratio for landscape images,
            # and for portrait images the aspect ratio is aliased to 1.0.
            aspect_ratio = image_data.size[0] / image_data.size[1]
            aspect_ratio = max(1.0, aspect_ratio)
            obj.empty_display_size = aspect_ratio * 2.0

        else:
            logging.warning("Unsupported Quill layer type: %s", layer.type)

    def setup_obj(self, obj, layer, parent_obj=None, layer_path=""):
        """
        Configure the Blender object representing the Quill layer, common to all layer types.
        """

        # Verify if the object already exists in the collection,
        # this can happen when importing model layers.
        if obj.name not in bpy.context.collection.objects:
            bpy.context.collection.objects.link(obj)
        obj.parent = parent_obj
        obj.matrix_local = transforms.convert_transform(layer.transform)

        # Store a reference to the original Quill project and layer.
        # This is used during export or reload, to swap back the original Quill data.
        obj.quill.active = True
        obj.quill.paint_layer = (layer.type == "Paint")
        obj.quill.scene_path = self.path
        obj.quill.layer_path = layer_path + "/" + layer.name

    def setup_animation(self, obj, layer, offset, do_scale=True, correction=None):
        """Set up the animation for the Blender object representing the Quill layer."""
        animated = transform_animation.setup(
            obj,
            layer,
            offset,
            mode=self.config["transform_keys"],
            do_scale=do_scale,
            correction=correction)

        return animated

    def configure_viewport_shading(self, quill_scene):
        """Configure 3D viewport solid shading to match Quill."""

        if not self.config["configure_shading"]:
            return

        # Solid shading
        for area in bpy.context.screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces[0].shading.light = 'FLAT'
                area.spaces[0].shading.color_type = 'VERTEX'
                area.spaces[0].shading.background_type = 'VIEWPORT'
                area.spaces[0].shading.background_color = quill_scene.sequence.background_color
                area.spaces[0].shading.show_object_outline = False

        # View transform to standard.
        bpy.context.scene.view_settings.view_transform = 'Standard'

    def create_quill_palette(self, color_palette):
        """Create a Blender palette from the Quill palette."""
        if (color_palette is None or
            len(color_palette) == 0 or
            len(color_palette) % 3 != 0):
            logging.warning("Invalid Quill color palette, skipping.")
            return

        palette_name = "Quill Palette"
        palette = bpy.data.palettes.new(palette_name)

        for i in range(0, len(color_palette), 3):
            color = palette.colors.new()
            color.color = color_palette[i:i+3]

        return palette

    def import_model_layer_fallback(self, layer, offset, parent_obj, layer_path):
        # Fallback function when importing a model layer fails.
        obj = bpy.data.objects.new(layer.name, None)
        obj.empty_display_type = 'CUBE'
        self.setup_obj(obj, layer, parent_obj, layer_path)
        self.setup_animation(obj, layer, offset)


def load(operator, filepath="", **kwargs):

    wm = bpy.context.window_manager
    wm.progress_begin(0, 100)

    try:
        wm.progress_update(0)

        with QuillImporter(filepath, kwargs, operator) as importer:
            importer.import_scene()

        wm.progress_update(100)

    except Exception as e:
        operator.report({'ERROR'}, f"Failed to import Quill scene: {str(e)}")
        return {'CANCELLED'}

    finally:
        wm.progress_end()

    return {'FINISHED'}