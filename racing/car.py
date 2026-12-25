"""Turn one of our designs into a full-size body for the race game.

    uv run --with pillow --with fast-simplification --with networkx python racing/car.py \
        data/designs/garuda_nf26_v2 apps/race/public/garuda.glb

The model car is scaled until its wheelbase matches the game's F1 car. Wheels, suspension, physics
and sound stay the game's, so its lap times say nothing about the model car's real drag.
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

F1_WHEELBASE_M = 3.6  # CAR.wheelbase in apps/race/src/core/constants.ts
WHEEL_RADIUS_M = 0.36
FACES = {"wing": 5000, "halo": 3500, "body": 8000}
TEAL, WHITE = "#0e7f86", "#f2f5f6"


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


def convert(design: Path, out: Path) -> None:
    scene = trimesh.load(design / "display.glb")
    if not isinstance(scene, trimesh.Scene):
        raise SystemExit("display.glb holds no named parts")
    axles = json.loads((design / "geometry.json").read_text())["axles"]
    front, rear = (axles[f"wheels_{end}"]["origin"][0] for end in ("front", "rear"))
    scale = F1_WHEELBASE_M / (rear - front)
    middle = (front + rear) / 2
    # The game's wheels are a little smaller, so the body drops to keep the axles inside them.
    drop = (axles["wheels_front"]["radius_m"] * scale - WHEEL_RADIUS_M) * 0.7

    def place(name: str, mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        """Model frame (x to the tail, z up) to the game's (x left, y up, z forward), full size."""
        mesh = mesh.copy()
        v = np.asarray(mesh.vertices)
        mesh.vertices = np.column_stack([-v[:, 1], v[:, 2], middle - v[:, 0]]) * scale
        mesh.vertices[:, 1] -= drop
        mesh.merge_vertices(merge_tex=True, merge_norm=True)
        limit = next((n for word, n in FACES.items() if word in name.lower()), 2000)
        if len(mesh.faces) > limit:
            mesh = mesh.simplify_quadric_decimation(face_count=limit)
        return mesh

    skip = ("wheel", "axle", "bearing", "ballast", "helmet", "tether")
    parts = {
        label: place(label, mesh)
        for name, mesh in scene.geometry.items()
        if not any(word in (label := name.partition("/")[2]).lower() for word in skip)
    }
    glb = Glb()
    glb.node("GARUDA")
    texture = {"index": glb.texture(png(paint(TEAL, WHITE, 26)))}
    shell = glb.material("paint", (1, 1, 1), 0.3, 0.2, baseColorTexture=texture)
    carbon = glb.material("carbon", (0.022, 0.023, 0.026), 0.42, 0.1)
    body = max((m for k, m in parts.items() if "body" in k.lower()), key=lambda m: m.area)
    low, high = body.bounds

    def side_view(v: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
        return np.column_stack(
            [(high[2] - v[:, 2]) / (high[2] - low[2]), 1 - (v[:, 1] - low[1]) / (high[1] - low[1])]
        )

    trim = [(mesh, carbon) for mesh in parts.values() if mesh is not body]
    glb.j["nodes"][0]["children"] = [
        glb.node("SHELL", mesh=glb.mesh("SHELL", [(body, shell)], side_view)),
        glb.node("TRIM", mesh=glb.mesh("TRIM", trim)),
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    glb.save(out)
    bounds = trimesh.util.concatenate(list(parts.values())).bounds.round(2).tolist()
    print(f"{out}: {out.stat().st_size // 1024} KB, scale {scale:.1f}, bounds {bounds}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    convert(Path(sys.argv[1]), Path(sys.argv[2]))
