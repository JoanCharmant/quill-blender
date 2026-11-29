# Add Grease Pencil

This operator creates a new Grease Pencil object and configures it to draw on this mesh and use its surface normals for Quill export.

The intended workflow is to import a Quill scene as Mesh and draw details on the surface using Grease Pencil. During export the Grease Pencil will be converted to Ribbon strokes aligned with the underlying Mesh surface. 

It can also be used on meshes coming from other sources or natively created in Blender.

![](images/operators-mesh-example3.jpg)

Left: Quill object imported as Mesh. Right: Grease Pencil strokes drawn on the mesh.

## What it does
- Creates a Grease Pencil object with the name of the Mesh plus a _GP suffix.
- Configures the Grease Pencil object:
    - use vertex colors
    - set Stroke Placement to `Surface` with an Offset of `0.005 m`.
- Configures the Quill properties on the Grease Pencil object:
    - export `Ribbon` strokes
    - orientation mode `Surface`
    - use the source mesh as reference.
- Enter draw mode.

At this point you should be ready to start drawing on the mesh.

## Limitations

The Grease Pencil feature of drawing on top of a mesh is not perfect, sometimes the strokes ends up partly below the surface. Usually if you see the stroke clipping through the surface in Blender it will also clip through when exported to Quill.

To mitigate this you can 
- increase the surface offset
- increase Post-Processing > Smooth
- try to draw perpendicularly to the surface


## Source mesh

When Grease Pencil is configured to draw in `Surface` mode it will draw on *any* mesh under it, not just the one selected in the Quill properties. 

The exporter on the other hand will only consider the mesh referenced in the Quill properties panel to calculate the normals. If your Quill object is in multiple layers you should make a merged copy first and use the operator on that. Or you should create one Grease Pencil object per source layer.
    
## Animation

Frame by frame animation is not supported at this point. 

For key frame animation, if the mesh is in a group that moves with transform keys it should work. The Grease Pencil object will be created next to it and will inherit the motion.


## Export

Once you are done drawing you can export the scene as usual. The Grease Pencil strokes will be converted to Quill strokes and oriented according to the underlying mesh surface.

You could either export just the Grease Pencil object and import it into the original or export the whole scene with the Grease Pencil object included.

