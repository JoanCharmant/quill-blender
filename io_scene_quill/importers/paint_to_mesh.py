import bpy
import math
import mathutils
import numpy as np
from .drawing_animation import animate
from ..model.paint import BrushType
from ..utils.keymesh import keymesh_init, keymesh_import
from ..utils import perfs

GEOMETRY_EPSILON = 0.0000001

def convert(config, parent_obj, layer, material, use_keymesh):
    """Converts a Quill paint layer to Blender mesh objects and animates it."""

    perfs.timings.clear()
    
    drawings = layer.implementation.drawings
    if drawings is None or len(drawings) == 0:
        return

    # Mark the parent as a paint layer, for export.
    # The parent_obj is the main representation of the layer.
    # For non-keymesh the parent is an empty and the drawings are children mesh objects.
    # For keymesh the parent is a single mesh object containing all the drawings.
    parent_obj.quill.paint_layer = True

    # Load all drawings into mesh objects.
    # Note: empty frames still have a drawing pointer, just no strokes.
    index = 0
    drawing_to_obj = {}
    for drawing in drawings:

        # Create a new mesh object for this drawing.
        name = layer.name + f"_{index}"
        mesh = bpy.data.meshes.new(name)
        obj = bpy.data.objects.new(mesh.name, mesh)
        drawing_to_obj[index] = obj

        # Remember the original drawing source for export.
        obj.quill.active = True
        obj.data.quill.scene_path = parent_obj.quill.scene_path
        obj.data.quill.layer_path = parent_obj.quill.layer_path
        obj.data.quill.drawing_index = index

        # Add to scene and make active.
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj

        # Parent to the layer object.
        if not use_keymesh:
            obj.parent = parent_obj

        # Load the drawing data into the mesh.
        vertices = []
        edges = []
        faces = []
        attributes = {
            "rgba": [],
        }

        base_vertex = 0
        with perfs.profile("Stroke conversion"):
            for stroke in drawing.data.strokes:
                count = convert_stroke(stroke, vertices, edges, faces, attributes, base_vertex)
                base_vertex += count

        with perfs.profile("Mesh construction"):
            mesh.from_pydata(vertices, edges, faces, shade_flat=False)

        with perfs.profile("Attribute assignment"):
            assign_attributes(mesh, attributes)
            mesh.materials.append(material)

        # Run Smart UV project on the mesh.
        with perfs.profile("Smart UV project"):
            if config["smart_project"]:
                    bpy.ops.object.editmode_toggle()
                    bpy.ops.mesh.select_all(action='SELECT')
                    bpy.ops.uv.smart_project()
                    bpy.ops.object.editmode_toggle()

        index += 1

    if use_keymesh:
        with perfs.profile("Keymesh import"):
            keymesh_init(parent_obj)
            keymesh_import(parent_obj, drawing_to_obj.values())
            bpy.context.view_layer.objects.active = parent_obj
    
    with perfs.profile("Animation"):
        animate(drawing_to_obj, layer, use_keymesh, parent_obj)

    # print timings
    # List of layer names to print timings for.
    layer_names_to_print = ["Bed", "Doorwall", "Hall", "Hair", "LSync-BABS-AP--1", "Arms"]
    for name, timing in perfs.timings.items():
        if layer.name in layer_names_to_print:
            print(f"{name}: {timing:.4f} seconds")


def convert_stroke(stroke, vertices, edges, faces, attributes, base_vertex):
    """Convert a Quill stroke to connected polygons."""

    # Stroke conversion.
    # One paint stroke becomes an island of connected polygons.
    # At each quill vertex, generate a cross section based on the brush type,
    # then connect the cross section vertices into quad faces.
    # We do this manually instead of using a curve and bevel object to have maximum control
    # over the resulting shape and match the Quill brush types as closely as possible.

    # base_vertex is the index of the next vertex to add,
    # this is used to index vertices from face corners.

    # Brush to mesh conversion parameters
    # resolution is the number of vertices in the cross section.
    offset = 0
    aspect = 1.0
    brush = stroke.brush_type
    if brush == BrushType.CYLINDER:
        # Cylinder brush: regular heptagon.
        resolution = 7
        face_count = resolution
    elif brush == BrushType.ELLIPSE:
        # Ellipse brush: flattened heptagon.
        resolution = 7
        face_count = resolution
        aspect = 0.3
    elif brush == BrushType.CUBE:
        # Cube brush: square.
        resolution = 4
        offset = - 0.75 * math.pi
        face_count = resolution
    else:
        # Ribbon brush: single face, no wrap around.
        resolution = 2
        face_count = 1

    sector = 2 * math.pi / resolution

    # Precompute the cross section on the unit circle.
    cross_section = [
        (
            math.cos(u * sector + offset),
            math.sin(u * sector + offset),
        )
        for u in range(resolution)
    ]

    # Convert all positions in the stroke to mathutils.Vector.
    positions = [
        mathutils.Vector(v.position)
        for v in stroke.vertices
    ]

    # Precompute normalized directions between consecutive points.
    # None indicates that the segment is too short to be used.
    directions = []
    for i in range(len(positions) - 1):
        delta = positions[i + 1] - positions[i]
        if delta.length >= GEOMETRY_EPSILON:
            directions.append(delta.normalized())
        else:
            directions.append(None)

    zero = mathutils.Vector((0, 0, 0))

    # Loop through quill vertices in the stroke.
    for i, quill_vertex in enumerate(stroke.vertices):

        center = positions[i]
        radius = quill_vertex.width

        # Cubic brush has a wider cross-section corresponding to the
        # circumscribed square around the idealized stroke circle.
        if brush == BrushType.CUBE:
            radius = math.sqrt(2*radius*radius)

        basis = compute_basis(positions, directions, i, quill_vertex.normal, zero)

        # Generate the cross section vertices.
        for cos_theta, sin_theta in cross_section:
            x = radius * cos_theta
            z = radius * sin_theta * aspect
            p = basis @ mathutils.Vector((x, 0, z))
            vertices.append(center + p)

        # Convert the color once.
        # All vertices in the cross section share the same color.
        r, g, b = quill_vertex.color
        rgba = (
            linear_to_srgb(r),
            linear_to_srgb(g),
            linear_to_srgb(b),
            quill_vertex.opacity,
        )

        attributes["rgba"].extend([rgba] * resolution)

        # Connect the vertices into quad faces.
        if i == 0:
            continue

        for u in range(face_count):
            # Clockwise winding starting bottom left.
            v0 = (i - 1) * resolution + u
            v1 = (i - 1) * resolution + (u + 1) % resolution
            v2 = i * resolution + (u + 1) % resolution
            v3 = i * resolution + u
            face = [v0 + base_vertex, v1 + base_vertex, v2 + base_vertex, v3 + base_vertex]
            faces.append(face)

    # Return the number of vertices generated.
    return resolution * len(stroke.vertices)


def compute_basis(positions, directions, i, normal, zero):
    # Basis to match the stroke rotation along its longitudinal axis.
    # This must reproduce exactly what Quill does as the brushes
    # are not isotropic (ribbon, ellipse, cube).
    #
    # This code is adapted from Element::ComputeBasis at
    # https://github.com/Immersive-Foundation/IMM/blob/main/code/libImmImporter/src/document/layerPaint/element.cpp

    yaxis = compute_tangent(positions, directions, i, zero)
    epsilon = GEOMETRY_EPSILON
    zaxis = mathutils.Vector(normal)
    xaxis = zaxis.cross(yaxis)
    
    if xaxis.length >= epsilon:
        xaxis = xaxis.normalized()
    elif abs(yaxis.x) < 0.9:
         xaxis = mathutils.Vector((0, yaxis.z, yaxis.y))
    elif abs(yaxis.y) < 0.9:
         xaxis = mathutils.Vector((-yaxis.z, 0, yaxis.x))
    else:
         xaxis = mathutils.Vector((yaxis.y, -yaxis.x, 0))

    zaxis = yaxis.cross(xaxis).normalized()

    basis = mathutils.Matrix((
        [xaxis.x, yaxis.x, zaxis.x, 0],
        [xaxis.y, yaxis.y, zaxis.y, 0],
        [xaxis.z, yaxis.z, zaxis.z, 0],
        [0, 0, 0, 1]))

    return basis


def compute_tangent(positions, directions, i, zero):

    # Compute direction of the stroke at a given point.
    # This code is adapted from Element::ComputeTangent at
    # https://github.com/Immersive-Foundation/IMM/blob/main/code/libImmImporter/src/document/layerPaint/element.cpp

    point = positions[i]
    
    # Find first valid forward difference.
    forward = directions[i] if i < len(directions) else zero
    if forward is None:
        forward = zero
        # The adjacent point has already been tested.
        for j in range(i + 2, len(positions)):
            delta = positions[j] - point
            if delta.length >= GEOMETRY_EPSILON:
                forward = delta.normalized()
                break

    # Find first valid backward difference.
    backward = directions[i - 1] if i > 0 else zero
    if backward is None:
        backward = zero
        # The adjacent point has already been tested.
        for j in range(i - 2, -1, -1):
            delta = point - positions[j]
            if delta.length >= GEOMETRY_EPSILON:
                backward = delta.normalized()
                break

    # Average
    yaxis = forward + backward
    if yaxis.length >= GEOMETRY_EPSILON:
        return yaxis.normalized()

    # If that's still zero, go for a desperate solution - overal stroke direction + noise.
    last = positions[-1]
    first = positions[0]
    yaxis = (last - first + mathutils.Vector((0.000001, 0.000002, 0.000003))).normalized()
    return yaxis


def assign_attributes(mesh, attributes):

    # Go back through all the created polygons and assign attributes.
    # The original Quill vertex data is spread over all the vertices making up the cross section.
    
    # Vertex colors on face corners.
    rgba = mesh.color_attributes.new(
        name="rgba",
        type="BYTE_COLOR",
        domain="CORNER",
    )

    # Get the vertex index of every mesh corner.
    indices = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", indices)

    # Convert the vertex colors to a NumPy array.
    colors = np.asarray(
        attributes["rgba"],
        dtype=np.float32,
    ).reshape(-1, 4)

    # Map vertex colors to corner colors.
    corner_colors = colors[indices]

    # Assign all corner colors at once.
    rgba.data.foreach_set(
        "color_srgb",
        corner_colors.ravel(),
    )


def linear_to_srgb(v):
    if (v > 0.0031308):
        return 1.055 * v ** (1./2.4) - 0.055
    else:
        return 12.92 * v