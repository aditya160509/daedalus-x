# The entrance film: the plan

Written on 31 December 2026, before any of it is built. `FILM.md` describes the live site as it is today.
This is the plan for replacing the first 18 seconds with a film rendered offline.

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

Starting values. Everything is judged on a picture, at 100 %.

| Material | Recipe |
|---|---|
| Gold | Metal 1, colour (1.0, 0.56, 0.17), roughness 0.12 to 0.28 driven by a large soft noise. Polishing lines along the body, stretched about 25 to 1. A thin lacquer on top with its own smoother normal. Edges a little brighter, hollows a little darker |
| Marks on the gold | One or two fingerprints and faint wipe arcs, in **roughness only**. They show when the light passes and vanish after |
| Rubber | Colour 0.02 to 0.03, never pure black. Roughness 0.55 to 0.8. Fine grain, a little sheen for dust |
| Halo | Colour 0.02, roughness 0.3 to 0.45, faint grain |
| Bare metal | Metal 1, roughness 0.2 to 0.35, turned rings with anisotropy |
| Floor | Near-black concrete. Roughness 0.05 where wet and 0.5 where dry, with real water edges, not one even mirror |
| Dust | Only on faces that look up, thin, and wiped off where a hand would go |

Rule of three: every surface has a large variation, a medium one and a fine one. If one is missing it looks like plastic.

## 7. Light

1. One key per shot, and one sentence saying what causes it. A second light only if the outline is lost.
2. Lamps are long, soft strips. On polished metal the lamp's reflection **is** the picture, so move the reflection, not the brightness.
3. On gold use almost neutral light (measured on the live site: blue light turns gold green). Put the cold colour in the mist, the floor and the edges.
4. The subject is half a stop to one stop above everything else. Shadows we should be able to read stay within 4 stops of the key.
5. Real black is allowed here, unlike in daylight films, but something always lives in it: an edge, a glint, dust.
6. Blender's motion blur ignores moving lamps. Fast light must be rendered in sub-frames or stay slow.

## 8. Camera

- Real lenses and a real sensor (36 mm). One lens per shot. No zoom to fake a move.
- Curves with weight: slow start, never a dead stop, never a plain sine. Tiny irregular movement from seeded noise.
- Focus is a decision. It may move once in a shot, to the thing the light has just found.
- Shutter 180 degrees. Blur comes from real movement only.
- Grain, halation and lens softness are added **after** rendering, once, the same for all shots.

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
| Samples | Start at 128 with a noise threshold, then lower the threshold until **playback** is clean | A clean still can still crawl |
| Denoiser | OpenImageDenoise, high, with albedo and normal guides, accurate prefilter | It is not stable over time, so it needs clean input |
| Seed | Animated | A fixed one looks like a dirty lens |
| Fireflies | Clamp indirect light at 10, direct off | Clamping direct light kills the glints |
| Bounces | 6 total, 4 glossy, caustics off | Enough for gold on a wet floor |
| Files | 16 bit OpenEXR with the noisy picture and guides kept | Grade and denoise again without rendering again |
| Colour | AgX | Keeps hot gold from turning flat yellow |

**Time.** The plain test scaled to this size and these samples is about 2.5 minutes a frame. With detail and mist,
expect 4 to 6. That makes 29 to 44 hours of work, or **1.5 to 2.5 hours on GitHub's 20 free machines**. An estimate
until one frame of each shot has been timed.

**Machines, in order of preference.**
1. GitHub Actions, free on this public repository: 20 jobs at once, 4 cores each, 6 hours a job at most. Jobs were still stuck in the queue when this was written, so prove it with one job first. Keep it to one or two full renders. Artifact storage is 500 MB, so jobs hand over finished frames in small parts.
2. Aditya's own Mac, if it has an Apple chip: Blender uses its graphics part.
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
| Copy Pixar's shots or the MF DOOM recording | We take the idea and the energy. Shots, set and drums are our own |

## 14. The order, with gates

Nothing moves on until its gate is passed. If a gate fails twice, stop and talk.

1. **The car for close-ups** (section 5). *Gate:* a grey render with striped reflections shows no dents.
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

- Is the car's design final?
- Is Aditya's Mac an Apple chip (M1 or newer)?
- Aditya's suggestion for the entrance, mentioned but not yet told.
- Where the melody of the track first came from.
- Whether GitHub's machines run again.

## Sources

- [Animating worlds](https://openai.com/index/animating-worlds/) (OpenAI), with frames from [Sulat's report](https://news.sulat.com/2026/12/24/gpt-ada-animation/)
- [Rally comparison](https://nanolize.github.io/nanolize-rally/) and [nano-code2video's rules](https://github.com/NVlabs/nanolize/tree/main/nano-code2video) (NVIDIA, Apache 2.0). Cost figures as reported by [KOCPC](https://en.kocpc.com.tw/archives/29924)
- [A film over several sessions](https://github.com/digitalsamba/agent-video-toolkit/blob/main/docs/blender/film-over-sessions.md) (Digital Samba)
- [Automotive rendering in Blender](https://geturna.com/en/guides/automotive-rendering-blender), [the craft of automotive CGI](https://xix3d.com/blog/photoreal-cgi-craft)
- [Denoising without flicker](https://fxrender.com/blog/blender-denoise-animation-flicker)
- [GitHub Actions limits](https://docs.github.com/en/actions/reference/limits), [Sunfield prices](https://sunfield.dev/pricing), [Bloodshot](https://github.com/anomalyco/bloodshot)
- *Cars* (2006), the trailer scene, studied from stills only
