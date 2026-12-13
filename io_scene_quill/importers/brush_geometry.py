import math
from typing import NamedTuple

from ..model.paint import BrushType

# Brush definitions and templates for importing Quill brushes into Blender.

class BrushGeometry(NamedTuple):

    # Number of vertices making up the cross-section of the brush.
    resolution: int

    # Aspect ratio of the brush cross-section.
    aspect: float

    # Vertices making up the cross-section of the brush on the unit circle.
    cross_section: tuple

    # Relative indices of the vertices making up the faces of the brush geometry.
    face_template: tuple


def make_brush_geometry(resolution, aspect=1.0, offset=0, closed=True):
    
    sector = 2 * math.pi / resolution
    cross_section = tuple(
        (
            math.cos(u * sector + offset),
            math.sin(u * sector + offset),
        )
        for u in range(resolution)
    )

    face_count = resolution if closed else resolution - 1
    face_template = []
    for u in range(face_count):
        next_u = (u + 1) % resolution
        face_template.append([u, next_u, next_u + resolution, u + resolution])

    return BrushGeometry(resolution, aspect, cross_section, face_template)


BRUSH_GEOMETRY = {
    BrushType.CYLINDER: make_brush_geometry(resolution=7),
    BrushType.ELLIPSE: make_brush_geometry(resolution=7, aspect=0.3),
    BrushType.CUBE: make_brush_geometry(resolution=4, offset=-0.75 * math.pi),
    BrushType.RIBBON: make_brush_geometry(resolution=2, closed=False),
}

BRUSH_GEOMETRY[BrushType.UNKNOWN] = BRUSH_GEOMETRY[BrushType.RIBBON]

