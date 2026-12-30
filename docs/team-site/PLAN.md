# Garuda team site: the final plan

Status: **version 3, tools and motion locked. First stills made, website not started.**

Branch: all work stays on the working branch. `main` feeds the live engineering site, so the team site only goes there when it is approved.

 New links go in the logbook at the end.

> 23 parts. Under one second. **Then a hand picks it up.**

One small car, treated like the most serious machine on earth. One canvas, one camera, one unbroken shot from the first frame to the last. The car is our CAD, the air is our CFD, the run is our simulation.

## Where it stands: one second

**The next version is planned in [FILM.md](FILM.md), which wins over this file.**

This replaces every colour, font and scene choice further down that differs from it.

**The idea.** The page lasts as long as the race. Scrolling moves the clock, not a page. Black is time running, white is time standing still. The team's crest is a race car with wings, so at the finish the solved air lets go of the real car and lies down as those wings.

| Clock | Scene |
|---|---|
| 0.000 | The car, with the X-ray under the pointer |
| to 0.105 | The cartridge opens |
| 0.105, frozen | The car comes apart and is laid out, 23 parts |
| to 0.42 | The air, which bends round the pointer |
| to 1.05 | The run |
| after | The air becomes the wings |

Then: what STEM Racing is, the start lights (your reaction against the car's distance), team, the expected time, sponsor try-on.

**Look.** Gold metal car, black and white floors, Mona Sans in two weights, a drawn wordmark, the team's own crest redrawn.

**The time is calibrated** in `apps/team/tools/race.py` on seven real cars and 55 runs (PiSim data, CC BY 4.0): 1.07 s, 90 % range 0.99 to 1.14 s. The cartridge's total push is refitted for each push length (0.1 to 0.3 s), each size of extra drag while the gas jet flows (0 to 67 %) and each scale on the real cars' listed drag (0.5 to 1). Our drag is our own air simulation with a 5 % spread, and our wheel inertia comes from CAD, with the wheels assumed to be printed nylon. The fit misses the seven cars' mean times by 31 to 47 ms (root mean square), so this is a simulated estimate, not a measurement. The platform's own default (0.995 s) starts from a 55 g car and 1.40 N s of push, while a legal car with a full cartridge weighs about 80 g and the fitted push is 1.7 to 2.6 N s.

Open: speed on real devices, sound checked by a person, measured thrust, mass and rolling, the platform's default inputs, the hand video, sponsors, contact address, supporters signing feathers.

## 1. The film, end to end

No scene ends with a cut. The last thing you see in one is the first thing you need in the next.

| # | Scene | What happens | Camera and light | How it hands over |
|---|---|---|---|---|
| 0 | Ignition | One line draws the side profile as the files load | Flat side view, no light yet | The line swells into a strip light and rolls along the bodywork |
| 1 | X-ray | The painted car in front of giant GARUDA lettering. The cursor melts the paint and shows what is inside | 70 mm lens, low three-quarter view, one long softbox above | The melted area spreads until only the bare block shape is left |
| 2 | Carve | A glowing cut crosses the block. Behind it, the finished car. Chips fly | Tracking shot locked to the cut, hard light from the side | The last chip leaves the frame and the camera follows it round to the nose |
| 3 | Take-apart | 23 parts drift out along their real assembly directions. Five stops: nose, wheels and bearings, halo, ballast, rear wing | 85 mm macro, shallow focus, rim light on every edge | At the widest point everything stops for one breath |
| 4 | Snap | Every part returns in one beat. The panels meet and the light flashes along the seams | Quick push in, tiny shake | The shock of the snap becomes the first gust of air |
| 5 | Wind | Smoke from the solved airflow splits over the nose and curls off the rear wing | Dark tunnel, light from behind so the smoke glows. Drag to turn | The smoke stretches into speed lines |
| 6 | Launch | Hold to charge, release. 20 m of track. The clock stops at 0.995 s, marked predicted | Low chase camera, widening lens, motion blur | The car crosses the line and stops. Silence |
| 7 | **The hand** | The car stops. A real human hand comes in and picks it up. It was 204 mm all along | Studio light gives way to real daylight | The camera follows the hand up to the person holding it |
| 8 | Team | That person, then everyone. Portraits that turn towards the cursor, roles, how we made it, results | Same softbox as scene 1, now on faces | The camera returns to the car's flank |
| 9 | Partners | Logos settle on the real bodywork. Contact. Giant GARUDA | The opening shot again, now with every name on it | Scroll up and the film runs backwards |

**Backgrounds:** off-white, orange, teal, deep teal, orange, real daylight, off-white, teal. One flat colour each.

**Two moments carry the site.** Scene 3 shows how good the engineering is. Scene 7 is the twist: for six scenes everything is shot to look full size, then a hand picks it up. Nothing before scene 7 may give the size away: no ruler, no hand, no "miniature" in the text. The "204 mm" line only appears after it.

**No helmet on the site.** The official white helmet is left out of every scene, so the car on screen has 23 of its 24 parts. The race car still needs it, so scrutineering documents and any "this is our legal car" picture must show it.

### Words on screen

- Nose: "First to meet the air."
- Wheels: "Eight hybrid bearings."
- Halo: "The official one. No shortcuts."
- Ballast: "5.24 grams of tungsten, exactly where we want it."
- Rear wing: "Small wing. Big argument."

### First stills, 30 December 2026

Rendered in Blender from the real CAD and the solved airflow. They set the bar the live site has to reach.

![X-ray](stills/1-xray.jpg)
![Take-apart](stills/2-take-apart.jpg)
![Wind](stills/3-wind.jpg)

Second round: helmet removed, small parts lit better, bright floor strip gone. The airflow was solved with the helmet on the car, so the wind scene says so in its small print.

Next notes. Push: deeper teal in the X-ray, real wheel faces. Leave alone: the lettering, the floating layout, the airflow.

## 2. Light, lens and material

**Light.** A glossy car is a curved mirror, so we design what it reflects, not only what lights it.

- One long overhead softbox, whose reflection runs unbroken from nose to rear wing
- Two narrow strip lights behind, for a bright line along every edge
- A black card on each side, so the body has dark shapes to turn against
- Bounced light and contact shadows baked in Blender Cycles. Reflections stay live, so they slide as the camera moves

**Lens.** 70 to 85 mm, so a 204 mm car looks monumental and not like a toy. Shallow focus in scene 3 only. Motion blur in scenes 4 and 6 only.

**Material.**

| Part | Look |
|---|---|
| Body | Teal base coat, very fine flakes, smooth clear coat on top. Flakes bend the base only, never the clear coat |
| Wings and nose | Satin orange with the faint grain of printed nylon |
| Halo | Satin black |
| Wheels | Rubber that is rough and never pure black, with a machined rim |
| Bearings and axles | Brushed steel with stretched highlights, ceramic balls |
| Ballast | Dark, heavy, slightly scratched tungsten |

**Colour.** AgX tone curve, so bright highlights roll off softly. Light film grain. Glow only on the cut line and the seams.

## 3. Motion

Measured from the Lando Norris site (Site of the Year 2025) and from launch-film recipes, then adapted to a machine.

### What makes his site feel that good

| He does | We do |
|---|---|
| One object, the helmet, returns on every page | The car never leaves the screen |
| The cursor stirs liquid and shows the helmet. It fades in 1 to 2 s | The cursor shows the inside of the car, same fade |
| Left alone for 2 s, an invisible cursor sweeps an S-shape in 2.5 s | Same, so the X-ray is seen even by people who only watch |
| The portrait turns half a beat behind the cursor | The car leans towards the cursor, up to 4 degrees |
| Default move: 0.75 s, very slow start, fast middle, long tail | The same curve for menus, labels and buttons |
| Big type drifts, and drifts faster when you scroll faster | GARUDA gets wider when you scroll faster |
| Page and 3D share one clock. Each frame covers a tenth of the distance left | Same |
| Hidden extra: type `disco` | Type `garuda`: the car takes off with its name |

### Where we go past him

His lowest marks were usability (7.90) and accessibility (7.00). His site ignores the reduced-motion setting, some links have no name for screen readers, and phones download about 8.8 MB. We fix all three from the first day.

### The take-apart, exactly

- Outside parts leave first. A part can only move once nothing holds it: wheels, then bearings, then axles, then their tubes.
- Each part slides along the axis it is really assembled on. It is an explanation, not an explosion.
- Neighbours start about 35 ms apart. Every part starts fast and settles slowly. **No bounce:** a part that bounces looks loose.
- Labels arrive one at a time, 0.3 s apart. Their lines stay attached to the part as it moves.
- Before the camera visits a hidden part, whatever blocks it moves aside.
- The snap runs in reverse, inside first, so the nose seats last. That click is the loudest sound on the site.

### House rules

- One signature effect per scene. Everything around it stays plain.
- No default easing anywhere.
- Pause on any frame and it should work as a poster.

## 4. The idea bank

One rule decides: does it make the car or the team more memorable? If it only shows off, it stays out.

### In the first release

| Idea | What the visitor gets |
|---|---|
| **The hand** | The twist above. One phone video of a real hand lifting the real car, on a stand, plain background |
| **The sealed prediction** | Before race day the site shows our predicted time locked behind a fingerprint (SHA-256) and a date. After the race, one press opens it and shows predicted against real, right or wrong. No other team site we found does this, and it is real science |
| **"You just lost"** | One quiet line times how long it takes to read: "You took 4.2 seconds to read this. Garuda finished four times." Real clock, real maths |
| **Actual size** | A button that shrinks the car to its true 204 mm on your own screen, set with a bank card held to the glass |
| **Portraits with an X-ray** | The cursor shows each person's job inside the picture: CAD lines, airflow, budget sheets, paint |
| **The ones that failed** | A shelf of earlier versions and what each one taught us. Honest, human, and judges ask about it anyway |
| **Type `garuda`** | The car takes off |

### After release

| Idea | What the visitor gets |
|---|---|
| Car on your desk | Phone camera places the car on a real table at real size |
| Your logo at speed | A sponsor drops in a logo and watches it do the 20 m run |
| Pit mode | The film loops on the pit screen, with a code to open the site on a phone |
| Live race day | Times appear as they happen, next to the sealed prediction |
| Your X-ray, saved | A picture of the shape your cursor made, ready to post |
| Lost page | "You left the track", with the car facing the wrong way |

### Rejected

- An invented driver or AI-made people. Judges meet the team in person, and everything else on the site is real.
- More than one signature effect in a scene.
- A loading game, a chatbot, background music that starts by itself.

## 5. The final toolset

One answer per job.

| Job | Tool | Version | Licence |
|---|---|---|---|
| Language | TypeScript, plus Python for the Blender scripts | | |
| Bundler | Vite | 8 | MIT |
| Live 3D | Three.js: WebGPU first, WebGL2 on older browsers | 0.188.0 | MIT |
| Effects | TSL, Three.js's shader language, written once for both | built in | MIT |
| Scroll timeline | GSAP with ScrollTrigger, SplitText and MorphSVG | 3.15.1 | free to use |
| Smooth scroll | Lenis, on the same clock as the 3D | 1.3.32 | MIT |
| 3D studio | Blender with Cycles, run by script | 5.3.1 | GPL, output is ours |
| Model packing | glTF-Transform with Meshopt | 4.5.1 | MIT |
| Chips in the carve | three-pinata, run once in advance and saved, never live | 2.0.1 | MIT |
| Sound | Web Audio directly, SoundKit recordings | | CC0 |
| Photo and text editor | Sveltia CMS | 5.27.1 | MIT |
| Launch film | HyperFrames for lettering and edit, Blender for the car shots | 0.10.82 | Apache 2.0 |
| Launch film trial | Bloodshot renders one shot against Blender. The better picture wins | 0.1.1 | MIT |
| Hosting | Vercel, as now | | |
| Testing | Playwright, plus a real iPhone and a real Android phone | | |

Versions were read from the package registry on 30 December 2026. The set has **not been installed together yet**. That is the first job of stage 1.

### Skills for Claude while building

- **Three.js Skills** by CloudAI-X: the general pack whose code was checked against r188
- **GSAP Skills** by GreenSock: from the makers of GSAP
- **teardown** by Elvar: rules for machines that come apart, and film capture

Each one is read before it is installed.

## 6. Code we start from

### Already ours, in this repository

| File | Gives us |
|---|---|
| `apps/cockpit/src/scene/cadCar.ts` | Loads the real car with every part named, wheels that roll |
| `apps/cockpit/src/scene/carLook.ts`, `partKind.ts` | Paint, rubber, carbon and metal for each part |
| `apps/cockpit/src/scene/studioLight.ts`, `stage.ts` | Softbox studio, renderer, camera, clean shutdown |
| `apps/cockpit/src/scene/smoothNormals.ts` | Smooth reflections on CAD surfaces |
| `apps/cockpit/src/scene/tunnel/` | Smoke and light driven by the solved airflow, already packed small |
| `apps/cockpit/src/scene/race/` | The 20 m track, launch, spray and cameras |

Scenes 5 and 6 are therefore mostly direction and polish, not new engineering.

### From GitHub

| Repository | We take |
|---|---|
| [cullenwebber/three-skull](https://github.com/cullenwebber/three-skull), MIT | The X-ray method: two matching scenes and one fluid mask. Scene 1 |
| [elvarofficial/teardown](https://github.com/elvarofficial/teardown), MIT | Part buttons, guided tour, shader warm-up. Scene 3 |
| [Spoon221/exploded-niva-concept](https://github.com/Spoon221/exploded-niva-concept), MIT | Scroll-linked camera and part picking. Scene 3 |
| [dgreenheck/three-pinata](https://github.com/dgreenheck/three-pinata), MIT | Broken pieces with proper inside faces. Scene 2 |
| three.js examples `webgpu_tsl_angular_slicing`, `webgpu_clearcoat` | The cut and the clear coat |
| [Faraz-Portfolio/demo-2025-car-paint](https://github.com/Faraz-Portfolio/demo-2025-car-paint) | How the paint flakes work |
| [flavioow/threejs-depth-portrait](https://github.com/flavioow/threejs-depth-portrait), MIT | Portraits that turn. Scene 8 |
| [rawcommit-dev/engine-sound-synth](https://github.com/rawcommit-dev/engine-sound-synth), MIT | Ideas for generated sound. Our car has no engine, so ours is gas, air and bearings |

**Licence rule.** This repository is open source, so ordinary open licences are fine. We only avoid code with no licence at all and copies of other people's websites: read them to learn, never paste them.

## 7. Checked and rejected

| Tool | Reason |
|---|---|
| Three Blocks 1.0.0 | Its own package says Three.js **below** 0.188. It would hold us on an old version |
| three-fluid-fx | The modern half needs WebGPU with no fallback, the other half needs the old renderer. The X-ray tutorial's method runs on both |
| Theatre.js | Good camera editor, last released in May 2024 |
| Raw WebGPU | Great demos, but shuts out older devices for nothing a visitor can see |
| Blood for the website | Days old. Bloodshot makes films, not live pages |
| Gaussian splats | For scanned places. Our CAD is sharper |
| ThreeRT, pmndrs/gi | One is not for browsers, the other is an unfinished prototype |
| Rive, Lottie | GSAP already covers our lettering and line drawing |
| Three signature effects in one opening | None of the winners studied did it. One effect, done properly |

## 8. Photo spaces

Every space has a designed stand-in, so the site looks finished before the photos arrive. A missing photo never leaves a hole.

| Space | How many | Shape | Smallest size | Notes |
|---|---|---|---|---|
| Team portraits | 1 per member | 4:5 | 1600 x 2000 | Same light, same distance, plain background, shoulders in frame |
| **The hand shot** | 1 video, 10 s | 16:9 | 4K if possible | Phone on a stand, plain background, soft window light. Hand enters from the right, lifts the car, holds still |
| Failed versions | as many as exist | 3:2 | 1600 wide | Sketches, broken prints, old CAD |
| Team photo | 1 | 16:9 | 2560 x 1440 | Room above the heads for lettering |
| Making the car | 6 to 10 | any | 1600 wide | Machining, sanding, paint, hands at work |
| Race day | 6 to 10 | any | 1600 wide | Track, pit, crowd |
| The real car | 3 | 3:2 | 2400 wide | Side, front three-quarter, detail |
| Sponsor logos | 1 each | SVG | - | Confirmed sponsors only |
| Trophies and results | as won | 1:1 | 1200 | |

**Changing them needs no code.** A private `/admin` page (Sveltia CMS, free, MIT) lets a team member sign in with GitHub, drop in a photo, edit names, roles, results and sponsors, and press save. The site crops, shrinks and republishes by itself. Every photo asks for a description, for people using screen readers.

Get permission from each member, and a parent where needed, before publishing a name with a face.

## 9. Friendly for everyone

- A menu and "skip to team" from the first second. Nobody is trapped in the film.
- **Judge mode:** car, data, team and sponsors on one clean page, readable in 60 seconds. Also runs on the pit screen.
- Works with a finger, a mouse or a keyboard. Text is real text.
- A calm version for people who switch motion off. Sound is off until asked for.
- Plain words. A ten-year-old and an engineer both understand every line.

## 10. How it is put together

```
STEP file from CAD
   -> Blender script: clean, name parts, smooth, bake light, render stills
   -> glTF-Transform: pack
   -> one car file, one light set, one small phone set

CFD result -> packed airflow          (already works)
Race model -> speed and position      (already works)
Photo editor -> names, roles, photos, sponsors

One timeline (0 to 1) -> camera, parts, light, colour, lettering, sound
```

- **One number drives everything.** Scroll becomes a value from 0 to 1. Camera, parts, light and lettering all read it, so nothing can drift apart, and scrolling back always works.
- **Two exceptions run on real time:** the snap and the launch, because an impact has to feel like one.
- **One canvas** stays open for the whole site. Only the scene on screen is calculated.
- **Everything is warmed up during Ignition,** so no scene stutters the first time.
- **Four quality levels,** chosen from the device and lowered by themselves if frames drop.

## 11. Limits that do not bend

| | Laptop | Phone |
|---|---|---|
| Whole site | under 5 MB | under 3 MB |
| First picture | under 1.5 s | under 2.5 s |
| Frame rate | 60 | 30 or better |
| Pixel ratio | up to 2 | up to 1.5 |
| Extras | all | no depth of field, smaller textures |

If an effect breaks a limit, the effect goes.

## 12. How we work

1. **Stills first.** One finished frame per scene. Nothing moves until it is approved.
2. **Grey version next.** Boxes and camera only. If it is boring in grey, it will be boring in colour.
3. **Half the effort goes into the car.**
4. **Zoom test.** Three random spots at 200 percent. Anything that looks like plastic is redone.
5. **Notes in three piles:** push, kill, leave alone.
6. **A fresh check before every long render:** floating parts, parts through parts, things that vanish.

## 13. Honest by design

- 0.995 s and 23.4 m/s say **predicted**, because the thrust is estimated. The real time replaces them after racing.
- The airflow says it is our own simulation.
- Only confirmed sponsors appear.

## 14. Stages, and what "done" means

| Stage | Work | Done when |
|---|---|---|
| 1. Stills | Install the toolset together. Final light and paint. One frame of X-ray, take-apart and wind | You would put them on a poster |
| 2. The magic | X-ray and take-apart, moving, on laptop and phone | A stranger scrolls back to see it again |
| 3. The film | Carve, snap, wind, launch, the hand and every handover | It plays end to end with no visible cut |
| 4. Ours | Team, partners, photo editor, judge mode, sound | You change a photo without help |
| 5. Release | Real phone tests, launch film, Awwwards entry | Every limit in section 11 is met |

**Cut first if short:** sound, launch film, drag to turn, carve. Never the take-apart or the hand.

## 15. Risks

| Risk | Answer |
|---|---|
| The tools do not work together | Found on day one of stage 1, before any design depends on them |
| Phones run out of memory | Own light version from the start, tested on a real iPhone |
| The X-ray is slow, because it draws the car twice | Inside view uses simple materials, and the mask runs small |
| It looks like every other dark 3D site | Flat bright colours, real data, our own words |
| The hand shot does not match the 3D | Film it to match a finished 3D frame, same angle and light. Test with a plain block first |
| Photos arrive late | Designed stand-ins, so the site can launch without them |

## 16. Still to decide

- Logo and exact colours
- Members, roles and photo consent
- Results, confirmed sponsors, contact address
- Web address

## Logbook

| Date | Link | What we take from it |
|---|---|---|
| 30 Dec 2026 | [Opus 5.6 playbook](https://x.com/cryptowluha/status/2135348319060631932) | Stills first, grey version, 200 percent zoom test, director's notes |
| 30 Dec 2026 | [2:47 film in code](https://x.com/maymunakli/status/2135183081891836262) | Darkness, one light, patience. Mood for Ignition and Wind |
| 30 Dec 2026 | [Motion graphics in code](https://x.com/athrix_codes/status/2135646790628389208) | Kinetic type standard for the launch film |
| 30 Dec 2026 | [Fluid X-ray tutorial](https://tympanus.net/codrops/2026/03/23/building-a-dual-scene-fluid-x-ray-reveal-effect-in-three-js) | Scene 1, almost exactly |
| 30 Dec 2026 | [three-fluid-fx](https://github.com/artcodev/three-fluid-fx) | Ready fluid mask, about 13 KB |
| 30 Dec 2026 | [teardown](https://github.com/elvarofficial/teardown) | Part buttons, guided tour, film capture |
| 30 Dec 2026 | [Formula One, Exploded](https://threejs.cc/en/item/f1-car-exploded) | The bar to beat for scene 3 |
| 30 Dec 2026 | [2026 F1 downforce demo](https://threejsai.com/daily/f1-racing-car-aerodynamic-downforce-simulation) | One physics idea a visitor can play with |
| 30 Dec 2026 | [Monet 100](https://dev.to/galiy/how-i-built-monet-100-walking-on-water-through-monets-paintings-with-blender-and-threejs-5b5g) | Scripted Blender pipeline, separate phone version |
| 30 Dec 2026 | [Live 3D without crashing Safari](https://carterogunsola.com/writing/interactive-launch-playbook) | Phone memory limits |
| 30 Dec 2026 | [Three.js skill comparison](https://threejsresources.com/ai/skills/compare) | CloudAI-X pack and GreenSock's GSAP pack match r188 |
| 30 Dec 2026 | [Lando Norris breakdown](https://rickcreates.com/design/r/2025-11-20-lando-norris) | One object carries the whole site |
| 30 Dec 2026 | [Car rendering in Blender 5.3](https://geturna.com/en/guides/automotive-rendering-blender) | Paint layers, softboxes, AgX |
| 30 Dec 2026 | [Scroll as a camera dolly](https://dubralex.com/blog/scroll-driven-3d-storytelling) | One progress value drives everything |
| 30 Dec 2026 | [SoundKit](https://github.com/soundza/soundkit) | Free recordings: compressed air, hits, whooshes |
| 30 Dec 2026 | [Exploded view recipe](https://motionboard.app/recipes/exploded-view-animation) | Stagger, labels, clearing the way for the camera |
| 30 Dec 2026 | [Exploded view, rules](https://motionwritten.com/atlas/sequencing/exploded-view) | Outside first, 35 ms, no bounce, close in reverse |
| 30 Dec 2026 | [What makes a site Awwwards-worthy](https://enrichr.dev/blog/what-makes-an-awwwards-site.html) | Custom easing, scroll owns the motion, one signature effect |
