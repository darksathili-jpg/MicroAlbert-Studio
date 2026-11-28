"""Create the editable Blender source and GLB for the 2.5D comparison candidate."""
import os
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "studio" / "three"
OUTPUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

vertices = [(x / 4, 0, -y / 4) for y in range(5) for x in range(5)]
faces = [(j, j + 1, j + 6, j + 5) for row in range(4) for j in range(row * 5, row * 5 + 4)]
mesh = bpy.data.meshes.new("PortraitLayerGrid")
mesh.from_pydata(vertices, [], faces)
mesh.update()
uv = mesh.uv_layers.new(name="PortraitUV")
for loop in mesh.loops:
    x, _, z = vertices[loop.vertex_index]
    uv.data[loop.index].uv = (x, 1 + z)
layer = bpy.data.objects.new("PortraitLayer", mesh)
bpy.context.collection.objects.link(layer)
bpy.context.view_layer.objects.active = layer
layer.select_set(True)

layer.shape_key_add(name="Basis")
warp = layer.shape_key_add(name="Bow")
turn = layer.shape_key_add(name="Turn")
for index, (x, _, z) in enumerate(vertices):
    v = -z
    profile = (4 * x * (1 - x)) * (4 * v * (1 - v))
    warp.data[index].co.z -= 0.14 * profile
    turn.data[index].co.x += 0.08 * profile

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.fspath(OUTPUT / "morph-plane.blend"))
bpy.ops.export_scene.gltf(
    filepath=os.fspath(OUTPUT / "morph-plane.glb"),
    export_format="GLB",
    export_materials="NONE",
    export_normals=False,
)
