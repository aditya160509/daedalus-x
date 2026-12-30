"""Blender: turn the CAD display mesh into the web car, its contact shadow and the stand-in pictures.

    uv run --no-project --python 3.13 --with bpy python car.py <display.glb> <out folder>
"""

import math
import sys
from pathlib import Path

import bpy  # isort: skip  (it makes the next two importable)
import bmesh  # isort: skip
from mathutils import Vector  # isort: skip

SOURCE, OUT = Path(sys.argv[1]), Path(sys.argv[2])
SHARP = math.radians(28)
# A lighter copy of the parts whose CAD mesh is far finer than a screen can show.
KEEP = {"nose": 0.42, "rearwing": 0.42, "halo": 0.6}


def clean_name(raw: str, centre: Vector) -> str | None:
    """The part's short web name, or None for what the site leaves out."""
    raw = raw.lower()
    end = "front" if centre.x < 1 else "rear"
    if "helmet" in raw:
        return None
    if "bearing" in raw:
        return "bearing_" + raw.split("#")[1].split("_")[0].split(".")[0]
    if raw.startswith("wheels/wheel") or "wheel_" in raw.split("/")[-1][:6]:
        return f"wheel_{end}_{'left' if centre.y > 0 else 'right'}"
    for key, name in (
        ("carrier", f"tube_{end}"),
        ("axle", f"axle_{end}"),
        ("tether", f"tether_{end}"),
        ("tungsten", "ballast"),
        ("halo", "halo"),
        ("rear_wing", "rearwing"),
        ("nose", "nose"),
        ("body", "body"),
    ):
        if key in raw.split("/")[-1]:
            return name
    raise SystemExit(f"unknown part {raw}")


def load() -> list[bpy.types.Object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE))
    scene = bpy.context.scene
    root = bpy.data.objects.new("root", None)
    scene.collection.objects.link(root)
    for o in list(scene.objects):
        if o.parent is None and o is not root:
            o.parent = root
    # The file is z-up already; undo the importer's turn. Ten units to the metre suits the web camera.
    root.rotation_euler = (-math.pi / 2, 0, 0)
    root.scale = (10, 10, 10)
    bpy.context.view_layer.update()
    parts = []
    for o in [o for o in scene.objects if o.type == "MESH"]:
        b = bmesh.new()
        b.from_mesh(o.data)
        b.transform(o.matrix_world)
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=2e-4)
        low = Vector(min(v.co[i] for v in b.verts) for i in range(3))
        high = Vector(max(v.co[i] for v in b.verts) for i in range(3))
        centre = (low + high) / 2
        name = clean_name(o.name, centre)
        if name:
            for f in b.faces:
                f.smooth = True
            for e in b.edges:
                e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < SHARP
            bmesh.ops.translate(b, verts=b.verts, vec=-centre)
            mesh = bpy.data.meshes.new(name)
            b.to_mesh(mesh)
            part = bpy.data.objects.new(name, mesh)
            part.location = centre
            scene.collection.objects.link(part)
            parts.append(part)
        b.free()
    for o in [o for o in scene.objects if o not in parts]:
        bpy.data.objects.remove(o)
    for o in parts:
        ratio = KEEP.get(o.name)
        if ratio:
            m = o.modifiers.new("light", "DECIMATE")
            m.ratio = ratio
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_apply(modifier=m.name)
            o.data.validate()
            o.data.set_sharp_from_angle(angle=SHARP)
    return parts


def shade(parts: list[bpy.types.Object]) -> None:
    """How much sky each point sees when the car is assembled, kept as one colour a vertex."""
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=30, location=(1, 0, 0))
    floor = bpy.context.object
    scene.world = scene.world or bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 0.55
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.render.bake.target = "VERTEX_COLORS"
    for o in parts:
        o.data.color_attributes.new("ao", "BYTE_COLOR", "POINT")
        o.data.color_attributes.active_color_index = 0
        o.data.materials.append(bpy.data.materials.new("m"))
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type="AO")
    scene.render.bake.target = "IMAGE_TEXTURES"
    bpy.data.objects.remove(floor)


def export(parts: list[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / "car-raw.glb"),
        use_selection=True,
        export_normals=True,
        export_texcoords=False,
        export_materials="NONE",
        export_vertex_color="ACTIVE",
        export_active_vertex_color_when_no_material=True,
        export_yup=True,
    )
    faces = sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in parts)
    print("parts", len(parts), "faces", faces, sorted(o.name for o in parts))


def shadow() -> None:
    """Soft contact shadow under the whole car, as a picture for one plane."""
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=1, location=(1.02, 0, 0))
    floor = bpy.context.object
    floor.scale = (3.4, 1.7, 1)
    image = bpy.data.images.new("shadow", 512, 256, float_buffer=False)
    m = bpy.data.materials.new("floor")
    m.use_nodes = True
    node = m.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    m.node_tree.nodes.active = node
    floor.data.materials.append(m)
    scene.world.light_settings.distance = 0.8
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 128
    bpy.ops.object.select_all(action="DESELECT")
    floor.select_set(True)
    bpy.context.view_layer.objects.active = floor
    bpy.ops.object.bake(type="AO")
    image.filepath_raw = str(OUT / "shadow.png")
    image.file_format = "PNG"
    image.save()
    bpy.data.objects.remove(floor)
    print("shadow ok")


OUT.mkdir(parents=True, exist_ok=True)
made = load()
shade(made)
export(made)
shadow()
