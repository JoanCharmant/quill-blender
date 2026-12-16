# Exporting Blender scenes

This page details the supported features when exporting Blender scenes to Quill using the addon.

Features are listed from the point of view of Blender.

The following key is used:
- ✅: full support
- ⚠️: partial support
- ❌: not supported

## Scene hierarchy
Blender organizes the scene into hierarchies of objects.

The following object types are supported when exporting Blender scenes:

| Feature |Status|
| ------------- |:---:|
| Mesh | ⚠️¹ ² |
| Curve | ❌² |
| Surface    | ❌ |
| Metaball  | ❌ |
| Text  | ❌² |
| Volume  | ❌ |
| Point cloud | ❌ |
| Grease Pencil  | ⚠️ |
| Armature  | ⚠️ |
| Lattice  | ❌ |
| Empty  | ✅ |
| Image  | ⚠️ |
| Light  | ❌ |
| Light probe  | ❌ |
| Camera  | ✅ |
| Speaker  | ❌ |
| Force field  | ❌ |
| Collection instance  | ❌ |

¹ If a mesh object was imported from Quill, it is exported back as its original Quill strokes. Otherwise it is exported as brush strokes of its wireframe (not a Model layer).

² Mesh, Curve and Text objects can be converted to Grease Pencil objects using Blender built-in converters and then exported to Quill. For Text, only the outline of the characters is converted.

### Object relationships

Blender supports parent-child relationships between arbitrary objects. When exporting to Quill only Empty objects become layer groups, preserving the hierarchy of their children. Other relationships like meshes parented to other meshes or meshes parented to armatures are not currently preserved (the children are not exported).


## Empty

Empty objects are converted to layer groups and their children are processed recursively.

Empty objects with the subtype "Image" are exported to Image layers.

## Camera

Camera objects are converted to Quill cameras.

| Feature |Status|
| ------------- |:---:|
| Lens type | ⚠️¹ |
| Field of view | ✅ |
| Lens unit | ✅ |
| Shift X, Y | ❌ |
| Clipping distance | ❌ |
| Sensor fit | ✅ |
| Sensor width, height | ✅ |

¹ Only the perspective camera type is supported.


## Grease Pencil

Grease pencil is the Blender feature closest to Quill painting model. The addon tries to convert Grease Pencil objects to Quill paint layers with corresponding data.

### Grease Pencil Quill export properties
Each Grease Pencil object has its own export options found in the Object properties (orange square), under the "Quill" header.

![](images/export-gpencil.png)

**Brush type**

The Quill brush type used for all the strokes of that Grease Pencil object.

**Stroke Orientation**

How the strokes are oriented in 3D space. Especially relevant for Quill brush types that have a flat side like Ribbon, Cube and Ellipse.

The options are:
- Stroke Plane: The strokes are assumed to be drawn on a plane and the orientation of the plane is calculated and used for all the strokes so that the flat side matches the plane. For example you can use this to paint on the floor plane with a ribbon brush.
- Mesh Surface: The strokes are assumed to be drawn on a mesh surface using Blender's Stroke Placement option "Surface". The orientation of the nearest face of the mesh is used for each stroke so that the flat side matches the face. For example you can use this to paint details on an imported Quill object.
- Camera Facing: The flat side of the strokes is oriented to face the camera.


**Reference Mesh**

If the option "Mesh Surface" is selected for Stroke Orientation, you must select a reference mesh object. The nearest face of this mesh is used to orient the strokes.

**Match Round Caps**

If the Grease Pencil strokes were created with round caps in Blender, the exporter will add extra vertices at each end of the strokes to make them round in Quill and match the Blender visual appearance.

**Round Cap Resolution**

If Match Round Caps is enabled, this option controls the number of intermediate vertices added per round cap. Higher values produce smoother caps but increase the number of vertices.

**Fill Outline Width**

If the Grease Pencil drawings contains fills, the exporter will create a ribbon stroke of their outline. This option controls the width of the ribbon stroke.

### Grease Pencil layers

A Grease Pencil object can contain several layers with their own transform. To support this the exporter creates a Quill Layer Group and converts each GP layer to a separate Quill paint layer.

#### Layers

| Feature |Status|
| ------------- |:---:|
| Blend mode | ❌ |
| Opacity | ✅ |
| Light | ❌ |
| Masks | ❌ |
| Transform | ✅ |
| Adjustments | ⚠️¹ |
| Relations | ❌ |

¹ Under Adjustments, Stroke Thickness is supported, it applies an offset to the thickness of all strokes of the layer. Tint color and Tint factor are not supported.

#### Stroke order

The option Data > Settings > Stroke Depth Order is ignored. Quill corresponds to `3D location`, not `2D layers`.

### Grease Pencil vertex data

| Feature |Status|
| ------------- |:---:|
| Width | ✅ |
| Color | ✅ |
| Opacity | ✅ |

Grease Pencil doesn't have a concept of "normal" for vertices while Quill uses it to rotate the cross section of the brushes (particularly evident for Ribbon and Cube brushes) and for directional opacity. In Quill this is based on the orientation of the controller.

### Grease Pencil material

Each stroke can use a specific [material](https://docs.blender.org/manual/en/latest/grease_pencil/materials/properties.html). This is what controls the visual aspect of the stroke in Blender.

Exporting Grease Pencil objects that don't have any material is not supported. Such objects may be created when converting from other Blender object types like Text for example. You must add a default material prior to exporting.

![](images/gp-material-surface.png)


#### Stroke component

| Feature |Status|
| ------------- |:---:|
| Line type: Line | ✅ |
| Line type: Dots | ❌ |
| Line type: Square | ❌ |
| Line style: Solid | ✅ |
| Line style: Texture | ❌ |
| Base color | ✅ |
| Hold out | ❌ |
| Self overlap | ❌ |

The final color is a mix between the base color and the vertex color.

#### Fill component

Fills don't exist as such in Quill. The exporter creates a ribbon stroke of the outline of the fill.


### Grease Pencil stroke caps

Stroke caps data is handled differently between Blender and Quill. In Blender the caps type information is a property of the stroke and is only handled at render time. Quill on the other hand doesn't store cap information separately, caps are created with an extra vertex of zero width. This difference is problematic for round-tripping.

To emulate Grease Pencil caps the exporter can add extra vertices at each end of the stroke. It only does this if the first vertex doesn't already have a zero width to try to detect round tripping. Note: The importer always configure imported Quill strokes using `Round` cap mode.

### Grease Pencil frame by frame animation

Each Grease Pencil layer can have multiple key frames with independent drawings for frame by frame animation. These are exported to Quill drawings.

| Feature |Status|
| ------------- |:---:|
| Frame rate | ✅ |
| Frame range | ✅ |
| Key frames | ✅ |
| Frame hold | ✅ |
| Empty key frame | ✅ |

### Grease Pencil visual effects

Grease pencil effects (blur, glow, wave distortion, etc.) are not supported.


## Mesh

Meshes that were created in Blender are converted to a wireframe representation. Each edge of each polygon is converted to a paint stroke. Vertex colors are transferred to the corresponding strokes.

Meshes that were imported from Quill are exported back as their original Quill strokes.

Non-uniform scaling is not supported in Quill. You should apply the scale before exporting. (Menu Object > Apply > Scale).

💡 Another way to export mesh wireframes is to use Blender built-in converter: with the mesh object selected, menu Object > Convert > Grease Pencil. This way you can tweak the grease pencil stroke width and color before the actual export. The Fill layer will not be exported.

⚠️ There is a limit to what Quill will accept as the total number of strokes in a single layer, probably around 200K strokes. If Quill freezes on import it's probably over quota. This can happen when converting heavy meshes.


## Armature

Armature objects (hierarchies of bones) are converted to a matching hierarchy of groups and layers in order to create a "rig".
Each bone is converted to a group with the appropriate transform and pivot, and a representation of the bone is created on a paint layer parented to the group.

Animation of the armature is exported as transform key frames. Key frames are generated for the length of the Blender timeline at the moment of the export. If the option `Animation` is unchecked in the export dialog only the pose of the current frame is exported.

The bones can be created as octahedral or stick-like paint strokes. The color of the generated strokes is random.

## Image

Blender supports adding Image references via Add > Image > Reference or Add > Empty > Image. Both methods result in an object of type "Empty" with a subtype "Image". These are converted to image layers at the corresponding location, orientation and scale.

| Feature |Status|
| ------------- |:---:|
| Size | ✅ |
| Offset | ❌ |
| Single image | ✅ |
| Image sequence | ❌ |
| Movie | ❌ |
| Generated | ✅ |
| UDIM tiles | ❌ |

For Image sequences and Movies the image exported is the one displayed in the Blender viewport at the moment of the export.

## Animation

Blender has many animation features, some are acting on the object transform and others on vertex positions or attributes. Generally speaking the features acting on the transform are supported for all object types and the features acting on vertices are only supported for Grease Pencil, if at all.

| Feature |Status|
| ------------- |:---:|
| Animated transform (key frames) | ✅ |
| Parenting to animated object | ✅ |
| Parenting to armature bones| ⚠️ |
| Deformation from armature (weight painting) | ⚠️ |
| Lattice | ❌ |
| Constraints (Follow Path, Track To, etc.) | ✅ |
| Drivers | ✅ |
| Shape keys | ❌ |
| Mesh caches (Alembic) | ❌ |
| Grease Pencil frame by frame | ✅ |

The exporter implements transform-based animation by creating a key frame at each frame and reading the final resulting value calculated by Blender.

For example you can have an Empty object with a constraint of type "Follow Path" and attach it to a Bezier curve animated over 100 frames, and further animate the time mapping of the Bezier curve to produce a non linear speed ramp along the path. The exporter will create a Group layer for the Empty, add key frames covering the entire Blender scene range, and update the transform at each key frame to match the motion of the Empty. If you have a camera or any other supported object inside the empty it will be carried along.

For bone deformation it is only for Grease Pencil objects and you have to bake the animation to Grease Pencil frames. Select the GP object, object mode, menu Object > Animation > Bake object transform to Grease Pencil. This creates a new Grease Pencil object with the deformation animation baked into frames (both transform and vertices) and this is exported to frame by frame drawings.

Similarly certain modifiers of Grease Pencil are acting on vertices like "Noise" or "Build". You also need to bake the animation to Grease Pencil frames before exporting. (Note: this is not the same as "Applying" the modifier).



## Export dialog

![](images/export-dialog.png)

### Include

**Object Types**

Types of objects exported: Grease Pencil, Camera, Mesh, Armature, Image, Speaker.

Empties are always exported since they are used for hierarchy. All other object types aren't exported.

Speaker objects are only exported when they come from a Quill scene.

**Limit to**

Behavior when exporting objects

- Selected Objects: only the selected object(s) are exported.
- Visible Objects: only the objects visible in the viewport are exported.
- Non-empty: This is only for Groups (created from blender object type "Empty"). When this option is checked they are only added to the Quill scene if they have children layers. This is useful for example when you only export a certain type of objects like cameras and you don't want to have the rest of the hierarchy coming along.

### Mesh Wireframe

Mesh objects are converted to their wireframe. These options control the generation of the wireframe paint strokes.

**Width**

Width of paint strokes

**Resolution**

Density of paint strokes, in number of points per stroke.

### Armature

Armature objects are converted to rigs.

**Bone shape**
- Octahedral
- Stick

**Animation**

If true the animated poses are converted to key frames. Otherwise only the pose of the current frame is exported.

**Interpolation**

If Animation is enabled this sets the interpolation type for key frames in Quill. The options are: Stepped or Linear.
