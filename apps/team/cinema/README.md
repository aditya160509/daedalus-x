# The entrance film

The first seconds of the team site, rendered in Blender 5.3 from code. The plan, the look and the limits are in
[`docs/team-site/ENTRANCE-FILM.md`](../../../docs/team-site/ENTRANCE-FILM.md).

**Version 3** (plan: [`docs/team-site/SITE-FILM.md`](../../../docs/team-site/SITE-FILM.md), what is built: F19): the clock is `V3` in `cut.py`, the programs
are `box.py`, `opened.py`, `dusk.py`, `lap.py`, `again.py`, `bench.py`; `air3.py` finishes the pictures, `mix3.py` makes the sound. All of them take the same arguments:

```bash
film-work/blender/bin/python apps/team/cinema/lap.py film-work/data/car.npz film-work/data OUT race_g --at 0.5 --wide 960 --samples 10
film-work/blender/bin/python apps/team/cinema/air3.py OUT/done OUT/race_g-0500.exr
```

Below are the files of version 2, most of which version 3 still uses.

| File | What it does |
|---|---|
| `mesh.py` | Takes the car from its CAD, with the exact direction of the surface at every point |
| `marks.py` | Turns the crest and the wordmark into height maps |
| `metal.py` | What things are made of |
| `cuts.py` | Cuts the crest, the name and the 26 into the car as real slopes, and opens the body under them |
| `fans.py` | Makes the crowd (`people.npz`) with the bodies of Leon Lin's city-after-dark and poses of our own |
| `kit.py` | Places in millimetres, lamps, camera with its drift, boxes, dust, mist, the garage |
| `arena.py` | The stands with their people, the ring of lamps, cameras going off, the race track |
| `shoot.py` | The car, the twelve shots, motion blur |
| `machine.py` | The gears inside the wheel, and the flight through them |
| `mix.py` | The sound: song, engine, stadium, chant, heart and silence. Recordings: `recordings/CREDITS.md`. The song's drop lands on the crest |
| `finish.py` | The star on the crest, small stars of lamps, glow, a red edge, fringes, grain. After the render |
| `cut.py` | Puts the shots on the beats of the song and joins them to one film |
| `look.sh` | Every shot, small, on one sheet |
| `judge.py` | Says no to a picture that is too bright, too grey or too empty |

```bash
uv run python apps/team/cinema/mesh.py source.step car.npz          # source.step: the design on the `site` branch
uv run --no-project --with numpy --with scipy --with pillow --with cairosvg python apps/team/cinema/marks.py art
blender/bin/python apps/team/cinema/cuts.py car.npz art cuts.npz      # beside car.npz
uv venv --python 3.13 blender && uv pip install --python blender/bin/python bpy==5.3.1
blender/bin/python apps/team/cinema/shoot.py car.npz art out spine --at 0.5            # one still
blender/bin/python apps/team/cinema/shoot.py car.npz art out spine --run 66 0 65 1     # the whole shot
```

A shot runs from 0 to 1. Lamps are set by how bright they look in the metal, not by their power, because polished
metal shows the lamp itself. Shots look first at `--wide 480 --samples 14`: all seven in about a minute.
