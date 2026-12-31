# The entrance film

The first seconds of the team site, rendered in Blender 5.3 from code. The plan, the look and the limits are in
[`docs/team-site/ENTRANCE-FILM.md`](../../../docs/team-site/ENTRANCE-FILM.md).

| File | What it does |
|---|---|
| `mesh.py` | Takes the car from its CAD, with the exact direction of the surface at every point |
| `marks.py` | Turns the crest and the wordmark into height maps |
| `metal.py` | What things are made of |
| `shoot.py` | The set, the lamps, the cameras and the seven shots |
| `machine.py` | The gears inside the wheel, and the flight through them |
| `mix.py` | The sound: the song comes closer, holds its breath, and lands on the crest |
| `finish.py` | Lens glow, a red edge, colour fringes and grain, added after the render |
| `cut.py` | Puts the shots on the beats of the song and joins them to one film |
| `look.sh` | Every shot, small, on one sheet |
| `judge.py` | Says no to a picture that is too bright, too grey or too empty |

```bash
uv run python apps/team/cinema/mesh.py source.step car.npz          # source.step: the design on the `site` branch
uv run --no-project --with numpy --with scipy --with pillow --with cairosvg python apps/team/cinema/marks.py art
uv venv --python 3.13 blender && uv pip install --python blender/bin/python bpy==5.3.1
blender/bin/python apps/team/cinema/shoot.py car.npz art out spine --at 0.5            # one still
blender/bin/python apps/team/cinema/shoot.py car.npz art out spine --run 66 0 65 1     # the whole shot
```

A shot runs from 0 to 1. Lamps are set by how bright they look in the metal, not by their power, because polished
metal shows the lamp itself. Shots look first at `--wide 480 --samples 14`: all seven in about a minute.
