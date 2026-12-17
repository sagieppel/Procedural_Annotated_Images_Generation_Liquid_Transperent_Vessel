"""Bake a Mantaflow liquid with a mesh flow source and a vessel collider."""

from pathlib import Path

import bpy
import numpy as np


# Attach a fluid modifier and set the object's simulation role.
def _fluid(obj, kind):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    modifier = obj.modifiers.new("Fluid", 'FLUID')
    modifier.fluid_type = kind
    bpy.context.view_layer.update()
    return modifier


# Bake the liquid simulation and return a surface mesh for each requested frame.
def bake(vessel, source, radius, height, wall, cache, frames, resolution):
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = max(frames)
    scene.frame_set(1)
    rand = np.random.rand
    flow = _fluid(source, 'FLOW').flow_settings
    flow.flow_type = 'LIQUID'
    flow.flow_behavior = 'GEOMETRY'
    flow.use_initial_velocity = rand() < 0.85
    if rand() < 0.75:
        flow.velocity_normal = 12 * rand() * wall
    if rand() < 0.4:
        flow.velocity_coord = ((6 * rand() - 3) * wall, (6 * rand() - 3) * wall, 2 * rand() * wall)

    collider = _fluid(vessel, 'EFFECTOR')
    collider.effector_settings.surface_distance = 0.39

    # Fit the grid to the vessel with room for splashes and a few cells below it.
    margin = max(2 * radius, height) * 0.12
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, height * 0.6))
    domain = bpy.context.object
    domain.name = "LiquidDomain"
    domain.scale = (radius + margin, radius + margin, height * 0.6 + margin)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    settings = _fluid(domain, 'DOMAIN').domain_settings
    settings.domain_type = 'LIQUID'
    settings.cache_type = 'ALL'
    settings.cache_directory = str(Path(cache).resolve())
    settings.cache_frame_start = 1
    settings.cache_frame_end = max(frames)
    settings.resolution_max = resolution
    settings.timesteps_max = np.random.randint(5, 19)
    settings.timesteps_min = 4
    settings.use_mesh = True
    settings.use_diffusion = True
    settings.viscosity_base = 1
    settings.viscosity_exponent = 6
    if rand() >= 0.4:
        settings.viscosity_exponent = np.random.randint(2, 8)
        settings.viscosity_base = 1 + rand() * 5
    if rand() < 0.11:
        settings.surface_tension = rand() * 10
    settings.mesh_particle_radius = 1 + rand() * 1.3
    if rand() < 0.12:
        settings.mesh_smoothen_pos = np.random.randint(2)
        settings.mesh_smoothen_neg = np.random.randint(2)
    if rand() < 0.06:
        settings.mesh_concave_upper = rand() + 0.2
        settings.mesh_concave_lower = rand() + 0.2
    settings.use_foam_particles = rand() < 0.14
    settings.use_bubble_particles = rand() < 0.14
    settings.use_spray_particles = rand() < 0.14
    settings.flip_ratio = rand() if rand() < 0.4 else 0.97

    bpy.context.view_layer.update()
    print(f"Baking liquid through frame {max(frames)} at resolution {resolution}", flush=True)
    if 'FINISHED' not in bpy.ops.fluid.bake_all() or not settings.has_cache_baked_mesh:
        raise RuntimeError("Mantaflow did not complete the liquid mesh bake")

    # Freeze evaluated surfaces before changing the collider or removing the cache.
    # The rendered geometry and the exported GLB then use the exact same mesh.
    surfaces = {}
    for frame in frames:
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = domain.evaluated_get(graph)
        if len(evaluated.data.vertices) <= 8:
            raise RuntimeError(f"No liquid surface at frame {frame}. Increase --fluid-resolution.")
        mesh = bpy.data.meshes.new_from_object(evaluated, depsgraph=graph)
        mesh.shade_smooth()
        mesh.transform(domain.matrix_world)
        surfaces[frame] = mesh
        print(f"Frame {frame} has {len(mesh.vertices)} liquid vertices", flush=True)

    bpy.data.objects.remove(domain, do_unlink=True)
    bpy.data.objects.remove(source, do_unlink=True)
    vessel.modifiers.remove(collider)
    return surfaces
