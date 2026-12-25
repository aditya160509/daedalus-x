"""Turn one of our designs into a full-size car for the driving game.

    uv run --with pillow python racing/car.py data/designs/garuda_nf26_v2 out/garuda

The model car is scaled until its wheelbase is a real F1 car's, and written as the rig LibreCorsa's
src/lib/ported-car-model.ts reads (docs/PORTING-CARS.md): BODY, and four WHEEL_xx pivots each with a
rim and a tyre. Physics and sound stay the game's 2026 F1 car: only the shape is ours, so its lap
times say nothing about the model car's real drag.
"""

from __future__ import annotations

import io
import json
import struct
import sys
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from PIL import Image, ImageDraw

F1_WHEELBASE_M = 3.4
TYRE_FROM = 0.66  # share of the wheel radius where rubber starts
# id: (name, main colour, second colour, number)
LIVERIES: dict[str, tuple[str, str, str, int]] = {
    "garuda": ("Garuda teal", "#0e7f86", "#f2f5f6", 26),
    "ember": ("Ember", "#c8281e", "#ffd23f", 16),
    "papaya": ("Papaya", "#ff7a00", "#10151c", 4),
    "midnight": ("Midnight", "#14213d", "#e63946", 1),
    "silver": ("Silver", "#b9c0c7", "#00a19b", 63),
    "racing": ("Racing green", "#0b4f3c", "#c7f464", 14),
    "sky": ("Sky", "#2f7fe0", "#ffffff", 23),
    "rose": ("Rose", "#f06ba8", "#123f8c", 10),
    "pearl": ("Pearl", "#f4f4f2", "#c1121f", 87),
    "lime": ("Lime", "#52c234", "#0d0f12", 27),
}


class Glb:
    """The smallest glTF writer that can hold the rig: nodes, plain materials and one texture."""

    def __init__(self) -> None:
        self.blob = bytearray()
        self.j: dict[str, Any] = {
            "asset": {"version": "2.0", "generator": "Daedalus X racing/car.py"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            **{k: [] for k in ("nodes", "meshes", "materials", "accessors", "bufferViews")},
        }

    def _view(self, data: bytes) -> int:
        self.blob += b"\0" * (-len(self.blob) % 4)
        self.j["bufferViews"].append(
            {"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(data)}
        )
        self.blob += data
        return len(self.j["bufferViews"]) - 1

    def _accessor(self, values: np.ndarray[Any, Any], kind: str, component: int) -> int:
        entry: dict[str, Any] = {
            "bufferView": self._view(values.tobytes()),
            "componentType": component,
            "count": len(values),
            "type": kind,
        }
        if kind == "VEC3":
            entry |= {"min": values.min(0).tolist(), "max": values.max(0).tolist()}
        self.j["accessors"].append(entry)
        return len(self.j["accessors"]) - 1

    def material(
        self, name: str, rgb: tuple[float, float, float], rough: float, metal: float, **more: Any
    ) -> int:
        pbr = {"baseColorFactor": [*rgb, 1], "roughnessFactor": rough, "metallicFactor": metal}
        self.j["materials"].append(
            {"name": name, "pbrMetallicRoughness": pbr | more, "doubleSided": True}
        )
        return len(self.j["materials"]) - 1

    def texture(self, png: bytes) -> int:
        self.j["images"] = [{"bufferView": self._view(png), "mimeType": "image/png"}]
        self.j["textures"] = [{"source": 0}]
        return 0

    def mesh(self, name: str, parts: list[tuple[trimesh.Trimesh, int]], uv: Any = None) -> int:
        primitives = []
        for part, material in parts:
            smooth = trimesh.graph.smooth_shade(part, angle=np.radians(32))
            attributes = {
                "POSITION": self._accessor(smooth.vertices.astype("<f4"), "VEC3", 5126),
                "NORMAL": self._accessor(smooth.vertex_normals.astype("<f4"), "VEC3", 5126),
            }
            if uv is not None:
                flat = uv(np.asarray(smooth.vertices)).astype("<f4")
                attributes["TEXCOORD_0"] = self._accessor(flat, "VEC2", 5126)
            index = self._accessor(smooth.faces.astype("<u4").ravel(), "SCALAR", 5125)
            primitives.append({"attributes": attributes, "indices": index, "material": material})
        self.j["meshes"].append({"name": name, "primitives": primitives})
        return len(self.j["meshes"]) - 1

    def node(self, name: str, **fields: Any) -> int:
        self.j["nodes"].append({"name": name, **fields})
        return len(self.j["nodes"]) - 1

    def save(self, path: Path) -> None:
        self.blob += b"\0" * (-len(self.blob) % 4)
        self.j["buffers"] = [{"byteLength": len(self.blob)}]
        text = json.dumps(self.j, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        size = 12 + 8 + len(text) + 8 + len(self.blob)
        path.write_bytes(
            struct.pack("<4sII", b"glTF", 2, size)
            + struct.pack("<I4s", len(text), b"JSON")
            + text
            + struct.pack("<I4s", len(self.blob), b"BIN\0")
            + bytes(self.blob)
        )


def paint(main: str, second: str, number: int) -> Image.Image:
    """The body seen from the side: nose at the left, floor at the bottom."""
    image = Image.new("RGB", (1024, 256), main)
    draw = ImageDraw.Draw(image)
    draw.polygon([(0, 256), (0, 205), (560, 176), (1024, 214), (1024, 256)], fill=second)
    draw.polygon([(600, 0), (660, 0), (760, 256), (700, 256)], fill=second)
    draw.polygon([(690, 0), (705, 0), (805, 256), (790, 256)], fill=second)
    draw.text((860, 40), str(number), fill=second, font_size=110)
    return image


def png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()


def convert(design: Path, out: Path) -> dict[str, Any]:
    scene = trimesh.load(design / "display.glb")
    if not isinstance(scene, trimesh.Scene):
        raise SystemExit("display.glb holds no named parts")
    axles = json.loads((design / "geometry.json").read_text())["axles"]
    front, rear = (axles[f"wheels_{end}"]["origin"][0] for end in ("front", "rear"))
    scale = F1_WHEELBASE_M / (rear - front)
    middle = (front + rear) / 2

    def place(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        """Model frame (x to the tail, z up) to the game's (x left, y up, z forward), full size."""
        mesh = mesh.copy()
        v = np.asarray(mesh.vertices)
        mesh.vertices = np.column_stack([-v[:, 1], v[:, 2], middle - v[:, 0]]) * scale
        return mesh

    parts = {name.partition("/")[2]: place(mesh) for name, mesh in scene.geometry.items()}
    glb = Glb()
    glb.node("CAR")  # filled in at the end
    name, main, second, number = LIVERIES["garuda"]
    shell = glb.material(
        "paint_body",
        (1, 1, 1),
        0.32,
        0.25,
        baseColorTexture={"index": glb.texture(png(paint(main, second, number)))},
    )
    carbon = glb.material("carbon_parts", (0.022, 0.023, 0.026), 0.42, 0.1)
    helmet = glb.material("helmet", (0.86, 0.88, 0.9), 0.25, 0.0)
    metal = glb.material("metal_axle", (0.62, 0.64, 0.67), 0.3, 0.9)
    rubber = glb.material("tyre_rubber", (0.018, 0.018, 0.019), 0.85, 0.0)
    rim = glb.material("rim_metal", (0.09, 0.095, 0.1), 0.35, 0.7)

    body = max((m for k, m in parts.items() if "body" in k.lower()), key=lambda m: m.area)
    low, high = body.bounds

    def side_view(v: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
        return np.column_stack(
            [(high[2] - v[:, 2]) / (high[2] - low[2]), 1 - (v[:, 1] - low[1]) / (high[1] - low[1])]
        )

    trim: list[tuple[trimesh.Trimesh, int]] = []
    wheels: dict[str, trimesh.Trimesh] = {}
    for label, mesh in parts.items():
        key = label.lower()
        if mesh is body or "ballast" in key or "bearing" in key:
            continue
        if key.startswith("wheel"):
            end = "F" if "front" in key else "R"
            wheels[f"{'L' if mesh.centroid[0] > 0 else 'R'}{end}"] = mesh
        else:
            look = helmet if "helmet" in key else metal if key.startswith("axle_") else carbon
            trim.append((mesh, look))
    children = [
        glb.node("SHELL", mesh=glb.mesh("SHELL", [(body, shell)], side_view)),
        glb.node("TRIM", mesh=glb.mesh("TRIM", trim)),
    ]
    root = [glb.node("BODY", children=children)]
    centres, radii, halves = {}, {}, {}
    for corner, mesh in wheels.items():
        centre = mesh.bounds.mean(axis=0)
        size = np.ptp(mesh.bounds, axis=0)
        radius, half = float(size[1] / 2), float(size[0] / 2)
        mesh.vertices = np.asarray(mesh.vertices) - centre
        far = np.linalg.norm(np.asarray(mesh.triangles_center)[:, 1:], axis=1) > TYRE_FROM * radius
        tyre, inner = (mesh.submesh([np.flatnonzero(pick)], append=True) for pick in (far, ~far))
        pivot = f"WHEEL_{corner}"
        kids = [
            glb.node(f"{pivot}_RIM", mesh=glb.mesh(f"{pivot}_RIM", [(inner, rim)])),
            glb.node(f"{pivot}_TYRE", mesh=glb.mesh(f"{pivot}_TYRE", [(tyre, rubber)])),
        ]
        root.append(glb.node(pivot, translation=centre.tolist(), children=kids))
        centres[pivot], radii[corner], halves[corner] = centre.tolist(), radius, half
    head = next(m for k, m in parts.items() if "helmet" in k.lower())
    eye = [
        0.0,
        float(head.bounds[0][1] * 0.35 + head.bounds[1][1] * 0.65),
        float(head.bounds[1][2]) + 0.05,
    ]
    nose = float(max(m.bounds[1][2] for m, _ in trim))
    top = float(max(m.bounds[1][1] for m, _ in trim))

    def camera(pos: list[float], pitch: float) -> dict[str, Any]:
        return {"pos": [round(v, 3) for v in pos], "pitchDeg": pitch, "fov": 60}

    swap = lambda d: {f"{k[0]}{k[1]}": round(v, 4) for k, v in d.items()}  # noqa: E731
    glb.j["nodes"][0] |= {
        "children": root,
        "extras": {
            "wheelCentres": centres,
            "tyreRadius": swap(radii),
            "tyreHalfWidth": swap(halves),
            "wheelbaseM": F1_WHEELBASE_M,
            "cameras": {
                "cockpit": camera(eye, -3),
                "tcam": camera([0, top + 0.15, eye[2] - 0.7], -7),
                "dash": camera([0, eye[1] + 0.05, eye[2] + 0.5], -4),
                "bumper": camera([0, 0.45, nose - 0.3], -1),
                "nearChase": camera([0, 1.9, -5.4], -8),
                "farChase": camera([0, 2.5, -7.6], -9),
            },
            "skinMaps": {"paint_body": "body.png"},
            "source": {"title": design.name, "converted": "racing/car.py"},
        },
    }
    out.mkdir(parents=True, exist_ok=True)
    glb.save(out / "car.glb")
    for ident, (_, one, two, num) in LIVERIES.items():
        folder = out / "skins" / ident
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "body.png").write_bytes(png(paint(one, two, num)))
    everything = trimesh.util.concatenate([m for m, _ in trim] + [body])
    size = np.ptp(everything.bounds, axis=0)
    return {"scale": scale, "length_m": size[2], "width_m": size[0], "radii": radii, "eye": eye}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(convert(Path(sys.argv[1]), Path(sys.argv[2])))
