# ---
def scene_options(p):
    p.add_argument("--scale", type=positive, default=UNITS_PER_METRE, help="DOOM units per Blender unit")
    p.add_argument("--mod", type=Path, help="read an existing Snapmap+ mod.json to resolve embedded asset names")
    return p


def load_scene(args):
    try:
        import bpy
    except ImportError:
        raise ValueError("Run this converter with Blender in background mode as shown in README.md") from None
    if not bpy.app.background:
        raise ValueError("Use a fresh background Blender process to protect open scenes")
    src = args.source.resolve()
    ext = src.suffix.lower()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext == ".obj":
        result = bpy.ops.wm.obj_import(filepath=str(src))
    elif ext == ".fbx":
        result = bpy.ops.wm.fbx_import(filepath=str(src))
    elif ext in {".glb", ".gltf"}:
        result = bpy.ops.import_scene.gltf(filepath=str(src), disable_bone_shape=True)
    else:
        raise ValueError("Expected OBJ, FBX, glTF or GLB")
    if "FINISHED" not in result:
        raise ValueError(f"Blender could not import {src}")
    bpy.context.view_layer.update()
    return bpy.context.scene
