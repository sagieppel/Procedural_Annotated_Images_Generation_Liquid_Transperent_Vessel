"""End-to-end checks. Run with blender -b --factory-startup --python-exit-code 1 -P tests/smoke.py."""

import json
from pathlib import Path
import struct
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import main
from VirtualDataSetEditCleanAndAddMasks import read_depth


# Validate the GLB header and return the vertex count of the first primitive.
def check_glb(path):
    with path.open("rb") as stream:
        magic, version, length, size, chunk = struct.unpack("<4sIII4s", stream.read(20))
        assert (magic, version, length, chunk) == (b"glTF", 2, path.stat().st_size, b"JSON")
        gltf = json.loads(stream.read(size))
        assert len(gltf["scenes"]) == len(gltf["meshes"]) == 1
        primitive = gltf["meshes"][0]["primitives"][0]
        return gltf["accessors"][primitive["attributes"]["POSITION"]]["count"]


# Check sample outputs and compare the masks with the rendered depths.
def check_sample(folder, frames):
    assert (folder / "Finished.txt").exists()
    assert not list(folder.glob("liquid-*"))
    assert check_glb(folder / "Vessel.glb") > 0
    assert json.loads((folder / "CameraParameters.json").read_text())["resolution_x"] == 128
    assert json.loads((folder / "ContentMaterial.json").read_text())["TYPE"] != "NONE"
    glass = json.loads((folder / "VesselMaterial.json").read_text())
    assert 0 <= glass["Roughness"] <= 0.2 and glass["Transmission"] >= 0.79
    assert 1.4 < glass["IOR"] <= 2
    plane = read_depth(folder / "Plane_Frame_0_Depth.exr")
    assert plane.shape == (128, 128) and np.isfinite(plane).all()
    vessel = read_depth(folder / "EmptyVessel_Frame_0_Depth.exr")
    assert (vessel < plane).any()
    assert np.array_equal(read_depth(folder / "VesselMask.png") > 0, vessel < plane)
    assert (read_depth(folder / "VesselOpening_Depth.exr") < 10000).any()
    depths = []
    for frame in frames:
        assert check_glb(folder / f"ContentObject0_Frame_{frame}.glb") > 8
        for prefix in ("VesselWithContent", "Content"):
            for suffix in ("RGB.jpg", "Depth.png", "Normal.exr", "Normal.jpg", "Depth.exr"):
                assert (folder / f"{prefix}_Frame_{frame}_{suffix}").stat().st_size > 0
        content = read_depth(folder / f"Content_Frame_{frame}_Depth.exr")
        assert (content < plane).any()
        depths.append(content)
        mask = bpy.data.images.load(str(folder / f"Content_Frame_{frame}_Mask.png"))
        pixels = np.array(mask.pixels[:]).reshape(128, 128, 4)
        assert np.array_equal(pixels[:, :, :3].any(axis=2), content < plane)
        bpy.data.images.remove(mask)
    if len(frames) > 1:
        assert not np.array_equal(depths[0], depths[-1])


original_scene = bpy.context.scene
original_cube = bpy.context.object
original_cube.name = "Vessel"
with tempfile.TemporaryDirectory() as output:
    for index, (mode, seed) in enumerate([("FlatLiquid", 8), ("Objects", 2), ("Liquid", 5)]):
        main(["--mode", mode, "--output", output, "--size", "128", "--samples", "2",
              "--seed", str(seed), "--frames", "1", "6", "--fluid-resolution", "32"])
        check_sample(Path(output) / str(index), [1, 6] if mode == "Liquid" else [0])
        assert original_scene.objects["Vessel"] == original_cube
        assert bpy.context.scene != original_scene
        assert not bpy.context.scene.compositor_effects
        assert all(obj.hide_render == obj.name.startswith("VesselOpenning")
                   for obj in bpy.context.scene.objects)
        print(f"{mode} passed", flush=True)
