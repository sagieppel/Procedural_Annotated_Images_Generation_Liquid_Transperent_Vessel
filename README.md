# Generate annotated images of transparent vessels

This procedural generator creates images of transparent vessels for the [TransProteus dataset](https://arxiv.org/pdf/2109.07577.pdf). You can use the dataset to train models to predict 2D segmentation masks and 3D shapes (via depth maps) of a vessel's contents from a single image.

The generator creates random vessel shapes and uses randomly selected HDRI environments for lighting and backgrounds. It fills each vessel with simulated liquid, a flat-topped mesh representing still liquid, or randomly selected objects from collections such as Objaverse or ShapeNet. The project includes sample objects and HDRI environments so you can get started right away.

Each sample shows the vessel with its contents and the contents alone. It also includes segmentation masks, depth and normal maps, camera parameters, and material properties. You can also export 3D meshes of the vessel and its contents.

For more details, see the paper [Predicting 3D shapes, masks, and properties of materials, liquids, and objects inside transparent containers, using the TransProteus CGI dataset](https://arxiv.org/pdf/2109.07577).

### **Updated for Blender 5.3



![Examples from the dataset](Figure1.jpg)


# How to use

## Requirements

1. Install Blender 5.3 or later.
2. You can render on a CPU. A compatible GPU can speed up rendering.
3. The project includes sample HDRI environments, object meshes, and PBR materials. For more variety, download HDRI environments from [Poly Haven](https://polyhaven.com/), objects from [ShapeNet](https://shapenet.org/), and PBR materials from [Vastexture](https://sites.google.com/view/infinitexture/home).

## Run from Blender

Open [DatasetGeneration.blend](DatasetGeneration.blend) in Blender. Adjust the settings at the top of the embedded `main.py` script, then click **Run Script** in the Text Editor. The script runs `Generator.py` directly in your Blender session and saves each sample in a numbered folder under `Output/`.

Blender's interface pauses during generation. When the run finishes, the last sample is active in a new scene. Use the scene selector to return to your original scene.

The scripts embedded in the `.blend` file are independent of the external Python files. Editing one copy leaves the other unchanged. When you run the embedded `main.py`, Blender uses the embedded scripts, including any unsaved edits, and ignores the external files.

## Run from the command line

The generator uses the Cycles renderer, Mantaflow for liquid simulation, and glTF support bundled with **Blender 5.3**. It builds the scene, shaders, world, and compositor in Python. No extra packages, add-ons, or custom startup files are required.

From the project folder, run any one of these commands.

```sh
./Run.sh

python main.py

blender -b --factory-startup --python-exit-code 1 -P main.py
```


By default, each command generates one **FlatLiquid** sample at 512 × 512 pixels with 32 Cycles samples per pixel. The first sample goes into `Output/0/`. Later runs use the next available numbered folder and leave existing data intact.

The Python and shell launchers look for `blender` on your system's `PATH` (should be available if Blender is installed).

This can also run from within bldner by opening in [DatasetGeneration.blend](DatasetGeneration.blend) in Blender and going to '''Scripting->main.py->Run Script''' (Note that Blender GUI will stop responding until the script is finish running). 

# Generation modes

Use `--mode` on the command line or set `MODE` in the embedded `main.py` script to choose what goes inside the vessel.

- **FlatLiquid** fills the lower part of the vessel with a flat-topped mesh to represent still liquid and renders frame 0.
- **Objects** places one or more randomly selected meshes inside the vessel and renders frame 0.
- **Liquid** bakes a Mantaflow liquid simulation from frame 1 through the last requested frame. By default, it saves frames 30, 65, 100, and 150 at a grid resolution of 64. Since its real liquid simulation baking can take several minutes. The generator removes its temporary cache after extracting the meshes.

To run a specific mode from the command line, use one of these commands.

```sh
./Run.sh --mode FlatLiquid
./Run.sh --mode Objects
./Run.sh --mode Liquid
```

* ***./Run.sh*** can be replaced by ***python main.py***

For a short simulation, use the following command.

```sh
./Run.sh --mode Liquid --frames 1 6 --fluid-resolution 32 --size 128 --samples 2
```

You can pass the same arguments to `python main.py`. When running Blender directly, use `--` to separate Blender options from generator options.

```sh
blender -b --factory-startup --python-exit-code 1 -P main.py -- --mode Objects --count 3
```

## Parameters

Pass these parameters on the command line. In Blender, set `MODE`, `COUNT`, `SIZE`, and `SAMPLES` at the top of the embedded `main.py` script. Use `EXTRA_ARGS` for the remaining parameters.

| Parameter | Default | What it does |
| --- | --- | --- |
| `--mode` | `FlatLiquid` | Chooses what fills the vessel. Use `FlatLiquid` for still liquid, `Objects` for imported meshes, or `Liquid` for simulated liquid. |
| `--count` | `1` | Sets how many new scenes to generate. Each scene gets its own numbered folder. |
| `--output` | `Output/` | Sets the folder where the generator saves all new scenes and their annotations. |
| `--seed` | Random | Sets the random seed for scene generation. Reuse the same seed, settings, and assets to reproduce a scene. Valid values range from 0 to 4294967295. |
| `--size` | `512` | Sets both the width and height of each image in pixels. For example, `--size 900` produces 900 × 900 images. |
| `--samples` | `32` | Sets the number of Cycles samples per pixel. Higher values reduce noise but increase rendering time. |
| `--frames` | `30 65 100 150` | Selects which frames to render in `Liquid` mode. Enter one or more frame numbers separated by spaces, starting at 1. |
| `--fluid-resolution` | `64` | Sets the Mantaflow simulation grid resolution in `Liquid` mode. Higher values capture finer details but require more time and memory. |
| `--no-export` | Off | Skips saving the 3D meshes of the vessel and its contents as GLB files to save disk space. |
| `--hdri` | `HDRI_BackGround/` | Sets the folder of HDR or EXR environment maps used for backgrounds and lighting. |
| `--pbr` | `PBRMaterials/` | Sets the folder of materials used for the ground plane. Store each material in its own subfolder. |
| `--objects` | `Objects/` | Sets the folder of glTF, GLB, OBJ, or FBX meshes to place around the vessel and, in `Objects` mode, inside it. |

Default paths are relative to the script. Relative paths you supply are resolved from the working directory. For command-line help, run `python main.py --help`.
### For example:

python main.py --mode Liquid --output output_liquid_dir --count 3

will run scene generation using simulated liquid  for vessel content and generate 3 random scene which will be saved to  output_liquid_dir folder (in the repo folder). Note that liquid simulation is time consuming.


## Output structure

Each scene gets its own numbered folder under `Output/` (or the folder set by `--output`). All frames, annotations, and meshes for that scene are stored together. For example, `Output/2/VesselWithContent_Frame_30_RGB.jpg` is the color image of the filled vessel in scene 2 at frame 30.

### Views and frames

Each image filename combines a view prefix and a file suffix. In the tables below, `N` is the frame number. **FlatLiquid** and **Objects** use frame 0. **Liquid** uses the frames selected with `--frames` (by default, 30, 65, 100, and 150).

| Filename prefix | Saved | What the view shows |
| --- | --- | --- |
| `VesselWithContent_Frame_N` | Once per requested frame | The complete scene, including the vessel and its contents. |
| `Content_Frame_N` | Once per requested frame | The same scene with the vessel hidden so you can see the contents directly. |
| `EmptyVessel_Frame_0` | Once per scene | The empty vessel with its contents hidden. |
| `Plane_Frame_0` | Once per scene | The surroundings with both the vessel and its contents hidden. This view provides the reference depth for the masks. |
| `VesselOpening` | Once per scene | The isolated vessel opening at the top of the vessel. Only depth and normal maps are saved. |

### Images and maps

Files with the same prefix show the same view and frame. Use the EXR files for numerical data and the PNG or JPEG previews for visual inspection.

| File suffix | What the file contains |
| --- | --- |
| `_RGB.jpg` | Color image rendered by Cycles. |
| `_Depth.exr` | 32-bit floating-point depth map giving the distance from the camera to the first surface at each pixel. |
| `_Depth.png` | 8-bit grayscale preview scaled separately for each depth map. |
| `_Normal.exr` | 16-bit floating-point surface normals. The red, green, and blue channels store the signed X, Y, and Z components, respectively. |
| `_Normal.jpg` | Color preview of the surface normals. |

### Masks, meshes, and scene information

| Filename | Saved | What the file contains |
| --- | --- | --- |
| `VesselMask.png` | Once per scene | Binary mask of the vessel silhouette. White pixels mark the vessel and black pixels mark the background. |
| `Content_Frame_N_Mask.png` | Once per requested frame | Three masks in one PNG. Red marks directly visible contents, green marks the subset visible through the opening, and blue marks contents behind the vessel wall. |
| `Vessel.glb` | Once per scene | 3D mesh of the empty vessel. |
| `ContentObject0_Frame_N.glb` | Once per requested frame | 3D mesh of the liquid or objects at frame `N`. Multiple objects share one mesh file. |
| `CameraParameters.json` | Once per scene | Camera position, rotation, focal length, sensor settings, and image resolution. |
| `VesselMaterial.json` | Once per scene | Vessel material properties, including roughness, transmission, and index of refraction. |
| `ContentMaterial.json` | Once per scene | Material settings for the liquid or objects, or the original material names if imported objects retain their materials. |
| `DepthNormalizationForPNG.txt` | Once per scene | One row per depth PNG with its filename, scale, and offset. For valid pixels, approximate the original depth with `pixel value × Scale + Min_Dist` using pixel values from 0 to 255. |
| `NoGroundPlane.txt` | Only for scenes without a ground plane | Empty marker indicating that the scene has no ground plane. |
| `Finished.txt` | Once the scene is complete | Empty marker indicating that rendering, mask generation, and any requested mesh exports succeeded. |

Use `--no-export` to skip both types of GLB files (3D meshes for vessels and content).



## Assets Sources

Large folder objects can be downloaded from come from [ShapeNet](https://shapenet.org/) and [objaverse](https://objaverse.allenai.org/). 
 Large set of HDRI environments HDRI enviroments can be download from [Poly Haven](https://polyhaven.com/). 

Dataset for PBR textures come from [Vastexture](https://sites.google.com/view/infinitexture/home), [Emergent Textures](https://huggingface.co/datasets/FlyingFrog/EmergenTexture), [ambientCG](https://ambientcg.com/), and [FreePBR](https://freepbr.com/).

# Example results

See the [liquid simulation examples](https://www.youtube.com/watch?v=voj72Jldhrs) and [generation video](https://www.youtube.com/watch?v=s41ziLguxKk). Download the original dataset from [mirror 1](https://e.pcloud.link/publink/show?code=kZfx55Zx1GOrl4aUwXDrifAHUPSt7QUAIfV), [mirror 2](https://icedrive.net/1/6cZbP5dkNG), or the [Zenodo subset](https://zenodo.org/record/5508261).

![Example rendered vessel](VesselWithContent_Frame_0_RGB.jpg)







