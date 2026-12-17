"""Build the dataset's material graphs with Blender 5.3 shader sockets."""

from pathlib import Path
import random

import bpy
import numpy as np


# Replace the object's materials with a new material using the chosen shader.
def _material(name, shader_type, obj):
    material = bpy.data.materials.new(name)
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    output.location = (320, 0)
    shader = tree.nodes.new(shader_type)
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return material, shader, output


# Generate a random RGB color with full opacity.
def _color():
    return (*np.random.rand(3), 1.0)


# Blend from white toward the base color by the given amount.
def _tint(base, amount):
    # Specular and sheen tints are now colors. White is the neutral tint.
    return tuple(1 + (c - 1) * amount for c in base[:3]) + (1.0,)


# Collect Principled BSDF settings for the sample metadata.
def BSDFMaterialToDictionary(Mtr):
    """Keep the original dataset keys, including their historical spelling."""
    inputs = next(n.inputs for n in Mtr.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    keys = {
        "Base Color": "Base Color", "Subsurface": "Subsurface Weight",
        "Subsurface Radius": "Subsurface Radius", "Subsurface Color": "Base Color",
        "Metalic": "Metallic", "Specular": "Specular IOR Level",
        "Specular Tint": "Specular Tint", "Roughness": "Roughness",
        "Anisotropic": "Anisotropic", "Anisotropic Rotation": "Anisotropic Rotation",
        "Sheen": "Sheen Weight", "Sheen tint": "Sheen Tint", "Clear Coat": "Coat Weight",
        "Clear Coat Roguhness": "Coat Roughness", "IOR": "IOR",
        "Transmission": "Transmission Weight", "Transmission Roguhness": "Roughness",
        "Emission": "Emission Color", "Emission Strengh": "Emission Strength", "Alpha": "Alpha",
    }
    result = {"TYPE": "Principled BSDF", "Name": Mtr.name}
    for key, name in keys.items():
        value = inputs[name].default_value
        result[key] = value[:] if hasattr(value, "__len__") else value
    return result


# Apply randomized glass to the vessel and return its material settings.
def AssignMaterialToVessel(name):
    material, shader, _ = _material("Glass", 'ShaderNodeBsdfPrincipled', bpy.data.objects[name])
    rand = np.random.rand
    base = _color() if rand() < 0.02 else (1 - rand() * 0.3,) * 3 + (1.0,)
    inputs = shader.inputs
    inputs["Base Color"].default_value = base
    inputs["Subsurface Weight"].default_value = rand() if rand() < 0.1 else 0
    inputs["Transmission Weight"].default_value = 1 - 0.2 * np.prod(rand(3)) if rand() < 0.15 else 1
    inputs["Roughness"].default_value = 0.2 * np.prod(rand(3)) if rand() < 0.2 else 0
    inputs["IOR"].default_value = 1.45 + rand() * 0.55 if rand() < 0.6 else 1.415 + rand() * 0.115
    inputs["Metallic"].default_value = 0.3 * np.prod(rand(3)) if rand() < 0.12 else 0
    inputs["Specular IOR Level"].default_value = rand() if rand() < 0.12 else 0.5
    inputs["Specular Tint"].default_value = _tint(base, rand() if rand() < 0.12 else 0)
    inputs["Anisotropic"].default_value = rand() if rand() < 0.12 else 0
    inputs["Anisotropic Rotation"].default_value = rand() if rand() < 0.12 else 0
    inputs["Coat Weight"].default_value = rand() if rand() < 0.1 else 0
    inputs["Coat Roughness"].default_value = rand() if rand() < 0.1 else 0.03
    return BSDFMaterialToDictionary(material)


# Apply a random Principled BSDF material and return its settings.
def AssignMaterialBSDFtoObject(ObjectName, MaterialName):
    material, shader, _ = _material(MaterialName, 'ShaderNodeBsdfPrincipled', bpy.data.objects[ObjectName])
    rand = np.random.rand
    inputs = shader.inputs
    inputs["Transmission Weight"].default_value = rand() if rand() < 0.9 else 1
    inputs["Roughness"].default_value = rand() * rand() if rand() < 0.8 else 0
    base = _color() if rand() < 0.9 else (1, 1, 1, 1)
    inputs["Base Color"].default_value = base
    inputs["Metallic"].default_value = rand() if rand() < 0.4 else float(rand() > 0.7)
    inputs["Specular IOR Level"].default_value = rand() if rand() < 0.12 else 0.5
    inputs["Specular Tint"].default_value = _tint(base, rand() if rand() < 0.12 else 0)
    inputs["Anisotropic"].default_value = rand() if rand() < 0.4 else 0
    inputs["Anisotropic Rotation"].default_value = rand() if rand() < 0.4 else 0
    inputs["Sheen Weight"].default_value = rand() if rand() < 0.4 else 0
    inputs["Sheen Tint"].default_value = _tint(base, rand() if rand() < 0.4 else 0.5)
    inputs["IOR"].default_value = 1 + rand() * 2.5
    if rand() < 0.02:
        inputs["Emission Color"].default_value = _color()
        inputs["Emission Strength"].default_value = rand() ** 2 * 100
    return BSDFMaterialToDictionary(material)


# Apply glass with volume absorption and return its settings.
def AssignTransparentMaterial(ObjectName="LiquidDomain", MaterialName="TransparentLiquidMaterial"):
    material, glass, output = _material(MaterialName, 'ShaderNodeBsdfGlass', bpy.data.objects[ObjectName])
    tree = material.node_tree
    volume = tree.nodes.new('ShaderNodeVolumeAbsorption')
    volume.location = (0, -360)
    tree.links.new(volume.outputs["Volume"], output.inputs["Volume"])
    rand = np.random.rand
    color = _color() if rand() < 0.5 else (1, 1, 1, 1)
    glass.inputs["Color"].default_value = color
    glass.inputs["Roughness"].default_value = 0 if rand() < 0.5 else 0.2 * rand()
    glass.inputs["IOR"].default_value = 1 + rand() * 1.2
    volume.inputs["Color"].default_value = color
    volume.inputs["Density"].default_value = 0.5 + rand()
    return {
        "TYPE": "Glass Transparent", "Name": material.name, "Distribution": glass.distribution,
        "Base Color": glass.inputs["Color"].default_value[:],
        "Roughness": glass.inputs["Roughness"].default_value,
        "IOR": glass.inputs["IOR"].default_value,
        "VolumeAbsorbtion Color": volume.inputs["Color"].default_value[:],
        "Density": volume.inputs["Density"].default_value,
    }


# Build and apply a material from a randomly chosen set of PBR textures.
def AssignPBRMaterialForObject(name, PbrMainDir):
    obj = bpy.data.objects[name]
    material, shader, output = _material("PbrMaterial", 'ShaderNodeBsdfPrincipled', obj)
    tree = material.node_tree
    coords = tree.nodes.new('ShaderNodeTexCoord')
    coords.location = (-1200, 0)
    mapping = tree.nodes.new('ShaderNodeMapping')
    mapping.location = (-1000, 0)
    tree.links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    mapping.inputs["Scale"].default_value = (np.random.rand() * 2 + 0.2,) * 3
    directory = random.choice(sorted(p for p in Path(PbrMainDir).iterdir() if p.is_dir()))
    files = sorted(p for p in directory.iterdir() if p.is_file())
    channels = {
        "Base Color": ("color", "albedo", "diffuse"),
        "Roughness": ("roughness", "rough"),
        "Metallic": ("metallic", "metalness", "metal", "metalic"),
        "Normal": ("normal", "norm", "normalgl"),
        "Height": ("height", "disp", "displacement"),
    }
    for index, (channel, suffixes) in enumerate(channels.items()):
        path = next((p for p in files if p.stem.lower().endswith(suffixes)), None)
        if path is None:
            continue
        texture = tree.nodes.new('ShaderNodeTexImage')
        texture.location = (-700, 400 - index * 300)
        texture.image = bpy.data.images.load(str(path), check_existing=True)
        if channel != "Base Color":
            texture.image.colorspace_settings.name = "Non-Color"
        tree.links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
        color = texture.outputs["Color"]
        if channel == "Height":
            displacement = tree.nodes.new('ShaderNodeDisplacement')
            displacement.location = (-300, -800)
            displacement.inputs["Scale"].default_value = 1
            tree.links.new(color, displacement.inputs["Height"])
            tree.links.new(displacement.outputs["Displacement"], output.inputs["Displacement"])
            material.displacement_method = 'BOTH'
            if np.random.rand() < 0.5:
                subdiv = obj.modifiers.new('Subdivision', 'SUBSURF')
                subdiv.subdivision_type = 'SIMPLE'
                subdiv.levels = subdiv.render_levels = np.random.randint(1, 7)
        elif channel == "Normal":
            normal = tree.nodes.new('ShaderNodeNormalMap')
            normal.location = (-300, -500)
            tree.links.new(color, normal.inputs["Color"])
            tree.links.new(normal.outputs["Normal"], shader.inputs["Normal"])
        else:
            tree.links.new(color, shader.inputs[channel])
