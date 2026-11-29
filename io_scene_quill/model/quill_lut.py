import os
from functools import lru_cache

from . import quill_utils
from .cube_lut import read_cube

# Functions to apply a LUT to a Quill scene.
# This file is independent of Blender.

def linear_to_srgb(v):
    result = v
    if (v > 0.0031308):
        result = 1.055 * v ** (1./2.4) - 0.055
    else:
        result = 12.92 * v

    return max(0.0, min(1.0, result))


def srgb_to_linear(v):
    result = v
    if v < 0.04045:
        result = 0.0 if v < 0.0 else v * (1.0 / 12.92)
    else:
        result = pow((v + 0.055) * (1.0 / 1.055), 2.4)

    return max(0.0, min(1.0, result))


def apply_lut_color(lut, rgb):
    '''Apply the LUT to a single RGB color.'''
    rgb = [linear_to_srgb(c) for c in rgb]
    rgb = lut.apply(rgb)
    rgb = [srgb_to_linear(c) for c in rgb]
    return rgb


def apply_lut_layer(transform_color, layer, include_hidden):
    '''Recursively visit the scene tree and apply the LUT to all vertex colors.'''

    if not layer.visible and not include_hidden:
        return

    if layer.type == "Group":
        for child in layer.implementation.children:
            apply_lut_layer(transform_color, child, include_hidden)

    elif layer.type == "Paint":
        print(f"Applying LUT to layer {layer.name}")
        drawings = layer.implementation.drawings
        if drawings is None or len(drawings) == 0:
            return

        for drawing in drawings:
            for stroke in drawing.data.strokes:
                for vertex in stroke.vertices:
                    vertex.color = transform_color(vertex.color)



def apply_lut_scene(lut, scene, include_background, include_hidden):
    """Apply the LUT to a Quill scene."""

    # Cached function to apply the LUT to a single color.
    # Takes a tuple because arguments of a cached function must be hashable.
    # Returns a tuple as tuples are immutable.
    # All layers share the same cache.
    # A fresh cache is created for every scene.
    @lru_cache(maxsize=65536)
    def transform_color(rgb):
        return tuple(apply_lut_color(lut, rgb))
    
    # Apply the LUT to the drawing data.
    apply_lut_layer(transform_color, scene.sequence.root_layer, include_hidden)

    # Apply the LUT to the background color
    if include_background:
        scene.sequence.background_color = apply_lut_color(lut, scene.sequence.background_color)

    print(transform_color.cache_info())
    

def process_scene(input_dir, lut_path, output_dir, include_background, include_hidden):
    """Apply a LUT to a Quill scene and save the result to a new folder."""

    # Figure out the quill project files and bail out if they don't exist.
    input_scene_path = os.path.join(input_dir, "Quill.json")
    input_qbin_path = os.path.join(input_dir, "Quill.qbin")

    if not os.path.isfile(input_scene_path):
        raise FileNotFoundError(input_scene_path)

    if not os.path.isfile(input_qbin_path):
        raise FileNotFoundError(input_qbin_path)

    if os.path.realpath(input_dir) == os.path.realpath(output_dir):
        raise ValueError(
            "Input and output folders must be different."
        )

    # Load the LUT first, this raises an exception if the LUT file is invalid.
    lut = read_cube(lut_path)

    # Load the Quill scene.
    # TODO: have a way to completely not touch the scene assets.
    # The LUT application doesn't modify topology so the assets addresses should remain the same.
    layer_types = {
        'PAINT',
        'VIEWPOINT',
        'CAMERA',
        'PICTURE',
        'SOUND',
    }

    # Load everything, it's only the application of the LUT that is selective.
    scene = quill_utils.import_scene(input_dir, layer_types)

    # Apply the LUT.
    apply_lut_scene(lut, scene, include_background, include_hidden)

    # TODO: include_palette.

    # Export the modified scene.
    os.makedirs(output_dir, exist_ok=True)

    state = quill_utils.create_state()
    quill_utils.export_scene(output_dir, scene, state)