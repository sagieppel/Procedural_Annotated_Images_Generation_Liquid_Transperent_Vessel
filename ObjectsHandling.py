"""Import, place and export meshes using Blender's bundled format support."""

import math
from pathlib import Path
import random

import bpy
from mathutils import Vector
import numpy as np


# List supported mesh files in sorted order.
def CreateObjectList(ObjectDir):
    return sorted(p for p in Path(ObjectDir).iterdir()
                  if p.is_file() and p.suffix.lower() in {'.gltf', '.glb', '.obj', '.fbx'})


# Merge the meshes into the first object and return it.
def _join(meshes):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    return meshes[0]


# Import a model, rotate it randomly and fit it to the given center and radius.
def LoadObject(path, center, radius):
    """Combine imported parts in world coordinates, then fit a bounding sphere."""
    before = set(bpy.data.objects)
    importer = {
        '.gltf': bpy.ops.import_scene.gltf,
        '.glb': bpy.ops.import_scene.gltf,
        '.fbx': bpy.ops.import_scene.fbx,
        '.obj': bpy.ops.wm.obj_import,
    }[path.suffix.lower()]
    importer(filepath=str(path))
    imported = [ob for ob in bpy.data.objects if ob not in before]
    meshes = [ob for ob in imported if ob.type == 'MESH' and ob.data.vertices]
    if not meshes:
        raise ValueError(f"No mesh in {path}")
    bpy.context.view_layer.update()
    transforms = [ob.matrix_world.copy() for ob in meshes]
    for ob, transform in zip(meshes, transforms):
        ob.parent = None
        ob.matrix_world = transform
        ob.animation_data_clear()
        ob.hide_set(False)
        ob.hide_render = False
    for ob in imported:
        if ob not in meshes:
            bpy.data.objects.remove(ob, do_unlink=True)

    obj = _join(meshes)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True, isolate_users=True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    bpy.context.view_layer.update()
    bound = max(Vector(v).length for v in obj.bound_box)
    if bound <= 0:
        raise ValueError(f"Degenerate bounds for {path}")
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = np.random.uniform(0, math.tau, 3)
    obj.scale = (radius / bound,) * 3
    obj.location = center
    return obj


# Scatter randomly sized models across the background.
def LoadNObjectsToScene(paths, radius, height, sx, sy, count):
    """Place background meshes behind the vessel, away from the camera ray."""
    for _ in range(count):
        size = np.random.uniform(0.15 * radius, min(max(radius, height), sy / 2))
        center = (np.random.uniform(-sx, sx), -np.random.uniform(radius + size, sy), size * 0.5)
        LoadObject(random.choice(paths), center, size)


# Fit random models inside the vessel and join them into one object.
def LoadNObjectsInsideVessel(paths, vessel, bottom, top, count):
    # Measure clearance in the evaluated mesh, including the wall modifiers.
    # A narrow bottle neck should not determine object size at the bottom.
    graph = bpy.context.evaluated_depsgraph_get()
    meshes = []
    for _ in range(count):
        z = bottom + np.random.uniform(0.2, 0.8) * (top - bottom)
        origin = Vector((0, 0, z))
        hit, point, _, _ = vessel.closest_point_on_mesh(origin, depsgraph=graph)
        if not hit:
            raise ValueError("Could not locate the vessel wall")
        radius = min((point - origin).length, top - z, z - bottom)
        size = radius * np.random.uniform(0.4, 0.9)
        distance = (radius - size) * np.random.rand()
        angle = np.random.rand() * math.tau
        center = (distance * math.cos(angle), distance * math.sin(angle), z)
        meshes.append(LoadObject(random.choice(paths), center, size))
    content = _join(meshes)
    content.name = "MeshInsideVessel"
    return content


# Export the object's current geometry as a GLB file.
def ExportObjectAsGTLF(obj, path):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    result = bpy.ops.export_scene.gltf(
        export_format='GLB', filepath=str(path), use_selection=True, use_active_scene=True, export_apply=True,
        export_current_frame=True, export_animations=False, check_existing=False,
    )
    if 'FINISHED' not in result or not path.is_file():
        raise RuntimeError(f"Could not export {path}")
