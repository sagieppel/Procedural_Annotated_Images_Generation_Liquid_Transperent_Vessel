"""Refresh both Blender projects from the external generator with Blender 5.3.

Run with blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/update_embedded.py
"""

from pathlib import Path

import bpy


ROOT = Path(__file__).resolve().parents[1]
PROJECTS = {
    ROOT / "DatasetGeneration.blend": "main.py",
    ROOT / "AddionalFilteringScripts/ScriptsAsSingleFile/DatasetGenerationSingleFile.blend":
        "DatasetGenerationSingleFile.py",
}
MODULES = (
    "LiquidSimulation.py", "MaterialsHandling.py", "ObjectsHandling.py", "RenderingAndSaving.py",
    "SetScene.py", "VesselGeneration.py", "VirtualDataSetEditCleanAndAddMasks.py",
)

LAUNCHER = '''"""Run this script to generate TransProteus samples in Blender 5.3.

Edit the settings below. Each scene gets a numbered folder under Output/
beside the Objects, HDRI_BackGround and PBRMaterials folders.
Generation runs here in Blender and leaves the last sample in a new scene.
"""

# Choose what goes inside the vessel.
# "FlatLiquid" creates a flat liquid surface, "Objects" inserts imported meshes,
# and "Liquid" simulates moving liquid with Mantaflow.
MODE = "FlatLiquid"  # Vessel contents
COUNT = 1            # Number of new scenes to generate
SIZE = 512           # Width and height of each image in pixels
SAMPLES = 32         # Cycles samples per pixel. Higher values reduce noise.

EXTRA_ARGS = [  # Uncomment any options you need. Keep all values in quotes.
    # "--frames", "1", "6",        # Liquid frames to save. Frame numbers start at 1.
    # "--fluid-resolution", "32",  # Liquid grid resolution. Increase for finer detail.
    # "--seed", "42",              # Random seed for scene generation (0 to 4294967295).
    # "--no-export",               # Skip GLB files for the vessel and its contents.
    # "--output", "output_dir",    # Output folder where rendered samples will be saved.
    # "--hdri", "/path/hdri",      # Folder of HDR or EXR environment maps.
    # "--pbr", "/path/pbr",        # Folder with one subfolder per ground material.
    # "--objects", "/path/meshes", # Meshes to place in or around the vessel.
]

from pathlib import Path
import sys
from types import ModuleType

import bpy


# Run the current embedded scripts, including unsaved edits.
def run(sources):
    # Both projects share the same assets, even though one lives two folders deeper.
    folder = Path(bpy.data.filepath).resolve().parent
    root = next((p for p in (folder, *folder.parents)
                 if all((p / d).is_dir() for d in ("Objects", "HDRI_BackGround", "PBRMaterials"))), None)
    if root is None:
        raise FileNotFoundError("Keep the .blend beside or below Objects, HDRI_BackGround and PBRMaterials.")

    # Later options from EXTRA_ARGS or the command line override the defaults.
    args = ["--mode", MODE, "--count", str(COUNT), "--size", str(SIZE), "--samples", str(SAMPLES),
            "--output", str(root / "Output"), "--objects", str(root / "Objects"),
            "--hdri", str(root / "HDRI_BackGround"), "--pbr", str(root / "PBRMaterials"), *EXTRA_ARGS]
    if "--" in sys.argv:
        args.extend(sys.argv[sys.argv.index("--") + 1:])

    # Keep imports local to this run, even if external modules were already loaded.
    previous = {}
    try:
        for filename, code in sources.items():
            name = Path(filename).stem
            previous[name] = sys.modules.get(name)
            module = ModuleType(name)
            module.__file__ = str(folder / filename)
            sys.modules[name] = module
            exec(compile(code, filename, "exec"), module.__dict__)
        sys.modules["Generator"].main(args)
    finally:
        for name, module in previous.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


if __name__ == "__main__":
    run({
@SOURCES@
    })
'''


# Build and syntax-check the text blocks for the chosen Blender project.
def scripts(entry):
    sources = {"Generator.py": (ROOT / "main.py").read_text(encoding="utf-8")}
    sources.update({name: (ROOT / name).read_text(encoding="utf-8") for name in MODULES})
    if entry == "main.py":
        entries = [f'        "{name}": bpy.data.texts["{name}"].as_string(),' for name in sources]
        blocks = sources
    else:
        # Keep the original single-text layout with every module readable and editable.
        entries = []
        for name, code in sources.items():
            if "'''" in code:
                raise ValueError(f"Cannot quote {name} with triple single quotes")
            entries.append(f'        "{name}": r' + "'''" + code + "''',")
        blocks = {}
    blocks[entry] = LAUNCHER.replace("@SOURCES@", "\n".join(entries))
    for name, code in blocks.items():
        compile(code, name, "exec")
    return blocks


# Replace the embedded scripts, save the project and verify them after reopening.
def update(path, entry):
    blocks = scripts(entry)
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=True, use_scripts=False)
    texts = bpy.data.texts
    if "LiquidSimulation" in texts and "LiquidSimulation.py" not in texts:
        texts["LiquidSimulation"].name = "LiquidSimulation.py"
    for name, code in blocks.items():
        # Clearing the path alone leaves Blender's external-file flag set.
        old = texts.get(name)
        text = texts.new(name)
        if old is not None:
            old.user_remap(text)
            texts.remove(old)
            text.name = name
        text.use_fake_user = True
        text.use_module = False
        text.from_string(code)
        text.cursor_set(0, character=0)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'TEXT_EDITOR':
                editor = area.spaces.active
                editor.text = texts[entry]
                editor.top = 0

    bpy.context.preferences.filepaths.save_version = 1
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(path), check_existing=False):
        raise RuntimeError(f"Could not save {path}")
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=True, use_scripts=False)
    for name, code in blocks.items():
        text = bpy.data.texts[name]
        if not text.is_in_memory or text.filepath or text.as_string() != code:
            raise RuntimeError(f"Embedded text verification failed for {path} / {name}")
    print(f"Verified {len(blocks)} embedded scripts in {path}", flush=True)


if __name__ == "__main__":
    if not bpy.app.background or bpy.app.version < (5, 3, 0):
        raise RuntimeError("Use Blender 5.3 in background mode to update embedded scripts.")
    for project, entry in PROJECTS.items():
        update(project, entry)
