# Work of others in this film

| Whose | What | Licence |
|---|---|---|
| Leon Lin, [city-after-dark](https://github.com/Leonxlnx/city-after-dark) | The bodies of the crowd are made by his `people.py`; `fans.py` runs it and adds the poses. The figures in `people.npz` come from it | MIT, `city-after-dark-LICENSE` |
| Leon Lin, [escapement](https://github.com/Leonxlnx/escapement) | `../leon/`: three of his files and his list of shots, one line changed. Film B runs his gears, his cameras and his light. `../parts.py` follows his way to close a car. And the list of recordings of engines | MIT, `escapement-LICENSE` |
| NVIDIA, [The Watchmaker](https://github.com/NVlabs) | `../nvidia/`: the watch movement of the film. `region_heart.py` is changed: it runs in Blender 5.3 and carries our words, not theirs. The places say "Garuda" | Apache 2.0, `watchmaker-LICENSE` |
| Leon Lin, escapement | `../leon/desk.py`: the walnut and the pencils of the last scene, unchanged | MIT, `escapement-LICENSE` |
| NVIDIA, [nanolize, rally](https://github.com/NVlabs/nanolize) | `../nvidia/operate/`: the person at the desk, the glove and how it takes hold, unchanged. The rubber in `../metal.py` follows their `wear.py`, the glow in `../lens.py` their `optics.py` | Apache 2.0, `rally-LICENSE` |
| Matthew Abides, [RallyBench](https://github.com/matthewthedude/rallybench-film) | The evening sky behind the door in `../box.py` follows his `evening()`; written anew, changed: "Garuda" | MIT, `rallybench-LICENSE` |
| Matthew Abides, RallyBench | `../rallybench/spray_core.py`, unchanged: the water of the race. `../spray3.py` feeds it with our drive; the look of a drop in `../lap.py` and the sky in `../dusk.py` follow his: "Garuda" | MIT, `rallybench-LICENSE` |
| Berkay Orhan, [formula-racing](https://github.com/Berkay2002/formula-racing) | The line of Silverstone with its heights, and his map extract, from which `../survey.py` makes `silverstone.npz` | MIT, `formula-racing-LICENSE` |
| OpenStreetMap contributors | Woods, hedges, stands, houses, roads and gravel of Silverstone in `silverstone.npz` | [ODbL 1.0](https://www.openstreetmap.org/copyright) |
| Environment Agency | The heights along the track: contains Environment Agency data, 1 m laser survey, 2022 | [Open Government Licence 3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| TUM, [racetrack-database](https://github.com/TUMFTM/racetrack-database) | The widths of the track | LGPL 3.0 |
| Leon Lin, city-after-dark | The same people also sit in the stands of `../land.py` | MIT, `city-after-dark-LICENSE` |
| Robin Witzner, [First Tracks](https://github.com/RWitzner/first-tracks-ski-film) | The way to put air on after the render, `../air3.py`; written anew | MIT, `first-tracks-LICENSE` |
| elcronos, [Window Seat](https://github.com/elcronos/window-seat) | The idea of the drops on the lens, `../air3.py`; written anew | MIT, `window-seat-LICENSE` |
| Troy Sobotka, Benjamin Wrensch | The AgX curve as a formula in `../air3.py` | MIT |
| NVIDIA, rally | How a bracket trembles and a body sits on its springs, `../lap.py`, `../drive3.py`; written anew | Apache 2.0, `rally-LICENSE` |
| [NVIDIA code2video-rally](https://github.com/NVlabs/nanolize/tree/code2video-rally) | The worn, wet road near the lens: `nvidia/rally/` (`paving.py`, `wet.py`, `assets.py`, `craft.py`, `sim.py`) unchanged, called by `../tarmac.py` | as in its LICENSE, `rally-LICENSE` |
| NVIDIA code2video-rally | The driver (helmet, suit, gloves) and the steering wheel in the race: built by its `region_driver.py` and `region_wheel.py`, frozen by `../driver_bake.py`, gloves recoloured | Apache 2.0, `rally-LICENSE` |
| [NVIDIA The Projection Booth](https://github.com/NVlabs/nanolize/tree/code2video-projection-booth) | The workbench wall of the garage: bench, power corner, racks, chair, jacket, built by its `region_*.py`, frozen by `../booth_bake.py` | Apache 2.0, `rally-LICENSE` |
| [Poly Haven](https://polyhaven.com) | The evening skies (`belfast_sunset`, `industrial_sunset`, `kloppenheim_06`, `overcast_soil`) and photographed surfaces (also `aerial_asphalt_01`, `rocky_terrain_02`, `leafy_grass`, `aerial_mud_1`, `corrugated_iron`, `concrete_wall_003`) | CC0 |
| [ambientCG](https://ambientcg.com) | Photographed asphalt and ground | CC0 |
| [f1-round2](https://github.com/aipulsedaily/f1-round2) | The oaks in all woods of Silverstone are grown by its `tree_oak.py`; `../oaks.py` runs it and keeps the shapes | GPL 3, `f1-round2-LICENSE` |
| Leon Lin, escapement | The five hits in `../opened.py` follow his `shot_2B` | MIT, `escapement-LICENSE` |
| Ryan, [anatomy](https://github.com/wheresryan22/anatomy) | The rules of the drawings on the page (`../../src/draw/`): one camera, four tones, one lit subject. The code is ours | MIT, `anatomy.txt` |
| Alejandro Paul, Herr Von Muellerhoff | The hand the feather writes with (`../../fonts/`, `../../tools/write.py`) | OFL 1.1, `../../fonts/OFL.txt` |
| Makers of the recordings | See `../recordings/CREDITS.md` | CC0 1.0 |

- `cinema/rallybench/sound_engine.py` and `sound_dsp.py`: the engine of RallyBench by Matthew Abides (MIT), unchanged; `motor.py` drives it with our own race.
- `cinema/hall_bake.py`: pillars, gallery and roof of NVIDIA's Robot Badminton (`nanolize`, Apache 2.0), taken from its own build; changed: mirrored, doubled, pictures made smaller.
- `cinema/verge_bake.py`: plants and trees grown with `kit/flora` of NVIDIA's Rally (Apache 2.0).
- `cinema/nvidia/rally/scene/kit/fitout/wear.py`, `craft.py`: unchanged (Apache 2.0); asked by `worn.py`.
- `cinema/rallybench/sound_road.py`: unchanged (MIT); asked by `motor.py`. Water on the visor: RallyBench's `rain_sim.c`, run once, only its result is used.
