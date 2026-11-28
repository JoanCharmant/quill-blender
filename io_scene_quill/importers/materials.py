import bpy

def create_diffuse(name):
    """Creates a basic Diffuse BSDF and bind vertex colors"""

    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()

    node_vc = nodes.new(type="ShaderNodeVertexColor")
    node_vc.layer_name = "rgba"
    node_vc.location = 0, 0

    node_bsdf = nodes.new(type="ShaderNodeBsdfDiffuse")
    node_bsdf.location = 200, 0

    node_output = nodes.new(type="ShaderNodeOutputMaterial")
    node_output.location = 400, 0

    material.node_tree.links.new(node_vc.outputs["Color"], node_bsdf.inputs["Color"])
    material.node_tree.links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    return material


def create_principled(name):
    """Creates a Principled BSDF and bind vertex colors"""

    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()

    # Main shader
    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = 460, 100
    node_bsdf.inputs["IOR"].default_value = 1.0

    # Vertex colors input
    node_vc = nodes.new(type="ShaderNodeVertexColor")
    node_vc.layer_name = "rgba"
    node_vc.location = 0, 100

    # Info node to get the object color where we stored layer opacity.
    node_info = nodes.new(type="ShaderNodeObjectInfo")
    node_info.location = 0, -40
    
    # Multiply vertex opacity by layer opacity.
    node_alpha = nodes.new(type="ShaderNodeMath")
    node_alpha.operation = 'MULTIPLY'
    node_alpha.location = 220, 40

    # Normals, fixed to a single direction to "flatten" the paint strokes.
    node_normal = nodes.new(type="ShaderNodeNormal")
    node_normal.location = 0, -240
    node_normal.outputs[0].default_value = (0, 0, 1)
    
    # Output
    node_output = nodes.new(type="ShaderNodeOutputMaterial")
    node_output.location = 760, 100

    # Noodles connecting everything.
    material.node_tree.links.new(node_vc.outputs["Alpha"], node_alpha.inputs[0])
    material.node_tree.links.new(node_info.outputs["Alpha"], node_alpha.inputs[1])
    material.node_tree.links.new(node_vc.outputs["Color"], node_bsdf.inputs["Base Color"])
    material.node_tree.links.new(node_alpha.outputs["Value"], node_bsdf.inputs["Alpha"])
    material.node_tree.links.new(node_normal.outputs["Normal"], node_bsdf.inputs["Normal"])
    material.node_tree.links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    # Transparency mode.
    # Material > Settings > Render method > Dithered.
    material.surface_render_method = "DITHERED"

    return material