

# Debug Notes

## Optional single-file version

[DatasetGenerationSingleFile.blend](AddionalFilteringScripts/ScriptsAsSingleFile/DatasetGenerationSingleFile.blend) has the same functionality as `DatasetGeneration.blend`. It combines all the generator code into one embedded script, `DatasetGenerationSingleFile.py`, for anyone who prefers to read or edit it in one place. You can skip this version entirely if you use the standard project.

The Principled BSDF metadata keeps the original field names. Blender 5.3 uses the base color for subsurface scattering, shares surface and transmission roughness, and uses color values for specular and sheen tints.

Masks are generated automatically. To rebuild them from existing EXR files, run `python VirtualDataSetEditCleanAndAddMasks.py /path/to/dataset`. This processes completed samples and skips unfinished folders.

## Verification

Run the end-to-end test with Blender. It renders all three modes in a temporary directory, checks the masks against the depth data, reads the GLB mesh headers, and verifies that the liquid surface changes between frames.

```sh
blender -b --factory-startup --python-exit-code 1 -P tests/smoke.py
```

To test **Run Script** in a separate Blender window, run the following command. The test makes an unsaved edit to the embedded settings, generates two small samples in a temporary directory and checks that the original scene and scripts survive. Close the test window without saving.

```sh
blender --factory-startup --disable-autoexec --python-exit-code 1 DatasetGeneration.blend -P tests/embedded.py
```

### Refresh the embedded scripts after editing the external files

The following command replaces the embedded generator scripts in every Blender project listed in `tools/update_embedded.py` with the current Python sources and resets the launch settings. Save any embedded-only edits elsewhere first. Blender keeps the previous versions as `.blend1` backups.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/update_embedded.py
```

On Linux, the Blender Snap can report `Bad file descriptor` when shell output is redirected directly to a file under `/tmp`. To save a log in Bash, use a pipe and keep Blender's exit status.

```sh
set -o pipefail
./Run.sh --mode Objects 2>&1 | tee /tmp/vessel.log
```
