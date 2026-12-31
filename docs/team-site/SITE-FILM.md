# The whole site as one story: the plan

Agreed with Aditya on 31 December 2026. The look, the gold, the light and the render settings are in
[`ENTRANCE-FILM.md`](ENTRANCE-FILM.md) and are not repeated here. Where the two differ on what happens on the page,
this file wins.

**This is the one plan.** Whatever we agree on is written here at once. If anything else says something different, this
file is right.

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

## 2. Where we are

Tick a line only when it has been looked at, not when it has been written.

**The show (film A)**
- [x] Car from its CAD, checked for dents
- [x] Gold, rubber, steel, engraved crest
- [x] First rough film with the song
- [x] Workshop, wet floor, dust
- [x] Gas hole out, nose in
- [x] McQueen's order and rhythm in the code
- [ ] 0 race flashes
- [ ] 2 the name along the edge
- [ ] 3 the wheel ends closer
- [ ] 4 the number from above
- [ ] 6 light pours over the car
- [ ] 8 the star of light on the crest
- [ ] 9 and 10 the dark box and the way out
- [ ] 11 the stadium
- [ ] Rough film of all of it, yes from Aditya
- [ ] Time stops, with the words over it

**The machine (film B)**
- [x] The cut from wheel to gear, tested: the rings hand over in place
- [ ] Gears from both libraries in our gold and steel
- [ ] Flight through the machine, rough
- [ ] The open car
- [ ] The car closes and pushes out the air

**The race (film C)**
- [ ] Gas and run, rough
- [ ] Golden wings and five names, rough

**The page**
- [ ] Clips that play by themselves and rest
- [ ] The parts explained
- [ ] Touchable wind over a rendered picture
- [ ] Five lights that start the race
- [ ] Partners with the hand, polished
- [ ] Phone framings and fallbacks

**Finish**
- [ ] One frame of each shot timed on the M4
- [ ] Yes to the timing, then yes to the look
- [ ] Final render, about 1,300 frames
- [ ] Live, scene by scene

### What is wrong with the pictures

Written against the bar, not against the last version. A line is ticked when the fault is gone in a full HD frame.
"Changed" means the code is different and a small picture looks right.

| Shot | Fault | State |
|---|---|---|
| All | Scratches in the gold were closed curves and read as loose hairs | Changed |
| All | The car stood in black nothing | Changed: a workshop with shelves, pipes and cracks in the floor |
| All | Every shot was fully lit from its first frame | Changed: light comes up with the movement |
| All | Water on the floor had the shape of a coast on a map | Changed |
| All | The hottest gold is still paler than gold (0.78 to 0.80, limit 0.75) | Open |
| All | No fingerprint, no wear where hands lift the car | Open |
| Lines | Empty; light leaked between the panels | Changed: light scrapes over the door |
| Spine | Blue smears behind the car | Changed |
| Wheel | Hub looked like granite, cover like a vinyl record, letters did not read | Changed |
| Wheel | Right half of the background is black | Changed, not yet seen |
| Above | Crossing the car needs a light on the floor that does not mirror the lamp | Changed, not yet seen |
| Above | The halo is one flat grey; it needs a cast grain and a highlight on its edge | Open |
| Hole | The gold around it looked like wood | Changed: rings from the lathe |
| Hole | The camera hardly moved | Changed: it travels in |
| Hole | No cold breath of gas | Open |
| Door | The opening was a flat pale rectangle | Changed twice; second version not yet seen |
| Door | The car has no bright outline against the light | Open |
| Door | Shelves are plain boxes; from here they need recognisable things | Open |
| Crest | Outlines at the top of the wings are heavy | Open |
| Gears | Wheel is too dark at the cut, so its rings do not hand over to the gear's | Changed, not yet seen |
| Gears | Faces are blotchy at close range; they need fine turning lines and worn teeth | Open |

## 3. The story

Three films with calm between them, so that each one feels special. Film rests, page, touch, play, film, page.

| # | What | Long | Kind | Sound |
|---|---|---|---|---|
| **A** | **The show** | **about 30 s** | **film** | |
| 0 to 8 | The entrance in the dark | 19 s | film | **The song**: far away, then closer, drop on the crest |
| 9 to 11 | Out of the box, the crowd, the whole car at last | 8.5 s | film | **The song**: full |
| | One flash, and time stops | 3 s, then it rests | film | Everything cut. One heartbeat |
| | *In the frozen moment: what is STEM Racing?* | until they scroll | words over the still | Heartbeat, far away |
| **B** | **The machine** | **12 s** | **film** | |
| 4 | Into the wheel, through the gears, out again | 7 s, then it rests | film | Ticking, metal, a low hum |
| 5 | The car is open: the parts explained | as long as they read | words and lines over the still | Near silence |
| 6 | The car closes, a ring of air leaves it | 5 s | film | One metal hit for each group |
| 7 | The wind | as long as they stay | **touch** | Air |
| | *The ones that failed, the time we expect* | | page | Quiet |
| 8 | Five lights | until they press | **play** | Ting, five times. Silence |
| **C** | **The race** | **14 s** | **film** | |
| 9 | The gas and the run | 6 s | film | Pin, burst, one long pass |
| 10 | The wings and the five names | 8 s, then it rests | film | Our own `wings` music |
| 11 | Partners with the hand, contact | | page | Quiet |

About 56 seconds of film, about 1,350 frames.

### 1 and 2. The entrance and the arena

McQueen's entrance, in his order and his rhythm, with our car. The idea in one line: **who is this?** It is answered one
piece at a time, each piece something you know the car by. Then the light explodes, and then you see it.

| # | Seconds | McQueen | Ours | State |
|---|---|---|---|---|
| 0 | 1.0 | Race flashes: blurred, bright, loud | Three glimpses of our car at full speed, then a hard cut to black | To make |
| 1 | 2.0 | Two lines of light | Two lines draw down the door, land on the wet floor | Good |
| 2 | 2.0 | The roof; the light uncovers his name | The gold edge; the light runs along it and uncovers **GARUDA**, engraved | Name is missing |
| 3 | 3.4 | The wheel, closer and closer. The longest look | The front wheel until it fills the picture, GARUDA on the rubber | Good, must end closer |
| 4 | 2.1 | "95" from above | From above; the light crosses the **number**, engraved | Number is missing |
| 5 | 2.0 | Headlights | The nose, low and close | Good |
| 6 | 3.5 | From behind: light pours over him, all else black | From behind: the door sinks, light pours over the wing and the back, all else black | Too grey |
| 7 | 1.4 | The bolt, waiting in the dark | The crest, waiting in the dark | Good |
| 8 | 1.4 | **The bolt explodes in a star of light** | **The crest explodes in a star of light, on the beat drop** | No real flash yet |
| 9 | 1.5 | He waits in the dark box, seen from outside | The car waits in the dark box, only its nose edge lit | To make |
| 10 | 4.0 | He rolls out, cameras flash everywhere | It rolls out onto the track, cameras flash everywhere | First try came out black |
| 11 | 3.0 | The whole stadium | The camera rises: the whole car, the whole stadium, the name | To make |

About 27 seconds, then time stops.

- **Rule for every dark shot:** almost black at first, the light crosses, one thing is recognised, cut. A shot in which
  nothing can be recognised does not belong here. That is why the gas hole is out; it comes back in the race.
- **The flash** is the peak: a white core on the crest, long thin streaks, a few soft discs of the lens, gone within a
  second. Song and flash land on the same frame.
- **After the flash** the song is at full power and nothing is dark any more. That is the reward for the waiting.
- **The song:** far away at the lines, closer with each shot, almost silent just before the door, held breath, drop on 8.
- **Flashes in the crowd** are small and scattered. The whole picture never flickers.

### 3. Time stops
**Every flash in the crowd fires at once. White for two or three frames, then dark.** White first, because the eye is
blinded and then finds everything changed. Dark after, because the gold needs it.

The crowd stands still. The flashes hang in the air as points, like stars, and go out from the back to the front until
only the car is left. The camera starts towards the front wheel, which still turns, very slowly.

**What is STEM Racing?** Showing this on a page of its own would break the film between the flash and the wheel. So it is
told *inside* the frozen moment. The film rests, the flashes hang still, and one short line after another appears:

> Five students.
> One tiny car.
> Twenty metres.
> About one second.
> **This is STEM Racing.**

- One line at a time, under half a minute of reading in all, large and calm, on the dark half of the picture.
- It moves on by scrolling. The next scroll lets time run again just enough for the camera to reach the wheel.
- The first 28 seconds of film end here, so the visitor gets a breath before the machine without ever leaving the story.
- "About one second" is our own prediction (1.07 s), and the page says so further down.
- A link for "tell me more" leads to the normal text. Judges and sponsors can get there at once.

One flash only, and the small lights in the crowd stay small: large flashes more than three times a second can cause
seizures. Whoever asks their device for less motion gets a slow fade instead.

### 4. Into the wheel
While the words were on the screen the wheel kept turning, very slowly. It is the only thing that moves in the frozen
world, so the eye is already on it when the camera goes there.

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
- One part lights up at a time while the others fall back into the dark, so it is always clear what the words are about.
- Order: body and its shape, wheels and bearings, wings, halo, gas chamber. From what everyone sees to what nobody sees.
- It waits. Whoever wants to read, reads. Scrolling on starts the next film.

### 6. The car closes
The parts go home in five or six groups, each with one hit and very few sparks. It is **not** the song again. The last part
locks, and the lock pushes a ring of air outwards.

### 7. The wind
The ring of air becomes the wind. The car, the room and the light are one rendered picture in film quality. Only the
lines of air on top are drawn live, only while they are on the screen, and a finger bends them. They pass behind the car
where they should, because the picture carries its depth with it. One honest limit: live air cannot throw light on the gold.
It is not the full film look, but close to it, and it costs far less battery than drawing the whole car.
 It is the air of our own simulation, as on the site now.

### 8. Five lights
The wind dies down. Ting, ting, ting, ting, ting. They go out, the visitor presses, and **that press fires the car**.
Their reaction time stays on the screen. Whoever does not press within two seconds gets the run anyway.

### 9. The gas and the run
The pin hits, the gas bursts out white, and the car is gone. Low lamps flicker over the gold. Finish line, black.

### 10. The wings
The air it leaves behind rises, turns to gold and opens as the wings of Garuda. The five names come up in the gold.
It rests there. This is the end of the film.

### 11. The normal site
Partners with the hand and your name on the car, then contact. The hand gets better light and skin, the idea stays.
The ones that failed and the time we expect move up, between the wind and the lights. The reaction game becomes scene 8.
The team's names stay as readable text for people and search engines, also when the film is not played.

## 4. What we reuse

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

## 5. Sound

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

## 6. How the page plays it

- The next film loads while the one before it plays. Nobody downloads a film they never reach.
- Each film ends on the picture the next one starts with, so waiting looks like a held shot.
- Scrolling on during a film goes to its end. Nobody is trapped.
- Tall phones get their own framing for the shots that need it: crest, arena, parts, wings.
- About 30 to 40 MB for someone who sees everything. To be measured.
- With less motion, less data, or a browser that refuses to play: the last frame of each film as a still.

## 7. The order of work

Nothing expensive is rendered before its cheap version is right.

1. **Entrance:** the song's build-up, light sweeps, door, gas hole, place. New rough film.
2. **The cut:** wheel to gear and back, small and rough. If it does not work, scene 4 changes before anything is built.
3. **Rough versions of all three films,** small, every fourth frame, with sound.
4. Aditya says yes to the timing.
5. Stills of every new scene in full quality. He says yes to the look.
6. Final render, scene by scene, on the M4 while it is plugged in, or on GitHub if its machines start again.
7. Onto the site: entrance first, then in order. The live site stays as it is until a scene is better than what it replaces.

A change later means rendering that one shot again, not the film.

## 8. Still open

- Final render time. At the 160 to 224 seconds a frame measured on our four slow cores, 1,300 frames are 58 to 81 hours
  there, 3 to 4 hours on 20 machines like it, and by public scores roughly 3 to 6 hours on the M4. Nothing but the
  first figure is measured.
- GitHub gives the whole account 20 machines at a time, across all projects. While another project uses them all,
  ours wait. A film render needs a free slot in that queue, so it has to be planned, not just started.
- Which facts go to which part in scene 5. The team should pick them.
- Whether the arena is rendered as a film or stays live. Film is the plan; the live one exists as a fallback.
