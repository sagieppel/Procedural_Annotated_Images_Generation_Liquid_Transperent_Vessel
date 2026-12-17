"""Build the world, ground and camera from a clean Blender scene."""

import math
from pathlib import Path
import random

import bpy
from mathutils import Vector
import numpy as np


# Set up world lighting with a random HDRI and an optional solid color.
def AddBackground(hdr_dir):
    paths = sorted(p for p in Path(hdr_dir).iterdir() if p.suffix.lower() in {".hdr", ".exr"})
    if not paths:
        raise ValueError(f"No HDRI files in {hdr_dir}")

    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    tree = world.node_tree
    tree.nodes.clear()
    coords = tree.nodes.new('ShaderNodeTexCoord')
    mapping = tree.nodes.new('ShaderNodeMapping')
    texture = tree.nodes.new('ShaderNodeTexEnvironment')
    background = tree.nodes.new('ShaderNodeBackground')
    solid = tree.nodes.new('ShaderNodeBackground')
    mix = tree.nodes.new('ShaderNodeMixShader')
    output = tree.nodes.new('ShaderNodeOutputWorld')
    for index, node in enumerate((coords, mapping, texture, background, mix, output)):
        node.location = (index * 300 - 1200, 0)
    solid.location = (-300, 200)
    tree.links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    tree.links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
    tree.links.new(texture.outputs["Color"], background.inputs["Color"])
    # Both Mix Shader inputs are labeled "Shader" in Blender.
    first, second = [socket for socket in mix.inputs if socket.type == 'SHADER']
    tree.links.new(solid.outputs["Background"], first)
    tree.links.new(background.outputs["Background"], second)
    tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])

    rand = np.random.rand
    texture.image = bpy.data.images.load(str(random.choice(paths)))
    solid.inputs["Color"].default_value = (*rand(3), 1)
    mix.inputs["Factor"].default_value = rand() if rand() < 0.09 else 1
    if rand() < 0.02:
        mix.inputs["Factor"].default_value = 0
    strength = 1 + 5 * np.prod(rand(3))
    background.inputs["Strength"].default_value = strength if rand() < 0.8 else 1 / strength
    x, y = np.random.uniform(-math.pi / 4, math.pi / 4, 2) if rand() < 0.30 else (0, 0)
    mapping.inputs["Rotation"].default_value = (x, y, rand() * math.tau)
    if rand() < 0.3:
        scale = 5 * rand() ** 2 + 1
        mapping.inputs["Scale"].default_value = (scale if rand() < 0.5 else 1 / scale,) * 3


# Create a randomly scaled and rotated ground plane.
def AddGroundPlane(name="Ground", x0=0, y0=0, z0=0, sx=10, sy=10):
    bpy.ops.mesh.primitive_plane_add(size=2, location=(x0, y0, z0))
    plane = bpy.context.object
    plane.name = name
    plane.scale = (sx * (np.random.rand() * 4 + 2), sy * (np.random.rand() * 4 + 2), 1)
    plane.rotation_euler.z = np.random.rand() * math.pi
    plane.modifiers.new('Solidify', 'SOLIDIFY')
    return plane


# Collect the active camera settings and render dimensions for export.
def CameraParamtersToDictionary():
    scene = bpy.context.scene
    camera = scene.camera
    data = camera.data
    return {
        "name": camera.name, "Focal Length": data.lens, "Location": camera.location[:],
        "Rotation": camera.rotation_euler[:], "Perseption": data.type,
        "shift_x": data.shift_x, "shift_y": data.shift_y, "sensor_width": data.sensor_width,
        "sensor_height": data.sensor_height, "sensor_fit": data.sensor_fit,
        "resolution_y": scene.render.resolution_y, "resolution_x": scene.render.resolution_x,
        "pixel_aspect_x": scene.render.pixel_aspect_x, "pixel_aspect_y": scene.render.pixel_aspect_y,
        "resolution_percentage": scene.render.resolution_percentage, "scale": camera.scale[:],
    }


# Position the camera above the rim and aim it at the vessel center.
def RandomlySetCameraPos(name, VesWidth, VesHeight):
    # Frame the entire bounding sphere, including wide vessels and close views.
    center = Vector((0, 0, VesHeight / 2))
    radius = math.hypot(VesWidth, VesHeight / 2)
    distance = radius * np.random.uniform(3.3, 5.5)
    # Keep the camera above the rim so the opening remains visible in the depth pass.
    angle = np.random.uniform(math.asin(VesHeight / (2 * distance)) + 0.1, 1.5)
    offset = Vector((0, math.cos(angle), math.sin(angle))) * distance
    bpy.ops.object.camera_add(location=center + offset)
    camera = bpy.context.object
    camera.name = name
    camera.data.lens = 50
    camera.data.clip_end = max(1000, distance * 5)
    camera.rotation_euler = (-offset).to_track_quat('-Z', 'Y').to_euler()
    camera.rotation_euler.rotate_axis('Z', np.random.uniform(-0.2, 0.2))
    bpy.context.scene.camera = camera
