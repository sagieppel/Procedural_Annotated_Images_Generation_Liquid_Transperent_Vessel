"""Procedural vessel profile, hollow wall, opening and closed liquid source."""

import math

import bpy
import numpy as np


# Pick how the vessel radius changes along the next segment.
def CreateSlope(slope0):
    """Choose a straight, curved or sinusoidal segment of the radial profile."""
    rand = np.random.rand
    p = rand()
    if p < 0.20:
        return 0, 0, 0, 0, 0
    if p < 0.38:
        return rand() * 3 - 1.5, 0, 0, 0, 0
    if p < 0.78:
        return slope0, rand() * 0.3 - 0.15, rand() * 0.2 - 0.1 if p >= 0.56 else 0, 0, 0
    return 0, 2 * rand() * rand(), 0, rand() * math.pi, rand() * rand()


# Generate the vessel radius at each height and choose initial fill limits.
def CreateRadiusArray(MinH, MaxH, MinR, MaxR):
    rand = np.random.rand
    height = np.random.randint(MinH, MaxH)
    top = np.random.randint(3, height + 1)
    bottom = np.random.randint(top - 1)
    radii = [np.clip(rand() * 50 + 8, MinR, MaxR)]
    slope, a, b, phase, frequency = CreateSlope(0)
    switch = rand() * 3 / height
    for _ in range(height):
        if frequency:
            phase += frequency
            slope = a * math.sin(phase)
        else:
            slope += a
            a += b
        radius = radii[-1] + slope
        radii.append(np.clip(radius, MinR, MaxR))
        if not MinR < radius < MaxR or rand() < switch:
            slope, a, b, phase, frequency = CreateSlope(0)
    return radii, top, bottom, height


# Build a mesh from vertex rings with optional end caps and subdivision.
def _mesh(name, rings, subdivisions, smooth, cap_bottom=True, cap_top=True):
    """Join successive rings, including the rim when the rings turn inward."""
    count = len(rings[0])
    verts = [v for ring in rings for v in ring]
    faces = []
    for base in range(0, len(verts) - count, count):
        for j in range(count):
            a = base + j
            b = base + (j + 1) % count
            faces.append((a, b, b + count, a + count))
    if cap_bottom:
        faces.append(tuple(reversed(range(count))))
    if cap_top:
        faces.append(tuple(range(len(verts) - count, len(verts))))

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    if smooth:
        mesh.shade_smooth()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if subdivisions:
        modifier = obj.modifiers.new('Subdivision', 'SUBSURF')
        modifier.levels = modifier.render_levels = subdivisions
    return obj


# Create the vessel, its contents and a separate mesh covering the opening.
def AddVessel(VesselName="Vessel", ContentName="MaterialContent", MinH=4, MaxH=80,
              MinR=4, MaxR=40, ScaleFactor=0.1, SimpleLiquid=True):
    rand = np.random.rand
    solidify = rand() < 0.5
    sides = np.random.randint(3 if SimpleLiquid else 8, 53)
    radii, top, bottom, height = CreateRadiusArray(MinH, MaxH, MinR, MaxR)
    stretch = [1.0, 1.0]
    if rand() < 0.04 and SimpleLiquid:
        stretch[np.random.randint(2)] = rand() * 0.8 + 0.2
    wall = min(max(radii) * (rand() + 0.1) / 11, min(radii) * min(stretch) / 3, height / 5)
    floor = math.ceil(wall)
    if not solidify and rand() < 0.2:
        floor += np.random.randint(height // 9 + 1)

    # Keep the initial blob large enough to occupy multiple simulation cells.
    rx = ry = 1
    bottom = floor
    if not SimpleLiquid:
        if rand() < 0.68:
            rx, ry = 1 - 0.4 * rand() ** 1.3, 1 - 0.4 * rand() ** 1.3
            bottom = np.random.randint(floor, max(floor + 1, height - 12))
        top = min(height, max(top, bottom + 12))
    else:
        top = min(height, max(top, bottom + 2))

    circle = [(math.cos(j * math.tau / sides), math.sin(j * math.tau / sides))
              for j in range(sides)]

    # Compute the vertices of one cross section at the given height.
    def ring(z, inset=0, x_scale=1, y_scale=1):
        x_radius = (radii[z] * stretch[0] - inset) * ScaleFactor * x_scale
        y_radius = (radii[z] * stretch[1] - inset) * ScaleFactor * y_scale
        return [(x * x_radius, y * y_radius, z * ScaleFactor) for x, y in circle]

    subdivisions = np.random.randint(3) if rand() < 0.9 else 0
    smooth = rand() < 0.9
    rings = [ring(z) for z in range(height + 1)]
    if not solidify:
        # The last ring is the inner floor. Capping an outer ring leaves a hole.
        rings.extend(ring(z, wall) for z in range(height, floor - 1, -1))
    vessel = _mesh(VesselName, rings, subdivisions, smooth, cap_top=not solidify)
    if solidify:
        modifier = vessel.modifiers.new('Solidify', 'SOLIDIFY')
        modifier.thickness = wall * ScaleFactor

    content = [ring(z, wall * 1.01, rx, ry) for z in range(bottom, top + 1)]
    source = _mesh(ContentName, content, subdivisions, smooth)
    opening = _mesh("VesselOpenning", [ring(height, wall)], subdivisions, smooth, cap_bottom=False)

    return (vessel, source, opening, max(radii) * ScaleFactor, height * ScaleFactor,
            floor * ScaleFactor, wall * ScaleFactor)
