"""Generate TransProteus samples with Blender 5.3, from Python or blender -b -P."""

import argparse
import json
import os
from pathlib import Path
import random
import sys
import tempfile

# Find the script on disk, including when run from Blender's Text Editor.
def script_path():
    # Run Script gives __file__ a virtual path based on the current .blend.
    # The Text Editor retains the external path, even in an unsaved scene.
    blender = sys.modules.get("bpy")
    if blender and not blender.app.background:
        text = getattr(blender.context.space_data, "text", None)
        if text and text.filepath and text.name == Path(__file__).name:
            return Path(blender.path.abspath(text.filepath)).resolve()
    return Path(__file__).resolve()


SCRIPT = script_path()
ROOT = SCRIPT.parent
if __name__ == "__main__" and str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# Parse a command-line integer and reject values below one.
def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


# Parse generator options, resolve paths and sort unique frame numbers.
def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["FlatLiquid", "Objects", "Liquid"], default="FlatLiquid",
                        help="fill the vessel with flat liquid, imported objects or simulated liquid")
    parser.add_argument("--count", type=positive, default=1, help="number of new scenes to generate")
    parser.add_argument("--output", type=Path, default=ROOT / "Output", help="folder for generated samples")
    parser.add_argument("--hdri", type=Path, default=ROOT / "HDRI_BackGround",
                        help="folder of HDR or EXR environment maps")
    parser.add_argument("--pbr", type=Path, default=ROOT / "PBRMaterials",
                        help="folder with one subfolder per ground material")
    parser.add_argument("--objects", type=Path, default=ROOT / "Objects",
                        help="folder of meshes to place in or around the vessel")
    parser.add_argument("--size", type=positive, default=512, help="square image size in pixels")
    parser.add_argument("--samples", type=positive, default=32, help="Cycles samples per pixel")
    parser.add_argument("--fluid-resolution", type=positive, default=64,
                        help="Mantaflow grid resolution for Liquid mode")
    parser.add_argument("--frames", type=positive, nargs="+", default=[30, 65, 100, 150],
                        help="frame numbers to save in Liquid mode, starting at 1")
    parser.add_argument("--seed", type=int, help="random seed for scene generation (0 to 4294967295)")
    parser.add_argument("--no-export", action="store_true", help="skip GLB export of the vessel and contents")
    args = parser.parse_args(argv)
    if args.seed is not None and not 0 <= args.seed < 2**32:
        parser.error("--seed must be an integer between 0 and 4294967295")
    for key in ("output", "hdri", "pbr", "objects"):
        setattr(args, key, getattr(args, key).expanduser().resolve())
    args.frames = sorted(set(args.frames))
    return args


# Save sample metadata as indented JSON.
def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# Build and render one scene, then save its annotations and optional meshes.
def generate(args, folder, paths):
    import bpy
    import numpy as np
    import LiquidSimulation
    import MaterialsHandling as materials
    import ObjectsHandling as objects
    import RenderingAndSaving
    import SetScene
    import VesselGeneration
    from VirtualDataSetEditCleanAndAddMasks import add_masks

    scene = bpy.context.scene
    renderer = RenderingAndSaving.Renderer(folder, args.size, args.samples)
    simulated = args.mode == "Liquid"
    vessel, source, opening, radius, height, floor, wall = VesselGeneration.AddVessel(
        "Vessel", "Content", ScaleFactor=1, SimpleLiquid=not simulated,
        MinH=24 if simulated else 4, MinR=14 if simulated else 4,
    )
    opening.hide_render = True
    opening.hide_viewport = True
    write_json(folder / "VesselMaterial.json", materials.AssignMaterialToVessel(vessel.name))

    if np.random.rand() < 0.8:
        ground = SetScene.AddGroundPlane(z0=-wall * np.random.uniform(0.25, 1) - 0.1, sx=radius, sy=radius)
        sx, sy = ground.scale[:2]
        if np.random.rand() < 0.95:
            materials.AssignPBRMaterialForObject(ground.name, args.pbr)
        else:
            materials.AssignMaterialBSDFtoObject(ground.name, "BSDFMaterial")
    else:
        (folder / "NoGroundPlane.txt").touch()
        sx, sy = radius * np.random.uniform(2, 6, 2)
    SetScene.AddBackground(args.hdri)
    if paths:
        objects.LoadNObjectsToScene(paths, radius, height, sx, sy, np.random.randint(11))

    frames = args.frames if simulated else [0]
    if simulated:
        with tempfile.TemporaryDirectory(prefix="liquid-", dir=folder) as cache:
            surfaces = LiquidSimulation.bake(vessel, source, radius, height, wall, cache,
                                             frames, args.fluid_resolution)
        content = bpy.data.objects.new("LiquidDomain", surfaces[frames[0]])
        scene.collection.objects.link(content)
    elif args.mode == "Objects":
        bpy.data.objects.remove(source, do_unlink=True)
        content = objects.LoadNObjectsInsideVessel(paths, vessel, floor, height, np.random.randint(1, 8))
    else:
        content = source

    if args.mode == "Objects" and np.random.rand() < 0.5:
        content_material = {"TYPE": "Imported", "Materials": [m.name for m in content.data.materials if m]}
    elif np.random.rand() < {"FlatLiquid": 0.35, "Liquid": 0.5, "Objects": 0.8}[args.mode]:
        content_material = materials.AssignMaterialBSDFtoObject(content.name, "BSDFMaterialLiquid")
    else:
        content_material = materials.AssignTransparentMaterial(content.name)
    write_json(folder / "ContentMaterial.json", content_material)
    if simulated:
        for frame in frames[1:]:
            surfaces[frame].materials.append(content.active_material)

    SetScene.RandomlySetCameraPos("Camera", radius, height)
    write_json(folder / "CameraParameters.json", SetScene.CameraParamtersToDictionary())
    if not args.no_export:
        objects.ExportObjectAsGTLF(vessel, folder / "Vessel.glb")

    for frame in frames:
        scene.frame_set(frame)
        if simulated:
            content.data = surfaces[frame]
        vessel.hide_render = False
        if not args.no_export:
            objects.ExportObjectAsGTLF(content, folder / f"ContentObject0_Frame_{frame}.glb")
        renderer.render(f"VesselWithContent_Frame_{frame}")
        vessel.hide_render = True
        renderer.render(f"Content_Frame_{frame}")

    scene.frame_set(0)
    content.hide_render = True
    vessel.hide_render = False
    renderer.render("EmptyVessel_Frame_0")
    vessel.hide_render = True
    renderer.render("Plane_Frame_0")
    for obj in scene.objects:
        obj.hide_render = obj not in (opening, scene.camera)
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    renderer.render("VesselOpening", rgb=False)
    # Leave the full scene ready to inspect. F12 must not overwrite the opening pass.
    for obj in scene.objects:
        obj.hide_render = obj == opening
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.compositor_effects.clear()
    add_masks(folder)
    (folder / "Finished.txt").touch()


# Limit batch cleanup to data created during this run, including imported meshes.
def sample_data():
    import bpy

    for collection in (bpy.data.objects, bpy.data.collections, bpy.data.meshes,
                       bpy.data.materials, bpy.data.images, bpy.data.worlds,
                       bpy.data.node_groups, bpy.data.cameras, bpy.data.lights,
                       bpy.data.armatures, bpy.data.actions):
        for item in collection:
            if not isinstance(item, bpy.types.Image) or item.type != 'RENDER_RESULT':
                yield item


# Run each sample in a fresh scene in the current Blender session.
def main(argv):
    args = arguments(argv)
    if "bpy" not in sys.modules:
        import subprocess

        raise SystemExit(subprocess.call([
            os.environ.get("BLENDER", "blender"), "-b", "--factory-startup",
            "--python-exit-code", "1", "-P", str(SCRIPT), "--", *argv,
        ]))

    import bpy
    import numpy as np
    import ObjectsHandling

    if bpy.app.version < (5, 3, 0):
        raise RuntimeError("This generator requires Blender 5.3 or newer.")
    if args.seed is not None:
        random.seed(args.seed)
        np.random.seed(args.seed)
    paths = ObjectsHandling.CreateObjectList(args.objects)
    if args.mode == "Objects" and not paths:
        raise ValueError(f"No supported meshes in {args.objects}")

    args.output.mkdir(parents=True, exist_ok=True)
    original = {item.session_uid for item in sample_data()} if args.count > 1 else set()
    previous = None
    index = 0
    for _ in range(args.count):
        while True:
            folder = args.output / str(index)
            index += 1
            try:
                folder.mkdir()
                break
            except FileExistsError:
                continue
        print(f"Generating {args.mode} in {folder}", flush=True)
        scene = bpy.data.scenes.new(f"TransProteus {folder.name}")
        bpy.context.window.scene = scene
        if previous is not None:
            bpy.data.scenes.remove(previous)
            bpy.data.batch_remove([item for item in sample_data() if item.session_uid not in original])
        previous = scene
        generate(args, folder, paths)
        print(f"Finished {folder}", flush=True)


if __name__ == "__main__":
    if "bpy" in sys.modules:
        main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    else:
        main(sys.argv[1:])
