# The entrance film: the plan

Written on 31 December 2026, before any of it is built. `FILM.md` describes the live site as it is today.
This is the plan for replacing the first 18 seconds with a film rendered offline.

> What happens on the whole page, and how the song is used, is now in [`SITE-FILM.md`](SITE-FILM.md).

**Settled with Aditya:** the car's design is final, the direction is McQueen's entrance, and his Mac has an M4.

**The bar.** OpenAI's rally car and "Animating worlds", and NVIDIA's "The Watchmaker". A still of ours is
finished when it can lie next to a frame of those and not be the obvious weaker one.

## 1. Decisions

| Question | Answer | Why |
|---|---|---|
| Engine | **Blender 5.3.1, Cycles** | See the race below. OpenAI's rally car and NVIDIA's copy of it were both made in Blender. |
| Not Bloodshot | Backup only | Equal speed, but its good denoiser runs on Macs only, so our frames came out grainy. It is version 0.1. |
| What is film | Beats 0 to 26.5 (18.2 s, 437 frames at 24 a second) | The dark part. It never changes with the visitor, so it can be a film. |
| What stays live | The arena, the roll-out, everything after | It reacts to scrolling, screen shape and sound. |
| Where they meet | The black cut at beat 26.5 | Nobody can see a seam in black. |
| Fallback | Today's live entrance | It works, and it is what slow connections and reduced motion get. |

**The race.** Same car, camera and lamps, 1100 x 500, 32 samples, on 4 processor cores without a graphics card:

| | Time | Picture |
|---|---|---|
| Blender, plain materials | 10.5 s | Clean edges, true black |
| Bloodshot | 11 to 12 s | Grain on every blurred edge |
| Blender, with surface detail | 29.6 s | An earlier test. This is why Blender first looked slower. |

## 2. What the references teach

Studied frame by frame: the rally car (OpenAI and NVIDIA versions), the red scarf, The Carry, the ice city,
the station, The Watchmaker. OpenAI's own page and X blocked our browser, so these came from published copies.

1. **Most of the frame is dark and quiet.** In the rally car about half the picture is nearly black. The eye has one place to go.
2. **Small true things sell it.** Stitching on a glove, a scuffed cuff, a screw, a label, drops on glass. None is important. Together they are.
3. **Nothing is one material.** The watch's brass is polished on edges, brushed on faces, stained near screws, engraved, and dusty.
4. **Light has a cause.** You can always say where it comes from.
5. **The camera has weight.** It is mounted to something, it is a little late, and its focus is chosen.
6. **Colour is rationed.** One warm or red thing in a grey-blue world.
7. **They are not perfect.** At full size the rally frames are soft and smeared in the dark. Our close-ups can be sharper than that.

**What it cost others.** NVIDIA published its figures for the 40 second rally film: 515 agent sessions, about
$4,500 in model fees, 33 hours, and 342 seconds a frame on an H100 at 4K. Reviewers saw 126 frames of its six
early films and took none for a photograph at first glance. Our film is far smaller: one hard object, dark, no
people, no forest, a finished model. That is the reason to believe we can reach the bar, and not a reason to rush.

### Read in the source code

**"The Watchmaker" (NVIDIA).** The nearest thing to our film that exists: warm metal, close up, in the dark.

- It has more than 30 separate metals. No two neighbouring parts share one. Edges are their own, brighter metal.
- Every metal has two noises, a large stain and a fine brushed line. Both drive **colour, roughness and relief together**.
- Over that lies one painted wear map with three channels: dirt (dark, rough), grease (shiny), scratches (bright, sunk in). It holds eight half-wiped fingerprints and about 1,500 scratches, most of them near edges and screws.
- Its close-up uses a 139 mm lens at f/24, not a wide-open one. The camera travels 9 mm in five seconds, at constant speed, turning by one degree.
- It is lit by some thirty small lamps. The ones that matter are slivers a few millimetres wide, seen only as reflections (they do not light matte things at all).
- Their blind votes: grain and a trace of red halation beat the clean render 8 to 0 for "more like a photograph". Softening the picture lost.

**"Escapement" (Leon Lin).** A car film made by an agent like ours in Blender, on a laptop. Its work logs list what went wrong:

| What they saw | The cause | What we do |
|---|---|---|
| Milky, grey, no blacks | Fog at 0.03 everywhere | Fog in small pools only, 0.002 to 0.004 elsewhere |
| "Too crazy bright", by the client, three times | Lamp strength 20 to 100 | Lamps you can see: strength 2 to 8, with a gradient, never a solid white bar |
| Paint looked like chrome | One colour, too smooth | Layered metal (section 6) |
| Seams sparkled white | You could see the bright room through the gap | A matte black inner shell behind every part line |
| A comb pattern on every face | Zero-size faces in the mesh | Clean the mesh and check normals before any material |
| Weave and moire on brushed metal | Two scratch directions crossing at a right angle, lines finer than a pixel | One main direction, and nothing finer than 2 pixels |
| Close-up was mush | f/2 at real scale | f/8 and up, checked on the picture |
| Dust looked like snow | Thousands of glowing specks | Few, dull, clumped, only visible where light falls |
| Lamps showed as cards in the wet floor | A mirror floor reflects hidden lamps | Link such lamps to the car only; ripple in the water |
| Frames appeared in a strange folder | Blender reads relative paths from the drive | Absolute paths only |

## 3. The one idea

> A cold light looks for something in the dark, finds gold, and the gold answers.

Every shot is that sentence. If a lamp, a move or a detail does not serve it, it goes.

**Scale.** The car is 20 cm long and must look enormous until the arena. So lens, blur, mist and lamps are set as
for a car of about five metres. Too much blur is what makes things look like toys, so stop down further than feels natural.

## 4. The shots

One beat is 60 / 87.4 = 0.6865 s, or 16.48 frames. Cuts go on the nearest frame (at most 21 ms off the beat).
The camera is always moving already when we cut to it, and still moving when we leave.

| # | Beats | What we see | Lens and move | Light | The small true things |
|---|---|---|---|---|---|
| 1 | 0.6 to 4.5 | Black. Two cold lines of light draw themselves down the edges of a shut door | 35 mm, slow push in | Only the gaps of the door | Dust in the light, a scratched floor, a worn door edge |
| 2 | 4.5 to 8.5 | The spine: only the top edge of the car | 85 mm, slides with the light | One long strip from behind, moving | Fine polishing lines, one fingerprint, a part line |
| 3 | 8.5 to 12.5 | Past a front wheel as tall as a house, along the flank | 28 mm, a hand above the floor | Strip travels ahead of the camera | Rubber grain, raised lettering, dust in the tread, the hub's screw |
| 4 | 12.5 to 16.5 | Straight down, nose to tail | 50 mm, level glide | The band of light crosses from side to side | Halo grain, screw heads, a trace of dust where nobody wipes |
| 5 | 16.5 to 18.5 | The hole the gas comes out of | 100 mm macro, 2 cm of travel | A crescent on the rim | Machining rings, a scorched lip, cold breath of mist |
| 6 | 18.5 to 22.5 | From behind: the door sinks, light and mist spill over the top, the car is a black shape | 50 mm, low, rising a little | One big cold source, seen through mist | Mist that really flows over the car, wet floor, water drops on the wing |
| 7 | 22.5 to 26.5 | Light runs down the flank, reaches the crest at 24.5, and it flares | 85 mm, drifts in | Small hard source | The crest is engraved, with real depth, and catches on its edges first |
| | 26.5 | Black. The live arena begins | | | |

Shot 7 is the best shot, so it gets the most time. Shot 2 is made first, because it proves the gold.

## 5. The car: what the model needs before any beauty

The web model is light on purpose. Close up it is too plain. The film gets its own version, made from the CAD.

- [ ] Start from the CAD mesh, not `car.glb`. Check it with a striped reflection: a wobble in the stripe is a dent in the picture.
- [ ] Bevel every edge, 0.1 to 0.3 mm at real size. No edge in the world is perfectly sharp.
- [ ] Part lines where nose, body and wing meet. Screws where the real car has them, and nowhere else.
- [ ] Tyres: a rounded shoulder, a fine moulding seam, raised GARUDA lettering. No thin flat discs.
- [ ] Halo: a slight cast grain and softer edges.
- [ ] Crest: cut into the body with real depth (0.2 mm), not a sticker.
- [ ] Cartridge hole: machining rings and a real rim.

**To agree with Aditya:** the lettering, scratches and dust are invented for the film. The shape and the parts are not.

## 6. Materials

**Tested, not guessed.** Shot 2 on our real car, 960 wide. Above: one plain gold. Below: the recipe.

![Plain gold above, layered gold below](img/gold-plain-and-layered.webp)

### The gold, layer by layer

One stage unit is 100 mm of the real car. Noise is read from the position in space, so lines run on across a part line.

| Layer | How | Values that worked |
|---|---|---|
| 1. Two golds | Mix by 60 % large stain and 40 % brushed line | (0.80, 0.40, 0.105) to (1.0, 0.62, 0.22) |
| 2. Polishing lines | Noise stretched 33 to 1 along the car | Scale 150 across; relief 0.16 at 0.0010 |
| 3. Finer lines on top | Stretched 20 to 1 | Scale 420; relief 0.10 at 0.0006 |
| 4. Roughness | 45 % lines and 55 % medium noise | 0.125 to 0.30, never one number |
| 5. Hands | Soft smeared patches, roughness only | Plus 0.10 |
| 6. Hairline scratches | Thin contour lines of a stretched noise, only inside patches | Relief 0.35, sunk in, a little smoother than the rest |
| 7. Direction | Anisotropy | 0.35 |
| 8. Lacquer | A separate thin coat | Weight 0.25, roughness 0.09 |
| 9. Edges | Real bevels in the mesh; on them a lighter, smoother gold | (0.99, 0.74, 0.38), roughness 0.17 |

It cost 18 s against 11 s for the plain gold. Still to add: the painted wear map (one fingerprint, dirt along part
lines), and real bevels in place of the shader trick, which costs 11 to 28 % more time against 5 %.

**What the test also showed.** The hottest line is nearly white: lower the lamp or spread it, so gold stays gold even
at its brightest. And too much of the frame is empty black: it needs a breath of haze and a dim edge behind the car.

### The rest

| Material | Recipe |
|---|---|
| Rubber | Colour 0.02 to 0.03, never pure black. Roughness 0.55 to 0.8. Fine grain, a little sheen for dust |
| Halo | Colour 0.02, roughness 0.3 to 0.45, faint grain |
| Bare metal | Metal 1, roughness 0.2 to 0.35, turned rings with anisotropy |
| Floor | Near-black concrete. Roughness 0.05 where wet and 0.5 where dry, with real water edges, not one even mirror |
| Dust | Only on faces that look up, thin, and wiped off where a hand would go |

### Down to the pixel

In a 1920 wide frame one pixel covers `distance x 0.01875 / lens`. That decides how fine a detail may be: **2 to 30
pixels is seen. Under 2 it crawls and flickers. Over 30 it is a shape, so it must be modelled.**

| Shot | Lens | About one pixel on the real car | Visible detail | So we model |
|---|---|---|---|---|
| 2 The spine | 85 mm | 0.03 mm | 0.06 to 1 mm | Part line, bevels |
| 3 The wheel | 28 mm | 0.03 mm | 0.07 to 1 mm | Lettering, seam, hub screw |
| 4 From above | 50 mm | 0.06 mm | 0.1 to 1.7 mm | Screws, halo edges |
| 5 The gas hole | 100 mm | 0.02 mm | 0.04 to 0.6 mm | Machining rings, rim, soot |
| 6 The door | 50 mm | 0.1 mm | 0.2 to 3 mm | Drops, wing edges |
| 7 The crest | 85 mm | 0.02 mm | 0.05 to 0.7 mm | The whole engraving, with tool marks in it |

Noise scales are set from this table for each shot, and faded out where the car turns away or is far off.

Rule of three: every surface has a large variation, a medium one and a fine one. If one is missing it looks like plastic.

## 7. Light

1. One key per shot, and one sentence saying what causes it. A second light only if the outline is lost.
2. Lamps are long, soft strips. On polished metal the lamp's reflection **is** the picture, so move the reflection, not the brightness.
3. On gold use almost neutral light (measured on the live site: blue light turns gold green). Put the cold colour in the mist, the floor and the edges.
4. The subject is half a stop to one stop above everything else. Shadows we should be able to read stay within 4 stops of the key.
5. Real black is allowed here, unlike in daylight films, but something always lives in it: an edge, a glint, dust.
6. Build each highlight from two or three lamps: one long soft strip for the shape, one sliver a few centimetres wide for the glint, one dim cold edge from behind.
7. Give strips a gradient, brightest in the middle and dying at the ends. An even white bar is the mark of a game.
8. Lamps that only make a reflection are switched off for matte surfaces, and bounce once. Cleaner and faster.
9. Dark cards on the far side cut black shapes into the metal. On polished things the dark reflections matter as much as the bright.
10. Blender's motion blur ignores moving lamps. Fast light must be rendered in sub-frames or stay slow.

## 8. Camera

- Real lenses and a real sensor (36 mm). One lens per shot. No zoom to fake a move.
- Almost constant speed. We join a move that has already begun and leave before it ends; a move that starts and stops inside a shot looks like a demonstration. Tiny irregular drift from seeded noise, about 2 to 5 pixels.
- Small moves. In a close-up a few centimetres of travel is plenty.
- f/8 to f/16 in the close shots. Less blur, more detail, and the car stays big.
- Focus is a decision. It may move once in a shot, to the thing the light has just found.
- Shutter 180 degrees. Blur comes from real movement only.
- Grain 5 % of a pixel's own brightness, a trace of red halation, very slight colour fringes in the corners. No softening. Bloom at most 0.12.
- All of that is added **after** rendering, once, the same for every shot.

## 9. Air and water

- Mist in shot 6 is a real baked simulation: it rises over the door and flows around the car. A drifting noise texture gives itself away.
- Everything else gets a very thin still haze, just enough to see a beam. Halve it whenever in doubt.
- Bake every simulation to disk first. Machines render frames out of order, so every frame must depend on its number alone.
- Drops on the wing in several sizes, a few merged, none on a grid.

## 10. Sound

The team's track stays the clock. New on top, all our own or CC0: a low room tone, metal ticking as it cools, the
door's weight, mist, and one clean ring exactly on the crest at beat 24.5. The film file itself is silent; the
page plays the sound, as it does now, so the change to the live part cannot be heard.

## 11. Render settings

| Setting | Value | Reason |
|---|---|---|
| Size | 1920 x 1080 frames, 24 a second | The page's black bars crop it. The spare height is for other screen shapes |
| Samples | Noise threshold 0.03, at least 32 samples, at most 1024 | The setting of the watch film. Lower it if **playback** crawls: a clean still proves nothing |
| Denoiser | OpenImageDenoise, high, with albedo and normal guides, accurate prefilter | It is not stable over time, so it needs clean input |
| Seed | Animated | A fixed one looks like a dirty lens |
| Fireflies | Clamp indirect light at 5, direct at 36 | Clamping direct light low kills the glints |
| Bounces | 8 total, 4 glossy, caustics off, light tree on | Close shots need the extra glossy ones |
| Mist | Only in shots 1 and 6 | It costs 1.9 to 2.5 times the render time |
| Shutter | Half a frame; shorter where the crest must stay crisp | |
| Files | 16 bit OpenEXR with the noisy picture and guides kept | Grade and denoise again without rendering again |
| Colour | AgX | Keeps hot gold from turning flat yellow |

**Time.** The plain test scaled to this size and these samples is about 2.5 minutes a frame. With detail and mist,
expect 4 to 6. That makes 29 to 44 hours of work, or **1.5 to 2.5 hours on GitHub's 20 free machines**. An estimate
until one frame of each shot has been timed.

**Machines, in order of preference.**
1. GitHub Actions, free on this public repository: 20 jobs at once, 4 cores each, 6 hours a job at most. Jobs were still stuck in the queue when this was written, so prove it with one job first. Keep it to one or two full renders. Artifact storage is 500 MB, so jobs hand over finished frames in small parts.
2. Aditya's M4 Mac. Blender uses its graphics part, and the M4 has ray tracing built in (switch on Metal, then MetalRT, and compare). It may well beat one GitHub machine many times over, so **time one frame there before the full render**. Best use: tests and stills during the day, a whole shot overnight.
3. Sunfield, rented: $1 free, then $1.08 an hour, with a hard spending limit.

## 12. Into the page

- Encode AV1, then HEVC for Safari, then H.264. Aim for 6 MB or less. Muted and inline, with a designed first frame.
- Dark gradients band easily: keep the grain and use 10 bit where the browser can.
- The live 3D loads and warms up behind the film. If it is not ready at beat 26.5, hold the black, never a frozen frame.
- The music is the clock. If the film drifts more than one frame, nudge its speed. Do not jump.
- **Phones.** A wide film loses its sides on a tall screen. Check every still in a tall crop before approving it. Shots 1, 4 and 6 will probably need their own tall render.
- Slow connection, data saver or reduced motion: today's live entrance or a still.
- Flashes: the crest is one flash with a slow fade. Never more than two in a second.

## 13. What not to do

| Do not | Because |
|---|---|
| Add detail with lots of blur and glow | It hides the model for one second and looks like a game for the rest |
| Use one roughness for a whole part | The strongest sign of computer graphics there is |
| Put scratches everywhere | Real wear has a cause: hands, tools, dust falling down |
| Leave edges sharp | They catch no light and read as plastic |
| Use blue light on gold | It turns green |
| Light the whole car | McQueen's shots show slices. Ours showed half the car the first time |
| Judge from a small picture | Check at 100 %, and in motion |
| Trust a good still | Flicker, crawling noise and bad pace only show in playback |
| Start the full render to "see how it looks" | Hours lost. Render every 64th frame first, then fill in |
| Render from an old scene file | It fails silently. Write the scene's checksum beside the frames |
| Let the maker be the only judge | Whoever wrote the shot sees what they meant, not what is there |
| Change engine, look and shot together | One change at a time, or nobody knows what helped |
| Use fine lines thinner than 2 pixels | They shimmer in motion, whatever the still looks like |
| Leave gaps open behind part lines | Light leaks through and the seam sparkles |
| Let a highlight go white over an area | Only a pinpoint may clip. Gold must stay gold |
| Trust a lamp you cannot explain | It shows up in the wet floor |
| Fix brightness in the grade | Fix the lamp. A grade cannot bring back a white patch |
| Copy Pixar's shots or the MF DOOM recording | We take the idea and the energy. Shots, set and drums are our own |

### Numbers every still must pass

| Measure | Limit |
|---|---|
| Clipped pixels | at most 0.5 % |
| Near-white area | at most 2 % |
| Darkest 5 % of the frame | below 0.08 brightness (no milk) |
| Brightest part of the gold | still clearly yellow: red above blue by at least a quarter |
| Difference between neighbouring frames in still areas | not visible at four times brightness |
| 100 % crops | three per still: the hero, an edge, a dark corner. All three hold |

Numbers can only say no. The eye says yes.

## 14. The order, with gates

Nothing moves on until its gate is passed. If a gate fails twice, stop and talk.

1. **The car for close-ups** (section 5): clean mesh, inner shell, real bevels, part lines, tyres, crest. *Gate:* a grey render with striped reflections shows no dents, combs or leaks.
2. **Hero still: shot 2.** *Gate:* next to The Watchmaker, at 100 %, it holds. Aditya says yes.
3. **Two seconds of shot 2, moving, with the track.** *Gate:* no flicker, no crawling, the light feels heavy.
4. **Stills of the other six shots**, wide and tall, on one sheet. *Gate:* someone who has not read this plan can say what happens in each. Aditya approves all seven.
5. **Rough film**, small and grainy, with sound. *Gate:* the pace is right. Last cheap moment to change anything.
6. **One finished frame per shot, timed.** *Gate:* the total fits the machines. GitHub proven with one job.
7. **Full render**, every 64th frame first, then 16th, 4th, all.
8. **Finish:** grade, grain, sound, encode. *Gate:* played on a laptop and on a phone.
9. **Onto the page** with the hidden switch, tested on a slow connection, with sound off, and with reduced motion.

**Changing something later:** one shot is about 10 to 20 minutes on 20 machines. Colour or sound needs no render. A
change to the car's shape or gold means the whole film again, so the car is locked at gate 2.

## 15. Still open

- How fast the M4 renders one of our frames.
- Whether the invented details (screws, lettering on the tyres, scratches) are welcome.
- Where the melody of the track first came from.
- Whether GitHub's machines run again.

## Sources

- [Animating worlds](https://openai.com/index/animating-worlds/) (OpenAI), with frames from [Sulat's report](https://news.sulat.com/2026/12/24/gpt-ada-animation/)
- [Rally comparison](https://nanolize.github.io/nanolize-rally/) and [nano-code2video's rules](https://github.com/NVlabs/nanolize/tree/main/nano-code2video) (NVIDIA, Apache 2.0). Cost figures as reported by [KOCPC](https://en.kocpc.com.tw/archives/29924)
- [The Watchmaker, source](https://github.com/NVlabs/nanolize/tree/code2video-watchmaker) (NVIDIA, Apache 2.0) and [Escapement](https://github.com/Leonxlnx/escapement) (Leon Lin, MIT). We learned from their numbers and logs; the code and the shots are our own
- [A film over several sessions](https://github.com/digitalsamba/agent-video-toolkit/blob/main/docs/blender/film-over-sessions.md) (Digital Samba)
- [Automotive rendering in Blender](https://geturna.com/en/guides/automotive-rendering-blender), [the craft of automotive CGI](https://xix3d.com/blog/photoreal-cgi-craft)
- [Denoising without flicker](https://fxrender.com/blog/blender-denoise-animation-flicker)
- [GitHub Actions limits](https://docs.github.com/en/actions/reference/limits), [Sunfield prices](https://sunfield.dev/pricing), [Bloodshot](https://github.com/anomalyco/bloodshot)
- *Cars* (2006), the trailer scene, studied from stills only
