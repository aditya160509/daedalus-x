# Garuda team site: the plan

Status: **planning only, nothing built.** New ideas and links are added to the logbook at the end.

> 204 mm. 24 parts. Under one second.

One small car, treated like the most serious machine on earth. It stays on screen the whole time and the scroll is the camera. The car is our own CAD, the air is our own CFD, the run is our own simulation.

## 1. The film

| # | Scene | What you see | What you do | Background |
|---|---|---|---|---|
| 0 | Ignition | One line draws the car's side profile while the page loads | Wait, under 3 s | Off-white |
| 1 | X-ray | The car in front of giant GARUDA lettering | The cursor melts the paint away and shows bearings, axles and tungsten | Off-white |
| 2 | Carve | A glowing cut turns a plain block into the car, chips fly | Scroll cuts it | Orange |
| 3 | Take-apart | 24 parts drift out and the camera flies between them | Scroll, or tap a part | Teal |
| 4 | Snap | Everything slams together, one beat of silence | Nothing | White flash |
| 5 | Wind | Smoke from the solved airflow runs over the car | Drag to turn the car | Deep teal |
| 6 | Launch | 20 m of track, the clock stops at the predicted time | Hold, then release | Orange |
| 7 | Team | Portraits that turn towards the cursor, roles, results | Hover or tap | Off-white |
| 8 | Partners | Sponsor logos on the real car, contact, giant GARUDA | Pick a spot on the car | Teal |

Scene 3 is the one people will share. It stops five times: nose, wheels and bearings, halo, ballast, rear wing. One short line each.

## 2. Photo spaces

Every space has a designed stand-in, so the site looks finished before the photos arrive. A missing photo never leaves a hole.

| Space | How many | Shape | Smallest size | Notes |
|---|---|---|---|---|
| Team portraits | 1 per member | 4:5 | 1600 x 2000 | Same light, same distance, plain background, shoulders in frame |
| Team photo | 1 | 16:9 | 2560 x 1440 | Room above the heads for lettering |
| Making the car | 6 to 10 | any | 1600 wide | Machining, sanding, paint, hands at work |
| Race day | 6 to 10 | any | 1600 wide | Track, pit, crowd |
| The real car | 3 | 3:2 | 2400 wide | Side, front three-quarter, detail |
| Sponsor logos | 1 each | SVG | - | Confirmed sponsors only |
| Trophies and results | as won | 1:1 | 1200 | |

**Changing them needs no code.** A private `/admin` page (Sveltia CMS, free, MIT) lets a team member sign in with GitHub, drop in a photo, edit names, roles, results and sponsors, and press save. The site crops, shrinks and republishes by itself. Every photo asks for a description, for people using screen readers.

Get permission from each member, and a parent where needed, before publishing a name with a face.

## 3. Friendly for everyone

- A menu and "skip to team" from the first second. Nobody is trapped in the film.
- **Judge mode:** car, data, team and sponsors on one clean page, readable in 60 seconds. Also runs on the pit screen.
- Works with a finger, a mouse or a keyboard. Text is real text.
- A calm version for people who switch motion off. Sound is off until asked for.
- Plain words. A ten-year-old and an engineer both understand every line.

## 4. The look

- **Type:** one very wide, heavy family with a width axis that stretches with scroll speed, plus one quiet reading family. Candidates: Science Gothic (width 50 to 200), Anybody, Bricolage Grotesque.
- **Colour:** one flat colour per scene from teal, orange and white. No neon, glass cards or purple gradients.
- **Rhythm:** slow drift, sudden snap. Quick start, soft landing. Heavy things squash slightly when they land.
- **Words:** headlines are written by us, not generated.

## 5. Technology

| Job | Pick | Licence | Why |
|---|---|---|---|
| Live 3D | Three.js r188, WebGPU with WebGL2 fallback | MIT | One code base for new and old browsers |
| X-ray opening | three-fluid-fx reveal mask, method from the Codrops X-ray tutorial | MIT | Two scenes, one fluid mask. Has WebGL and WebGPU versions |
| Take-apart | Our own code on the 24 named CAD parts; `teardown` as reference | MIT | Parts keep exact positions and return without drift |
| Carve | Moving cut plane; `three-pinata` for the chips | check before use | Real slicing, live |
| Air | Our solved CFD field, GPU particles; Three Blocks if needed | MIT | Real data, not decoration |
| Light | Blender 5.3 Cycles, baked | GPL tool, our output | Film light at almost no cost while running |
| Paint | Physical material, clearcoat, fine flakes | MIT | Reads as painted, not plastic |
| Portraits | Depth-map portrait, `threejs-depth-portrait` as reference | MIT | The face turns a little towards the cursor |
| Scroll | GSAP ScrollTrigger and Lenis on one clock | free / MIT | Page and 3D move in the same frame |
| Files | glTF with Meshopt; KTX2 only after testing on an iPhone | MIT | Small download, low memory |
| Photos and text | Sveltia CMS | MIT | Editing without code |
| Launch film | Test Bloodshot, Blender and HyperFrames on one shot, keep the best | MIT / GPL / check | 15 s for the site, Instagram and the pit screen |

Proven on 30 December 2026: Blender 5.3.1 imported all 24 parts separately and rendered one 1280 x 720 frame of the real car in 51 s on a 4-core machine with no graphics card.

### Looked at and left out

- **Raw WebGPU without a library:** impressive demos, but it drops older phones and laptops and gains us nothing visible.
- **Blood for the website:** language and web framework are days old. Bloodshot makes films, not live pages.
- **Gaussian splats:** for scanned places. Our CAD is sharper. Maybe a scan of the workshop later.
- **ThreeRT:** ray tracing in an app, not in a browser.
- **pmndrs/gi:** live bounced light, still a prototype, no fallback, not run on iPhone.
- **The Lando Norris clone on GitHub:** a copy of someone else's site and files.

## 6. How we work

Taken from what worked in the Opus 5.6 playbook and the Monet 100 write-up.

1. **Stills first.** One finished frame per scene. Nothing moves until the frame is approved.
2. **Grey version next.** Boxes and camera only. A shot that is boring in grey will be boring in colour.
3. **Half the effort goes into one object:** the car.
4. **Zoom test.** Three random spots at 200 percent. Anything that looks like plastic is redone.
5. **One timing file.** Picture and sound both read from it.
6. **Notes in three piles:** push, kill, leave alone.
7. **A fresh check before every long render:** floating parts, parts through parts, things that vanish.

## 7. Limits that do not bend

| | Laptop | Phone |
|---|---|---|
| Whole site | under 5 MB | under 3 MB |
| First picture | under 1.5 s | under 2.5 s |
| Frame rate | 60 | 30 or better |
| Pixel ratio | up to 2 | up to 1.5 |
| Extras | all | no depth of field, one light setup, smaller textures |

If an effect breaks a limit, the effect goes. Tested on a real iPhone, including inside the Instagram browser.

## 8. Honest by design

- The race time (0.995 s, 23.4 m/s peak) says **predicted**, because the thrust is estimated. The real time replaces it after racing.
- The airflow says it is our own simulation.
- Only confirmed sponsors appear.

## 9. Stages

1. **Stills:** one frame each of scenes 1, 3 and 5.
2. **The magic:** X-ray and take-apart, on laptop and phone. If it is not stunning, fix it before going on.
3. **The film:** carve, snap, wind, launch.
4. **Ours:** team, partners, photo editor, judge mode, sound.
5. **Release:** phone tests, launch film, Awwwards entry.

Cut first if short: sound, launch film, drag to turn, carve. Never the take-apart.

## 10. Still to decide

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
