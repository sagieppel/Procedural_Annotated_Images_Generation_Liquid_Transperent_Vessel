"""Write RGB, depth and normal passes from the same Cycles render."""

import bpy


class Renderer:
    # Configure Cycles and the compositor to save RGB, depth and normal passes.
    def __init__(self, folder, size, samples):
        scene = bpy.context.scene
        render = scene.render
        render.engine = 'CYCLES'
        render.resolution_x = render.resolution_y = size
        render.resolution_percentage = 100
        render.use_compositing = True
        render.use_sequencer = False
        render.compositor_precision = 'FULL'
        scene.cycles.samples = samples
        scene.cycles.transmission_bounces = 12
        scene.cycles.use_denoising = True

        layer = bpy.context.view_layer
        layer.use_pass_normal = True
        layer.use_pass_z = True
        layer.pass_alpha_threshold = 0
        tree = bpy.data.node_groups.new("Dataset passes", 'CompositorNodeTree')
        scene.compositor_effects.new("Dataset").node_group = tree
        layers = tree.nodes.new('CompositorNodeRLayers')
        layers.layer = layer.name
        tree.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
        output = tree.nodes.new('NodeGroupOutput')
        output.location = (400, 300)
        tree.links.new(layers.outputs["Image"], output.inputs["Image"])

        self.outputs = []
        for source, suffix, fmt, depth in [
            ("Image", "RGB", 'JPEG', '8'),
            ("Normal", "Normal", 'JPEG', '8'),
            ("Normal", "Normal", 'OPEN_EXR', '16'),
            ("Depth", "Depth", 'OPEN_EXR', '32'),
        ]:
            node = tree.nodes.new('CompositorNodeOutputFile')
            node.location = (400, -300 * len(self.outputs))
            node.directory = str(folder)
            node.format.media_type = 'IMAGE'
            node.format.file_format = fmt
            node.format.color_mode = 'RGB'
            node.format.color_depth = depth
            node.save_as_render = source == "Image"
            node.file_output_items.new('RGBA', suffix)
            tree.links.new(layers.outputs[source], node.inputs[suffix])
            self.outputs.append((node, source, suffix, "jpg" if fmt == 'JPEG' else "exr"))
        self.folder = folder

    # Render the selected passes and check that each output file has data.
    def render(self, prefix, rgb=True):
        expected = []
        for node, source, suffix, extension in self.outputs:
            node.file_name = prefix + "_"
            node.mute = source == "Image" and not rgb
            if not node.mute:
                expected.append(self.folder / f"{prefix}_{suffix}.{extension}")
        bpy.ops.render.render()
        for path in expected:
            if not path.is_file() or not path.stat().st_size:
                raise RuntimeError(f"Render did not produce {path}")
