"""Run with Blender -P after opening either generator project in a test session."""

from pathlib import Path
import tempfile

import bpy


original = bpy.context.scene
scenes = len(bpy.data.scenes)
entry = bpy.data.texts.get("main.py") or bpy.data.texts["DatasetGenerationSingleFile.py"]
area = next(area for area in bpy.context.screen.areas if area.type == 'TEXT_EDITOR')
area.spaces.active.text = entry
with tempfile.TemporaryDirectory() as output:
    # Use an empty mesh directory to keep both samples small.
    args = ["--output", output, "--objects", output, "--count", "2", "--size", "64",
            "--samples", "1", "--seed", "8"]
    entry.from_string(entry.as_string().replace("EXTRA_ARGS = [", f"EXTRA_ARGS = {args} + [", 1))
    with bpy.context.temp_override(area=area):
        assert 'FINISHED' in bpy.ops.text.run_script()
    for index in range(2):
        assert (Path(output) / str(index) / "Finished.txt").is_file()
    assert bpy.context.scene != original
    assert len(bpy.data.scenes) == scenes + 1
    assert bpy.context.scene.camera
    assert bpy.data.texts[entry.name] == entry
    assert str(output) in entry.as_string()
    print(f"Direct execution passed for {entry.name}", flush=True)
