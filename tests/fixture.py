"""Blender-only test scene. Write a weighted, animated cube in three interchange formats."""
from pathlib import Path
import sys

import bpy

folder = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end, scene.render.fps = 1, 71, 30
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
mesh = bpy.context.object
mesh.data.materials.append(bpy.data.materials.new("Paint"))
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.wm.obj_export(filepath=str(folder / "cube.obj"), export_triangulated_mesh=True)
bpy.ops.object.armature_add(enter_editmode=True)
rig = bpy.context.object
bone = rig.data.edit_bones[0]
bone.name = "stand"
bone.head, bone.tail = (0, 0, 0), (0, 0, 0.5)
lever = rig.data.edit_bones.new("lever")
lever.head, lever.tail, lever.parent = (0, 0, 0.5), (0, 0, 1), bone
bpy.ops.object.mode_set(mode="OBJECT")
mesh.parent = rig
mesh.modifiers.new("Armature", "ARMATURE").object = rig
for name, weight in (("stand", 0.25), ("lever", 0.75)):
    mesh.vertex_groups.new(name=name).add(list(range(8)), weight, "REPLACE")
joint = rig.pose.bones["lever"]
joint.rotation_mode = "XYZ"
for frame, amount in ((1, 0), (36, 0.6), (71, -0.25)):
    joint.rotation_euler.z = amount
    joint.location.x = amount
    joint.keyframe_insert("rotation_euler", frame=frame)
    joint.keyframe_insert("location", frame=frame)
scene.frame_set(1)
rig.animation_data.action.name = "Move"
bpy.ops.export_scene.fbx(filepath=str(folder / "arm.fbx"), add_leaf_bones=False,
                         bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False)
for ext, mode in [("glb", "GLB"), ("gltf", "GLTF_SEPARATE")]:
    bpy.ops.export_scene.gltf(filepath=str(folder / ("arm." + ext)), export_format=mode)
