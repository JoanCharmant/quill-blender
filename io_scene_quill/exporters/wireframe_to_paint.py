
import bpy
import math
import mathutils
from ..model import paint, quill_utils, sequence
from . import transforms


def convert(mesh, config):
    """Convert a mesh object into a Quill drawing of its wireframe"""

    # Create a default paint layer and drawing.
    drawing = sequence.Drawing.from_default()
    drawing.data = paint.DrawingData()

    # Retrieve mesh vertex colors, if available.
    vertex_colors = get_vertex_colors(mesh)

    # Produce a paint stroke for each edge.
    # https://docs.blender.org/api/current/bpy.types.Mesh.html
    stroke_id = 0
    for (v1, v2) in mesh.edge_keys:
        p1 = transforms.swizzle_yup_location(mesh.vertices[v1].co)
        p2 = transforms.swizzle_yup_location(mesh.vertices[v2].co)
        c1 = vertex_colors[v1] if vertex_colors else (0, 0, 0)
        c2 = vertex_colors[v2] if vertex_colors else (0, 0, 0)

        stroke = make_edge_stroke(p1, p2, c1, c2, stroke_id, config)
        if stroke is None:
            continue
        drawing.data.strokes.append(stroke)
        drawing.bounding_box = quill_utils.bbox_add(drawing.bounding_box, stroke.bounding_box)
        stroke_id += 1

    return drawing


def make_edge_stroke(start, end, color_start, color_end, id, config):
    # Expects start and end to be in Quill's coordinate system (Y up, Z forward)."""
    brush_type = paint.BrushType.CYLINDER
    disable_rotational_opacity = True

    dist = (end - start).length
    min_size = 0.001
    max_size = dist / 4
    if dist < 0.004:
        return None

    brush_size = max(min(config["wireframe_stroke_width"], max_size), min_size)
    segments = math.ceil(dist * config["wireframe_segments_per_unit"])
    segments = max(segments, 3)

    points = []
    for i in range(segments):
        points.append(start.lerp(end, i / segments))
    points.append(end)

    # Location of the blender camera, used to get a normal.
    camera_position = mathutils.Vector((0, 0, 0))
    camera = bpy.context.scene.camera
    if camera is not None:
        camera_position = bpy.context.scene.camera.matrix_world.to_translation()
        camera_position = transforms.swizzle_yup_location(camera_position)

    # The stroke is straight so all points have the same tangent.
    tangent = (end - start).normalized()

    vertices = []
    for i in range(len(points)):

        p = points[i]

        # Set the normal to be in the direction of the camera.
        normal = (camera_position - p).normalized()

        # Interpolate color along the stroke based on the segment index.
        t = i / segments
        color = (
            color_start[0] + (color_end[0] - color_start[0]) * t,
            color_start[1] + (color_end[1] - color_start[1]) * t,
            color_start[2] + (color_end[2] - color_start[2]) * t,
        )

        opacity = 1.0
        width = min_size if (i == 0 or i == segments) else brush_size
        vertex = paint.Vertex(p, normal, tangent, color, opacity, width)
        vertices.append(vertex)

    bounding_box = quill_utils.bbox_from_points(start, end)

    stroke = paint.Stroke(id, bounding_box, brush_type, disable_rotational_opacity, vertices)
    return stroke


def get_vertex_colors(mesh):
    """Return RGB colors per mesh vertex, or None if unavailable."""
    color_attribute = mesh.color_attributes.active_color
    if color_attribute is None:
        return None

    if color_attribute.domain == 'POINT':
        return [
            tuple(item.color[:3])
            for item in color_attribute.data
        ]

    if color_attribute.domain == 'CORNER':
        colors = [[0.0, 0.0, 0.0] for _ in mesh.vertices]
        counts = [0] * len(mesh.vertices)

        for loop in mesh.loops:
            vertex_index = loop.vertex_index
            color = color_attribute.data[loop.index].color

            for channel in range(3):
                colors[vertex_index][channel] += color[channel]

            counts[vertex_index] += 1

        return [
            tuple(c / count for c in color) if count else (0, 0, 0)
            for color, count in zip(colors, counts)
        ]

    return None
