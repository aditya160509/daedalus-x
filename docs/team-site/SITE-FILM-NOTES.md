# Notes to the films: the long version

> **This is no longer the plan.** The plan is [`SITE-FILM.md`](SITE-FILM.md). Here is everything behind it: how each picture feels, numbers, what was
> tried, criticism, sources. Nothing was removed. Older parts contradict newer ones; the plan decides.

Agreed with Aditya on 31 December 2026. The look, the gold, the light and the render settings are in
[`ENTRANCE-FILM.md`](ENTRANCE-FILM.md) and are not repeated here. Where the two differ on what happens on the page,
this file wins.

**New here? Read [`HANDOVER.md`](HANDOVER.md) first:** repositories, set up, twenty machines, how to work, and what the best films
teach.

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
- [x] 0 race flashes: built, judged in small pictures
- [x] 2 the name along the edge: built, judged in small pictures
- [x] 3 the wheel ends closer: built, judged in small pictures
- [x] 4 the number 26 from above: built, judged in small pictures
- [x] 6 light pours over the car: built, judged in small pictures
- [x] 8 the star of light on the crest: built, judged in small pictures
- [x] 9 and 10 the dark box and the way out: built, judged in small pictures
- [x] 11 the stadium, chanting: built, judged in small pictures
- [x] Rough film of all of it with sound (take 4), sent to Aditya
- [x] Aditya saw the first rough film. What he and I found wrong is in section 26
- [x] Repaired: new opening, five new shots after the crest, time stops, real crowd, real engine, clean gold, feather
- [ ] New rough film (take 6, every picture), yes from Aditya
- [ ] The team's own Ga-ru-da, recorded on a phone. Until then the chant is calculated
- [x] Everything moves like film: motion blur, a camera with weight: built, not yet judged in motion
- [x] Crest, name and number really cut into the gold
- [x] The gold has a world to mirror
- [ ] Time stops, with the words over it

**The machine (film B)**
- [x] The cut from wheel to gear, tested: the rings hand over in place
- [x] NVIDIA's whole watch movement builds in our Blender 5.3 (4 seconds, 75 parts, one small change)
- [x] Leon's gears and NVIDIA's watch run in our Blender, with our words
- [x] Flight through the machine, rough
- [x] The open car, rough
- [x] The car closes and pushes out the water, rough
- [ ] Rough film B with sound, yes from Aditya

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
- [ ] Yes to the timing, then yes to the look, for all three films
- [ ] Final render of **all three films in one run,** about 1,290 frames (agreed: not film by film)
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
| All | **No motion blur and no camera drift in the code at all,** though the rules ask for both | Open, first |
| All | The world around the car is black (0.001), so the gold mirrors nothing and turns brown | Open, first |
| Crest | It is a painted dent (a bump), so its lines are black outlines. No side of a cut ever catches light | Open, first |
| All | Fingerprints read as rings in wood. **Cause:** they are life size on a 20 cm car, so in the film's world a thumb is half a metre wide. Section 16 | Open, first |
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

He is a cartoon and we are not: real gold, real rubber, real water. The same scene should hit harder with us.

| # | Shot | Seconds | From to | You recognise | State |
|---|---|---|---|---|---|
| 0 | Race flashes | 1.0 | 0.0 to 1.0 | Speed | To make |
| 1 | Lines of light | 2.0 | 1.0 to 3.0 | A door, something behind it | Good |
| 2 | The gold edge | 2.0 | 3.0 to 5.0 | The name **GARUDA** | Name missing |
| 3 | The wheel | 3.4 | 5.0 to 8.4 | GARUDA on the rubber | Good, must end closer |
| 4 | From above | 2.1 | 8.4 to 10.5 | The number **26** | Number missing |
| 5 | The nose | 2.0 | 10.5 to 12.5 | Its face | Good |
| 6 | From behind | 3.5 | 12.5 to 16.0 | The shape of the whole car, black | Too grey |
| 7 | The crest waits | 1.4 | 16.0 to 17.4 | The crest | Good |
| 8 | **The flash** | 1.4 | 17.4 to 18.8 | The crest, burned into the eye | No real flash |
| 9 | The dark box | 1.5 | 18.8 to 20.3 | It is about to come | To make |
| 10 | The way out | 4.0 | 20.3 to 24.3 | The car, moving | Came out black |
| 11 | The stadium | 3.0 | 24.3 to 27.3 | All of it | To make |

**Rules for shots 1 to 7**
- Almost black at first. One light crosses. One thing is recognised. Cut. Nothing else is explained.
- The camera already moves when we cut to it and still moves when we leave. Slow, never stopping.
- Every cut falls on a beat of the song (0.6865 s), at most one frame beside it. The table is rounded.
- 24 frames a second, 2.35 to 1, a real shutter of half a frame's time.
- Behind the car there is always the workshop, barely there. Never pure black nothing, never bright enough to look at.

---

#### 0. Race flashes, 1.0 s, 25 frames
The loudest second, so that the next one is the quietest.
- **Pictures:** three, cut hard, 8 frames each. (a) A front wheel from the side at 20 cm, the track a grey streak under it.
  (b) Head on and low: the car comes at us, passes on the left, half out of the picture. (c) From behind and above: gold
  shoots away into a row of lamps.
- **Camera:** 24 mm, 24 mm, 50 mm. Shaken by hand, off level by up to 8 degrees. This is the only place where it shakes.
- **Light:** the bright arena, cold lamps from above, warm on the gold. Brightest part of the first 17 seconds.
- **Blur:** very strong, a full frame of shutter. Nothing can be studied; one feels gold and speed.
- **Made from:** the run of film C, so the running car is built once and used twice.
- **Sound:** three passes, left, right, away, with the crowd behind them. Then cut to nothing within one frame.
- **Right when:** someone who saw it says "a race", and cannot say what the car looks like.

#### 1. Lines of light, 2.0 s, 48 frames
- **Picture:** the inside of a shut door, straight on. Two cold lines draw themselves down its edges, from the top to the
  floor, in 1.1 s. They scrape over the panels, so the door appears. They reach the wet floor and lie in it.
- **Camera:** 28 mm, 9 mm above the floor of the model, dead centre, tilted up, so that the two lines **lean towards each other** as
  McQueen's do. Pushes in by a quarter of the way.
- **Light:** only the two lines. White core, blue-green edge. Panels lit from the side, the middle of the door stays black.
- **True details:** panel joints, dust turning in the light, cracks in the floor, a pool on each side.
- **Sound:** one lock. A low hum. The crowd far away, as through a wall. The song only as a pulse one is not sure of.
- **Right when:** the two lines are the only thing one remembers.

#### 2. The gold edge, 2.0 s, 49 frames
- **Picture:** the upper edge of the car from nose hump to wing, a thin cold line on black. A warm light runs along it
  from left to right, and in its path the word **GARUDA**, engraved along the flank under the edge, comes out of the dark
  letter by letter and sinks back.
- **Camera:** 100 mm, f/11, 117 mm away. The name fills 80 % of the width. Slides 6 mm; the light does the travelling.
- **Light:** one long warm strip that travels, one cold strip low behind for the rim.
- **To make:** the wordmark cut into the gold like the crest, 5.4 mm high, 34 mm long, on the flank from x = 47 to 81 mm,
  z = 32 to 38 mm (measured: the flank is flat there up to z = 40). Its path is `mark.png`. The crest ends at x = 42.5 and stays
  outside the picture, because it is still a secret.
- **True details:** fine polishing lines, a wiped smear beside the last letter, shelves out of focus behind.
- **Sound:** a soft rush that follows the light. The song a step closer.
- **Right when:** the name can be read once, in the middle of the shot, and not before.

#### 3. The wheel, 3.4 s, 82 frames. The longest look
- **Picture:** we glide past the front wheel at the height of its axle, and it grows until rubber and GARUDA fill the
  picture. Behind it the gold flank wakes up and leads away to the rear wheel.
- **Camera:** 28 mm, 13 mm above the floor, from in front of the wheel to its face. Ends with the wheel 110 % of the height,
  as his does. Now it ends at about 70 %.
- **Light:** a strip travels ahead of us along the flank. A flat sliver skims the rubber so that the raised letters throw
  shadows. The turned centre catches one spark.
- **True details:** seam of the mould, dust in the letters, the bolt, the wheel mirrored in the water.
- **Sound:** tyres on a wet floor, almost nothing. The song has a shape now.
- **Right when:** one wants to touch the rubber.

#### 4. From above, 2.1 s, 50 frames
- **Picture:** straight down on the black halo and the gold behind it. A band of light crosses from one side to the other
  and shows the number **26**, engraved behind the halo, large.
- **Camera:** 50 mm, f/11. Glides from halo to tail **and sinks**, from 110 to 60 mm above the deck, so that the number ends at two
  thirds of the picture's height, as his 95 does.
- **Light:** one soft band, 34 mm wide, crossing in 1.6 s. It lights the car only; the floor must not mirror it.
- **To make:** the 26 in the letter shapes of the wordmark, 12 mm high, cut like the crest, centred at x = 56 mm. The flat deck is
  16 mm wide (measured), so 14 mm would run over its edge. NF26 is the car's name.
- **True details:** cast grain and worn edges on the halo, the axles, polishing lines that bend with the surface.
- **Sound:** the band passes from left to right in the ears.
- **Right when:** the number is read before the cut, in one glance.

#### 5. The nose, 2.0 s, 49 frames. Its face
- **Picture:** low and close at the front corner. The light comes from the tip and runs up the nose. The front wheel stands
  black behind it.
- **Camera:** 60 mm, f/8, 13 mm above the floor, creeps around the tip by 20 mm.
- **Light:** warm from the front side, cold rim along the top line, one thin sliver on the front wing. **Two short bright glints side
  by side** near the tip, from two small lamps seen only in the gold. They are its eyes: they open one after the other.
- **True details:** the joint between nose and body, the edge of the front wing, two small lamps out of focus behind.
- **Sound:** the song is close, one wall away. It stops within a beat at the end of the shot.
- **Right when:** it looks as if it were looking at something.

#### 6. From behind, 3.5 s, 83 frames
- **Picture:** black, for a quarter of a second. A bolt, and the door begins to sink. Light pours in over its top edge, over
  the wing, down the back of the car. **Everything else is black.** The car is a hole in the light with a burning outline.
- **Camera:** 45 mm, low, dead centre, creeps closer and rises a little.
- **Light:** one blaze high behind the door, so strong that its edge disappears. Beams stand in the mist. Rim on the wing, the
  shoulders, both tyres. Shelves only as faint edges, at most a tenth as bright as now.
- **To fix:** mist far thinner, no flat bright field behind the door, no round lamps that can be counted.
- **True details:** mist rolling over the top of the door and falling, drops on the wing, light running forward on wet floor.
- **Sound:** bolt, motor, wind. The crowd comes in with the light, as if somebody opened a window. Tension rises.
- **Right when:** a small black and white copy of it still reads at once.

#### 7. The crest waits, 1.4 s, 33 frames
- **Picture:** the flank with the crest, almost dark. Light creeps in from the left and touches the first wing.
- **Camera:** 85 mm, f/8, drifts in.
- **Light:** the long warm strip, coming. The crest itself is only edges.
- **Sound:** everything rises, and then, for three frames before the flash, there is nothing at all.
- **Right when:** one holds one's breath.

#### 8. The flash, 1.4 s, 33 frames. The peak of the film
- **Picture:** the light reaches the crest and the crest explodes. In frame 1 a white core on the star in its middle. In
  frame 2 long thin streaks: one level across the whole picture, one steep, several short. In frames 3 to 8 soft discs of the
  lens drift the other way. By frame 20 it has gone, and the crest stands there in full gold light.
- **Camera:** the same shot as 7, no cut. A tiny jolt on frame 1.
- **Light:** a hard small lamp on the crest, 12 times the strength before, fading by half every 3 frames.
- **To make:** the star in `finish.py`, added after the render, so it can be tuned without rendering again. White core, cold
  streaks with a trace of rainbow at the ends, gold in the discs. It covers at most a third of the picture.
- **Sound:** **the beat drops on frame 1.** The song at full power, for the first and only time on the site.
- **Right when:** one blinks.

#### 9. The dark box, 1.4 s, 33 frames
- **Picture:** outside now, for the first time. The box stands open in the bright arena, its inside black. In it only a thin
  gold line: the edge of the nose. Left and right of the box the crowd, out of focus, full of small flashes.
- **Camera:** 50 mm, low, dead centre, 260 mm in front of the opening, still creeping.
- **Light:** cold stadium lamps from above on the frame of the box and the ramp. Nothing lights the car yet.
- **Sound:** song and crowd together.
- **Right when:** everyone knows what comes next.

#### 10. The way out, 4.1 s, 98 frames
- **Picture:** the car rolls towards us. Light climbs over it from the nose to the wing as it leaves the box. It passes the
  edge of the box, turns a little to the side, and is suddenly all there. Cameras go off left and right.
- **Camera:** 40 mm, the height of the nose, moves back with the car but slower, so the car grows.
- **Light:** three high stadium lamps with soft edges, a warm strip on the near side. Each flash close by lights the gold for
  one frame. The gold must be bright and rich here: this is the reward.
- **To fix:** the first try was black because the roof of the box stood between lamps and car. Lamps go in front of the box
  and lower. The box ends behind the car.
- **True details:** wheels turn at the right speed for the way they travel, wet tyre marks behind them, drops shaken off.
- **Sound:** flashbulbs, tyres, the roar.
- **Right when:** it feels heavy and proud, not like a toy being pushed.

#### 11. The stadium, 3.1 s, 75 frames
- **Picture:** the camera leaves the car and rises backwards. The car small and gold on a dark wet track, around it the stands,
  full to the top, thousands of small lights, the ring of lamps above. The word GARUDA stands large over it.
- **Camera:** 28 mm. Rises like a drone, from beside the car to 300 mm up and 880 mm away, slowing: 7.5 m and 22 m in the film's world.
  Tried: higher up, the ring of lamps leaves the picture and the car turns into a toy. From here lamps, stands and car fit together,
  and the car is one seventh of the width.
- **Light:** lamps burn into the lens a little. Light shafts in the haze. The car stays the warmest thing in the picture.
- **To make:** stands as rows of seats with simple figures, 6 kinds, placed 4,000 times. The word is part of the page, not of
  the film, so it stays sharp and can be read by a screen reader.
- **Sound:** the whole stadium chants **Ga-ru-da**, three beats, over the song. Made from many layered voices of our own or
  free recordings.
- **Right when:** it is the picture one would put on a wall. The film rests on it until all cameras fire at once and time stops.

---

**The song, on one line:** nothing, pulse, shape, close, silence, wind and crowd, rise, nothing, **drop**, full, chant.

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

**The wind tunnel, agreed with Aditya:** in a film one can only watch. Here one can do something, so this part is live code and not video. It stands between film B and film C and explains why the car looks as it does.
- **How one gets in:** the last picture of film B or the first of C becomes pure lines, the mesh our simulation was calculated on. From there it is live.
- **What one can do:** turn the car. Hold a finger or the mouse into the air and see it part. Change what is shown:

| View | What one sees | Data |
|---|---|---|
| Air | Ribbons that carry the real speed as colour and as pace | Here: `air.bin`, lines traced through the solved flow |
| Pressure | The solved pressure on the gold | Here: `pressure.bin`. Today it shows only near the hand, then it covers the whole car |
| Lines | The car as the computer sees it | To make from the CAD |
| Wake, vortices, smoke, laser sheet | Where the air breaks behind wheels and wing | **We have it.** The team's own Wind Tunnel (garuda-f1.vercel.app/simulate) shows Smoke, Streamlines, Pressure, Flow-vis, Wake, Vortices and Laser from the same run, `garuda_10mm_settled`. Take over its data and its way of drawing, in gold and in our light |

- One number at a time beside it, only numbers the team has confirmed.
- **For drawing it more beautifully,** to be looked at: `three-windline` (ribbons), `force-field-vfx` (smoke around a body). Our data stays the truth, they only draw. Licence, quality and phones are not checked yet.
- Without 3D on a device: three pictures, one for each view, with the same words.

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

### Sizes and speed

- **Render at full size, 1920 wide, with few light samples: 14.** Never small and enlarged. Tested on the crest, both really
  rendered in the same time (about 62 s), against a frame with 128 samples (310 s): full size with 14 samples keeps **96 %** of
  the fine detail, 1280 enlarged only **85 %**, with soft, stepped edges. The denoiser gets the exact shapes at full size.
- An earlier test said that enlarging loses nothing. It shrank a finished frame instead of rendering a small one, and was wrong.
- To check before the final render: that 14 samples do not flicker in motion. If they do, 24 or 32 for that shot.
- Sizes to deliver: 1920 for phones, 2560 for large screens, one 3840 for a stage. Render the largest one directly if time allows.
- Twenty machines made 214 frames at 960 wide in 12 to 13 minutes. The 27 seconds are about 658 frames: at 1920 with 14 samples
  roughly 40 to 60 minutes, by the test above. Not yet measured there.
- Shots that turn out noisy get more samples, shots that are mostly black fewer.

## 7. The order of work

Nothing expensive is rendered before its cheap version is right.

1. **Entrance:** the twelve shots of section 3, in this order of work: 8 flash, 9 and 10 way out, 6 door, 2 name, 4 number,
   3 closer wheel, 11 stadium, 0 race flashes. Then one rough film with everything.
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

---

# Part two: the shooting script

Added on 31 December 2026 after reading the code of "Escapement" (all work logs, gears, car, edit, sound) and "The Watchmaker" (the
whole movement, all three shots, light, lens). Part one says **what** happens. Part two says **frame by frame how**, and why it will
look real. Where a number here differs from part one, part two is newer. The feather, the passing shadow and the real car on a hand
(once marked as ideas) were agreed with Aditya the same day.

## 9. Why theirs look expensive and ours not yet

Each line: what they do, where it stands, what we do now.

| # | They | Proof | We, until today | From now on |
|---|---|---|---|---|
| 1 | **Cut letters into the mesh.** Every stroke is a V with two slopes and a ridge at full depth | `incise()` and `cut()` in `region_heart.py` | Bump on a smooth face | Real cuts. One slope flashes, the other goes dark |
| 2 | **Give metal something to mirror.** Blue night at 0.67, a dozen dim sheets, then slivers of 4 by 36 mm | `look.py` `_rig`, `shot_s3.py` `_lighting` | World at 0.001, one or two strips | A dim blue-grey room around the car, then slivers |
| 3 | **Change the metal at every edge.** Face, bevel, inner wall and slot are four materials | `mill(..., m, e)`, `bridge()` | One gold with a lighter edge mask | Face, bevel, cut wall, cut floor: four |
| 4 | **Nothing repeats.** 13 screw heads each get a polish turned to its own angle | `_screw_heads()` | Same gold everywhere | Every part of the car gets its own brushing angle, stain and roughness |
| 5 | **History.** 8 half-wiped thumbprints, 1,500 scratches crowded where tools touch, oil that crept out of a bearing | `patina_map()`, `SCARS` | Even noise | One wear map, crowded at edges, nose tip, wing ends |
| 6 | **Calm colour.** For the close-up they take 13 to 31 % of the colour *out* of the gold | `_metals()` | Orange-brown gold | Paler, cleaner gold, and blue beside it |
| 7 | **Light that moves by a cause.** The lamp swings, and its reflection with it. A bicycle passes, and light crosses the room | `_passage()`, `_rain_bounce()` | Lamps slide because we want it | Every moving light gets a source one could name |
| 8 | **Almost no camera.** One degree and 9 mm in five seconds, plus a drift of 0.0002 radians | `_camera()` | Bigger moves, no drift | Smaller moves, always drift |
| 9 | **Shutter chosen per shot.** 1/200 of a frame where detail must be read, 0.75 where a wheel should smear | `shot_s3.py`, `act1_gears.py` 1E | None | Table in section 10 |
| 10 | **Measure, then look.** A script refuses a still before a human sees it | `exposure_check.py`, `judge/TELLS.md` | `judge.py`, rarely used | On every still. Then the five questions of section 14 |

**The one sentence:** they do not add effects, they add *causes*. A scratch has a tool, a glint has a lamp, a movement has a weight.

### Where we can go beyond them
- **They have no story in the object.** A watch ticks, a car is built. Ours is a question: *who is this?* Every shot must answer one
  word of it, or it goes.
- **Leon's fast shots cannot be read.** We hold until the eye has landed, then cut 4 frames later.
- **NVIDIA's film has no peak.** It is beautiful from the first to the last second. We have one: the flash. So we may be darker before
  it and brighter after it than either of them.
- **Neither uses the real thing.** Our car exists, 20 cm long, built by five students. The last film can say so.

## 10. Rules of making, for every shot

**Order of building a shot.** Shape, then light, then camera, then surface, then things lying around, then lens. Never the other way.

**The world is not black.** World colour about (0.13, 0.30, 1.0) at a strength found by test, starting at 0.03 before the flash and
0.3 after it. It lights nearly nothing, but every curve of the gold now carries a thin blue line beside its warm one. If the
floor turns grey, it is too strong.

**Five kinds of lamp, and no other**
| Kind | Size on the car's scale | Job |
|---|---|---|
| Key | 90 to 230 by 20 to 40 mm | Draws the big shape. One per shot |
| Sliver | 4 by 36 mm | One travelling spark. Seen only as a reflection |
| Rim | long and thin, low, behind | Cuts the outline out of the dark. Cold |
| Sheet | 360 by 190 mm, very dim | So that metal in shadow is dark gold, not black |
| Cause | the visible one | The slit, the door, the camera flash. One must be able to point at it |

A lamp may never show as a card in the wet floor: link it to the car.

**Four golds.** Face: brushed, roughness 0.15 to 0.30, colour a little paler than now. Edge: polished, 0.12, nearly the colour of
light. Cut wall: bright, 0.14. Cut floor: matt, 0.35, dark brown, never black.

**Real cuts.** The flank under the crest is replaced by a fine patch of about 0.02 mm per point, about 700,000 points. The height
comes from the distance to the edge of each line.
| | Line width, measured | Cut | Depth |
|---|---|---|---|
| Crest | 0.19 to 0.34 mm | V, 45 degrees | up to 0.15 mm, thicker lines go deeper by themselves |
| Name | 1.2 mm | Sloped walls, flat floor | 0.3 mm |
| 26 | about 2.6 mm | Sloped walls, flat floor with tool marks | 0.4 mm |

**Shutter**
| Where | Part of a frame | Why |
|---|---|---|
| Race flashes, run | 0.9 to 1.0 | Only speed may be left |
| Way out, stadium | 0.5 | Film |
| Lines, gold edge, nose, wheel, door | 0.5 | Film, and they hardly move |
| Crest, name, number | 0.2 | It must be read |
| Gear at the cut | 0.75 | Teeth smear into the ring that hands over to the tyre |

Cycles does not blur a moving **lamp**. A light may cross at most 2 % of the picture per frame, or it is seen to jump.

**Camera with weight.** Constant speed inside the shot, eased only where the shot ends in rest. On top a slow, irregular drift of
0.0003 to 0.0015 radians, different for up and sideways, 35 to 57 frames a swing, made from seeded noise. Never a sine. A hit gives
a jolt that decays over five frames: 1, -0.6, 0.35, -0.15, 0.05.

**Handing over a cut.** The eye stays where it was. Where the brightest thing is in the last frame, something must be in the first
frame of the next shot. The table in section 11 gives this place for every cut.

**Things that hang in the air** are never glowing dots. Dust is dull, clumped, and seen only where light hits it.

**After the render, in this order:** star and ghosts, glow, red edge, colour fringe, vignette, grain. All in linear light, after the
render, so that it can be tuned without rendering again. No softening: in NVIDIA's blind test softer pictures lost in detail and won nothing.

**What stops a shot** (measured on the finished still)
| | Dark shots 1 to 7 | After the flash |
|---|---|---|
| Middle brightness | 0.03 to 0.12 | 0.15 to 0.40 |
| Brightest 5 % | over 0.25, or nobody sees the subject | over 0.55 |
| Darkest 5 % | under 0.03 | under 0.08 |
| Burned out | at most 0.5 % | same. Only the flash frames may break it |

## 11. Film A, the show. Frame by frame
**After the first rough film: read section 26 and 27 too. They list what is wrong and propose a new last third.**


658 frames, 27.4 s; the exact cuts in beats stand in section 17. **Eye** is where one looks, in parts of the picture from the left and from the top.

**The rhythm:** loud 25, still 48, 49, long 82, 50, 49, long 83, short 33, **bang** 33, breath 33, reward 98, widest 75.

| Cut | Eye before | Eye after | What carries over |
|---|---|---|---|
| 0 to 1 | anywhere, white blur | centre, black | Nothing. The shock is the cut |
| 1 to 2 | right line, 0.75 / 0.6 | light on the edge, 0.3 / 0.4 | The line lies down: upright light becomes a lying one |
| 2 to 3 | last A of GARUDA, 0.8 / 0.5 | GARUDA on the tyre, 0.65 / 0.3 | The same word |
| 3 to 4 | round hub, centre | round of the halo, centre | Circle to circle |
| 4 to 5 | the 26, 0.55 / 0.5 | first eye, 0.45 / 0.55 | Bright spot stays |
| 5 to 6 | black | black | We close the eyes and open them |
| 6 to 7 | burning wing, 0.5 / 0.35 | light coming in from the left | Direction: towards the light |
| 7 to 8 | the star, no cut | the star | One shot |
| 8 to 9 | gold, centre | black box, a gold line in its centre | Gold stays in the centre, everything around it turns inside out |
| 9 to 10 | gold line | nose | No cut in feeling, 4 frames of overlap in position |
| 10 to 11 | car, 0.45 / 0.55 | car, 0.5 / 0.6 | The car stays, the world grows |

### 0. Race flashes, frames 1 to 25
*Five words: gold thing, far too fast.*
- **1 to 8.** The front wheel at the right edge, 20 cm away, filling the height. GARUDA is a pale ring. The floor is only lines.
- **9 to 16.** Head on, low. Frame 9: the size of a coin. Frame 13: half the height. Frame 15: past us on the left, a wall of gold.
- **17 to 25.** From behind. It is already leaving. Lamps are long stripes. The last two frames grow brighter, then black.
- The camera is bolted to something: 16 mm, lines bend, exposure late. Each picture lasts only a third of a second, so it
  starts 1.5 stops too bright and comes down inside its 8 frames.
- **Colour:** the one place with orange, white and cold blue at full strength.

### 1. Lines of light, frames 1 to 48
*Something is behind this door.*
- **1 to 4.** Black. Not grey. The sound is the only thing that is there.
- **5.** The left lamp flickers once, two frames, and dies.
- **8 to 34.** Both lines run down, the right one three frames late. Where they touch the floor (frame 32 and 35) the water lights up and
  the panels appear out of nothing.
- **35 to 48.** Nothing moves but dust and we. Someone's shadow crosses the lower end of the right line for five frames.
- **Beside the car:** a cloth over a handle, one bent panel, a strip of yellow tape on the floor, worn away in the middle.

### 2. The gold edge, frames 1 to 49
*Its name is Garuda.*
- **1 to 6.** One hair of cold light on black: the top line. One does not know the size of it. It could be a mountain.
- **7 to 40.** The warm light comes from the left. First it only lifts the brushing, then the slope of the G flashes and goes out, then A,
  R, U, D, A. At any moment two letters burn, one is coming, one is dying.
- **24.** Middle of the shot: the whole word can be read, once.
- **41 to 49.** The light runs on up the wing's foot and leaves. The last A keeps a rest of it for four frames.
- **Surface:** brushing along the car, cut walls across it, so letters and body never shine at the same time. That is what makes them
  readable, and it is what we do not have today.

### 3. The wheel, frames 1 to 82
*A wheel as tall as a house.*
- **1 to 20.** From the front, 13 mm above the floor. The tyre is a black curve on black, seen only by its blue rim.
- **21 to 50.** A low flat light creeps over the side. The seam comes first, then dust, then the raised letters with their shadows.
- **40.** Behind it the flank wakes: at first dark red-brown, then gold. **The rubber stays dark, the gold gets rich.** This is his trick
  with the red paint.
- **60.** The turned hub catches one spark, for three frames.
- **82.** The wheel is 110 % of the height. We leave while still moving.
- **Close to the lens, lower left:** a soft dark cable. **On the floor:** one wheel nut in its own small puddle, chalk mark "26" half wiped.

### 4. From above, frames 1 to 50
*Its number is twenty-six.*
- **1 to 16.** Straight down on the black halo, 110 mm up. It fills the picture and is nearly nothing. A warm edge crosses it and bends.
- **17 to 34.** We slide off its rear edge, sinking. Black turns to gold in one line, right across the picture.
- **28 to 46.** The band of light reaches the 2, then the 6. Upper walls burn, floors stay brown.
- **46 to 50.** The number stands at two thirds of the height, whole, in its own light. Four frames. Cut.

### 5. The nose, frames 1 to 49
*It looks at us.*
- **1 to 14.** Black. A thin gold line shows the lower lip: the edge of the front wing.
- **15.** The first eye opens: a short bright glint near the tip. **21.** The second, a little smaller, because it is further away.
- **22 to 42.** Light runs up the nose behind them. The wheel behind stays a black wall.
- **43 to 49.** The lamps go out from the back to the front. The eyes are the last to go. Black on the beat, song gone.
- **On the floor:** a cloth and a nut, out of focus. **One small golden feather,** see section 12.

### 6. From behind, frames 1 to 83
*The door opens. It is ready.*
- **1 to 6.** Black. Then the bolt: the picture jolts by two pixels.
- **7 to 14.** A white hair above the door. It is so bright that it eats into the door's edge.
- **15 to 55.** The hair becomes a blade, the blade a flood. It falls from above onto the wing first, then the shoulders, then both tyres.
  The car itself stays a hole. **Nothing between the outlines may be seen.**
- **30 on.** Mist comes over the door's top, rolls down its inside and lies on the floor. It is thick only in the light.
- **56 to 83.** The light walks along the wet floor to us. In its last ten frames it reaches the lens and everything goes milky for a breath.
- **Never again:** a flat bright window, lamps one can count, shelves one can look at. Shelves are at most three lines of light.

### 7 and 8. The crest, frames 1 to 33, then 34 to 66. One shot
*Wait. Wait. Now.*
- **1 to 12.** Dark gold, nearly brown. The lines of the crest are only a different brushing.
- **13 to 30.** The strip comes from the left. The first wing answers feather by feather, each feather's upper wall for two frames.
- **31 to 33.** The strip stops short of the star. No sound. Nothing moves. This is the most important silence of the film.
- **34, the beat drops.** The star in the crest's middle is a white point with a core of 3 % of the width. One jolt.
- **35.** Rays: one level through the whole picture, one steep at 60 degrees, six short ones of unequal length. Cold white, a trace of
  rainbow in the outer third. A soft veil of 10 % over the rest.
- **36 to 42.** The rays shrink from outside in, by half every 3 frames. Four soft discs run through the middle to the other side: gold,
  gold, green-blue, dark red, 2 to 7 % wide, none round: they have the nine edges of our aperture.
- **43 to 54.** Behind it the light has reached the whole flank. Now the cuts work: every upper wall gold, every lower one dark.
- **55 to 66.** Rest. The full crest in rich gold. A last sparkle on a wing tip at 60.

### 9. The dark box, frames 1 to 33
*Outside. Everyone is waiting for it.*
- **1.** After the gold: a black rectangle in a blue-white world. At its middle, exactly where the star was, a thin gold line.
- **1 to 20.** Left and right the stands, soft, full of tiny lights. Ten to fifteen cameras flash in each second, never two at one place.
- **21 to 33.** The gold line gets a second one under it. It has moved. The crowd's flashes double.
- **Scale:** a tripod, a cable drum, a ramp. The frame is dark blue with a worn white line, **not red:** red and yellow took the eye from the
  gold. The people wear mostly blue and grey for the same reason.
- The car waits 150 mm further forward than in the garage, so that its line of gold is large enough to be seen.

### 10. The way out, frames 1 to 98. The reward
*There it is.*
- **1 to 24.** The nose comes into the lamps. Light runs over it from the tip, as if it were pulling the light over itself.
- **25 to 48.** Halo, front wheels, letters turning at the right speed. A flash from the left: for one frame every cut and edge is white.
- **49 to 72.** It turns by 12 degrees. The crest shows, bright, in passing. Whoever saw shot 8 knows it now.
- **60.** The front wheels leave the ramp. The body sinks by 1 mm, comes up, rests after 8 frames. Drops fall from the wing.
- **73 to 98.** All of it, three quarters from the front, wing burning in the back light. Tyres leave two wet lines.
- **The gold is richer here than anywhere.** Three high lamps with soft edges, a warm sliver on the near side, blue world at 0.3, and the crowd's
  thousand lights in the polish. That last thing is what no studio light can do.
- **Longest look of the film,** as with him: his way out has the most stills of all.

### 11. The stadium, frames 1 to 75
*All this, for something this small.*
- **1 to 20.** The camera lets go of the car and rises backwards. First the ring of lamps comes in from above.
- **21 to 55.** Stands, full. 4,000 figures of 12 kinds. Lights come in waves on the three beats of the chant: Ga, ru, da.
- **56 to 75.** Slowing. The car is one seventh of the width and still the warmest thing. The word GARUDA appears on the page over it.
- **Then:** every camera at once. White, 2 frames. Time stops.

## 12. The thread through all three films

**One golden feather.** It costs almost nothing, nobody explains it, and it makes three films one.

| Where | What it does |
|---|---|
| A 5, the nose | It lies on the wet floor, out of focus. One takes it for dirt |
| A 6, the door | The first air under the door lifts it. It crosses the light, one second |
| Time stops | It hangs in the air beside the front wheel, sharp. Now one sees that it is a feather |
| B, the machine | It sinks between two gears. For one beat everything holds, then a tooth lets it go |
| B, the car closes | The ring of air carries it off |
| C, the run | It lies on the track. The car passes. It is gone |
| C, the wings | It is the first of thousands |

**One heart.** When time stops, one low heartbeat. In the machine it *is* the tick of the escapement. When the car closes it is the five
hits. At the lights it is the five tings. Same distance between them each time, 0.6865 s, the beat of the song. Nobody notices, everybody
feels that it belongs together.

**Three colours of light, one per film.** A: cold blue and gold. B: gold, blue steel and ruby, bright, a jewel box. C: white, then black,
then only gold.

## 13. Films B and C, shot by shot

### Film B, the machine
**The final plan is section 28. How each picture feels is in sections 20 to 24.** What always holds:

- Wheels that touch really mesh: a tooth stands in a gap, and speeds follow the number of teeth. One slow pair is close enough to check.
- The escapement moves as a real one: it goes back by 1 % before it lets go, jumps in one frame, runs 7 % too far, returns.
- Sparks: at most seven per hit, 3 to 8 frames long, falling, white to orange to dark red. If in doubt, none.

### Film C, the race. 14 s, 336 frames
| # | Frames | Shot | Lens, light | Sound |
|---|---|---|---|---|
| C1 | 18 | The pin, macro, a hair from the foil. It trembles | 100 mm, f/16. One cold sliver | Nothing |
| C2 | 10 | It hits. Foil bends inwards, tears, white frost grows on the steel in four frames | same shot | Pin, then burst |
| C3 | 28 | From behind: white gas fills the picture, and in it the car is already small | 35 mm on the floor. Gas lit from inside the lane | The burst rolls away |
| C4 | 40 | Beside the front wheel, bolted to the car. Lamps run over the gold in stripes, faster and faster: they tell the speed | 16 mm, shutter 1.0, exposure late | Lamps as a beat that closes up |
| C5 | 22 | Lying on the track: it comes and goes **over us.** Belly, axle, gone | 24 mm | One pass, left and right |
| C6 | 26 | The finish line, a thin light across the track. The car cuts it. **1.0 something seconds** is on the page, not in the film | 85 mm, side on | Cut to nothing |
| C7 | 24 | Black. The air is still moving: wet mist turns, a single feather in it | 50 mm | Air |
| C8 | 96 | The mist takes the shape of two wings, from the roots to the tips, turning to gold. Thousands of feathers, each a small brushed sheet with a real edge | 35 mm, rising slowly. Light comes from between the wings | Our `wings` |
| C9 | 72, rests | Five names come up in the gold, cut like the crest, one after the other. Then the wings hold still | still | One soft tone per name |

- The movement of the car is calculated once, 480 steps a second: push, roll, dip, wheel speed. Camera, lamps and gas all read from it.
- The real run lasts about 1.07 s by our own prediction. The film stretches it and does not pretend otherwise: the page gives the number.
- **The last picture:** after the names, one frame of the real car on a real hand, 20 cm long. Everybody thought it was five
  metres. That is the smile at the end.

## 14. Before anyone says "finished"

Ask the still, not the maker. Name the fault as something one can see, never as a feeling.
1. In 240 pixels: what is it, within one second?
2. The largest surface: how do brightness and colour change across it? If they do not, stop.
3. The smallest things: do they have thickness, do two neighbours differ, is there anything nobody would have planned?
4. Where things touch: is there dirt, a dark line, a wet edge?
5. The light: can I point at where it comes from?

Then the one thing that gives it away most is mended, and only that. Then again. A shot is finished when question by question the answer
would be the same for a photograph, or when Aditya says so.

---

# Part three: what the best cameramen and editors add

Second pass, same day: cinematography read on the web, NVIDIA's cards on small cameras, movement and water, their judges' questions, and
Leon's sparks, dust and jolts. While reading part two again, mistakes were found in it. They are corrected in place and named in section 18.

## 15. Cinematography, in the words of this film

**A car is a mirror.** A studio that lights cars for a living says it in one line: you never light the car, you light what it reflects.
So the question in each shot is not "where is the lamp" but **"what does the gold see?"** Before a lamp is placed, that is written down:

| Shot | What the gold sees |
|---|---|
| 2 Gold edge | One long warm sheet passing on the right, a cold thin window behind, black in front |
| 3 Wheel | A low warm sheet ahead of us, blue night above, the wet floor below |
| 4 Above | A warm sheet moving across, black halo in the middle, blue at both ends |
| 5 Nose | Two small lamps (its eyes), one long sheet from the tip upwards |
| 6 Door | Nothing but one blaze over the top edge |
| 7, 8 Crest | A warm sheet from the left that stops, then a point as hard as a camera flash |
| 10 Way out | Three high lamps, the blue hall, a thousand small lights, the dark box behind it |

- **The edge of the lamp does the work, not its middle.** The way from bright to dark across the metal *is* the shape. So each sheet has one soft side
  (fading over a third of its width) and one hard side. Ours are soft on all four sides, and that is why curves look like fog.
- **Black is placed too.** In a studio black cloth is hung where the car should not reflect. A black sheet beside a highlight makes it
  twice as bright without more light. One black sheet per shot, to cut the highlight off where the shape turns.
- **Small lamps last.** First the big shape is right, then a small hard lamp picks out hub, letters, bolts.

**Have the courage of one source.** What people recognise in Roger Deakins is that he relies on a single light and lets the rest of
the picture go black, and that one still sees exactly what one must. That is shot 6. The rest of the room may vanish.

**Let the light change who it is.** In *Blade Runner 2049* the light keeps moving, so that the same face is hidden, then threatening,
then known. That is our whole first half: in each shot the light arrives from **another side** (2 left, 3 ahead, 4 across, 5 from the tip,
6 behind, 7 left again, close). The car never looks the same twice until shot 10, when it is lit from everywhere.

**Weight.** Pixar's animators had one rule for the cars: they are metal, they weigh tons, they may not bend. So nothing on ours is
ever soft or springy. Only two things move on it: the wheels, and the whole body, a little and slowly.

**One frame, three depths, one path.** Something dark and soft near the lens at an edge, the subject, a place behind it. One line in
the picture leads to the subject: a light line on the floor, the wing's edge, the row of lamps. If a line leads out, turn the camera.

**Where the subject stands.** Not in the centre while we are guessing (2, 3, 5: at a third). Exactly in the centre when it is a statement (1, 6, 9, 11).

### Cutting
Walter Murch weighs a cut: feeling 51, story 23, rhythm 10, where the eye is 7, the rest 9. His own opinion, not a measurement, but the order is right.
- **Feeling first.** Each shot has one, and the cut comes when it is there: 0 thrill, 1 unease, 2 curiosity, 3 awe, 4 "I think I know",
  5 being looked at, 6 fear and joy, 7 breath held, 8 shock, 9 smile, 10 pride, 11 "I was there".
- **Cut when the thought is finished,** not when the movement is. The name is read: four frames later we are gone.
- **At least 30 degrees or a clearly different size** between two pictures of the same thing. All our cuts pass: side, low front, top, front corner, back, side.
- **A cut hides behind a movement** that begins on the same frame. So each shot starts with its light already moving.
- **Sound does not cut where the picture cuts.** Section 17.

## 16. How big the world is

The car is 20 cm and is filmed as if it were 5 m, 25 to 1. **Everything beside it belongs to the 5 m world until the very last picture.**
Whatever breaks this makes a toy of it at once.

| Thing | In the film's world | In millimetres of the car | Today |
|---|---|---|---|
| Thumbprint | 20 mm | **0.8** | about 15. This is the "wood grain" |
| Hair-fine scratch | 0.1 to 0.5 mm | 0.004 to 0.02 | too wide. Under a pixel it goes, see below |
| Wheel nut | 24 mm | 1 | |
| Drop on the wing | 2 to 6 mm | 0.1 to 0.25 | |
| Yellow tape | 50 mm | 2 | |
| Cloth | 400 mm | 16 | |
| Feather, a large one | 250 mm | 10 | |
| Person | 1.75 m | 70 | |
| Shelf | 2 m high | 80 | 118 |
| Door | 7 m high | 178 to 210 | right for a hall |

- What is smaller than two pixels in the finished picture is not built. At the crest one pixel is about 0.02 mm of the car, so a true scratch there is one
  pixel wide: scratches appear only as a few longer ones and as roughness.
- **Heavy things are slow.** Something 25 times larger swings and falls 5 times slower (the root of 25). So the dip after the ramp takes 8 frames at
  first contact and 20 more to die; drops fall slowly; the door needs three seconds.
- Mist is made of large slow rolls, never of small curls.
- The camera is a full-size one too: it moves centimetres in *its* world. 1 m in the film's world is 40 mm here.

## 17. The exact cuts and the sound

87.4 beats a minute. One beat is 16.48 frames. These are the numbers for `cut.py`; the pictures' own frame numbers in section 11 start at 1 in each shot.

| Shot | Starts on beat | Frames | Sound begins |
|---|---|---|---|
| 0 flashes | -0.9 | 25 | with the picture |
| 1 lines | 0.6 | 48 | **silence cuts in 1 frame early.** Lock at 5 |
| 2 gold edge | 3.5 | 49 | the rush of the light 8 frames early |
| 3 wheel | 6.5 | 82 | tyre on wet floor 6 frames early |
| 4 above | 11.5 | 50 | the sweep starts in the left ear on the cut |
| 5 nose | 14.5 | 49 | two tiny glass notes, with the eyes. Song stops at 33 |
| 6 door | 17.5 | 83 | **bolt 4 frames early, over black** |
| 7, 8 crest | 22.5, drop on **24.5** | 66 | everything out 3 frames before the drop |
| 9 box | 26.5 | 33 | the crowd 10 frames early, over the gold |
| 10 way out | 28.5 | 98 | flashbulbs before the car moves |
| 11 stadium | 34.5 | 75 | the first "Ga" 6 frames early |
| end | 39.0 | | all cameras. Cut |

**Loudness is a curve, not a level.** Loud, nothing, quiet, a little, a little more, near, nothing, wind, rising, **nothing**, everything, everything
and voices. The silence before the drop is worth more than any effect. It must be real silence: no room, no hiss.

**Three layers in each shot, never more:** one thing that is there (room, crowd), one thing that happens (bolt, sweep), the song.
Each thing seen to hit is heard on the same frame. Metal sounds are low and slow, for a car of five metres.

## 18. How each hard thing is made

| Thing | How, exactly | Learned from |
|---|---|---|
| Motion blur | The scene is built new for each frame, so nothing "moves" yet. Camera, car, wheels, drops get their place at t - 1/2, t and t + 1/2 frame as keys, 9 steps for wheels. Lamps stay | Leon 1E, `key_cam_path` |
| Real cuts | Height map from the distance to the edge, laid on a fine patch, moved along the surface. Rim of the patch at zero, so that no seam shows | `incise()` |
| Star | `shoot.py` writes beside each picture where the crest's star, lamps and cameras are, and whether a wall hides them. `finish.py` draws core, rays and lens discs there, in linear light. No EXR needed | own |
| Sparks (B, C) | Little capsules, as long as speed times shutter, 3 to 8 frames, falling, 15 % bounce once at a third of the speed; white-yellow, orange, dark red | Leon `spark_burst` |
| Jolt | 1, -0.6, 0.35, -0.15, 0.05 of the distance, one frame each | Leon `impulse` |
| Gas, wet dust | One soft ball per frame at the source, grows to 8 times in 20 frames, thins from 1.6 to 0.1, lit from behind | Leon `launch_dust` |
| Crowd | 12 figures, 4,000 copies on points, each turned, 5 to 15 % different, one in eight not sitting where it should. Never real copies | `density.md` |
| Drift | Seeded noise, two waves (one swing in 50 frames, one in 20 at a quarter), never a sine | `motion.md`, `craft.sway` |
| Racing car | One calculation at 480 steps a second: push, wheel speed, road bumps, springs. Body, camera and lamps read it | `simulate.py` |
| Camera on the car | 16 mm, bent lines, all sharp. But with a film shutter: a true action camera freezes each frame, and we need the smear | `camlike.md` |
| Wet floor | Water lies in the hollows, brim lines, a darker damp edge around it; rings only where a drop falls | `wet.md` |

**Mistakes found on the second reading, and mended above**
1. The stadium camera was to look down from high up. The ring of lamps cannot be seen from there; it now stays low and far.
2. Lengths of shots 0, 9, 10 and 11 did not fall on beats of the song.
3. Fingerprints were life size, in a world 25 times larger.
4. The bolted camera was to answer half a second late in pictures that last a third of a second.

## 19. The first full frame

**Shot 8, frame 54** (the crest at rest, before the last sparkle). It decides everything: gold, cuts, world, surface. If this frame does not
hold beside "15 RUBIS" of the watch, no other is made.

Order of work: 1. the blue world, 2. paler gold, four finishes, small wear, 3. the crest cut for real, 4. sheets with one hard side and one black sheet, 5. blur and drift,
6. the star, then frame 35.

**It is right when**
- [ ] each line of the crest has a bright side and a dark side, at 100 % size
- [ ] nobody says "wood" or "drawn on"
- [ ] a thin cold line lies somewhere beside the warm one
- [ ] the brightest gold is still yellow (blue at most 0.75 of red)
- [ ] three places in the metal differ in roughness, and one can say why
- [ ] in 240 pixels one sees wings
- [ ] Aditya says yes

**Sources of part three:** [Granary, lighting a car](https://granary.digital/lighting-a-car-in-a-studio.html),
[Neil Oseman on Deakins](https://neiloseman.com/roger-deakins-oscar-winning-cinematography-blade-runner-2049),
[Murch's rule and the research on cuts](https://vinc.ai/blog/walter-murch-rule-of-six), [Cars, production](https://en.wikipedia.org/wiki/Cars_(film)),
and the cards in `ref/nanolize`. Read as summaries, not the original books.

---

# Part four: from the last flash to the closed car

The script for the frozen moment and for film B, as deep as film A. Written on 31 December 2026 after reading the site's own code
(`main.ts`, `sound.ts`, `keys.ts`), Leon's gears and assembly line by line, and after building NVIDIA's watch in our own Blender.

**The feeling of this part in one line:** the world was as loud as it can be, and now you hear a heart. You go inside it, and it is a machine
made by five people, and when it closes, it breathes.

| | What | How long | Made as |
|---|---|---|---|
| 20 | Time stops | 3 s | film, last piece of A (72 frames, shot `stop`) |
| 21 | Five lines of words in the frozen world | until they scroll | page over a still, with four small live things |
| 22 | Film B, first half: into the wheel, through the machine, out again | 8 s, 192 frames | film |
| 23 | The open car, explained | until they scroll | page over a still |
| 24 | Film B, second half: the car closes, the air leaves it | 5 s, 120 frames | film |

## 20. Time stops, frames 1 to 72
**How it now joins the new ending and the first second of the film: section 31.**

*Everybody took the same picture.*

**Where we come from:** the last frame of the stadium. Car small and gold, bottom centre, stands full, third "da" of the chant.

- **1 to 2. White.** Every camera in the bowl fires. Not a white card: 400 stars that run together, the car's outline still in it, dark on
  white. Two frames, no more.
- **3.** The picture is back, and it is **dark**: a quarter of the light. The ring of lamps is out. The eye was blinded, so it accepts it.
  What burns now are the flashes themselves. They did not go out. **They stand in the air as points**, one for each camera, like stars.
- **3 on, nothing moves.** People with their arms up, one in the middle of a jump, drops in the air behind the tyres, dust. The sound was cut
  with a knife at frame 1.
- **4 to 50.** Only the camera is free. It falls from its height, forwards and down, in one long curve, past hanging drops as big as
  marbles, towards the front wheel. Slower and slower.
- **Behind it the stars go out, from the back row to the front.** A wave of darkness comes down the stands and closes around the car.
- **24.** The first heartbeat. Low, soft, felt more than heard. The second at 41, the third at 57: 16.5 frames apart, one beat of the song.
- **With each beat a very small thing happens:** the gold gets a breath brighter and falls back, over six frames.
- **50 to 72.** We stand 330 mm in front of the wheel, straight on its axle, a little to the left of the picture's centre. The right half is
  quiet and dark: that is where the words will be. **The wheel turns.** One turn in eight seconds. It is the only thing in the world that does.
- **The feather hangs beside it,** sharp, 40 mm before the tyre, seen a little from its edge. The first time one sees that it is a feather.

**Camera:** 28 mm at the start to 50 mm at the end is a zoom, and we do not zoom. So it is 35 mm all the way, and it goes closer instead.
**Light at the end:** one flat strip over the rubber, one cold line on the flank behind, one tiny warm point on the hub. Nothing else.
**Made with:** the arena of film A, frozen: same people, same seed, at the frame of the last beat. The flashes become small balls that shine.
Their order of dying is the row they sit in. Drops: 300 of them, 0.1 to 0.6 mm, on the paths they had when time stopped.
**Right when:** the visitor stops scrolling without being asked to.

**The last frame is the most important one.** It becomes the still the words stand on, the picture film B starts from, and the picture people with a
slow connection see. It is rendered at full quality, 2560 wide, and in an upright version for phones (wheel above, words below).

## 21. The words in the frozen world. This is normal website code

**What the visitor sees.** The film has come to rest on its last frame. It does not look like a pause. It looks like the world is holding its breath. Out of the
dark half comes a line, large and calm:

| Line | Stands | Beside it, in the picture |
|---|---|---|
| Five students. | alone | five of the hanging stars light up a little, one after another |
| One tiny car. | alone | the edge of the car's gold gets its breath of light |
| Twenty metres. | alone | a hair-thin line runs over the floor from the front wheel into the dark |
| About one second. | alone | the wheel turns once, quickly, and is slow again |
| **This is STEM Racing.** | stays | all of it goes quiet. Under it, small: *Tell me more* and *Go on* |

**How it moves on.** By scrolling, one line for about 60 % of a screen's height, five lines are three screens. Nothing runs by itself here: this is the one place
where the visitor sets the pace. Whoever stops scrolling can stay as long as they like, and the heart goes on beating.

**How it is built, piece by piece**

| Piece | What it does | Built with |
|---|---|---|
| The film | One `<video>`, muted, `playsinline`. Plays by itself when its section arrives. On `ended` it stays on its last frame | new file `clip.ts`: one class `Clip`: load, play, rest, go to end |
| The still | The same last frame as a picture (AVIF, WebP), under the video. It is there **first**, so there is never a black hole, and it takes over when the video rests: sharper than a video frame | `<picture>` with a wide and an upright file |
| The hand-over | Video fades onto the still in 200 ms. They are the same picture, so nobody sees it | CSS `opacity` |
| The turning wheel | The wheel turns in the frozen world. **A short loop of its own:** 192 frames, 8 s, only the square around the wheel, soft edge, laid exactly over the still. The cover has one line across it, so half a turn is a full loop | second small `<video loop>`, 480 by 480 points, under 700 KB |
| The hanging stars | About sixty points of light at the places `shoot.py` writes into its list. They tremble very little. A finger or the mouse makes the near ones brighter | one `<canvas>`, 2D, drawn only while seen, stopped after 8 s without movement |
| The heart | Every 0.6865 s x 2 the still gets 3 % brighter and falls back. Same clock as the sound | one CSS variable, set by the sound's own clock |
| The words | Real text in `<h2>` and `<p>`. Each letter group comes up out of the dark with the light, not from below | `data-show` and `rises` as they are now |
| Sound | On frame 1 everything is cut (`sound.hush()` exists). Then one new loop: `heart` | `sound.ts`, one more loop |

**Order of loading.** While film A plays, the still, the loop and the first half of film B are fetched. Nothing is fetched that is not one scene away.
**Scrolling on in the middle of film A** jumps to its rest. Scrolling back shows the still, never the film again by itself.
**Weight:** still 250 KB, loop 700 KB, nothing else.

**For everyone**
- **Phone, upright:** wheel in the upper half, words below it, own still and own loop.
- **Less motion:** no white flash. The still fades in, the wheel stands still, the words are all there.
- **No video, old device, saving data:** the still and the words. The story is complete.
- **Screen reader and search engine:** five sentences in the right order, as text.
- **Keyboard:** the words are reached by scrolling, *Tell me more* and *Go on* are real links.
- **Flashing light:** one flash of two frames in the whole site. The stars never blink more than twice a second.

**Tell me more** opens the normal text about the competition on the same page: what is raced, how long the track is, who judges, what the five of us each do.
A judge or a sponsor gets there with one press from any point of the film.

**Right when:** someone who has never heard of STEM Racing can say what it is, and did not notice that they were being told.

## 22. Film B, first half. Into the wheel, and through the machine
**The order of shots is now Leon's, see section 28. What is said here about each picture stays right.**


**Eight words:** a wheel, a heart, a watch, a wheel.

### What we take, exactly
| Part | From | Licence | What we change |
|---|---|---|---|
| **The hero movement**: bridges, screws, rubies, balance, blue spring, escapement, all of `region_heart.py` | NVIDIA, The Watchmaker | Apache 2.0 | Tested: all 75 parts build in Blender 5.3 in four seconds after one small change (how curves are read). Our words instead of theirs, our gold, our light |
| The cut of screw heads, the slivers of light, the camera of `shot_s3.py` | NVIDIA | Apache 2.0 | Our picture shape 2.35 to 1 |
| The flight: `gear_wall`, `gear_chain`, gates, the path, the speed curve of shot 1E | Leon | MIT | Cycles instead of EEVEE, so his lamps and fog go. Gold and steel of ours |
| `castle_nut`, `hairspring`, `jewel`, `bridge_plate` for the middle distance | Leon | MIT | as they are |
| The way parts fly home: hover, dart in 7 frames, 2.5 cm too far, back, rest | Leon, `explode_assemble` | MIT | Our 23 parts, smaller overshoot |
| Three rings that hand over from wheel to gear | Leon's idea | | built already in `machine.py` |

**Agreed with Aditya: take as much of their code as possible.** We write something new only where theirs does not run in our Blender, does not fit our car, or would make it look like their film. The closing car (section 24) is built on Leon's `explode_assemble`.

**Yes, we may use it as it is.** Both licences allow using, changing and publishing. What they ask for: their licence text and their copyright line go into our repository with the
first file (`apps/team/cinema/licenses/`), and for NVIDIA's we write into the file that we changed it. Their names and logos are never shown as if they made our film.
**But it must become ours.** A visitor who knows the watch film must not say "that is the watch film". So these change for certain: every engraved word, the case (ours has none: it is a
machine without an end), the camera, the light, the colours beside the gold, and what it does in the story.

**What is engraved instead**
| Theirs | Ours | Where |
|---|---|---|
| 15 RUBIS | **26 RUBIS** | the silver bridge. 26 is the car's number |
| No 317 | **No 26** | the rose-gold bridge, large |
| SUISSE | **GARUDA** | along the rim |
| ANCRE | **ONE SECOND** | the centre bridge, very small |
| A / R on the scale of the regulator | **F / S**, faster, slower | the fan |
| M. Perrin, by hand | **the five first names,** in the same handwriting | rims of five wheels, and all five on the back of one bridge |

The five names are taken from `content.ts`, so they are spelled as on the site.

### The rhythm
192 frames, 8.0 s. The clock is the **tick**: every 8.24 frames, half a beat. No music. Everything one hears is made by something one sees.

| # | Frames | Long | Shot | Eye at the end | Feeling |
|---|---|---|---|---|---|
| B1 | 1 to 33 | 33 | The last metre to the wheel | centre | pulled in |
| B2 | 34 | cut | **The wheel is a gear** | centre | did I see that? |
| B3 | 34 to 74 | 41 | The jewel box | 26 RUBIS, 0.6 / 0.4 | wonder |
| B4 | 75 to 99 | 25 | The heart | blue spring, 0.45 / 0.5 | tenderness |
| B5 | 100 to 116 | 17 | The tick | ruby on the tooth, 0.5 / 0.5 | precision |
| B6 | 117 to 172 | 56 | The flight | far gear, centre | speed, joy |
| B7 | 173 to 192 | 20 | **The gear is the wheel**, and it lets go of us | the open car | oh |

### B1. The last metre, frames 1 to 33
- Begins exactly on the frozen still: same wheel, same place, turning.
- **1 to 24.** We go straight at it. The tyre grows from 35 % of the height to 95 %. All the light in the world dies but one flat strip across the rubber.
- **The letters of GARUDA pass the strip one after another as the wheel turns,** and flash. The turning is getting faster: a turn in 8 s, then in 3 s, then 12 degrees a frame.
- **25 to 33.** Rubber, cover, hub are only three rings of light on black. Everything else has gone. The heart beats at 1, 17, 33. The third beat is the cut.

### B2. The cut, between 33 and 34
- Edge of the tyre, edge of the cover, hub: 95, 64 and 20 % of the height. In the next frame they are the tips of blackened teeth, a polished steel ring, a gold centre.
- Same place to within two pixels, same direction, same 12 degrees a frame, same smear (shutter 0.75), darkest moment of the film.
- **The heartbeat ends as a tick.** Same frame. One was soft, the other is metal.
- **Why the eye accepts it:** it follows the three rings, not what they are made of. It understands four frames later.

### B3. The jewel box, frames 34 to 74
- **34 to 41.** The gear slows and the light comes up, as if somebody had opened a lid. After thirty seconds of night this is the first **bright** picture: warm gold, silver, blue screws,
  one violet, rubies like drops of wine.
- We have not moved: the gear we looked at is one wheel of a whole movement, and it lies in the middle of it.
- **42 to 74.** The camera drifts, one degree and 9 mm, no more. A sliver of light wanders over the silver bridge and reads **26 RUBIS**, then the rose bridge: **No 26**.
- **Lens** 139 mm, f/24, all of it sharp. Shutter 1/200, so that the timing screws of the balance can be counted.
- **Beside it, soft:** a spare ruby on a black cloth, a pair of tweezers left open, brass dust. Somebody has just gone to fetch something.
- **Light:** NVIDIA's family of slivers (4 by 36 mm, 24 by 8, 4 by 21), the first hanging on a lamp that swings very slowly.
- **Colour:** gold 60, silver 25, blue 10, ruby 4, violet 1. The blue is what makes the gold golden.
- **Right when:** one wants to stop the film and read it.

### B4. The heart, frames 75 to 99
- The balance fills the picture, a quarter from above, 30 to 40 degrees. The gold ring swings one way, waits, swings back. **The blue spring breathes:** it opens and closes like a chest.
- One swing takes 33 frames, two beats. It is the heartbeat we heard in the frozen world, and now one sees it.
- A small light goes through the ruby in the middle when the spring is at its smallest.
- Lens 100 mm, f/11. The rim runs out of focus in front, that is our dark soft thing near the lens.

### B5. The tick, frames 100 to 116
- One tooth, one ruby, filling the picture. The tooth leans on the stone.
- **100 to 107.** Nothing. The tooth goes **back** by one percent as the stone slides off.
- **108.** It jumps. One frame, half a tooth. **109** seven percent too far. **110** back. **111** it stands. A glint runs over its tip and is gone in four frames.
- The oil on the stone trembles until 114.
- Exactly on 108: the clearest tick of the film. The picture shakes by one pixel.
- Lens 150 mm, f/16, 24 degrees above the plane. Seen from the side one would understand nothing (Leon's first mistake).

### B6. The flight, frames 117 to 172
- The tick opens the way: the escape wheel turns on and we fall past it, down into the machine.
- **117 to 130.** Slow. Between two bridges, a wheel turns so close that its teeth cross the lens as dark soft waves.
- **131 to 155.** Faster. Eight gates of big wheels, left and right. At 142 we go **through the window between two spokes** of a wheel as large as a door. We bank into each curve, up to 25 degrees.
- **On the rims of five wheels, one after another, a name.** Each is lit for six frames. Nobody will read all five. Someone will stop the video.
- **The feather** (its place is agreed, section 12) sinks between two teeth at 148. For one tick everything holds. Then a tooth lets it go, and it is behind us.
- **156 to 172.** Braking. The way opens into black. Far ahead, straight on, one gear, blackened teeth and a polished ring. 45 % of the height at 160, 95 % at 172. It spins up to 26 degrees a frame. Never 30: with six
  arms it would seem to run backwards.
- **Lens** 28 mm, f/4. Shutter 0.3 in the flight, 0.75 at the end. Warm pools of light every 60 mm, cold haze from the side, never a lamp into the lens.
- **All that turns, turns rightly:** neighbours in opposite directions, speeds by the number of teeth, a tooth always in a gap.

### B7. The wheel again, frames 173 to 192, and it rests
- **173.** Cut on the three rings, backwards: teeth become rubber. The spinning dies in half a second.
- **177 to 192.** We are pulled back, fast and then slower, and **the car is open.** All 23 parts hang in the dark, in the order in which they belong together, each with one thin line of light on its edge.
- The gold is quiet. The floor under it is black water, and in it hangs the same car upside down.
- **192** is the next still.

**Sound of the whole half:** heart, tick, tick, a low hum of the plate, close metal, the rush of the flight as the air between wheels, a long note that rises with the last gear, and then nothing: a large, quiet room.

## 23. The open car, explained. Website code again
- The still of frame 192, 2560 wide, and an upright one. `shoot.py` writes where each part's middle lies in the picture (as it does for the stars), so the lines always point at the right thing on every screen.
- **One part at a time,** by scrolling. The named part keeps its light, the others sink to a fifth. This needs one more picture per group: five of them, each with only that group lit, laid over each other and faded. No live 3D.

| Step | Lit | Line | Numbers we can prove |
|---|---|---|---|
| 1 | Body, nose | The shape that lets the air go | from our own simulation |
| 2 | Wheels, bearings, axles | What turns must turn for nothing | eight bearings |
| 3 | Wings | What presses it to the track | from our own simulation |
| 4 | Halo | What the rules ask for, made light | |
| 5 | Gas chamber, cartridge | All the power there is | 8 grams of gas |

- The words are the team's to write. The lines above only hold the place. No number stands there that the team has not confirmed.
- It ends with all parts lit once, softly, together: **23 parts.** The next scroll closes the car.

## 24. Film B, second half. The car closes, frames 1 to 120
*Now it is one thing.*

**The beat:** hits at frames 16, 33, 49, 66 and 82, one beat of the heart apart. The lock comes at 99.

| Hit | What comes home | From | Sound |
|---|---|---|---|
| 16 | axles, tubes, ballast into the body | below | low iron |
| 33 | four wheels, all at once | the sides | rubber and bearing |
| 49 | the cartridge into the bore | behind | a dry steel "tock" |
| 66 | halo and rear wing | above | light metal, ringing |
| 82 | the nose | in front | the heaviest |
| 99 | **the lock.** A quarter turn, seen from very near | | the bolt of the door in film A, the same sound |

- **Each part:** hovers and drifts a little, is drawn together in 7 frames, faster and faster, goes 0.4 mm too far, comes back, rests after three. Neighbours feel it: the body dips by 0.3 mm.
- **The lamps dip** to a third on each hit and are back in three frames, as if it took their power.
- **Sparks:** none at the wheels, four to seven at iron and nose, 3 to 8 frames long, falling, bouncing once.
- **Camera:** one half circle from low behind to low in front, 35 mm, never stopping, shaken by each hit: 1, -0.6, 0.35, -0.15, 0.05.
- **99 to 104.** Nothing. The car stands closed on the water. One hears that it is **tight**.
- **105 to 120. It breathes out.** The air that was between the parts leaves as a ring, low over the wet floor: the water shivers in a circle that runs outwards, the mist is pushed away, the feather is carried off.
  The ring runs past us, and the first thin lines of the wind are already in it. Here the live wind takes over.
- **The last frame** has the car from the side, as the wind scene shows it now, so that film and live air fit on each other.
- **Right when:** one would like to knock on it.

## 25. Order of work for film B, and what could go wrong
1. Port of the movement: `watch.py` in our folder, with licence and note, our words, our light. One still of B3 beside theirs.
2. B2 and B7: both cuts, small, in motion. If the eye stumbles, nothing else is built.
3. B5 and B4, because their movement is exact and can be checked by numbers.
4. B6 with grey materials first: is the way free, is it readable at that speed?
5. The shot `stop`, then the closing car.
6. Rough film of all of it with sound, then Aditya looks.

| What could go wrong | How we notice early | Then |
|---|---|---|
| It looks like NVIDIA's film with other words | Lay both stills side by side after step 1 | Other camera height, no case, black cloth, our gold |
| Leon's gears look poor beside NVIDIA's | One frame of B6 with both | NVIDIA's within 80 mm of the lens, Leon's behind |
| The flight cannot be read | Watch it at 480 wide, once, and say what was there | Fewer gates, 10 frames longer |
| The movement is heavy: half a million faces near the lens | Time per frame on one machine | Build only the parts the shot sees |
| The frozen people look like dolls when we fall past them | One frame at 30 | Keep the way over the track, stands only as shapes |

---

# Part five: after the first rough film

Aditya watched take 4 (27.4 s, half size) on 31 December 2026. **This part is only written, nothing of it is repaired yet.** That was his wish: write it, understand it,
then repair it.

## 26. What is wrong with film A

### What Aditya said
| Time | His words, in short | State |
|---|---|---|
| 0 to 1 s | Flashes: more cinematic. The audience looks odd. Can the course be more like a real circuit? That it runs into the dark is good | to repair |
| 1 to 16 s | Lines, name, 26: good. Song good | **keep, do not touch** |
| 16 to 18.8 s | The light on the crest with the "ting": great. "Perfect cinema" | **keep, do not touch** |
| 19 s | The film loses its charm here | to repair |
| 20 s | One sees the split: another camera angle, the picture jumps. The camera movement is bad | to repair |
| 20 to 24 s | Wants a close shot, like McQueen when **half of him** comes into the light. Perhaps a camera at the halo, so that one sees the crowd shouting | to repair |
| 24 to 27 s | Fine, but the last piece may be shorter | to trim |

### Measured, and it proves him right
| Shot | Seconds | Picture that is gold | Nearly black | Change per frame |
|---|---|---|---|---|
| Crest | 16.1 to 18.8 | **21.9 %** | 16 % | 0.013 |
| Dark box | 18.8 to 20.2 | **0.0 %** | 62 % | **0.004,** a still picture |
| Way out | 20.2 to 24.3 | **0.1 %** | 43 % | 0.010 |
| Stadium | 24.3 to 27.4 | **0.1 %** | 11 % | 0.021 |

**After the peak the hero is gone for 8.6 seconds.** A third of the film is about a grey box.

### Why 20.2 looks like a mistake
It is one: a **jump cut.** Shot 9 and shot 10 look at the same car, from the same side, nearly equally large. NVIDIA's own rule for their editor says it: "Two shots of the same size from
the same side of the same thing do not cut together." The eye does not see a new picture, it sees a picture that hopped. Every cut needs another size **or** another side, better both.

### The worst critic in the world
Written on purpose without mercy, with NVIDIA's watch beside it.
1. **"You showed me a jewel, and then a garage door."** The song explodes and the picture goes empty. The strongest second of the music gets the weakest picture.
2. **"Where is the entrance?"** Four seconds of a small dark thing growing slowly. No wheel over the sill, no light running over the body, no weight. It slides like a chess piece.
3. **"The gold goes out when the lamps go on."** Outside under a hundred lamps the car is darker than in its garage. It should be the other way round.
4. **"Those are bowling pins."** Round heads, no necks, no cloth, all standing equally straight. In the race flashes they are 60 times nearer than they were made for.
5. **"The race track is a bowling alley."** Coloured boards, equal lamps, clean floor. No kerb, no rubber, no fence, no dirt. Nothing says 300 km/h except blur.
6. **"The stadium has a box in it."** The largest and brightest edges belong to the box. The car is at the bottom, where one looks last.
7. **"Twice you left me in the dark for nothing."** Shot 1 is 84 % black, shot 5 80 %. The first builds tension. The second only waits.
8. **"The gold is dirty, not old."** Clouds without a cause. In NVIDIA's watch every scratch has a direction, because a tool or a hand made it.
9. **"There is nothing in the corners."** In NVIDIA's bench there are two hundred things and each has a use. Our garage has shelves with boxes.
10. **"I was promised a feather."** It cannot be found.
11. **"The crowd is a machine."** Hiss, not voices. This one a microphone solves, not a computer.
12. **"All your cameras float."** Same speed, same softness. Only the flashes have a body. A camera that is bolted, carried or dropped feels different each time.

**What he would have to admit:** the name, the wheel, the 26 and the crest hold up at full size, and the light on the crest lands exactly on the drop.

## 27. Proposal: a new last third for film A
**Agreed on 31 December 2026, and built.** It starts where he said "perfect cinema" ends. Same length in the song, 18.8 s on, but five shots instead of three, and the car fills the picture in the first four.

| # | Frames | Shot | Size of the car | Camera |
|---|---|---|---|---|
| N1 | 33 | **Half of it.** The black mouth of the box, very near. The nose comes out of the black and stops the light: one half gold, one half still night. The front wheel rolls over the sill, the body dips | 80 % of the width | 85 mm, very low, on a stand. It does not move, the car does |
| N2 | 33 | **The car's own eyes** (Aditya's idea). Camera behind the halo, looking forward: black, then the opening grows, light runs over the nose towards us, and the whole stadium bursts open | halo and nose frame the picture | 18 mm, bolted to the car, so it shakes with it |
| N3 | 41 | **The flank.** The camera drives beside it. GARUDA and the crest pass through the lamps, the crowd is only light behind them | more than the width | 65 mm, on a rail, a little slower than the car |
| N4 | 41 | **The hero picture.** Low in front, three quarters. It rolls up to the lens and stops. Tyres settle, a drop falls from the wing. One hundred flashes in the gold | 70 % of the width | 35 mm, comes to meet it, 200 mm above the ground at most |
| N5 | 50 | **The stadium, shorter.** From N4 straight up and back. The box is behind us and never seen again | 20 % at the end, in the middle, not at the bottom | drops upwards like a crane, slows, then every camera fires |

- 198 frames instead of 206. Each cut changes size **and** side. Each falls on a beat.
- **Never again a frame after the drop with less than 5 % gold.** This is measured for each shot before a film is sent.
- **My opinion on the halo camera:** yes, but only for N2 and only 1.4 seconds. It shows the crowd better than anything, but not the car, so before and after it the car must be large.
- **A second possible use:** the live site could let people look around from the halo later. Not now.

### The race flashes
- **My opinion on the circuit:** yes to real, no to a copy of a famous one. Real circuits are brands, and free models found on GitHub rarely say clearly where they came from. We build one straight and one bend of our own.
- **What makes it real is small:** red and white kerbs worn grey, black rubber lines, a catch fence, tyre walls, marbles of rubber at the edge, a bridge with lamps, heat over the asphalt, sparks from the floor.
- **The thought behind it:** the flashes are what the car **dreams.** A real circuit at night, engine screaming. Film C shows the truth: twenty metres, one second, a breath of gas. That makes both better.
- **Camera from Leon:** wheel height beside the car (his 3A), the car drives over the lens (3G), the narrow chase (3H). Eight frames each, a real flash of white between them, a different shake each time.
- **People:** near the lens never as figures. Only what an exposure of a race shows: smeared colour, a raised phone, a flag, out of focus.

### The crowd, for the whole film
NVIDIA's own kit says how near a simple figure may come: **12 % of the picture's height,** nearer than that one sees mitten hands and missing faces. Their figures move with recorded human
movement. So: beyond that limit figures like theirs, with necks, shoulders, cloth and different clothes, no two alike. Nearer than it only dark shapes, out of focus, with light behind them.

## 28. Film B, the final plan
**Agreed with Aditya on 31 December 2026.** Leon's order and camera, NVIDIA's watch, our car, and the five ideas of section 34 in their places. If another part of this document says something else about film B, this table is right.

| # | What one sees | Whose code | Hits because | Frames |
|---|---|---|---|---|
| 0 | The flash, the stars, the words, **the heart skips one beat** (section 37) | ours, page | One waits for the beat | page |
| 1 | The heart is back, harder. Straight into the same wheel, in the same place. **It becomes a gear** | ours | Heart becomes tick | 24 |
| 2 | Huge teeth, a lamp slides over them. They cross the lens and are black: the first hidden join | Leon 1A | Scale | 32 |
| 3 | Tooth and ruby. **Tick** | NVIDIA | One frame, exact | 14 |
| 4 | The blue spring breathes. We come close to the red stone: **the frozen stadium is in it,** small, upside down | NVIDIA, picture ours | One understands where one is | 40 |
| 5 | Bare gold. **Five ticks, five names, cut by an invisible hand.** Chips fly, then are blown away | NVIDIA's graver | It is about people | 5 ticks, 82 |
| 6 | Along the gears and through them. The feather between two teeth, for one tick everything holds | Leon 1D, 1E | Speed after the calm | 72 |
| 7 | The gear is our wheel. It lets go of us, all 23 parts hang over black water | Leon 2A, our car | Silence | 30 |
| | **It rests. The page explains the parts.** Film and page use the same picture, and closing begins from it | page | | |
| 8 | Five hits. Each part has its own weight: iron short and hard, rubber soft, the wing rings | Leon 2B, our car | Beat of the heart | 88 |
| 9 | Real bolts are driven in, a quarter turn, the red marks meet. One second, not half | Leon 2C, ours | The full stop | 24 |
| 10 | A finger's shadow, a spark: now it has a cause. **It roars,** sinks on its wheels, trembles after. Real breath rolls out over the water | Leon 2F, real smoke | Everything lets go | 36 |
| 11 | **The black hall breaks into gold leaf.** Behind it stand the start lights of film C | Leon 2G | The next film has already begun | 40 |

About 294 frames and 188 frames: **12.3 s and 7.8 s.** From 1 to 7 one sees no cut.

**Order of building**
1. The three mistakes of section 33, and light on the car.
2. The last touch (section 34, "What makes theirs look real"), because every later picture gains by it.
3. The names, the stadium in the ruby.
4. Weight, sparks, bolts.
5. One light for all, then the joins one does not see.
6. Real breath, and the hall that breaks, together with the beginning of film C.
7. Test for flicker, then the big render of all three.

**As built** (rough, 31 December 2026)
| Shot in the code | Frames | Whose code runs | Ours in it |
|---|---|---|---|
| `into` | 24 | ours | The GARUDA wheel |
| `teeth`, `train`, `flight` | 32, 16, 56 | **Leon's `act1_gears.py`, as it is** | Rendered in Cycles, without his fog. Five first names on five beams of his corridor |
| `tick`, `heart` | 14, 54 | **NVIDIA's `region_heart.py`** | 26 RUBIS, 26, GARUDA, ONE SECOND. Our light and camera. It ticks with our song |
| `open`, `close`, `lock`, `roar` | 30, 88, 12, 36 | ours, after Leon's `explode_assemble` and `shot_2B` | 23 real parts, five hits, a red mark that comes into line, a ring of water |

Still open: the feather between two teeth, **the names cannot be read yet** (too small, too fast, hidden by wheels), the names on wheels instead of beams, the ring of air that turns into the live wind.

**Swapping gears for NVIDIA's, how it works:** Leon's scenes and NVIDIA's movement are both Python that builds objects. We keep Leon's camera and timing, leave out his objects in shots 3 and 4, and place NVIDIA's
movement in their stead, scaled and turned so that the same part stands in the same place of the picture. In the flight both stand in one scene. One gold, one steel and one light for all, or it looks glued together.

**Leon's third row, where the car drives off:** not in film B. His studio breaks up into a canyon, and that is his film. But the driving shots are too good to leave: they go into the
race flashes (section 27) and into **film C,** the wheel at the start and the car over our lens.

**Going beyond him:** his car is black and generic, ours is a real one with names in it. He has light from real time graphics, we have true mirrors of light in gold. He rushes past the open car, we stop and explain it.
And his weakest point is ours to win: his gears have no engraving, no screws, no history.

### His sound
- The sound files are not in his repository. His list says where each one came from. **We take those marked CC0** from Freesound: they may be used and passed on freely. Those from Mixkit may be used in a film, but
  not lie in our repository as files, so we avoid them.
- **Engine:** `supercar_rev`, `v8_acceleration`, `v8_revs_amg`, `highrpm_outside`, `passby_loud`, `passby_v8_supercar`. All CC0.
- **Where:** in the flashes at the very start (raging, cut off dead), very low under N1 and N2, and at the end of film B. **Film C has no engine:** there one hears the truth, a breath of gas.
- **Honest note:** our real car has no engine, it runs on gas. In a dream that is allowed. On the page it is said clearly, so that no judge thinks we do not know our own car.
- **Machine:** his ticks at the contact microphone, his two door slams (`slam_door_heavy`, `slam_door_smash`), `slam_heavy_reverb`, `gong`. The five hits get rising loudness, as in his list.

## 29. Rules taken from NVIDIA's own notes
From `nanolize`, the kit their films were made with. They are now ours too:
1. Say in five words what a picture is about. If that is not possible, it has no subject.
2. Look at it 240 points wide. The subject must still be the first thing one sees. **Our way out and our stadium fail this.**
3. The subject is two of three: brightest, sharpest, most colourful.
4. A third of the picture may be quiet, but quiet is not empty.
5. One accent colour.
6. A move has a start, a reason and an end. Slower than one thinks.
7. The first and last frame of each shot must hold as pictures.
8. Wide after close, long after quick. Never two of the same size from the same side.
9. Cameras tremble irregularly, never like a wave, and differently when bolted, carried or driven.

---

# Part six: what we take from whom, and how the ending joins the frozen moment

Written after reading Leon's two skills, `cinetic` (film) and `earshot` with `real-sound` (sound), and his films `cube-to-cafe-racer` and `city-after-dark`. All MIT.

## 30. What we take, one list
### From NVIDIA (Apache 2.0)
| What | Where it goes |
|---|---|
| The whole movement: bridges, rubies, blue screws, balance, spring, escapement. **Tested, runs in our Blender** | Film B, shots 3 and 4, and nearest to the lens in the flight |
| How its engraving, wear and screw heads are made | Our gold: scratches with a direction instead of clouds |
| Slivers of light that wander over metal | Film B, and N3, the flank |
| How cameras tremble (`tremble.py`): bolted, following, carried | Flashes, N2, film C |
| How near simple figures may come: 12 % of the height | The crowd |
| How water on a road is made, from the rally film | The wet floor outside, the circuit |
| The checklist for a picture (section 29) | Every shot |
| **Not taken:** their case, their words, their shop, their green cloth | |

### From Leon (MIT)
| What | From | Where it goes |
|---|---|---|
| Order, camera, five hits, flight | `escapement` | Film B |
| Beside the wheel, over the lens, the narrow chase | `escapement` 3A, 3G, 3H | Race flashes, film C |
| **People with faces, hair, coats and phones in the hand** (`people.py`, with `standing` and `crowd_far`) | `city-after-dark` | The front rows of our crowd. **To be tested:** they are made for his own renderer, the shapes must be carried over, the materials made again, and arms raised |
| Wet road at night, lamps in it | `city-after-dark` | Our circuit. To look at, we build our own |
| Parts that click, not only fly: screws, latches, a pause before the last one | `cube-to-cafe-racer` | The closing car |
| His rules for joins | `cinetic` | Every cut, see below |
| His way to make sound | `real-sound` | All three films, section 32 |

### The rules for joins, from `cinetic`
1. **Every cut carries something:** the thing one is looking at stands at the same place and nearly the same size after it. Or it is a hard cut on an event of the music. Nothing else.
2. A join is one movement. The old picture's way out is the new picture's way in.
3. Cut on the fastest frame, not after everything has stopped.
4. Write a list of all joins before rendering: last thing seen, first thing seen, what is carried, on which beat.
5. Never a white flash to hide a cut. **Ours has a reason in the story:** the crowd takes a photograph.

**The old cut at 20.2 fails rule 1, 2 and 3.** That is why one sees it.

## 31. The dream, and the ending that joins it
**Agreed on 31 December 2026, and built.**

### The dream, in three sentences
A car of 20 cm sleeps in the dark. In the first second we see **what it dreams of:** a real circuit at night, 300 km/h, an engine that screams. Then it wakes up in its garage, and the film begins.

It is never explained and no word says it. It gives the first second a reason, it allows an engine sound for a car without an engine, and it makes film C strong: there is the real thing, twenty metres, one second, and it is enough.

### The first second again
| Frames | Picture | Carried into the next |
|---|---|---|
| 1 to 2 | Black. The engine is already there, as if one had opened a door | |
| 3 to 10 | **Front wheel beside us,** the letters a pale ring, kerbs red and white under it, sparks from the floor | the round wheel |
| 11 | One frame of a photographer's flash | |
| 12 to 18 | Head on, low. Two bends of lamps. It grows from a coin to a wall and goes over the lens | the dark under the car |
| 19 to 25 | From behind, leaving into the dark, fence and lamps as long lines. This one stays as it was: he liked it | the dark |
| 26 | Black. The engine is cut, not faded. One hears a drop of water in a garage | |

### The ending, five shots and the frozen moment as one movement
| Shot | Frames | Last thing one sees | First thing of the next | Carried |
|---|---|---|---|---|
| Crest, as it is | | the glint on the tip of the wing | a line of light on the edge of the nose | **the point of light,** same place |
| N1, half of it | 33 | the front wheel rolls over the sill, the car dips | the picture dips too, we sit on the car | **the movement** |
| N2, from the halo | 33 | the opening passes over us, all lamps | lamps run over the flank | **the light** |
| N3, the flank | 41 | the nose reaches the edge of the picture | the nose comes towards us | **the nose** |
| N4, the hero picture | 41 | it stands. Flashes in the gold | the same car, the camera already lifting off | no cut at all, N4 and N5 are one shot |
| N5, the stadium | 50 | third "da", every camera fires | white, with the car's dark outline in it | **the car,** same place, same size |
| Time stops | 72 | the front wheel, turning alone | film B, the same wheel | **the wheel** |

**So the frozen moment is no longer a new shot.** Same camera, same place: up with the crowd, flash, and from there down to the wheel. Up and down are one arc.

**And it closes the circle:** the front wheel of the first second and the wheel of the last second stand **in the same place of the picture, equally large.** In the dream it was a blur, one could not read it. Now it turns so slowly
that one reads GARUDA. In the white of the flash the dream comes back for a single frame. Few will notice, all will feel it.

### The engine tells it too
| When | Engine |
|---|---|
| First second | Screaming, near, then cut dead |
| Garage | Nothing. Only once, under the light on the crest, a deep breath of it, almost not there |
| N1 | It starts. The body shivers |
| N2 | Low and warm, all around us, because we sit on it |
| N3, N4 | Two short roars, answered by the crowd |
| N5 | It climbs, together with the chant, higher and higher |
| **The flash** | **Cut.** Not a tail, nothing. Then a heartbeat |

The song stays the leader. The engine sits below it and has its loud moments where the song leaves room.

**Length of film A with this:** 452 frames up to the crest, 198 for the new ending, 72 for the frozen moment: **722 frames, 30.1 s.**

### As built
| Shot in the code | Beats | Frames | What differs from the plan |
|---|---|---|---|
| `flashes` | -0.9 to 0.6 | 25 | Our own circuit: two bends, worn kerbs, rubber, rails, tyres, fence, towers, a bridge. Sparks under the car |
| `half`, `halo` | 26.5, 28.5 | 33, 33 | The halo camera sits higher, or the halo hides the gold |
| `flank`, `hero` | 30.5, 33.0 | 41, 41 | |
| `stadium` | 35.5 | 49 | Same camera as `hero`, no cut. The box is gone |
| `stop` | 38.5 to 43 | 74 | Two frames of white, and in the second one the dream |

Together 723 frames, 30.1 s. The crowd is Leon's people with new poses of ours (`fans.py`).

## 32. Sound, after Leon's skills
**What the first rough film did wrong by his rules:** crowd and chant are calculated noise. His first rule for a film is: every sound is a **real recording,** and code only cuts, places and mixes it.

- **`earshot` was tried:** it runs here. A heartbeat, a camera shutter and a car starting come out clean. But it says itself that it has **no stadium and no roaring engine.** So:

| Sound | Comes from |
|---|---|
| Engine, passing cars | Recordings marked CC0, the list is in section 28 |
| Stadium | Found: De Kuip in Rotterdam during a match, CC0. And a cheer, CC0 |
| **Ga-ru-da** | **The team.** Five people, one phone, ten times, near and far. Laid over each other it becomes thousands. Nothing bought can replace this |
| Heartbeat | A recording, CC0 |
| Door, tyres, ticks, metal | Recordings marked CC0 |

- **How it is laid:** a hit begins on its frame. A rushing sound has its peak on the fastest frame. A rising one ends a breath **before** the hit.
- A sound may be 45 ms early or 75 ms late, not more.
- **One family of materials:** steel, air, rubber. Not a new material for each effect.
- **No sound on a cut only because it is a cut.** Few sounds, each with a cause one sees.
- The loudest moment of the film is the light on the crest. Then the roar before the flash. Then silence, which is louder than both.
- Loudness 14 below full (LUFS), peaks at 1.5 below: right for web and phones.
- Every recording is written down with name, author, link and licence: `apps/team/cinema/recordings/CREDITS.md`.
- **How the team's chant gets in:** cut each "Ga-ru-da" so that it starts at once, save as `chant-1.mp3`, `chant-2.mp3` and so on in that folder. `mix.py` finds them.
- **I cannot hear.** His tool can measure and compare for me, but the last word on every sound is Aditya's.

---

# Part seven: film B before anyone has seen it move, and what is still on the table

Written on 31 December 2026 from test pictures, from measuring the cameras, and after a second walk through both repositories. **Only written, nothing repaired.** Aditya's own list comes when he has seen
the rough film.

## 33. The worst critic, film B

### Three real mistakes, measured
| # | Mistake | Numbers |
|---|---|---|
| 1 | **Film A and film B do not fit together.** A rests on the wheel, B begins on the same wheel, but elsewhere and smaller. The page would hop | A ends: wheel at 0.33 of the width, 43 % of the height. B begins: 0.50 and 28 % |
| 2 | **The open car hops too.** It rests seen from the front left. When it begins to close, we stand behind it | Camera from (-118, -292, 80) to (340, -139, 24) |
| 3 | **The best cut of the film is missing at the start.** The script says the wheel becomes a gear. Built is: wheel, then a wall of teeth. The cut on three rings exists only at the end of the flight | |

### What he would say
*Aditya: only criticism of the picture counts. Whose code it is, no visitor knows. So the first point is struck.*
1. ~~"I have seen this watch."~~
2. **"Three films glued together."** The teeth are orange, the watch is grey and gold, the car is black and blue. Three kinds of light, three kinds of metal.
3. **"The hero is the darkest thing again."** Car shots are 57 to 68 % black, the watch 1 %. The same mistake as in film A.
4. **"Where are the names?"** They are there. Nobody can read one.
5. **"The flight is brown soup."** One colour, no air, no far end one flies towards. It is fast, but one does not know where to.
6. **"Five hits, and nothing weighs anything."** Body, wheels and wing land the same way. Iron and rubber should not.
7. **"Matches."** The sparks are straight sticks of the same length.
8. **"Confetti."** The ring of water is white ovals.
9. **"Click, and over."** The lock has half a second. It is the full stop of the sentence.
10. **"Why does it roar?"** Nobody pressed anything. A sound needs a cause.
11. **"Black wheel on black."** In the cut from gear to wheel the gear has a bright ring and golden arms, our wheel has a black cover. The eye loses it.
12. **"No feather."** It was promised.

**What he would have to admit:** the ruby and the tooth, the blue spring, the teeth in the dark, and the open car over black water.

## 34. Five ideas that hit
**All five agreed with Aditya on 31 December 2026.** In the order in which I would do them.

### 1. An invisible hand engraves your names, while the watch ticks
On the bare gold of a bridge a line begins to cut itself. **One name with each tick, five ticks, five names,** in handwriting, with bright walls and tiny golden chips. When the fifth is done the chips are blown away.
- NVIDIA's code engraves by strokes of a tool (`script`, `hand`, `k.cut`). We let it cut only so many strokes as the moment allows. **It solves the names nobody can read.**
- Their watch bears the name of a watchmaker. Ours bears five students.

### 2. The stadium in the ruby
We come close to the red stone in the middle of the heart. **In it, small and upside down, is the stadium of film A,** with all its lights standing still. Outside no time passes, in here it ticks. One picture explains where we are.
- The stone is real glass in NVIDIA's code, the stadium is ours. It is a picture put where the stone looks.

### 3. One shot without a cut
From the wheel through its hub into the machine, past teeth, tick, spring and names, through the flight and out at our wheel again. **Nine seconds, no cut one can see.** NVIDIA's rally film runs forty seconds in one shot, and that is why one
believes it. The joins hide in black teeth that cross the lens.
- It also solves "three films glued together", because it forces one light on all of it.

### 4. The hall falls apart, and behind it is the race
Leon's best trick, still unused: his studio breaks into thousands of cubes that blow away, and behind it lies the world (`shot_2G`, `build_voxel_room2`). With the roar **our black hall breaks into gold leaf, and behind it stand the start lights of film C.**
So all three films hang together without one hard end.
- The gold leaves are feathers. The first of them is ours.

### 5. Real air
Both the ring at the roar and the gas of film C are drops and tricks so far. NVIDIA's kit has a way to **calculate real smoke** in Blender and to check it (`kit/medium`, `wet`). Our Blender can do it (checked). The breath of the car rolls over the water,
the water shivers under it, and the gas of the start really pushes.

### What makes theirs look real, and is missing in ours
Found on the second walk through the code. **This matters more than any new shot, and it works on all three films.**

| | What they do | What we do now | What we take |
|---|---|---|---|
| **1. The lens sees light, not a finished picture** | Every frame is kept with its full light (EXR). Glow, red edges, stray light and grain are laid on that, and only then does it become a picture (NVIDIA rally `optics.py`, `lensfilm`) | We make the picture first and lay the glow on afterwards. A lamp a hundred times brighter than white is only white, so lamps and glints look flat | Keep the full light, move `finish.py` before the last step. **Costs no render time.** The greatest gain of all |
| **2. Everything has a past** | Three layers on each thing near the lens: what it is made of, what use has done to it, what lies on it now. Oil that has crept up one side of a ruby, turning marks, a slip of the knife (`patina`, `lubricate`, `residues`, `burnish_wheel`) | That is in their watch. **Our car has only the first layer.** It comes from the CAD and nobody has touched it | A trace of a finger where one lifts it, bright edges at the wheels, oil at the axles, rubber dust, a scratch from the pin, a drop at the edge |
| **3. Things touch** | A dark line, a rim of water or oil wherever two things meet | Our wheels stand on the water like a sticker | A bent rim of water around each tyre, wet to a certain height |
| **4. One reason for the light** | One sentence for each shot: where does it come from. Nothing one should see lies more than four stops below it. Black stays under a tenth of the picture, unless meant | Many lamps without a reason, and car shots 57 to 68 % black | One sentence for each shot of film B, then the lamps that serve it. All others go |
| **5. The air can be seen** | Thin haze in layers, only where the shot is (`filmlook.haze`) | Leon's fog is switched off, so his flight has no depth | Their haze in his corridor: the far end becomes blue, the near stays gold |
| **6. Nothing stands still** | A lamp that hangs swings, and all shadows with it. Oil trembles | Only wheels move | The lamp of the watch swings after each tick, by a hair |

### Smaller things we can take at once
| From | What | For |
|---|---|---|
| Leon `shot_2C` | Real bolts, driven in by a tool | The lock: one sees what closes the car |
| Leon `shot_2F` | The car trembles before and after the roar, a second small wave in the springs | The roar |
| Leon `spark_burst` | Sparks that bend, bounce and cool from white to red | The hits |
| Leon `sheen_card`, `mat_blued` | Blue steel and cold light in his gears | The brown soup |
| Leon, cube and motorbike | Parts that fold and latch, a pause before the last one | Weight |
| Leon `shot_5B`, `shot_5C` | A run across a desk, under a magnifying glass, and the dive into a watch | Another way into film B, if the wheel is not enough |
| NVIDIA `region_tools` | Loupe, tweezers, brass shavings | Something soft near the lens |
| NVIDIA `region_lamp` | A lamp that swings, and all shadows with it | The watch lives, even when it stands |
| NVIDIA `region_life` | Dust, down and a moth in moving air | **The feather:** it moves like something light |
| NVIDIA `wet` | Rings on water, wet edges | Floor of A and B |
| NVIDIA `fitout/wear` | Traces of hands, tools, heat, where they belong | Gold and rubber |
| NVIDIA rally, `simulate.py` | Four wheels asked 480 times a second what the ground does | Weight of the car in all films |
| **NVIDIA rally `reveal.py`, `mesh.py`** | The camera moves back out of the car while its skin fades and the frame below appears. And the same picture as pure lines | The open car: once we look **through** the gold before it opens. And the wind tunnel, see section 3, scene 7 |
| Leon `edit.py` | Speed inside a cut: a turn of the head, a pull, a leak of warm light | The cuts of the dream and the hits |
| NVIDIA `burst.py`, `TELLS.md` | A test for flicker, and a strict list of what gives a computer away | Before the big render |

**Not taken:** clocks, street, workshop, forest, canyon, temple. Beautiful, but another story.

## 35. What another reader said
Aditya showed the plan to ChatGPT. Its five points, and mine to them:
| Its point | Answer |
|---|---|
| The entrance is long. Skipping must be easy, above all on a second visit | **Right.** A Skip button exists. New: whoever has seen it once lands on the still, with "Watch again" |
| Show how the 23 parts come apart | Aditya: leave it out |
| Let visitors change between speed, pressure and turbulence of the air | **Right.** It is now part of the wind tunnel, section 3, scene 7 |
| Test for flicker before the big render | **Right, and important.** Few rays can look fine as a picture and boil as a film. Eight pictures in a row at full size, of each shot with gold, mist or small lights, before the big render |
| One list that rules everything, because the document holds old and new versions | **Right.** `cut.py` rules the timing already. New: it writes one file with every shot, its frames, its program and its sounds, and the page reads the same file. Old parts of this document get a line through them |

## 37. From the flash to the machine: one chain of hits
**Agreed with Aditya:** film A and film B are deeply connected. The flash has to hit. Then the words about STEM have to hit. Then the wheel. Nothing in between may feel like a page that loads.
**The missing beat is agreed too.** The rest of the table is how I would do it.

| Beat | What one sees | What one hears | What it hands on |
|---|---|---|---|
| 1. The climb | Up over the stadium, the chant and the engine rise together | Louder and louder | the car in the middle |
| 2. **The flash** | White. In it, for one picture, the dream | Everything cut dead | the outline of the car |
| 3. Nothing | Dark. The flashes hang in the air as stars. We fall towards the wheel | Nothing for one whole beat, then the heart | the wheel |
| 4. **The words** | One line with each heartbeat the visitor scrolls to. With every line a part of the stars goes out | The heart | the light goes to the wheel |
| 5. **This is STEM Racing.** | All stars out at once. Only the wheel is left. The words stand alone | The heart stops. One beat is missing | the wheel |
| 6. The wheel | It turns faster, we go straight in. **The same wheel, the same place, the same size** | The heart is back, harder | three rings of light |
| 7. **The gear** | The rings are a gear | The heartbeat is a tick | the tick |

- **The rule:** each beat takes something from the one before. If nothing is handed on, it is rebuilt.
- **The missing heartbeat in 5 is the trick (agreed).** The visitor waits for it without knowing, and what comes is film B.
- Beats 6 and 7 repair mistakes 1 and 3 of section 33.
- The page hides that it is a page: film, still, words and film are the same picture, and the wheel never stops turning.

## 38. How we work
- When Aditya talks, we talk. Built is only what he has said "do it" to.
- Order: finish film B first. Film C gets its own ideas after that.
