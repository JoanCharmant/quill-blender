import bpy
import logging
import math
import mathutils
from mathutils.bvhtree import BVHTree
from ..model import paint, quill_utils, sequence
from . import transforms


class SurfaceNormalSampler:
    """Find flat normals on the original mesh, without evaluating modifiers."""

    def __init__(self, mesh_obj):
        mesh = mesh_obj.data
        self.bvh = BVHTree.FromPolygons(
            [vertex.co.copy() for vertex in mesh.vertices],
            [tuple(poly.vertices) for poly in mesh.polygons],
        )
        self.world_to_mesh = mesh_obj.matrix_world.inverted()

    def for_layer(self, layer_to_world):
        # Stroke positions are in Grease Pencil layer coordinates.
        # BVH positions and normals are in reference mesh coordinates.
        layer_to_mesh = self.world_to_mesh @ layer_to_world
        return SurfaceNormalLayerSampler(self.bvh, layer_to_mesh)


class SurfaceNormalLayerSampler:
    def __init__(self, bvh, layer_to_mesh):
        self.bvh = bvh
        self.layer_to_mesh = layer_to_mesh

        # Normal transformation from reference mesh to GP layer space.
        # This is the transpose of the position transform's 3x3 part.
        self.normal_to_layer = layer_to_mesh.to_3x3().transposed()

    def sample(self, point_layer):
        point_mesh = self.layer_to_mesh @ point_layer
        _, normal_mesh, _, _ = self.bvh.find_nearest(point_mesh)
        if normal_mesh is None:
            return None

        normal_layer = self.normal_to_layer @ normal_mesh
        if normal_layer.length_squared < 1e-12:
            return None
        normal_layer.normalize()

        # Keep the same coordinate convention as exported GP point positions.
        return transforms.swizzle_yup_location(normal_layer)


def convert(obj, config):
    """Converts a Grease pencil object to a Quill paint layer."""

    gpencil_data = obj.data

    count_layers = len(gpencil_data.layers)
    if count_layers == 0:
        return None

    # Grab the add-on properties with the export options for this object.
    quill_props = obj.quill

    # Build the surface sampler once for all layers and all strokes.
    surface_sampler = None
    if quill_props.gp_stroke_orientation == 'SURFACE':
        mesh_obj = quill_props.gp_orientation_mesh
        if mesh_obj is None or mesh_obj.type != 'MESH':
            logging.warning(
                "Stroke orientation is 'Surface' but there is no valid reference mesh. "
                "Falling back to 'Camera'."
            )
        elif not mesh_obj.data.polygons:
            logging.warning(
                "Stroke orientation is 'Surface' but the reference mesh has no faces. "
                "Falling back to 'Camera'."
            )
        else:
            surface_sampler = SurfaceNormalSampler(mesh_obj)

    # We only support depth order = "3D" and thickness space = "WORLDSPACE",
    # as that’s what corresponds to Quill model.

    gpencil_stroke_thickness_scale = 1
    if bpy.app.version < (4, 3, 0):
        gpencil_stroke_thickness_scale = gpencil_data.pixel_factor

    gpencil_layers = gpencil_data.layers
    gpencil_materials = gpencil_data.materials

    # Bail out if there is no material (which defines the stroke configuration).
    # This may happen when converting from Text object to Grease Pencil for example.
    # The user should add at least a default material.
    if len(gpencil_materials) < 1:
        logging.warning("Grease Pencil object has no material.")
        return None

    # Always create a group with one or more paint layers inside.
    # This is necessary to support the layer-level transform that can be different from the object level one.
    group_layer = quill_utils.create_group_layer(obj.name)
    for gpencil_layer in gpencil_layers:
        
        if gpencil_layer.hide:
            continue
        
        paint_layer = make_paint_layer(gpencil_layer, gpencil_materials, gpencil_stroke_thickness_scale, config, quill_props, obj, surface_sampler)
        if paint_layer is None:
            continue
        
        group_layer.add_child(paint_layer)

    return group_layer


def make_paint_layer(gpencil_layer, gpencil_materials, thickness_scale, config, quill_props, gp_obj, surface_sampler):

    gpv3 = bpy.app.version >= (4, 3, 0)

    if gpencil_layer.frames == 0:
        return None

    if not gpv3 and gpencil_layer.is_ruler:
        return None

    # Convert Grease pencil to Quill.
    # The data models are not an exact match.
    #
    # 1. In Grease pencil but not in Quill:
    # - fills
    # - textured brushes.
    # - masking, holdout.
    # - layer stack blending modes.
    #
    # 2. In Quill but not in Grease pencil:
    # - brush type defines the shape of the stroke cross section (round, square, flat).
    # - directional opacity.
    #
    # References
    # https://docs.blender.org/api/current/bpy.types.GreasePencil.html
    # https://docs.blender.org/api/current/bpy.types.GPencilLayer.html
    # https://docs.blender.org/api/current/bpy.types.GPencilStroke.html
    # https://docs.blender.org/api/current/bpy.types.MaterialGPencilStyle.html

    # Create a default paint layer and drawing.
    paint_layer = quill_utils.create_paint_layer(gpencil_layer.name if gpv3 else gpencil_layer.info)

    # Blend (gpencil_layer.blend_mode): Ignore. We only support "Regular".
    # Opacity.
    paint_layer.opacity = gpencil_layer.opacity

    # Layer-level transform
    gp_layer_transform = gpencil_layer.matrix_local if gpv3 else gpencil_layer.matrix_layer

    # A layer may have its own transform, independent of the GP object.
    layer_sampler = None
    if surface_sampler is not None:
        layer_to_world = gp_obj.matrix_world @ gp_layer_transform
        layer_sampler = surface_sampler.for_layer(layer_to_world)

    translation, rotation, scale, flip = utils.convert_transform(gp_layer_transform)
    paint_layer.transform = sequence.Transform(flip, list(rotation), scale[0], list(translation))

    # Ajustments > Stroke thickness
    # Thickness change to apply to current strokes, this may be zero or negative.
    thickness_offset = gpencil_layer.radius_offset if gpv3 else gpencil_layer.line_change

    # Set all layers to the Blender frame rate.
    paint_layer.implementation.frame_rate = bpy.context.scene.render.fps
    paint_layer.implementation.max_repeat_count = 1

    # (?)
    #gpencil_layer.tint_color
    #gpencil_layer.tint_factor
    #gpencil_layer.vertex_paint_opacity

    # Frame by frame animation:
    # Grease pencil "frames" corresponds to Quill drawings aka key frames.
    # Blender timeline frames corresponds to Quill frames.
    ticks_per_second = 12600

    # Drawing list
    for gp_frame in gpencil_layer.frames:
        drawing = sequence.Drawing.from_default()
        drawing.data = paint.DrawingData()
        paint_layer.implementation.drawings.append(drawing)

        gp_strokes = gp_frame.drawing.strokes if gpv3 else gp_frame.strokes

        # Convert all Grease Pencil strokes to Quill ones.
        for gp_stroke in gp_strokes:

            # Ignore single-point GPencil strokes using flat cap as they can't really be represented in Quill.
            # For round cap we will generate a perfect sphere.
            flat_cap = (gp_stroke.start_cap == 1) if gpv3 else (gp_stroke.start_cap_mode == 'FLAT')
            point_count = len(gp_stroke.points)
            if (point_count == 0) or (point_count == 1 and flat_cap):
                continue

            material = gpencil_materials[gp_stroke.material_index].grease_pencil
            
            # Stroke, Fill or both.
            # Prior to Blender 5.10 this was an attribute of the material.
            # After 5.10 it's an attribute of the stroke.
            show_stroke = False
            show_fill = False
            if bpy.app.version >= (5, 1, 0):
                show_stroke = not gp_stroke.hide_stroke
                show_fill = gp_stroke.fill_id is not None and gp_stroke.fill_id != 0
            else:
                show_stroke = material.show_stroke 
                show_fill = material.show_fill

            # Bypass if neither are enabled.
            if not show_stroke and not show_fill:
                continue

            if show_stroke:
                # This can be represented by a normal Quill stroke.
                stroke = make_normal_stroke(gp_stroke, material, thickness_scale, thickness_offset, config, quill_props, layer_sampler)
                if stroke is None:
                    continue
                drawing.data.strokes.append(stroke)
                drawing.bounding_box = quill_utils.bbox_add(drawing.bounding_box, stroke.bounding_box)

            if show_fill:
                # This requires special handling.
                stroke = make_fill_stroke(gp_stroke, material)
                if stroke is None:
                    continue
                drawing.data.strokes.append(stroke)
                drawing.bounding_box = quill_utils.bbox_add(drawing.bounding_box, stroke.bounding_box)

    # Animation frame list.
    if len(gpencil_layer.frames) == 1:
        # If there is a single frame don't create an animation.
        paint_layer.implementation.frames = [0]

    else:
        # If there is a frame by frame animation bake the blender timeline to the frame list.
        # Quill stores a fully expanded frame list.
        # e.g: [0, 1, 1, 1, 2, 2, 3, 3, 3]
        # Blender stores a map of key frames to frame numbers.
        # e.g: {0:0, 1:1, 2:4, 3:6]
        # Unlike Quill, Blender keeps the list ordered.
        scn = bpy.context.scene
        frame_start = scn.frame_start
        frame_end = scn.frame_end

        # Loop through the blender frames and assign the correct drawing.
        # We know the frame rates are matching at this point.
        paint_layer.implementation.frames = []
        current_gp_frame = 0
        for blender_frame in range(frame_start, frame_end + 1):

            # Check if we should switch to the next drawing.
            if current_gp_frame < len(gpencil_layer.frames) - 1:
                next_gp_frame_number = gpencil_layer.frames[current_gp_frame + 1].frame_number
                if blender_frame >= next_gp_frame_number:
                    current_gp_frame += 1

            paint_layer.implementation.frames.append(current_gp_frame)

    # Handle the case where the first key frame is not at the start of the timeline.
    # Modify the first visibility key frame.
    in_frame = gpencil_layer.frames[0].frame_number - bpy.context.scene.frame_start
    in_ticks = in_frame / bpy.context.scene.render.fps * ticks_per_second
    paint_layer.animation.keys.visibility[0].time = int(in_ticks)

    return paint_layer


def make_normal_stroke(gp_stroke, material, thickness_scale, thickness_offset, config, quill_props, surface_sampler):

    gpv3 = bpy.app.version >= (4, 3, 0)

    # Convert a Grease pencil stroke to a Quill stroke.
    thickness_factor = 1
    if not gpv3:
        stroke_thickness = max(gp_stroke.line_width + thickness_offset, 1)
        thickness_factor = (stroke_thickness * thickness_scale) / 1000

    disable_rotational_opacity = True

    # Default to Cylinder brush.
    brush_type = paint.BrushType.CYLINDER
    if config["greasepencil_brush_type"] == "ELLIPSE":
        brush_type = paint.BrushType.ELLIPSE
    elif config["greasepencil_brush_type"] == "CUBE":
        brush_type = paint.BrushType.CUBE
    elif config["greasepencil_brush_type"] == "RIBBON":
        brush_type = paint.BrushType.RIBBON

    # Ignore cap modes (ROUND, FLAT).
    # gpencil_stroke.start_cap_mode, gpencil_stroke.end_cap_mode.

    # Line type (material.mode): we only support "Line", not "Dots" or "Square"
    # Line style (material.stroke_style): we only support "Solid", not "Texture".

    # Line color (material.color).
    # Color model: in Grease pencil the final color of the point is a mix between
    # the vertex color and the material color, in Quill there is only one color.
    # We compute the rendered color and bake it in the Quill stroke point.
    # TODO: the color of all strokes on a layer can also be tinted via
    # GPencil > Layers > Adjustments > Tint Color + Factor.
    base_color = material.color

    # Export option for the normal orientation.
    normal_orientation_mode = quill_props.gp_stroke_orientation
    if normal_orientation_mode == 'SURFACE' and surface_sampler is None:
        normal_orientation_mode = 'CAMERA'
    
    point_count = len(gp_stroke.points)
    planar_normal = mathutils.Vector((0, 1, 0))
    camera_position = mathutils.Vector((0, 0, 0))

    if normal_orientation_mode == 'PLANE':
        planar_normal = get_planar_normal(gp_stroke, gpv3, point_count)
    elif normal_orientation_mode == 'CAMERA':
        camera_position = get_camera_position()
            
    bbox = quill_utils.bbox_empty()
    vertices = []
    
    for i in range(point_count):

        gp_point = gp_stroke.points[i]
        location = gp_point.position if gpv3 else gp_point.co
        p = transforms.swizzle_yup_location(location)

        if normal_orientation_mode == 'PLANE':
            normal = planar_normal
        elif normal_orientation_mode == 'SURFACE':
            normal = surface_sampler.sample(location)
        elif normal_orientation_mode == 'CAMERA':
            normal = (camera_position - p).normalized()

        # If guessing failed, fallback to up.
        if normal is None:
            normal = mathutils.Vector((0, 1, 0))
        
        tangent = compute_tangent(gp_stroke, i, p)

        # Mix between the vertex color and the base color.
        alpha = gp_point.vertex_color[3]
        beta = 1.0 - alpha
        color = (
            gp_point.vertex_color[0] * alpha + base_color[0] * beta,
            gp_point.vertex_color[1] * alpha + base_color[1] * beta,
            gp_point.vertex_color[2] * alpha + base_color[2] * beta)
        opacity = gp_point.opacity if gpv3 else gp_point.strength

        # Thickness
        if gpv3:
            # Failure case:
            # Creating a file in Blender 4.2 and setting thickness scale at the layer level
            # (Grease pencil > Data > Strokes > Thickness scale, and data: "pixel_factor").
            # When opening the file in Blender 4.3, this info is somehow retained and causes strokes
            # to be thicker or thinner than expected even with regards to the UI (brush circle is wrong).
            # When exporting we would need to apply that thickness scale as well but it's nowhere to be found.
            # Consequence: files created in 4.2 and imported in 4.3 and then exported to Quill will have a
            # wrong thickness if the original file used thickness scale.
            width = gp_point.radius + thickness_offset
        else:
            width = (gp_point.pressure / 2.0) * thickness_factor

        width = max(width, 0.00001)

        vertex = paint.Vertex(p, normal, tangent, color, opacity, width)
        vertices.append(vertex)
        bbox = quill_utils.bbox_add_point(bbox, p)

    # Add an extra vertex at the start if the stroke is marked "cyclic" (rectangle and circle tools)
    if (gpv3 and gp_stroke.cyclic) or (not gpv3 and gp_stroke.use_cyclic):
        vertex = paint.Vertex(vertices[0].position, vertices[0].normal, vertices[0].tangent, vertices[0].color, vertices[0].opacity, vertices[0].width)
        vertices.append(vertex)

    # Add extra vertices for caps if needed.
    # Heuristic:
    # - if the stroke already has a zero width extremities we don't do anything (assume it was imported from Quill).
    # - if the stroke was created with FLAT caps in Blender, we add end vertices with zero width.
    # - if the user disabled round caps in export settings, we also just add zero width extremities.
    # - otherwise it's round caps and we add a bunch of vertices to rebuild them.
    # This is independent of the export brush type.
    if vertices[0].width > 0:
        caps_type = "FLAT"
        has_round_caps = (gpv3 and gp_stroke.start_cap == 0) or (not gpv3 and gp_stroke.start_cap_mode == 'ROUND')
        if has_round_caps and config["greasepencil_match_round_caps"]:
            caps_type = "ROUND"
        add_caps(vertices, caps_type, bbox)

    id = 0
    return paint.Stroke(id, bbox, brush_type, disable_rotational_opacity, vertices)


def get_camera_position():
    # Get the camera position in world space.
    # If there is no camera, use the origin.
    scene = bpy.context.scene
    if scene.camera is not None:
        camera_position = scene.camera.matrix_world.to_translation()
        camera_position = transforms.swizzle_yup_location(camera_position)
        return camera_position
    else:
        return mathutils.Vector((0, 0, 0))


def get_planar_normal(gp_stroke, gpv3, point_count):
    # Guess the drawing plane by looking at 3 points from the stroke.
    # This assumes all the points are on the same plane (we don't fit a plane).
    # If the user has drawn a stroke in 3D space, or imported from Quill, they should not 
    # use that export option.
    eps = 0.000001
    start = gp_stroke.points[0].position if gpv3 else gp_stroke.points[0].co
    end = gp_stroke.points[-1].position if gpv3 else gp_stroke.points[-1].co

    if point_count >= 3:
        
        mid_idx = point_count // 2
        mid = gp_stroke.points[mid_idx].position if gpv3 else gp_stroke.points[mid_idx].co
        
        p = transforms.swizzle_yup_location(start)
        p2 = transforms.swizzle_yup_location(mid)
        p3 = transforms.swizzle_yup_location(end)

        v1 = p2 - p
        v2 = p3 - p
        
        planar_normal = (v1).cross(v2)

        if planar_normal.length_squared > eps:
            planar_normal.normalize()
        else:
            # Colinear
            direction = v1 if v1.length_squared > eps else v2
            planar_normal = get_arbitrary_normal(direction)
            
    elif point_count == 2:
        
        p = transforms.swizzle_yup_location(start)
        p2 = transforms.swizzle_yup_location(end)
        direction = p2 - p
        planar_normal = get_arbitrary_normal(direction)

    elif point_count == 1:
        # Single point, no orientation, fallback to up.
        planar_normal = mathutils.Vector((0, 1, 0))


def get_arbitrary_normal(v):
    # Return an arbitrary normal vector that is not colinear with v.

    eps = 0.000001
    if (v.length_squared < eps):
        return mathutils.Vector((0, 1, 0))

    v = v.normalized()

    x_axis = mathutils.Vector((1, 0, 0))
    y_axis = mathutils.Vector((0, 1, 0))
    z_axis = mathutils.Vector((0, 0, 1))

    # Pick the axis least aligned with v.
    dot_x = abs(v.dot(x_axis))
    dot_y = abs(v.dot(y_axis))
    dot_z = abs(v.dot(z_axis))

    if dot_x <= dot_y and dot_x <= dot_z:
        return v.cross(x_axis).normalized()
    elif dot_y <= dot_x and dot_y <= dot_z:
        return v.cross(y_axis).normalized()
    else:
        return v.cross(z_axis).normalized()


def compute_tangent(gp_stroke, i, p):

    gpv3 = bpy.app.version >= (4, 3, 0)

    # Compute the direction of the stroke at point i.
    epsilon = 0.0000001

    # First valid forward difference.
    forward = mathutils.Vector((0, 0, 0))
    for j in range(i + 1, len(gp_stroke.points)):
        location = gp_stroke.points[j].position if gpv3 else gp_stroke.points[j].co
        p2 = transforms.swizzle_yup_location(location)
        delta = p2 - p
        if delta.length >= epsilon:
            forward = delta.normalized()
            break

    # First valid backward difference.
    backward = mathutils.Vector((0, 0, 0))
    for j in range(i - 1, -1, -1):
        location = gp_stroke.points[j].position if gpv3 else gp_stroke.points[j].co
        p2 = transforms.swizzle_yup_location(location)
        delta = p - p2
        if delta.length >= epsilon:
            backward = delta.normalized()
            break

    # Average
    yaxis = forward + backward
    if yaxis.length >= epsilon:
        return yaxis.normalized()

    # If that's still zero, go for a desperate solution - overal stroke direction + noise.
    last_location = gp_stroke.points[-1].position if gpv3 else gp_stroke.points[-1].co
    first_location = gp_stroke.points[0].position if gpv3 else gp_stroke.points[0].co
    last = transforms.swizzle_yup_location(last_location)
    first = transforms.swizzle_yup_location(first_location)
    yaxis = (last - first + mathutils.Vector((0.000001, 0.000002, 0.000003))).normalized()
    return yaxis


def add_caps(vertices, caps_type, bbox):

    # Create the caps if needed.
    # We assume both start and end caps are the same, it's seemingly impossible to
    # set different start and end cap types from Blender UI.

    # If the first point already has zero width we assume this is already
    # imported from Quill and we don't need to add caps.
    if vertices[0].width == 0:
        return

    round_cap_segments = 5

    if caps_type == 'FLAT':

        # Flat cap: add a single vertex at the start and end with zero width.
        # Note: we extend the stroke by a small length on each side.
        # If we set the extra points exactly at the same location as the current end points
        # it behaves badly when imported back.

        # Start cap
        p = vertices[0].position - (vertices[0].tangent * vertices[0].width / 10)
        normal = vertices[0].normal
        tangent = vertices[0].tangent
        color = vertices[0].color
        opacity = vertices[0].opacity
        width = 0
        vertex = paint.Vertex(p, normal, tangent, color, opacity, width)
        vertices.insert(0, vertex)

        # End cap
        p = vertices[-1].position + (vertices[-1].tangent * vertices[-1].width / 10)
        normal = vertices[-1].normal
        tangent = vertices[-1].tangent
        color = vertices[-1].color
        opacity = vertices[-1].opacity
        width = 0
        vertex = paint.Vertex(p, normal, tangent, color, opacity, width)
        vertices.append(vertex)

    elif caps_type == 'ROUND':

        def make_hemisphere(vertices, start_index, end_index, radius, count):
            # Create intermediate points to make a hemisphere.
            # start_index is at the base of the hemisphere.
            extra_vertices = []
            for i in range(count):
                k = (i+1)/(count+1)
                dir = (vertices[end_index].position - vertices[start_index].position).normalized()
                p = vertices[start_index].position + dir * (k * radius)
                dist = (p - vertices[start_index].position).length
                angle = math.acos(dist / radius)
                width = math.sin(angle) * radius

                normal = vertices[start_index].normal
                tangent = vertices[start_index].tangent
                color = vertices[start_index].color
                opacity = vertices[start_index].opacity

                vertex = paint.Vertex(p, normal, tangent, color, opacity, width)
                extra_vertices.append(vertex)

            return extra_vertices

        # Start cap
        p = vertices[0].position - (vertices[0].tangent * vertices[0].width)
        normal = vertices[0].normal
        tangent = vertices[0].tangent
        color = vertices[0].color
        opacity = vertices[0].opacity
        width = 0
        vertex = paint.Vertex(p, normal, tangent, color, opacity, width)
        vertices.insert(0, vertex)
        bbox = quill_utils.bbox_add_point(bbox, p)
        extra_vertices = make_hemisphere(vertices, 1, 0, vertices[1].width, round_cap_segments)
        for i in range(len(extra_vertices)):
            bbox = quill_utils.bbox_add_point(bbox, extra_vertices[i].position)
            vertices.insert(1, extra_vertices[i])

        # End cap
        p = vertices[-1].position + (vertices[-1].tangent * vertices[-1].width)
        normal = vertices[-1].normal
        tangent = vertices[-1].tangent
        color = vertices[-1].color
        opacity = vertices[-1].opacity
        width = 0
        vertex = paint.Vertex(p, normal, tangent, color, opacity, width)
        vertices.append(vertex)
        bbox = quill_utils.bbox_add_point(bbox, p)
        extra_vertices = make_hemisphere(vertices, len(vertices) - 2, len(vertices) - 1, vertices[-2].width, round_cap_segments)
        for i in range(len(extra_vertices)):
            bbox = quill_utils.bbox_add_point(bbox, extra_vertices[i].position)
            vertices.insert(len(vertices) - 1, extra_vertices[i])


def make_fill_stroke(gp_stroke, material):
    return None
