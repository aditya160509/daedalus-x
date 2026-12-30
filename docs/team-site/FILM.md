# The one second, film version

The plan for the next build. It keeps the story, the gold, the crest and the length, and replaces how every scene is lit, shot and moved. It wins over `PLAN.md` wherever they differ.

## Where it stands

**The story now: the logo is missing its wings.** The film opens on the crest without them and ends on the same frame, complete. Only then does the name appear.

| Scene | Built |
|---|---|
| Opening, told in time and cut on the beat of the team's track | Two cold lines of light along a shut door. Four details in the dark: the spine, the flank past a front wheel, straight down from above, the hole the gas comes out of. The door sinks and the car is a black shape. The light reaches the crest and it flares. Then outside: the car rolls out into a full arena and five lamps strike. About 29 seconds, with a Skip button; scrolling hurries it. Shots, camera curves and light are data in `src/film/keys.ts` (`LINES`, `DETAILS`, `DOOR`, `STRIKES`, `REST`); the set is `garage.ts`, `arena.ts` and `flare.ts` |
| The pin | Macro on the cartridge, the steel pin goes in, the gas takes the lens, cut to the side |
| Time stands still | A sheet of light through the car, then a flight between the hanging parts in front of the frozen gas, then the flat lay on white |
| The air | A ride along the car. Touching it shows the solved pressure on the gold (`tools/pressure.py`) |
| The run | Six shots, each shorter than the last, the car always in the middle. Camera shake from the car's speed. Black and silence at the line |
| The wings | The first frame again. The air becomes the wings, one beat puts the lamps out, the name appears |
| The team | One feather falls beside each person |
| Partners | The gloved hand puts the car down and lets go |

**Scroll.** The camera follows the page on a critically damped spring. Big moments run on slowly by themselves once someone has scrolled into them (`SELF` in `src/main.ts`); any input takes over at once. Off for reduced motion.

**Sound.** The visitor chooses with or without before the film starts, because browsers stay quiet until then. In the opening the track is heard through the closed door and the door lets it out; it is never filtered below what a phone speaker can play. While it plays, the music is the clock of the picture, so cuts stay on the beat on slow computers too. There is no running clock any more. `ember` (one low note) and `wings` (the melody, in major) are written in `tools/score.py`. The run plays the team's own track, `run`: their remix without its sampled drums, with new ones from `tools/beat.py`. It starts on the launch and is cut dead at the line. Nobody has judged them by ear yet.

**Checks.** `?t=2.3` holds the opening at a second, `?lit` skips it, `?keep` holds full quality and stops the self-moving scroll.

Not built: per-pixel motion blur (the shutter is worked out for lamps and floor instead), and any test on real phones by us.

## The rule that makes it film

Every frame has one light with a reason, one lens with a focus distance, and one thing that moves. Everything is a pure function of the clock, so scrolling back plays it backwards.

## The scenes

| Clock | Scene | What is new |
|---|---|---|
| 0.000 | **First light** | The X-ray blob goes. The screen is black. One long lamp hangs over the car and the pointer or finger moves it: its reflection slides along the gold, and the letters behind catch the same light. Nobody touching it: the lamp makes one slow pass by itself. The car no longer hides the letters |
| to 0.105 | **The pin** | Macro on the cartridge, shallow focus. The pin goes in, a beat of silence, then cold gas with real volume fills the lens, lit from behind |
| 0.105, frozen | **Bullet time** | The gas hangs still. The camera flies through it while 23 parts come apart, and focus is pulled from part to part. A thin sheet of light passes through the body and shows the inside, which is where the X-ray lives now. It ends in the flat lay |
| to 0.42 | **The air** | Fine smoke carried by the full solved air, 2.76 million cells, instead of thin lines. It fades in from nothing, rolls off the wheels and curls behind the car. A hand parts it. Where the hand is near the body, the real pressure shows on the gold |
| to 1.07 | **The run** | Cut like a race film: a lens beside the front wheel, a very wide one at the nose, one low chase. Low lamps pass overhead one after another. True motion blur, the car mirrored in the floor. At the finish it cuts a beam of light and the sound stops |
| after | **The wings** | Feathers with thickness and polished edges. The air gathers, the wings open once, one beat pushes the smoke off the floor, and they hold as the crest |

After the film: STEM Racing, the start lights, the team with one line on what each person made, the expected time, sponsors.

## The engine

| Now | Next | Taken from |
|---|---|---|
| Exact flat colours, no film response | Light in real ratios, then exposure and a film curve, set per shot | athenaion `core/pipeline.js`, open-water `fx/post.js` |
| Jagged edges hidden by 4 samples | Temporal anti-aliasing | three.js `TRAANode` |
| No blur of movement | Per-pixel motion blur from true velocity | three.js `MotionBlur`; method from afterglow `core/accum.js` |
| Everything sharp | A real lens: millimetres, aperture, focus distance | afterglow `core/lens.js`, `three-cinematic-dof` (MIT) |
| Flat ground shadow | Dark floor that mirrors the car | three.js `SSRNode` or a second camera, whichever is cheaper |
| Camera path of key poses | A shot list as data: lens, focus, move and reason per shot | afterglow `camera/shots.js` |
| 160 lines of air | About 100 000 points on paths solved beforehand, so they can be scrubbed | our `garuda_10mm_settled` |
| Round sprites of gas | Volume baked in Blender, lit in the browser | light model from this-house-doesnt-exist `fx/vapor.js` |
| Sparks | Not used: a cold gas has none | |

Phones get the same story with fewer points, no reflection pass and a cheaper blur. WebGL2 stays the base, WebGPU is used where it proves better.

Sound is rebuilt with it: room tone, the pin, one deep hit, air that follows the hand, the lamps passing, then silence at the line.

## What the search found

- F1: The Movie. Cars felt fastest under lamps only 6 m high, because the light flickers over them; outside shots felt fast and inside shots felt like a taxi, so they went wide and close. [American Cinematographer](https://theasc.com/article/f1-the-movie-cinematography/)
- The liquid X-ray reveal became a public tutorial in March 2026, so it no longer looks new. [Codrops](https://tympanus.net/codrops/2026/03/23/building-a-dual-scene-fluid-x-ray-reveal-effect-in-three-js/)
- Monet 100, Site of the Day on 6 December 2026: one idea behind every effect, light baked in Blender so phones can show it, a separate lighter path for phones. [Making of](https://egor.digital/blog/how-i-built-monet-100)
- Live wind tunnels in the browser exist now, so the air alone is not special. Ours being solved around our own car, and becoming our crest, is.

## Order of work

1. The engine and **First light**. Stop and judge it. If the first frame is not film, nothing after it matters.
2. The run.
3. The air and the wings, which share one system.
4. The pin and bullet time.
5. Sound, phones, speed.

Done means: 60 frames a second on a laptop and 30 or more on a mid-range phone, measured on real devices; every scene has survived a harsh comparison with a still from a real film.

## Open

- The logo's own lettering as a vector file. The large letters on the site are drawn by us and do not match it.
- One line per person: what they made.
