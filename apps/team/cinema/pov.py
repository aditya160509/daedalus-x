"""Where he sits: what the eyes of the driver see of his own car. The edge of the cockpit with its padding, the gold of the nose
running away before him, the halo, two mirrors that show what is behind, screws of NVIDIA's Rally (`fitout/parts.py`, Apache 2.0,
unchanged), and a display that one can read. Numbers here are metres from his eyes: x back, y to the right, z up.
"""

import math
import sys
from pathlib import Path

import bpy
import kit
import numpy as np
import take
from kit import SCALE
from mathutils import Matrix, Vector

KIT = Path(__file__).parent / "nvidia" / "rally" / "scene" / "kit"


def spot(eyes, x: float, y: float, z: float) -> tuple:
    return eyes[0] + x / SCALE, eyes[1] + y / SCALE, eyes[2] + z / SCALE


def carbon(name: str, shine: float):
    """Woven carbon under clear coat: threads over two and under two, each way with its own gleam."""
    p = take.metal.Paint(name)
    x, y, z = p.node("SeparateXYZ", p.place).outputs
    u, v = p.math("DIVIDE", p.math("ADD", x, p.math("MULTIPLY", z, 0.7)), 0.0042), p.math("DIVIDE", p.math("ADD", y, p.math("MULTIPLY", z, 0.7)), 0.0042)
    over = p.math("LESS_THAN", p.math("MODULO", p.math("ABSOLUTE", p.math("ADD", p.math("FLOOR", u), p.math("FLOOR", v))), 4.0), 1.5)
    thread = p.mix(over, p.math("SINE", p.math("MULTIPLY", u, math.pi)), p.math("SINE", p.math("MULTIPLY", v, math.pi)))
    dust = p.between(p.noise(0.06, detail=7), 0.52, 0.72, 0, 0.5)
    colour = p.mix(over, (0.013, 0.013, 0.014), (0.024, 0.024, 0.026))
    colour = p.mix(dust, colour, (0.040, 0.038, 0.035))
    return p.finish(Base_Color=colour, Roughness=p.mix(dust, 0.34, 0.55), Normal=p.relief(thread, 0.0006, 0.35), Coat_Weight=shine, Coat_Roughness=0.05)


def padded():
    """Suede over foam: stitched, darker where his arms rub."""
    p = take.metal.Paint("cockpit padding")
    grain, rub = p.noise(0.004, detail=5), p.noise(0.10, detail=4)
    return p.finish(Base_Color=p.mix(p.between(rub, 0.4, 0.65, 0, 1), (0.014, 0.014, 0.015), (0.026, 0.025, 0.024)), Roughness=p.between(grain, 0.3, 0.7, 0.72, 0.92), Normal=p.relief(grain, 0.0012, 0.5), Sheen_Weight=0.35)


def strip(name, rings, look, closed=False, smooth=True) -> str:
    """A skin over rings of points that all have the same count."""
    n, rows, faces = len(rings[0]), [q for r in rings for q in r], []
    for i in range(len(rings) - 1):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            faces.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    o = take.mesh(name, rows, faces, look)
    if smooth:
        o.data.shade_smooth()
    return o.name


def pipe(name, path, r, look, flat=1.0, n=14) -> str:
    """A tube along a path; `flat` presses it from above."""
    path, rings = [Vector(q) for q in path], []
    for i, q in enumerate(path):
        way = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        side = way.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 0.05 else Vector((0, 1, 0))
        up = side.cross(way)
        rr = r(i / (len(path) - 1)) if callable(r) else r
        rings.append([tuple(q + side * math.cos(a) * rr + up * math.sin(a) * rr * flat) for a in np.linspace(0, math.tau, n, endpoint=False)])
    return strip(name, rings, look, closed=True)


def built(eyes, c: dict, f: float) -> list[str]:
    at = lambda x, y, z: spot(eyes, x, y, z)  # noqa: E731
    gold = bpy.data.objects["body"].data.materials[0]
    weave, black, soft = carbon("cockpit carbon", 0.8), kit.plain("cockpit black", (0.012, 0.012, 0.013), 0.42), padded()
    names = []
    # The edge: a horseshoe round him, open behind. Inside padding, outside the gold shoulder of the car that falls away.
    path = []
    for t in np.linspace(-1, 1, 61):
        a = t * 2.05
        path.append((-0.36 - 0.60 * math.cos(a) * (1.0 if abs(a) < 1.571 else 1.9), 0.335 * math.copysign(min(1.0, abs(math.sin(min(abs(a), 1.571))) ** 0.62), t), -0.245 + 0.050 * (1 - math.cos(a)) * 0.9))
    cross = ((-0.060, -0.10), (-0.046, -0.030), (-0.030, 0.004), (-0.006, 0.018), (0.020, 0.016), (0.040, 0.004), (0.052, -0.012))
    rings, shoulder = [], []
    for i, (x, y, z) in enumerate(path):
        a, b = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
        way = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
        out = Vector((way.y, -way.x, 0))
        if out.dot(Vector((x + 0.36, y, 0))) < 0:
            out = -out
        beside = float(np.interp(abs(np.linspace(-1, 1, 61)[i]), (0.0, 0.42, 0.72, 1.0), (0.16, 0.22, 0.85, 1.25)))  # padding beside his head; before him only a lip of rubber
        rings.append([at(x + out.x * u * beside, y + out.y * u * beside, z + w * beside) for u, w in cross])
        drop = 0.5 + 0.5 * abs(math.sin(min(1.571, abs(np.linspace(-1, 1, 61)[i] * 2.05))))
        shoulder.append([at(x + out.x * (u * (1.5 - 0.6 * (1 - drop)) - 0.046 * (1 - beside / 1.25)), y + out.y * (u - 0.046 * (1 - beside / 1.25)), z - 0.006 - w * drop) for u, w in ((0.050, 0.0), (0.075, 0.004), (0.11, 0.016), (0.16, 0.052), (0.20, 0.115), (0.225, 0.20), (0.235, 0.34))])
    names += [strip("cockpit edge", rings, soft), strip("cockpit shoulder", shoulder, gold)]
    # The nose, seen along its back: a ridge, two falling sides, narrower to the front.
    rings = []
    for u in np.linspace(0, 1, 30):
        x, half, z = -0.98 - 1.95 * u, 0.265 - 0.150 * u**0.8, -0.262 - 0.235 * u**1.25
        rings.append([at(x, half * s, z - 0.030 * abs(s) ** 2.4 * (1 + 1.5 * u) - (0.16 if abs(s) > 1.01 else 0)) for s in (-1.06, -1, -0.92, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 0.92, 1, 1.06)])
    names.append(strip("cockpit nose", rings, gold))
    # A dark hood before the wheel keeps the light off the display; on it a small mast that measures the air.
    rings = [[at(-0.80 - 0.20 * u, y, -0.212 - 0.012 * u - 0.9 * y * y + 0.016 * math.sin(math.pi * u)) for y in np.linspace(-0.245, 0.245, 17)] for u in np.linspace(0, 1, 9)]
    names.append(strip("cockpit hood", rings, weave))
    names.append(pipe("cockpit mast", [at(-1.52, 0, -0.33), at(-1.53, 0, -0.27), at(-1.56, 0, -0.235), at(-1.64, 0, -0.232)], lambda u: (0.0075 - 0.004 * u) / SCALE, black))
    # The halo: one leg before him, a hoop over the road, back to both shoulders.
    hoop = [at(0.30 - 1.16 * math.cos(a) ** 0.9 if math.cos(a) > 0 else 0.30, 0.43 * math.sin(a), 0.075 + 0.052 * math.cos(a)) for a in np.linspace(-1.5, 1.5, 49)]
    names.append(pipe("cockpit halo", hoop, 0.036 / SCALE, weave, flat=0.72, n=18))
    names.append(pipe("cockpit halo leg", [at(-1.02 + 0.16 * u**1.6, 0, -0.235 + 0.345 * u) for u in np.linspace(0, 1, 14)], lambda u: (0.030 - 0.011 * math.sin(math.pi * u)) / SCALE, weave, flat=1.9))
    for side in (-1, 1):
        names += mirror(at, side, black, gold)
    names += screws(eyes, side_path=path)
    names.append(screen(eyes, c, f))
    for n in names:  # the warm sheets that our gold lives from know only what belongs to the car
        o = bpy.data.objects[n]
        if o.data.materials and o.data.materials[0] == gold:
            kit.group("car").objects.link(o)
    return names


def mirror(at, side: int, black, gold) -> list[str]:
    """A housing of gold on two thin stalks, in it real glass: it shows what the scene has behind him, with drops on it."""
    x0, y0, z0, w, h = -0.74, 0.60 * side, -0.150, 0.100, 0.036
    lean = 0.33 * side  # turned to his eyes
    way = Matrix.Rotation(-lean, 3, "Z") @ Matrix.Rotation(0.10, 3, "Y")
    put = lambda a, b, c: at(*(Vector((x0, y0, z0)) + way @ Vector((a, b, c))))  # noqa: E731
    form = [(math.copysign(abs(math.cos(t)) ** 0.45, math.cos(t)), math.copysign(abs(math.sin(t)) ** 0.55, math.sin(t))) for t in np.linspace(0, math.tau, 44, endpoint=False)]
    shell = [[put(a, b * w * k, c * h * k) for b, c in form] for a, k in ((0.004, 0.93), (0.006, 1.0), (-0.004, 1.03), (-0.03, 1.0), (-0.058, 0.80), (-0.074, 0.46), (-0.079, 0.10))]
    names = [strip(f"cockpit mirror {side}", shell, gold, closed=True)]
    p = take.metal.Paint(f"mirror glass {side}")
    wet = p.between(p.noise(0.010, detail=2), 0.60, 0.66, 0, 1)
    look = p.finish(Base_Color=(0.86, 0.88, 0.90), Metallic=1.0, Roughness=p.mix(wet, 0.012, 0.10), Normal=p.relief(p.noise(0.010, detail=2), 0.0008, p.math("MULTIPLY", wet, 0.6)))
    rings = [[put(0.002 - 0.010 * (1 - k * k), b * w * 0.93 * k, c * h * 0.93 * k) for b, c in form] for k in (1.0, 0.75, 0.5, 0.25, 0.02)]  # a little curved, as they are
    names.append(strip(f"cockpit mirror glass {side}", rings, look, closed=True))
    for dx in (-0.012, -0.045):
        names.append(pipe(f"cockpit mirror stalk {side} {dx}", [put(dx, -0.02 * side, -h * 0.9), at(x0 + dx - 0.02, y0 - 0.13 * side, z0 - 0.085), at(x0 + dx - 0.03, y0 - 0.24 * side, z0 - 0.135)], 0.0055 / SCALE, black, flat=2.2, n=10))
    return names


def screws(eyes, side_path) -> list[str]:
    """NVIDIA's button heads and washers where panels end: round the hood, at the foot of the halo, along the shoulder."""
    for p in (str(KIT / "fitout"), str(KIT)):
        if p not in sys.path:
            sys.path.insert(0, p)
    try:
        import parts
    except Exception as e:  # the picture is worth more than its screws
        print("no screws:", e)
        return []
    parts.QUIET, before = True, set(bpy.data.objects)
    places = [((-0.985, y, -0.226 - 0.9 * y * y), (0.1, 0.9 * y * 2, 1)) for y in (-0.21, -0.13, 0.13, 0.21)]
    places += [((-0.815, y, -0.204 - 0.9 * y * y), (0, 1.8 * y, 1)) for y in (-0.22, 0.22)]
    places += [((-1.045 + 0.05 * math.cos(a), 0.045 * math.sin(a), -0.262), (0, 0, 1)) for a in (0.8, 2.3, 4.0, 5.5)]
    for s in (-1, 1):
        places += [((x, s * 0.452, -0.212 - 0.02), (0, s * 0.35, 1)) for x in (-0.50, -0.34, -0.18, -0.02)]
    for k, (q, n) in enumerate(places):
        parts.bolt("M5", 0.012, "button", material="zinc", lod=1, at=Vector(spot(eyes, *q)) * SCALE, normal=Vector(n).normalized(), turn=0.7 * k)
    made = [o for o in bpy.data.objects if o not in before]
    shift = Matrix.Translation((-kit.MIDDLE * SCALE * 0, 0, 0))
    for o in made:
        o.matrix_world = shift @ o.matrix_world
    return [o.name for o in made if o.type == "MESH" and o.parent is None]


SHIFTS = 34  # the picture on which he takes the next gear


def screen(eyes, c: dict, f: float) -> str:
    """What stands on the display: gear, speed, lamps of the revs, four tyres with their warmth, the charge. Numbers, no words."""
    from PIL import Image, ImageDraw, ImageFont

    wide, high = 1100, 620
    picture = Image.new("RGB", (wide, high), (3, 4, 6))
    pen = ImageDraw.Draw(picture)
    font = ImageFont.load_default
    c = dict(c)  # he pulls the lever once: the lamps run full, the number jumps, the revs fall
    c["gear"], c["rpm"] = (7, 10900 + 1750 * min(1.0, f / 33)) if f < SHIFTS else (8, 10700 + 26 * (f - SHIFTS))
    lit = float(np.clip((c["rpm"] - 9000) / 3600, 0, 1)) * 15
    for k in range(15):
        on = k < lit and (lit < 14.2 or int(f * 1.5) % 2)
        colour = ((30, 235, 70), (255, 40, 24), (70, 120, 255))[k // 5] if on else (22, 24, 28)
        x = 44 + k * 69
        pen.rounded_rectangle((x, 26, x + 52, 62), 9, fill=colour)
    white, dim, amber = (238, 240, 236), (96, 104, 112), (255, 176, 40)
    pen.text((wide / 2, 330), str(int(c["gear"])), font=font(330), fill=white, anchor="mm")
    pen.text((212, 175), f"{int(c['v'] * 3.6)}", font=font(108), fill=white, anchor="mm")
    pen.text((888, 175), f"-0.{180 + int(f) // 6 * 7}", font=font(92), fill=(70, 240, 110), anchor="mm")
    pen.text((212, 300), f"{int(c['rpm'] * 1.45) // 50 * 50}", font=font(64), fill=dim, anchor="mm")
    pen.text((888, 300), f"{61 + int(f / 9)}", font=font(64), fill=amber, anchor="mm")
    for k, (x, y) in enumerate(((110, 400), (250, 400), (110, 500), (250, 500))):
        warm = 0.45 + 0.3 * math.sin(1.7 * k + f / 50)
        pen.rounded_rectangle((x, y, x + 62, y + 82), 12, fill=(int(60 + 180 * warm), int(200 - 90 * warm), 50))
    pen.rounded_rectangle((770, 420, 1010, 470), 10, outline=dim, width=4)
    pen.rounded_rectangle((778, 428, 778 + int(224 * (0.82 - 0.003 * f)), 462), 6, fill=(80, 150, 255))
    pen.rounded_rectangle((770, 510, 1010, 560), 10, outline=dim, width=4)
    pen.rounded_rectangle((778, 518, 778 + int(224 * (0.55 + 0.002 * f)), 552), 6, fill=amber)
    pen.line((390, 110, 390, 590), fill=(30, 34, 40), width=3)
    pen.line((710, 110, 710, 590), fill=(30, 34, 40), width=3)
    image = bpy.data.images.new("display", wide, high)
    image.pixels.foreach_set((np.dstack([np.asarray(picture.transpose(Image.FLIP_TOP_BOTTOM), np.float32) / 255, np.ones((high, wide), np.float32)])).ravel())
    image.pack()
    p = take.metal.Paint("display")
    uv = p.nodes.new("ShaderNodeTexCoord").outputs["UV"]
    t = p.node("TexImage", uv)
    t.image = image
    look = p.finish(Base_Color=(0.004, 0.004, 0.005), Roughness=0.16, Coat_Weight=0.6, Coat_Roughness=0.03, Emission_Color=t.outputs[0], Emission_Strength=1.9)
    x0, z0, w, h = 26.0, 47.1, 3.9, 2.2
    rows = [(x0 + 0.35 * b * h / 2, a * w / 2, z0 + b * h / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o = take.mesh("display", rows, [(0, 1, 2, 3)], look)
    layer = o.data.uv_layers.new(name="UVMap")
    for loop, q in zip(layer.data, ((0, 0), (1, 0), (1, 1), (0, 1)), strict=True):
        loop.uv = q
    return o.name
