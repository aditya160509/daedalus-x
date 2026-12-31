# The whole site as one story: the plan

Agreed with Aditya on 31 December 2026. The look, the gold, the light and the render settings are in
[`ENTRANCE-FILM.md`](ENTRANCE-FILM.md) and are not repeated here. Where the two differ on what happens on the page,
this file wins.

**One car wakes up, shows itself, stops time, opens, meets the wind, races, and leaves its wings behind.**

## 1. Decisions

| Decision | Why |
|---|---|
| The big scenes are rendered films, not live 3D | Live 3D drains the battery and the scroll never felt smooth |
| Each film plays by itself when it is reached, then rests on its last frame | Dragging a film back and forth with the finger stutters |
| The team's song plays **once**: entrance and arena | It is the peak. Heard again it is worth less |
| Every scene causes the next one | The finished car cannot suddenly be in pieces |
| Two things stay live: the wind you can touch, and the five lights | People should use the site, not only watch it |
| The names, the partners with the hand, and the normal pages stay as they are | They already work |
| From McQueen, Leon and NVIDIA we take ideas, and code where the licence allows. Never pictures | The film has to be ours |

## 2. The story

| # | Scene | Long | Kind | Sound |
|---|---|---|---|---|
| 0 | Flashes of a race, then black | 1.5 s | film | Three passes, cut off |
| 1 | The entrance in the dark | 18 s | film | **The song**: far away, then closer |
| 2 | The arena | 8 s | film | **The song**: full |
| 3 | One flash, and time stops | 4 s | film | Everything cut. One heartbeat |
| 4 | Into the wheel: the machine | 7 s | film | Ticking, metal, a low hum |
| 5 | The parts, explained | as long as they read | film that rests, text on top | Near silence, a tick for each line |
| 6 | The car closes | 5 s | film | One metal hit for each group of parts |
| 7 | The wind | as long as they stay | **live** | Air |
| 8 | Five lights | until they press | **live** | Ting, five times. Silence |
| 9 | The gas and the run | 6 s | film | Pin, burst, one long pass |
| 10 | The wings | 8 s | film that rests, names on top | Our own `wings` music |
| 11 | The normal site | | page | Quiet |

About 58 seconds of film. The first 18 exist in rough form.

### 0. Flashes of a race
Three blurred glimpses, each under half a second, then black. They make the silence after them louder.
All three are our own car. Nothing in them can be read clearly, so the car is still a secret.

### 1. The entrance
The seven shots of `ENTRANCE-FILM.md`. New after seeing the rough film:

- **Song.** Only air and a far, muffled hint of it at first. It opens up with each shot. Almost silent in the black
  before the door (12.3 s). **The beat drops when the crest lights up (16.4 s).**
- **Light sweeps.** Every shot starts nearly black and is woken by light crossing the car.
- **Door.** The opening must glow and spill over the car. Now it is a flat white window.
- **Gas hole.** The camera must travel. Now it looks like a photo.
- **Place.** Worn walls, scratched wet floor, pipes and tools that are barely there, mist that moves with the door.

### 2. The arena
The car rolls out of the black, low camera, a crowd full of phone lights. The camera rises and the whole car is seen for
the first time. The name appears.

### 3. Time stops
**Every flash in the crowd fires at once. White for two or three frames, then dark.** White first, because the eye is
blinded and then finds everything changed. Dark after, because the gold needs it.

The crowd stands still. The flashes hang in the air as points, like stars, and go out from the back to the front until
only the car is left. The camera starts towards the front wheel, which still turns, very slowly.

One flash only, and the small lights in the crowd stay small: large flashes more than three times a second can cause
seizures. Whoever asks their device for less motion gets a slow fade instead.

### 4. Into the wheel
1. The wheel fills the picture, seen straight along its axle.
2. **The cut: the wheel is now a gear.** Same size, same place, same speed.
3. The camera flies through a machine of gold and steel gears, out of true darkness.
4. One gear ahead, straight on, grows until it fills the picture.
5. **The cut back: that gear is the wheel again.**

Our car has no gears. This is the picture of precision, not a claim about the car, so no text here says otherwise.

**How the cut works.** Leon's does not depend on the spokes but on three rings that stand in the same place before and
after. Our wheel has the same three, measured from the CAD:

| Ring | Real size | Part of the picture's height |
|---|---|---|
| Outer edge of the tyre | 28.3 mm across | 95 % |
| Edge between rubber and cover | 19.2 mm across | 64 % |
| Centre | about 6 mm across | 20 % |

The gear gets blackened teeth out to 95 %, a bright ring at 64 % and a bright centre at 20 %. Both turn the same way at
the same speed, and the picture is darkest at the cut. Leon stays under 30 degrees per frame because his gear repeats
every 60 degrees and would seem to turn backwards. Our cover has one line across it, which repeats every 180.

### 5. The parts, explained
The camera pulls back from the wheel. **While we were inside, the car has opened.** All 23 parts hang in the dark. The
film rests here, and thin lines run to the real parts with real facts, one at a time. This is where the engineering is.

- Lines and text are part of the page, not of the film: sharp on every screen, readable aloud, changed without rendering.
- Only facts we can show: 23 parts, 8 grams of gas, 20 metres, and the numbers from our own simulation.
- It waits. Whoever wants to read, reads. Scrolling on starts the next film.

### 6. The car closes
The parts go home in five or six groups, each with one hit and very few sparks. It is **not** the song again. The last part
locks, and the lock pushes a ring of air outwards.

### 7. The wind
The ring of air becomes the wind. The car behind it is a still from the film. Only the air is live, it runs only while it
is on the screen, and a finger bends it. It is the air of our own simulation, as on the site now.

### 8. Five lights
The wind dies down. Ting, ting, ting, ting, ting. They go out, the visitor presses, and **that press fires the car**.
Their reaction time stays on the screen. Whoever does not press within two seconds gets the run anyway.

### 9. The gas and the run
The pin hits, the gas bursts out white, and the car is gone. Low lamps flicker over the gold. Finish line, black.

### 10. The wings
The air it leaves behind rises, turns to gold and opens as the wings of Garuda. The five names come up in the gold.
It rests there. This is the end of the film.

### 11. The normal site
What STEM Racing is, the ones that failed, the time we expect, the partners with the hand and your name on the car, contact.
As now. Only the reaction game moves up, into scene 8.

## 3. What we reuse

| From | Licence | What | For |
|---|---|---|---|
| Leon, `lib/act1_kit.py` | MIT | `gear`, `gear_wall`, `screw`, `jewel`, `bridge_plate`, `castle_nut`, `hairspring` | The mass of gears |
| Leon, `shots/act1_gears.py`, `shot_1E` | MIT | The flight along a path between gears, ending straight on one | Scene 4 |
| Leon, `shots/act2_car.py` | MIT | `explode_assemble`, `slam_fx`, `spin_decel` | Scene 6 |
| NVIDIA, `region_heart.py` | Apache 2.0 | `wheel`, `burnish_wheel`, `toothring`, `jewel`, `bridge`, and the metals | The four or five gears close to the lens |
| NVIDIA, `shot_s3.py`, `look.py` | Apache 2.0 | How a watch is lit and filmed close | Light of scene 4 |
| Ours | | Car from CAD, layered gold, garage, crest, cutting, finish | Everything |

- NVIDIA's close up, Leon's behind. NVIDIA's wheels have worn teeth, turning lines and punch marks that only show close up.
- Leon renders in EEVEE, we render in Cycles. His shapes and movements carry over. His lamps, fog and materials do not.
- NVIDIA's code is written for Blender 4.5, ours runs in 5.3. `filmlook.py` needs changes; the shapes should not.
- Their licence texts and names go into the repository with the first line we copy, and changed files say that they were changed.
- NVIDIA's name and logo appear nowhere.

### Mistakes Leon already made for us
- Milky picture: fog everywhere at 0.03. He ended at 0.004 with haze only in places.
- Comb lines on every gear: points on top of each other in the mesh. Clean it first.
- Cameras too flat, so wheels were seen from the edge. 24 to 36 degrees reads.
- Dust like a snowstorm. A few soft points are enough.
- Sparks: few, small and short, 3 to 8 frames.
- A part flies in, goes 2.5 cm too far on a full-size car, comes back and rests. That is what makes it feel heavy.

## 4. Sound

| Where | What |
|---|---|
| Entrance and arena | The team's song, once |
| Time stops | A hard cut to silence, then one low heartbeat |
| Machine | Ticking and metal, all from our own and CC0 recordings |
| Car closes | Hits on a steady beat of our own |
| Lights | Five clean tings |
| Run | Burst and one pass |
| Wings | Our own `wings` |

Everything starts silent until the visitor picks sound, as now.

## 5. How the page plays it

- The next film loads while the one before it plays. Nobody downloads a film they never reach.
- Each film ends on the picture the next one starts with, so waiting looks like a held shot.
- Scrolling on during a film goes to its end. Nobody is trapped.
- Tall phones get their own framing for the shots that need it: crest, arena, parts, wings.
- About 30 to 40 MB for someone who sees everything. To be measured.
- With less motion, less data, or a browser that refuses to play: the last frame of each film as a still.

## 6. The order of work

Nothing expensive is rendered before its cheap version is right.

1. **Entrance:** the song's build-up, light sweeps, door, gas hole, place. New rough film.
2. **The cut:** wheel to gear and back, small and rough. If it does not work, scene 4 changes before anything is built.
3. **Rough film of everything,** small, every fourth frame, with sound.
4. Aditya says yes to the timing.
5. Stills of every new scene in full quality. He says yes to the look.
6. Final render, scene by scene, on the M4 while it is plugged in, or on GitHub if its machines start again.
7. Onto the site: entrance first, then in order. The live site stays as it is until a scene is better than what it replaces.

A change later means rendering that one shot again, not the film.

## 7. Still open

- Final render time on the M4. One frame per shot has to be timed first.
- GitHub's machines have not started a job of ours since 30 December.
- Which facts go to which part in scene 5. The team should pick them.
- Whether the arena is rendered as a film or stays live. Film is the plan; the live one exists as a fallback.
