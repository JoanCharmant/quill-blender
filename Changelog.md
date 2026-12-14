# Changelog


## 1.8.1

Importer
- Added progress indicator on the cursor while importing.
- Paint layers: improved loading performances.
- Fix: Model layers and Groups could fail to import correctly.
- Fix: the frame rate of the scene could be incorrectly modified during model import.

Exporter:
- Wireframe: export vertex colors.

## 1.8.0

Updated minimum version to Blender 4.3.0.

Importer

- Support the full animation model for transform keys, either as baked or sparse key frames.
- Baked mode: support for pivot not located at the origin.
- Key frames mode: transform key frames inside loops are keyed once and repeated with a modifier.
- Key frames mode: layers inside clips fall back to baked mode.
- Support layer opacity, including inherited opacity from parent groups and animated opacity.
- Support opacity for Mesh, Grease Pencil, Images, Models and Sound layers (volume control).
- Option to import the color palette from the Quill state file.
- Fix: camera field of view was wrong.
- Fix: rotations now use quaternions to avoid flip issues.
- Fix: transform keys could be using the wrong frame rate.
- Fix: animated root layer rotation could be wrong.
- Fix: animated cameras and viewpoints scale could be wrong.
- Removed lipsync import system based on file name matching. Use the new operator instead.

Exporter

- Grease Pencil: export options are now on each Grease Pencil object instead of the export dialog.
- Grease Pencil: new option to use the nearest face of a reference mesh to orient the strokes.
- Grease Pencil: new option to set the resolution of round caps.
- Grease Pencil: export the outline of fill objects as a ribbon stroke.
- Wireframe: support exporting Keymesh animations.
- Camera: support for sensor fit and sensor width and height.
- Export of Quill.json is now closer to what Quill produces.
- Fix: grease Pencil round caps geometry was slightly incorrect.
- Fix: camera field of view was wrong.


Operators

- New operator on meshes to create a Grease Pencil object and configure it for surface painting.
- New operator on meshes to import a Moho .dat lipsync file and apply it to a Keymesh object.


## 1.7.0

Importer
- Picture layers: import image from the original file.
- Picture layers: restore image data from the QBin file if the original file is no longer available.
- Model layers: import mesh from the original file.

Exporter
- Fix: groups were exported as sequences instead of normal groups.


## 1.6.1

Exporter
- Fix export of Grease Pencil paint strokes that are perfectly vertical.


## 1.6.0

Importer
- Import lipsync data from Papagayo/Moho .dat format and apply it to keymesh target layer.
- Import sound data into the sound layer structure and write it on export.
- Import picture data of viewpoint thumbnails and write it on export.

Exporter
- Fix export of Grease Pencil for Blender 5.10.
- Export speaker objects if they were created by the importer.


## 1.5.1

Exporter
- Armature: avoid exporting unecessary key frames.

## 1.5.0

Importer
- Fix: import of the ease in/out interpolation mode was broken.

Exporter
- Armature: export a hierarchy of layers creating a rigged stick figure.
- Armature: export animation to key frames.
- Grease Pencil: guess stroke orientation.
- Grease Pencil: support all Quill brush types.
- Grease Pencil: do not export hidden layers.
- Grease Pencil: fix cyclic strokes.


## 1.4.3

- Fix round trip for group layers with multiple children.


## 1.4.2

- Fix: the add-on could not be installed on versions prior to 4.5.0.


## 1.4.1

Importer
- Fix: importing scenes with model layers could fail.


## 1.4.0

Importer
- Fixes for Blender 5.0.0.
- Added option to auto-configure solid shading to match Quill.
- Added option to select which layer types are imported.
- Added option to not include groups with no children.
- Mesh: keep track of the Quill scene, layer and drawing the mesh was imported from.
- Mesh: if the Keymesh add-on is installed, convert Paint layers to animated Keymesh objects.
- Support sound layers. Create a speaker object and sound strips in the sequence editor.
- Sound layers: if the original audio file is not found, extract the sound data from the QBIN data into a local .wav file.
- Viewpoints: increased field of view of the created camera.

Exporter
- When exporting Mesh objects imported from Quill, use the original Quill drawing.
- When exporting Empty objects imported from Quill paint layers, reconstruct the animation.
- When exporting Keymesh objects containing blocks imported from Quill, use the original Quill drawings and reconstruct the animation.


## 1.3.1

Importer
- Fix: local time calculation could result in an out of bound error.
- Fix: non-looping paint layer were always imported as looping.
- Fix: paint layers with single-frame clips were hidden.


## 1.3.0

Importer
- Option to import paint layers as Curve objects.
- Mesh: option to generate UVs when importing.
- Mesh: support for looping and clips in sequences and visibility spans in groups.

Exporter
- Export Blender Image references to Image layers.


## 1.2.0

Importer
- Grease Pencil: support frame by frame animation and looping.
- Support image layers.
- Improved handling of scenes where the existing Blender scene starts after frame 1.

Exporter
- Export Blender cameras as Quill cameras instead of spawn areas.
- Export animated transforms.
- Always include empties on export since they are used for hierarchy.
- Added option to not include groups with no children.
- Added option to export Grease Pencil as Ribbon strokes, facing up.
- Made matching round caps of Grease Pencil optional.
- Sanitize layer names before exporting.


## 1.1.1

- Fixes for Grease Pencil v3
- Fix crash when importing as mesh in Blender 4.3


## 1.1.0

Importer
- Support transform keyframes.
- Support visibility keyframes.
- Mesh: support frame by frame animation and looping.
- Mesh: basic support for clips and offsets at the paint layer level.
- Mesh: fix normals orientation.

Exporter
- Grease Pencil: export frame by frame animations to Quill.
- Grease Pencil: support layer-level transform.
- Grease Pencil: generate round and square caps.
- Grease Pencil: support single-point round cap strokes.
- Grease Pencil: fixed Grease Pencil width.
- Grease Pencil: support thickness scale.
- Grease Pencil: fixed last vertex was not exported.
- Grease Pencil: fixed exception on GP objects with no material.
- Fixed stroke Id in exported qbin.
- Fixed normals and tangent when exporting.


## 1.0.0

First official release. No changes compared to 0.0.4.


## 0.0.4

Importer
- Import Camera layers as Blender Camera objects.
- Fixed some corner cases in Mesh importer that weren't tesselated correctly.
- Fixed importing into non default Collection.

Exporter
- Export armatures as sticks.
- Fixed exported files could not be loaded in Quill.
- Fixed export of armatures.


## 0.0.3

Importer
- Import Paint layers as Mesh objects.
- Create a shared material for linking vertex colors and alpha.
- Fixed flip transforms.


## 0.0.2

Importer
- Improved UI with foldable panels.

Exporter
- Export Grease pencil to paint layers.
- Export Armatures to paint layers.
- Export Mesh wireframe to paint layers.


## 0.0.1

Importer
- Import the Quill layer hierarchy as Blender objects under a "Root" object.
- Import Paint layers as Grease pencil objects.
- Chain of transforms.
- Vertex colors.
- Import Viewpoint layers as Blender cameras.
- Other assets are converted to empty layers of some type.
- Options to include or exclude hidden layers and viewpoints.







