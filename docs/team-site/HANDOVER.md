# Handover of 31 December: old

**The valid handover is section F43 in [`SITE-FILM.md`](SITE-FILM.md).** Below only section 5 (traps) and 6 (what the films teach) still hold; prompt, branches and shots are old.

For whoever builds the film next, person or agent. It says what is agreed, where everything lies, how to work here, and what
two of the best code-made films teach. What the film *is* stands in [`SITE-FILM.md`](SITE-FILM.md), the one plan. What the
gold, light and render settings are stands in [`ENTRANCE-FILM.md`](ENTRANCE-FILM.md).

Read in this order: this file, then `SITE-FILM.md` (the one plan), then
`apps/team/cinema/README.md`. An hour.

## 0. The prompt for a new session

Choose `aditya160509/daedalus-x` and `krishna31102004/blender-render-repo`, on the account whose GitHub is `aditya160509`.

```text
Run: bash apps/team/cinema/setup.sh
Then read docs/team-site/HANDOVER.md and docs/team-site/SITE-FILM.md completely.
Open and look at the pictures: film-work/ref/watch/assets/cover.jpg and show_watchmaker.jpg,
film-work/ref/rally/assets/cover.jpg, film-work/ref/escapement/docs/contact_sheet.jpg, and ours in docs/team-site/img.
Read light.md, frame.md, real.md, lens.md and density.md in film-work/ref/nanolize/nano-code2video/harness/kit/cards.

Build film A shot by shot, in the order given at the end of section 8. The bar is NVIDIA's watch.
Work in the loop of section 5. Never wait for a render: write the next shot meanwhile.
Render on the twenty machines through the render repository, always all twenty.
Push after every step that works. Change SITE-FILM.md in the same turn when we agree on something.
Send me a rough film with sound as early as you can, and tell me what is bad in it first.
Do not ask me about technical choices. Decide, say why in one sentence, go on.
```

## 1. The task in five lines

1. Build film A, "the show": twelve shots, about 27 seconds, McQueen's entrance in order and rhythm, with the Garuda car.
2. The bar is NVIDIA's "The Watchmaker" and Leon Lin's "Escapement". A still of ours beside one of theirs must hold.
3. Python and Blender 5.3.1 Cycles. Rough versions first, always with sound. Final frames last.
4. Render on twenty free machines through the second repository. Nothing has to run on anybody's laptop.
5. Then film B, "the machine", then film C, "the race". Then onto the site, one scene at a time.

## 2. The repositories

| Repository | Branch | For | Access |
|---|---|---|---|
| `aditya160509/daedalus-x` | `claude/hopeful-goodall-aimobd`, also merged to `main` | **The source of everything.** Plan, code, site | Push |
| `krishna31102004/blender-render-repo` | `film` | **Only rendering.** A fork; its owner's twenty machines do the work | Push, as `aditya160509`, who is a collaborator |
| `Leonxlnx/escapement` | default | Study and reuse, MIT | Public, read |
| `NVlabs/nanolize` | `code2video-watchmaker` | The watch. Study and reuse, Apache 2.0 | Public, read |
| `NVlabs/nanolize` | `code2video-rally` | The rally car. Same | Public, read |
| `NVlabs/nanolize` | `main`, folder `nano-code2video/harness` | Their lessons: `kit/cards/*.md`, `judge/TELLS.md` | Public, read |

**One command fetches all of it,** with the car's data and Blender, in well under a minute:

```bash
bash apps/team/cinema/setup.sh
```

Everything lands in `film-work/`, which git ignores: `ref/escapement`, `ref/watch`, `ref/rally`, `ref/nanolize`, `render`, `data`,
`blender`. Below, `ref/` and `render/` mean these folders.

In a cloud session, choose both of our repositories when the session starts, or attach the second one when it is needed. The
session works as `aditya160509`. That is enough: the machines count for whoever **owns** the repository, not for who pushes.

- Never render through Actions in `daedalus-x`. Its owner's twenty machines are busy with research for days.
- The render repository was agreed for this film only. Push only to its branch `film`. Do not touch the owner's other projects.
- `film.yml` in `daedalus-x` is a leftover test and can go.

## 3. The first pictures

`film-work/data/` holds the car from its CAD (525,625 triangles with exact normals) and the height maps of crest and wordmark.
They only have to be made again (`mesh.py`, `marks.py`) if the car changes, and its design is final.

```bash
B=film-work/blender/bin/python; D=film-work/data; C=apps/team/cinema
$B $C/shoot.py $D/car.npz $D out crest --at 0.51 --wide 480 --samples 14      # one still, 10 seconds
BLENDER=$B $C/look.sh $D out/a1                                              # every shot on one sheet, 1 to 2 minutes
$B $C/shoot.py $D/car.npz $D out crest --run 66 0 65 4                         # a shot, every 4th frame
uv run --no-project --with numpy --with scipy python $C/mix.py apps/team/public/sound mix.wav
python3 $C/cut.py out film.mp4 --song mix.wav                                # joins what exists, on the beats
```

## 4. Rendering on twenty machines

```bash
cp apps/team/cinema/*.py film-work/render/apps/team/cinema/        # 1. the code travels by hand: the fork does not follow by itself
$EDITOR film-work/render/film-data/render.json                     # 2. what to render; raise "take", or nothing starts
cd film-work/render && git add -A && git commit -m "Film, take 3" && git push origin film
gh api repos/krishna31102004/blender-render-repo/actions/runs --jq '.workflow_runs[0]|[.id,.status]|@tsv'
gh api "repos/krishna31102004/blender-render-repo/actions/runs/RUN/artifacts?per_page=50" --jq '.artifacts[]|select(.name=="film")|.id'
gh api repos/krishna31102004/blender-render-repo/actions/artifacts/ID/zip > film.zip
```

`render.json`: `wide`, `samples`, `every` (2 = every second frame), `take` (any new number), `shots` (names from `cut.py`).
Only a change to this file starts a run. A new push stops the run before it.

| Job | Setting | Measured |
|---|---|---|
| Rough film, 214 frames | 960 wide, 32 samples, every 2nd | 12 to 13 minutes with joining |
| One full HD frame, 96 samples | there | 138 to 332 s, 233 on average |
| 32 instead of 96 samples | full HD | keeps 97 to 99.6 % of fine detail |
| **1920 wide, 14 samples** | crest, 63 s on this machine | **keeps 96 %. Use this for final frames** |
| 1280 wide, 32 samples, enlarged | crest, 62 s | keeps 85 %, soft edges. Do not |
| 1920 wide, 128 samples | crest, 310 s | the frame both were compared with |

For stills, use the machines too: `every` can be large, and one run gives a frame of each shot from twenty machines.

## 5. How to work here: the loop

This is what made the work fast, and what was learned by losing time.

1. **Change one thing you can name.** "The door is too grey", not "improve the door".
2. **80 pixels, 1 sample, 3 seconds.** Does it run? Most mistakes die here. Never start a long render without this.
3. **480 wide, 14 samples.** Is the light and the framing right? Look at the picture. Not at the code, not at the log.
4. **A sheet of all shots.** Does it still fit its neighbours? A change to a material changes seven shots.
5. **A crop at 100 % of a full HD frame.** Only here do wood, hair, granite and plastic show.
6. **Write down what is wrong, hardest first,** in `SITE-FILM.md`. Then go to 1.
7. **Never wait.** While machines render, write the next shot. Twenty machines render, this one is for trying.
8. Commit and push after each step that works. The session can end at any time, and only pushed work survives.

**Judge like a stranger.** Whoever built the shot sees what they meant. Ask three questions of the picture alone: What is this,
within one second? Photograph or render? What is the one thing that gives it away? Fix that one thing.

### Traps already paid for

| What happened | Why | So |
|---|---|---|
| Blender died at random, 5 of 6 runs | `normals_split_custom_set_from_vertices` crashes in 5.3.1 | Normals go into the attribute `custom_normal`, as in `shoot.py` |
| Shot was black for half its length | The camera stood inside the car | Look at t = 0, 0.5 and 1, not only at the middle |
| Gear cut aimed at the wrong place | Shot coordinates start at the middle of the car; the front axle is at x = -53.9 | Use `at()` and the named numbers |
| Pale rectangle on the floor | Wet floor mirrors the lamp itself | `car_only=True` on lamps meant for the car |
| Black disc on the halo | A new object was not in the group the lamps light | Put new parts of the car into `group("car")` |
| Beam never reached the car | The lintel stood in its way | Draw lamp, edge and target as a line and calculate |
| Way out was nearly black | Same: the roof of the box, and the camera began inside it | Lamps in front of the opening and below its top; camera further out; box ends behind the car |
| Door full of dots of light | Light leaked between panels | Light source in the gap itself, a sheet behind the panels |
| Gold looked like wood | Straight coarse brushing on the flat tail | Rings around the bore, as from a lathe |
| Scratches looked like hairs | Contour lines of noise are closed curves | Short straight scratches in three directions |
| "Enlarging loses nothing" | The test shrank a finished frame instead of rendering a small one | Test what will really be done |
| Fixes silently lost | A script replaced text that did not match and stopped halfway | Check every match first, then write all files at once |
| An automatic fix broke the maths | A linter's unsafe fix turned a sum of vectors into a longer list | Never apply unsafe fixes unseen |
| Film stopped at 10 s | The song is a loop of 10.98 s | `mix.py` repeats it |

## 6. What the three films teach

### The Watchmaker, NVIDIA. Fifteen seconds, 360 frames, 4K
Look at `ref/watch/assets/cover.jpg` at full size before touching a gear.

- **It is not dark.** The close-up is bright, and it lives from **colour against colour**: blued steel, ruby, violet screws and
  green cloth beside gold. Our gears are gold on brass on black, and that is why they look poorer.
- **Every metal is finished differently.** Turned, brushed, engraved, polished, blued. Two neighbours never share a finish.
  Even the two halves of a screw head are polished in a direction of their own (`_screw_heads` in `shot_s3.py`).
- **It is signed.** "15 RUBIS", "No 317", leaves engraved on the bridges. Words make it a real object with a maker.
- **The camera nearly stands still.** 139 mm, a turn of one degree and a few millimetres in five seconds. The watch moves.
- **Sharp nearly everywhere.** f/24 at that scale. One can read all of it. Blur is used on the table, not on the subject.
- **Light is a family of small strips.** 4 by 36 mm, 24 by 8, 4 by 21, each with one job and one bounce, most of them seen only
  as reflections. One moves with the swinging lamp, so highlights travel over still metal.
- **Things lie around it.** A spare ruby, a chain, screws: somebody was just here.

### Rally, NVIDIA. Forty seconds in one take
- **Nothing is new.** Tape on the tubes, hand-written labels, a strap, dust in the corners, one yellow mark on the wheel. The
  picture is grey, and a few small red and yellow things carry it.
- **Movement has causes.** The road shakes the wheels, the wheels the body, the body the camera. It is calculated once, 480
  times a second, and everything follows. That is why it feels heavy.
- **A small camera behaves like one.** Wide, everything sharp, exposure half a second late. Useful for shot 0.

### Escapement, Leon Lin. Forty-five seconds, 1,082 frames
- **Rhythm.** Details last 12 to 14 frames. The big moments last 48 to 72. The short ones make the long ones feel long.
- **Assembly on the beat.** Five groups land at frames 12, 24, 36, 48 and 60: chassis, wheels, body, wings, lights. Each hovers,
  darts home in 7 frames, goes 2.5 cm too far, comes back, rests. One small burst of sparks, 3 to 8 frames long.
- **The match cut** needs the same outline, place, speed and brightness. The picture is darkest at the cut, and only a bright
  ring at 95 % of the height is seen. His lamps sit around the tyre so that its edge glows.
- **Something dark and soft close to the lens** in almost every shot. It gives depth for nothing.
- **Warm against cold, always.** Copper light and blue-green dark. Two colours, no more.
- **Weakness to avoid:** fast shots are smeared until nothing can be read, and dark ones get muddy. We hold longer and read clearer.

### Their rules, with numbers
Taken from `ref/nanolize/nano-code2video/harness/kit/cards/`, where the reasons stand. Read `light.md`, `frame.md`, `real.md`,
`lens.md` in full.

**Picture**
- Say in five words what the shot is about. If you cannot, it has no subject yet.
- The subject wins two of three: brightest, most saturated, sharpest. Everything else at half its contrast.
- A third of the picture may be quiet, with texture but nothing to stop at.
- Three layers: something dark near the lens, the subject, a place behind it.
- One accent colour near the subject, one far away and half as strong.
- It must still read when the picture is 240 pixels wide.

**Light**
- One sentence for where the light comes from in each shot. Every lamp that does not serve it goes.
- Subject half to one stop above its surroundings. Fill two to three stops under the key at night. Nothing that must be read lies
  more than four stops under the key.
- Lamps of one kind differ: 300 K up and down, a third in strength. One in ten is dead.
- They keep black under a tenth of the picture. McQueen's dark shots are far blacker on purpose: use their number after the flash,
  not before it.

**Camera**
- A move has a start, a reason and an end. A shot cut out of a longer move has constant speed.
- 10 to 30 cm in five seconds is a move, on a car filmed as 5 m long. In a close-up it is a few centimetres.
- Never perfectly still: 0.0015 radians of slow, irregular drift is a heavy tripod, 0.004 a hand. Never a sine.
- Close shots f/8 to f/11. Real lenses: 24, 28, 35, 50, 85.

**Things**
- No two alike: 8 to 12 kinds of everything that repeats, each copy 5 to 15 % different, turned by 5 to 25 degrees, one in eight
  out of place.
- What is smaller than a pixel is wasted. What is 2 to 30 pixels large decides whether it looks real.
- Every edge broken: 0.3 to 1 mm on things for the hand, 2 to 5 mm on doors and frames.
- Roughness matters more than colour. One value over a whole surface is what plastic means. Let it vary by 0.1 to 0.2.
- No pure black below 0.02, no pure white above 0.85 in a material.
- Where things meet it is darker and dirtier. A thing without that floats.
- One story every two metres: mended, replaced, left behind, added later.

**What gives a render away** (their judges ask this, `judge/TELLS.md`): surface, wear, density, geometry, light, lens, motion. Name
the property, never the impression. Not "looks artificial" but "every box the same grey, no edge worn".

## 7. What to make better, by shot

New ideas from the study, on top of the plan. They change how, not what.

| Shot | Change |
|---|---|
| All dark shots | Put one soft dark shape close to the lens at an edge: a shelf corner, a tyre, a cable |
| All | One accent: a small red standby lamp somewhere in the garage, out of focus. Never near the crest |
| 0 Race flashes | `camlike.py` in the NVIDIA kit is a camera bolted to a car: 16 mm, bent lines, late exposure. Port the idea |
| 1 Lines | The two lamps differ a little; one flickers once, in the first five frames |
| 2 Name | Strip light 4 by 36 mm beside the long one, for one travelling spark on the letters' edges |
| 3 Wheel | Longest hold. Label, chalk mark or tape on the garage floor behind it. End at 110 % of the height |
| 4 Number | The band of light bends over the halo. Let it: that is the proof that the surface is real |
| 5 Nose | Two things lie on the floor out of focus: a wheel nut, a cloth. Somebody was just here |
| 6 Door | Black under a tenth is wrong here. Rim only: wing, shoulders, tyres. Mist moves over the door's edge |
| 8 Flash | Star in `finish.py`, on light above 1. Needs the frame saved as EXR, not only PNG |
| 10 Way out | Weight: the body dips 1 mm as it leaves the ramp and settles in 8 frames. Tyres leave wet marks |
| 11 Stadium | 8 to 12 kinds of people, copies on points (`density.md`, "Instance on Points"), never real copies |

**Film B, gears: rebuild `machine.py` with what the watch teaches**
- Colours: gold wheels, blued steel screws and springs, ruby bearings, one violet screw. Small, near the lens, saturated.
- Four finishes: turned, brushed, engraved, polished. Use NVIDIA's `wheel`, `jewel`, `bridge`, `burnish_wheel` from
  `region_heart.py` for the four or five wheels near the lens, ours or Leon's behind.
- Sign it: a bridge engraved **GARUDA No 26**. The five names, tiny, on the rims of five wheels. Nobody is told; someone will find it.
- Brighter than film A. Coming out of the dark stadium, this is the jewel box.
- Fewer cuts, slower camera, more that turns. Wheels that mesh must really mesh: teeth in gaps, speeds by tooth count.

**Film C, the run**
- Calculate the movement once: push, roll, pitch, wheel speed. Camera and car both follow from it (as in Rally).
- Lamps pass at the right rhythm for the speed. Their light on the gold tells the speed, not the blur.

## 8. State on 31 December 2026

| Shot | Code | Picture |
|---|---|---|
| 0 race flashes | none | none |
| 1 lines | `lines` | good |
| 2 gold edge | `spine` | good, name missing |
| 3 wheel | `wheel` | very good, must end closer |
| 4 from above | `above` | good, number missing |
| 5 nose | `face` | good, new |
| 6 door | `door` | weak: too grey |
| 7, 8 crest | `crest`, flash at t = 0.5 | crest very good, flash is only brighter |
| 9, 10 way out | `out`, `roll`, `crowd` | first draft, nearly black |
| 11 stadium | none | none |
| B: wheel to gear | `into`, `inside`, `machine.py` | the cut works; gears need the list above |
| gas hole | `hole` | put away for film C; its camera is aimed badly |

Times in `cut.py` are in beats (87.4 a minute). `mix.py` finds the drop by itself: the middle of the crest shot. If the crest's
length changes, check that the song still lands on the flash.

**Next, in this order:** 8 star, 9 and 10 way out, 6 door, 2 name, 4 number, 3 closer wheel, 11 stadium, 0 flashes, then one rough
film of everything with sound for Aditya.

### Our own pictures so far

| Picture | What it shows |
|---|---|
| ![](img/film-new-garage-and-light.webp) | **The newest look**, small and rough: workshop, light, gold. The gas hole in it is no longer used |
| ![](img/film-seven-shots-full-quality.webp) | The shots in final quality, before the workshop was built |
| ![](img/film-crest-full-hd.webp) | The crest at full size. Since then its outlines were made finer |
| ![](img/film-nose-and-door.webp) | The nose, and the door that is still too grey |
| ![](img/film-wheel-becomes-gear.webp) | Wheel, gear, and the first look through it |
| ![](img/film-size-test-128-enlarged-14.webp) | The size test: 128 samples, small and enlarged, full size with 14 samples |

A rough film with the song, still in the old order: `film-work/render/film-data/samples/`. Newer ones are in the runs of the render
repository, as the artifact `film`.

## 9. Working with Aditya

- Plain English, short, honest. Say what is bad before what is good. He writes Hindi and English mixed; answer in English.
- He does not want to choose technical things. Choose, say why in one sentence, go on.
- When something is agreed, `SITE-FILM.md` is changed in the same turn.
- Rough film early, always with sound. Mark clearly what is old and what is new in it.
- The team's song plays once on the whole site.
- McQueen: order, rhythm, camera ideas and the flash are the model. Stills in order:
  <https://animationscreencaps.com/cars-2006/>, first page. Our pictures are our own.
- Search for the newest tools before choosing one. Upscalers were searched on this date: the strong ones (SeedVR2, RelayVSR)
  invent detail and break engraved lines, so not for the crest. Intel's Open Image Denoise 3 cleans and enlarges in one step but
  runs on few graphics cards so far; final frames are planned for version 3.1 in mid 2027.

## 10. Reused code and its licences

Nothing of Leon's or NVIDIA's has been copied yet; `machine.py` uses Leon's idea of three matching rings and says so. As soon as a
line is copied: put their licence text into `apps/team/cinema/licenses/`, keep their copyright line in the file, and for NVIDIA's
Apache 2.0 also say that the file was changed.
