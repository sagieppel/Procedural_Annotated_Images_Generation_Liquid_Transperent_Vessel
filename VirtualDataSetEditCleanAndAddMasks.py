"""Create depth previews and masks from the dataset EXRs using Blender's image I/O."""

from pathlib import Path
import os
import subprocess
import sys


# Read the first image channel into a 2D array of depth values.
def read_depth(path):
    import bpy
    import numpy as np

    image = bpy.data.images.load(str(path))
    try:
        width, height = image.size
        pixels = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        return pixels.reshape(height, width, 4)[:, :, 0].copy()
    finally:
        bpy.data.images.remove(image)


# Save a grayscale or RGB array as a PNG using Blender.
def _save_png(path, data):
    import bpy
    import numpy as np

    height, width = data.shape[:2]
    image = bpy.data.images.new(path.name, width, height, alpha=False, is_data=True)
    try:
        rgba = np.ones((height, width, 4), dtype=np.float32)
        rgba[:, :, :3] = data if data.ndim == 3 else data[:, :, None]
        image.pixels.foreach_set(rgba.ravel())
        image.file_format = 'PNG'
        image.save(filepath=str(path))
    finally:
        bpy.data.images.remove(image)


# Create vessel and content masks, depth previews and normalization data.
def add_masks(folder):
    import numpy as np

    plane = read_depth(folder / "Plane_Frame_0_Depth.exr")
    vessel = read_depth(folder / "EmptyVessel_Frame_0_Depth.exr")
    opening = read_depth(folder / "VesselOpening_Depth.exr") < 10000
    _save_png(folder / "VesselMask.png", vessel < plane)

    rows = ["File_Name\tScale\tMin_Dist\t(Real_Depth=PNG_Depth*Scale+Min_Dist)\n"]
    for path in sorted(folder.glob("*_Depth.exr")):
        depth = read_depth(path)
        if path.name.startswith("Content_Frame_"):
            content = depth < plane
            direct = content & (depth < vessel)
            # RGB order corresponds to the original OpenCV script's BGR masks.
            mask = np.stack((direct, direct & opening, content & ~direct), axis=-1)
            _save_png(path.with_name(path.name.replace("Depth.exr", "Mask.png")), mask)

        valid = np.isfinite(depth) & (depth < 10000)
        offset = float(depth[valid].min()) - 2 if valid.any() else 0.0
        relative = np.where(valid, depth - offset, 0)
        scale = float(relative.max()) / 255 if valid.any() else 1.0
        _save_png(path.with_suffix(".png"), relative / (255 * scale))
        rows.append(f"{path.stem}.png\t{scale}\t{offset}\n")
    (folder / "DepthNormalizationForPNG.txt").write_text("".join(rows), encoding="utf-8")


if __name__ == "__main__":
    if "bpy" not in sys.modules:
        raise SystemExit(subprocess.call([
            os.environ.get("BLENDER", "blender"), "-b", "--factory-startup", "--python-exit-code", "1",
            "-P", str(Path(__file__).resolve()), "--", *sys.argv[1:],
        ]))
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    root = Path(args[0]).resolve() if args else Path(__file__).resolve().parent / "Output"
    for marker in sorted(root.glob("*/Finished.txt")):
        print(f"Adding masks to {marker.parent}")
        add_masks(marker.parent)
