"""What the page needs to show the hand and the car live, with the models of the film.

python apps/team/cinema/live.py arm  <out folder>                    the right arm of NVIDIA's operator: skeleton, movement, its look baked
python apps/team/cinema/live.py desk <out folder> <car.npz> <art>    the desk without car and arm, as the camera of the page sees it
python apps/team/cinema/live.py room <out folder> <car.npz> <art>    the same light, all round the car: what the gold mirrors
"""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import race

LAST = race.COUNT["desk"] - 1
RIGHT = ("upper_arm.R", "forearm.R", "wrist.R", "hand.R")


def arm_faces(o) -> np.ndarray:
    """Which faces of the jacket belong to the arm that is live."""
    names = {g.index for g in o.vertex_groups if g.name in RIGHT}
    mine = np.array([sum(g.weight for g in v.groups if g.group in names) > 0.5 for v in o.data.vertices])
    return np.array([all(mine[i] for i in p.vertices) for p in o.data.polygons])


def cut(o, gone: np.ndarray) -> None:
    import bmesh

    b = bmesh.new()
    b.from_mesh(o.data)
    b.faces.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[b.faces[i] for i in np.nonzero(gone)[0]], context="FACES")
    b.to_mesh(o.data)
    b.free()


def arm(out: Path) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    big = bpy.data.objects.new("home", None)
    scene = bpy.context.scene
    scene.collection.objects.link(big)
    race.seated(big)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.data.pose_position = "REST"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    keep = []
    for name, many, wide in (("man.glove.R", 15000, 1024), ("man.suit", 9000, 1024)):
        high = bpy.data.objects[name]
        if name == "man.suit":
            cut(high, ~arm_faces(high))
        low = high.copy()
        low.data = high.data.copy()
        scene.collection.objects.link(low)
        low.shape_key_clear()  # how the leather swells: too fine for the page
        for m in [m for m in low.modifiers if m.type == "SUBSURF"]:
            low.modifiers.remove(m)
        bpy.ops.object.select_all(action="DESELECT")
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        less = low.modifiers.new("less", "DECIMATE")
        less.ratio = many / (2 * len(low.data.polygons))
        bpy.ops.object.modifier_move_to_index(modifier="less", index=0)
        bpy.ops.object.modifier_apply(modifier="less")
        for a in [a.name for a in low.data.attributes if not a.is_internal and not a.is_required]:
            if a in low.data.attributes and a != "UVMap":
                low.data.attributes.remove(low.data.attributes[a])
        low.data.shade_smooth()
        if not low.data.uv_layers:
            low.data.uv_layers.new(name="UVMap")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")
        look = bpy.data.materials.new(name + " live")
        look.use_nodes = True
        tree, body = look.node_tree, look.node_tree.nodes["Principled BSDF"]
        low.data.materials.clear()
        low.data.materials.append(look)
        pictures = {}
        for kind, pass_ in (("color", "DIFFUSE"), ("rough", "ROUGHNESS"), ("normal", "NORMAL")):
            im = bpy.data.images.new(f"{name}-{kind}", wide, wide)
            if kind != "color":
                im.colorspace_settings.name = "Non-Color"
            node = tree.nodes.new("ShaderNodeTexImage")
            node.image = im
            tree.nodes.active = node
            high.hide_render = False
            bpy.ops.object.select_all(action="DESELECT")
            high.select_set(True)
            low.select_set(True)
            bpy.context.view_layer.objects.active = low
            bpy.ops.object.bake(type=pass_, pass_filter={"COLOR"}, use_selected_to_active=True, cage_extrusion=0.004, max_ray_distance=0.012, margin=6)
            im.pack()
            pictures[kind] = node
        tree.links.new(pictures["color"].outputs[0], body.inputs["Base Color"])
        split = tree.nodes.new("ShaderNodeSeparateColor")
        tree.links.new(pictures["rough"].outputs[0], split.inputs[0])
        tree.links.new(split.outputs[1], body.inputs["Roughness"])
        bend = tree.nodes.new("ShaderNodeNormalMap")
        tree.links.new(pictures["normal"].outputs[0], bend.inputs["Color"])
        tree.links.new(bend.outputs[0], body.inputs["Normal"])
        body.inputs["Metallic"].default_value = 0
        low.name = "glove" if "glove" in name else "sleeve"
        keep.append(low)
        print("LIVE", low.name, len(low.data.polygons), "faces")
    rig.data.pose_position = "POSE"
    scene.frame_start, scene.frame_end = 1, LAST + 1
    scene.render.fps = 24
    bpy.ops.object.select_all(action="DESELECT")
    for o in (*keep, rig, big):
        o.select_set(True)
        p = o.parent
        while p:
            p.select_set(True)
            p = p.parent
    bpy.ops.export_scene.gltf(filepath=str(out / "arm.glb"), use_selection=True, export_format="GLB", export_image_format="WEBP", export_image_quality=82,
                              export_animations=True, export_animation_mode="ACTIVE_ACTIONS", export_force_sampling=True, export_frame_range=True, export_skins=True, export_def_bones=False,
                              export_apply=False, export_tangents=False)  # fmt: skip


def scene_without() -> None:
    sys.argv = sys.argv[:1]
    race.scene_of("desk", LAST, CAR, ART)
    race.shoot.world(0.03)
    for o in race.group("car").objects:
        o.hide_render = True
    bpy.data.objects["man.glove.R"].hide_render = True
    suit = bpy.data.objects["man.suit"]
    cut(suit, arm_faces(suit))
    bpy.context.scene.render.use_motion_blur = False


def desk(out: Path) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene_without()
    race.cycles(1920, 96, 7)
    scene, camera = bpy.context.scene, bpy.context.scene.camera
    camera.data.dof.use_dof = True
    m = camera.matrix_world
    (out / "camera.json").write_text(json.dumps({"matrix": [round(v, 6) for row in m for v in row], "lens": camera.data.lens, "sensor": camera.data.sensor_width, "shift": list(kit_shift())}))
    file = out / "desk.png"
    scene.render.filepath = str(file)
    bpy.ops.render.render()
    file.with_suffix(".json").write_text(json.dumps([[0, 0, 1, "raw"]]))
    race.glass.develop(file)


def kit_shift():
    c = bpy.context.scene.camera.data
    return c.shift_x, c.shift_y


def room(out: Path) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene_without()
    race.cycles(512, 128, 7)
    scene = bpy.context.scene
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.visible_glossy:
            o.visible_camera = True
    data = bpy.data.cameras.new("round")
    data.type, data.panorama_type, data.clip_start = "PANO", "EQUIRECTANGULAR", 0.01
    eye = bpy.data.objects.new("round", data)
    scene.collection.objects.link(eye)
    eye.location = race.spot((58, 0, 30))
    eye.rotation_euler = (math.pi / 2, 0, 0)  # looks along +y, up is z
    scene.camera = eye
    scene.render.resolution_x, scene.render.resolution_y = 512, 256
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = str(out / "room.hdr")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    what, OUT = sys.argv[1], Path(sys.argv[2]).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    if what != "arm":
        CAR, ART = sys.argv[3], Path(sys.argv[4])
    {"arm": arm, "desk": desk, "room": room}[what](OUT)
