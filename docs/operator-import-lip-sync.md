# Import Lip Sync

⚠️ This operator requires the [Keymesh add-on](https://extensions.blender.org/add-ons/keymesh/) and is only enabled on meshes that have Keymesh frames (imported from animated paint layers).

This operator imports a Moho .dat file and animates the Keymesh drawings to match the lip sync.

It doesn't do the lip sync itself, you should have done the actual synchronization in Papagayo-NG or another software and exported a .dat file in Moho format.

The .dat file is a simple text file with a list of (frame index -> mouth shape code) pairs.

You can follow along the steps below with the following example Quill scene and .dat file provided by llazzllo:

[Sync_Test_Mouths.zip](samples/Sync_Test_Mouths.zip)

## Preparing the Quill scene

- In Quill create a layer for the mouth shapes drawings.
- The mouth drawings don't have to be located at the origin or anything, put them in location on top of the face.
- Each mouth shape should be a separate drawing in the layer (key frame).
- You **MUST** use the following order for the mouth shape drawings, see below for the meaning of each code.
    - "AI", "O", "E", "U", "etc", "L", "WQ", "MBP", "FV", "rest"

Your Quill scene should look like this:

![](images/operators-lipsync-quill.jpg)

When you import the Quill scene into Blender it will look like this:

![](images/operators-lipsync-blender4.png)

At this point the timeline has the reference mouth shapes frames imported from Quill, one after the other.

## Using the operator

Go to the object properties panel (orange square) on the Mouth layer and click the "Import Lip Sync" button.

![](images/operators-lipsync-blender6.png)

Select the .dat file and click "Import Lip Sync".

The Keymesh drawings will be animated to match the content of the file.

![](images/operators-lipsync-blender5.png)



## Mouth shapes reference

The mouth shapes are based on the Preston Blair set.

![](images/Preston-Blair-Phoneme-Series-Gary-C-Martin-CGI.png)

You can find more info on Gary C Martin website: [https://www.garycmartin.com/mouth_shapes.html](https://www.garycmartin.com/mouth_shapes.html)

Remember that the drawings need to be in a specific order in the Quill layer.

- "AI", "O", "E", "U", "etc", "L", "WQ", "MBP", "FV", "rest"

We don't have a way to name individual drawings in Quill so the order is the only way to know which drawing corresponds to which mouth shape.

You can rename the drawings in Blender on the Keymesh object by double-clicking on the name in the Frame Picker. Do not re-order the drawings before applying the operator.


## How to create the .dat file

You can use Papagayo-NG to perform the synchronization and export the .dat file.

