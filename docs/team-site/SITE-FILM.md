# The team site as three films: the plan

**This is the one plan and the only file.** Whatever Aditya and Claude agree on is changed *here*, in its place, not added at the end.
Sections 1 to 4 are the story, 5 to 8 how we work, 9 to 14 what one needs while building. New here? Read [`HANDOVER.md`](HANDOVER.md) first.

**One car dreams of a race, shows itself, stops time, opens, races, and leaves its wings behind.**

## 1. The whole page

| | What | Long | Kind | Sound |
|---|---|---|---|---|
| **A** | **The show** | 30 s | film | The team's song, once. Engine, crowd |
| | *The words: what is STEM Racing?* | as long as they like | page over the frozen picture | A heart. It skips one beat |
| **B** | **The machine,** first half: into the car | 14 s | film | Heart, ticking, metal |
| | *The open car: what the parts are* | as long as they like | page over the open car | Nearly silent |
| **B** | **The machine,** second half: the car closes | 8 s | film | Five hits, a lock, the engine |
| **C** | **The race, and the wings** | 23 s | film | Five tings, gas, one pass, silence, the ting of the crest, our `wings` |
| | Team, partners, contact | | page | Quiet |

**What always holds**
- Each film plays by itself when it is reached and rests on its last picture. The next part begins with exactly that picture.
- Each thing hands something to the next. If nothing is handed on, it is rebuilt.
- Skip is always there. Whoever has seen it once lands on the resting picture, with "Watch again".
- Two threads through everything: **one golden feather,** and **one heart** (heartbeat, tick, five hits, five tings: always the same distance, one beat of the song).
- From McQueen, Leon and NVIDIA we take ideas, and code where the licence allows it. Never pictures.
- Only the picture counts for the visitor. Whose code it is, nobody asks.

### The order that counts now
**Aditya's final decision, 31 December, after testing:** the films are **one film without a stop**, at the start, after the entrance. The parts between the films broke the flow. Everything else comes after it, at the visitor's own pace. Where the sections below say otherwise, this holds.

| | | |
|---|---|---|
| 1 | **Entrance, 8.5 s** (`cinema/quill.py`, `mix_e.py`): a golden eagle's feather falls out of the dark, writes in wet gold **"Some wings are built."**, is let go, touches the ground, and there the film begins. The line is only understood at the end of film C, when the wind builds the wings | rendered as film, joined in front |
| 2 | **The film, about 85 s:** A, B, five lamps, C. Skip is always there | `tools/films.sh a b c d e` |
| 3 | What is STEM Racing: the drawn machine | scrolling |
| 4 | The car as a drawing | |
| 5 | The hand, "Your name here" | scrolling |
| 6 | The desk: team, photos, numbers, contact | |

Gone: the watch of the entry, the gold writing between the films, the end of film C as the end of the page.

**The hand becomes real 3D again** (Aditya, 31 December, after seeing the whole site live: "that should not be a video"). Built together with the final films, one deployment for both.

- Row 5 now shows 91 pictures cut from film C (`public/films/hand/`). As in the first site (`old.html`, `src/film/props.ts`, `Hand`), it becomes a live model: scrolling brings the car down, it lands, the hand opens and leaves. The visitor can turn the car a little.
- **The same models as in the film:** NVIDIA's operator (glove, gold thread, gold cuff, sleeve; Apache 2.0) exported from `cinema/race.py`, only the arm that is seen, in a few poses to blend between (holding, open, gone). Our car from `public/film/car.glb`. The blueprint and the mat of the desk below it. Not the old CC0 hand in `hand.bin`.
- "Your name here" is written on the model itself, so it turns with the car.
- **Light on the device,** simple and usual things only: compressed models, loaded shortly before they are needed; one WebGL renderer for all drawings; pixel ratio at most 2, on phones 1.5; light and shadows on the desk baked into one picture; draws only when something moves or the visitor scrolls, never outside the screen or in a hidden tab; the film's video is stopped and let go after it has ended.
- If a device has no WebGL, the pictures stay as the way out.
- Then the whole site is checked once from top to bottom, on laptop and phone size.

**Result, 31 December:** hand and car are live (`cinema/live.py`, `src/draw/desk.ts`), the film is whole in full quality (94 s with the entrance), the call is a computer voice (`cinema/call.py`): no free recording exists, all are cut from broadcasts.

**A commentator at the start lights** (Aditya, 31 December). When the five lamps go out, a voice calls "Lights out and here we go!" or something close to it.

1. Look for a free recording: Freesound, Pixabay, Wikimedia, OpenGameArt. Only CC0, CC BY or a licence that clearly allows use on a public site, and only if the uploader made it. A clip cut from a Formula 1 broadcast is not free, whatever its page says.
2. If there is none that is good: a voice made by an open text to speech model whose licence allows it. An excited voice of its own, never a copy of a real commentator.
3. If that sounds fake: leave the lamps as they are, without a voice. The team can still record it.

Mixed into film d (`mix_d.py`) as if from the loudspeakers of the stadium, under the engines. Source and licence go into `public/sound/CREDITS.md`.

**Targets for speed and battery** (Aditya, 31 December: only what the site takes from the computer, at very good levels). Measured with `node tools/bench.cjs URL desk|phone`.

| | Target | Before | Final version |
|---|---|---|---|
| CPU, nothing moves | **5 % of one core at most** | machine and car 100 % | 4 to 6 %, hand 4 % |
| CPU, scrolling (scripts) | **half of one core at most** | not measured | about 10 % |
| RAM, the page's own memory | **100 MB at most** | 9 to 16 MB | 10 to 16 MB |
| GPU, one picture | **100 000 triangles**, pixel ratio 2, phone 1.5 | | hand about 80 000 with its shadow, machine 34 000 |
| Battery | **No drawing when nothing moves**, film let go after it ended | always drawing | 0 pictures at rest, film let go after 4 s |

Not measured: pictures per second and GPU memory, which only a real device can tell. The machine still needs about 320 draw calls (wish: 50); left so, it draws only while somebody scrolls.

**When to stop:** one pass with the usual means, biggest cost first, then measure once. If the next step would bring less than about 10 %, stop there and say so. No second round for small misses.

### The site around the films, second version
*Talked about on 31 December 2026, after Aditya saw it live. Nothing of this is built. Where it says otherwise above, this holds.*

**What is wrong with it now** (S1 to S8 from Aditya, S9 to S11 from Claude)
| No. | Fault | |
|---|---|---|
| S1 | Entry is only a logo and two buttons | **A** |
| S2 | "Play the film", "Play with sound", "Press to start the lights": the visitor is asked. **It is our call.** Films start by themselves, only Skip is always there | **A** |
| S3 | The stops between the films are bad: the picture freezes and words lie on it | **A** |
| S4 | The part with the explanations of the parts is weak. The video runs through, and who wants to know more gets a 2D version | **A** |
| S5 | Five lights must not be pressed, need sound and a commentator, and must look better | **A** |
| S6 | The hand that comes down while one scrolls is missing | **A** |
| S7 | Too little site around the videos | **A** |
| S8 | Flow from part to part | **A** |
| S9 | On phones much of each film is cut off | **A** |
| S10 | After the films the page is suddenly white and plain, as if from someone else | **A** |
| S11 | Nothing says what a visitor should do at the end: partner, judge, new member | B |

**The order** (Claude's proposal, Aditya's yes on 31 December). **Being built since 31 December** (his go): `apps/team/src/main.ts` leads, `writer.ts` the gold, `draw/` the machine and the car.

**One thread:** the golden feather leads through the whole site. It falls at the end of film A, it is the pen that writes, its line becomes the track,
the track draws the car, it passes between the gears in film B, and it closes the wing in film C. So each part hands something to the next.

#### 1. Entry: a watch is wound (4 to 6 s, by itself)
- Black. One tick, seen before it is heard: a spark of light on one ruby.
- Very near: the blue spring of our watch. While the films load, it is wound tighter, turn by turn. The light climbs with it. **It shows how much is loaded, there is no bar and no number.**
- Loaded: the wheel is let go, ticks once, the picture falls through the ruby, flash of two frames, film A.
- At the edge, small, once: "Tap anywhere for sound". Gone after the first tap. Skip from the first second.
- *How:* about 100 pictures of our own watch, the shots of film B. The page shows the picture that fits what is loaded, and never jumps back. Fast line: at least 3 s. Slow line: when half of film A is there it starts.
- *Risk:* the watch comes again in film B. So here only spring and ruby, in the dark, never the whole.

#### 2. Film A
Unchanged. Its last picture is the car among the drops, with the feather sinking.

#### 3. Bang, black, and gold writing (about 12 s, by itself)
- The flash of every camera, a bang, black, one second of nothing. Only the feather still falls.
- It touches the black as a pen touches paper, and **writes, in one golden line, by hand.** The gold is wet where the pen is and dries behind it. A line stays until the next one is written. Sound: a real nib on paper, below it the heart.
- *Words* (Aditya: better words, with our name; chosen by Claude): **Months to build.** / **One second to race.** / **We are Garuda**
- The tail of the last word does not stop. It runs out to the right, straight: **it is the track.**
- *How:* real strokes, not a typeface that fades in. Best of all: one of the five writes the lines on paper, we follow their strokes. Until then a free script font, its strokes drawn by hand. Also there as real text for readers and search.

#### 4. What is STEM Racing: one drawn machine (scrolling)
- The golden line goes on and becomes the edge of a drawing: a small machine as from an old engineer's book, seen from above at an angle. A belt with **five stations.** Scrolling turns the belt. A plain block rides on it and becomes our car:
  1. **Think.** A pencil on an arm draws the shape over the block.
  2. **Test.** A small fan blows, lines of air run over it, a needle shows the drag.
  3. **Make.** A cutter takes away what is too much, chips fly.
  4. **Build.** Wheels, bearings, wings and the gas come down from above and click in.
  5. **Race.** Five lights, a pin, and the car is gone, out of the picture, along the golden line: 20 metres in 1.07 s, **in real time.** While it runs its speed is drawn below, from our own race data.
- One short sentence at each station, never more. At the end: "Judges also score the engineering, the brand, and how well a team explains itself. This is us, explaining."
- Drag to turn it, press a station to run it again. Alone it goes round by itself.
- *How:* in the way of `anatomy` by Ryan (MIT): one camera, solid parts, four tones, one thing in gold, every number from the model that moves it. The car and its parts come from our CAD.

#### 5. Film B, in one piece
- At the end of 4 the drawn car stands exactly as in the first picture of film B, from the same camera. The lines fill with gold and the drawing *is* the film. That replaces the direct cut from A to B.
- No stop in the middle. 25 s.

#### 6. The car as a drawing, for who wants more
- After film B one line, in passing: "Take it apart yourself". Who scrolls on misses nothing.
- Our car as a drawing. Drag turns it, a second drag pulls it apart along its axis, all 23 parts. Touch a part: it turns gold, the others go pale, and beside it stands what it does, what it is made of, what it weighs, and **one thing we got wrong before.**
- Three small switches: *parts, air, weight.* Air: the real lines of our wind tunnel. Weight: each part as heavy as it is drawn dark.
- Link: "See the real wind tunnel".

#### 7. Five lights (5 s, by itself)
- Dark. Near before us five real glass lamps, with dust, a thread of glowing wire, drops. One by one on the beat, each with a deep hit one feels. The breath of the crowd is held.
- The voice, ours: "Five red lights ... and it's lights out! Garuda is away!" (or whatever our speaker likes to shout).
- Out. The same frame: the pin of film C.
- *How:* a new clip, about 120 pictures, joined to the front of film C, so that nothing can load in between.

#### 8. Film C up to the logo and the names
The feather closes the wing. The names. The logo turns out to be a card on a desk, and there the film rests.

#### 9. The hand (scrolling)
- Scrolling brings the hand with the car down onto its drawing. Scroll up and it lifts it again. It never plays by itself, the visitor holds the car.
- When it stands: "Your name here", written on the car while one types.
- *How:* the 91 pictures of `desk`, about 4 MB, fetched while film C runs.

#### 10. The rest, on the paper of the desk
Not white: the page is the desk. Blueprint blue, warm paper, gold only for what matters. Each part is a thing that lies there:
| | | Needs |
|---|---|---|
| **Us** | Five large portraits, name, job, one honest sentence each | photos, sentences |
| **Photo wall** | Prints lying about, as many as there are. Take one, it comes near | photos |
| **From idea to car** | A row in time: sketch, CAD, air, cutting, paint, track | dates, photos |
| **The ones that failed** | Cars and ideas that did not work, and what they taught us. *No other team shows this* | the team |
| **Numbers** | 20 m, 1.07 s expected, 23 parts, 8 g. Large, each with a drawing | exists |
| **Next race** | Date, place, days left | the team |
| **Partners** | Who helps us, what they get, one button: "Talk to us" | email, names |
| **How this film was made** | Three pictures: drawing, grey model, finished | exists |

#### 11. The end of the page is the end of the film
At the very bottom the camera flies low over the desk towards the car, the lamp goes out, click, dark, one heartbeat, and the engine wakes. "Again?" leads back to the entry.

**Upright phones:** each film gets a list of which part of the picture one sees at which second, changed only at cuts. Names and logos are always whole. The drawings are made for a thumb.

**In which order we build:** 3 and 5 (the feather writes, the drawing turns into the film), 8, 9 and 11 (film C cut in three), 4, 6, 10, then the two new clips for 1 and 7.

**Limits**
- Sound: browsers forbid sound until the visitor has touched the page once. Nobody can get round that. So everything starts at once, and the first touch anywhere switches the sound on. One small line says so.
- Commentator: the recordings of Formula 1 belong to Formula 1. We need a voice of our own: somebody of the team shouts it into a phone, in his own words.
- Who asks for less motion gets the stills and the 2D.

## 2. Film A, the show
*Built. The new rough film (take 6) is with Aditya. 723 frames, 30.1 s, on the beat of the song (87.4 a minute). The timing lives in `cut.py`.*

| Shot | Seconds | What one sees |
|---|---|---|
| `flashes` | 0 to 1 | **What it dreams of:** a real circuit at night, sparks, a screaming engine. Cut dead |
| `lines` | 1 to 3 | Its garage. Two lines of light find the edges of a door |
| `spine` | 3 to 5 | A light reads GARUDA |
| `wheel` | 5 to 8.5 | Past a wheel as tall as a house |
| `above` | 8.5 to 10.6 | The 26 |
| `face` | 10.6 to 12.6 | The nose. Two eyes open |
| `door` | 12.6 to 16 | From behind, the door sinks. The car is black in the light |
| `crest` | 16 to 18.8 | Light runs to the crest, the song drops, **the crest answers** |
| `half` | 18.8 to 20.2 | Half of it comes out of the black. The engine starts |
| `halo` | 20.2 to 21.6 | The car's own eyes: the whole stadium bursts open |
| `flank` | 21.6 to 23.3 | Beside it, GARUDA and the crest pass through the lamps |
| `hero` | 23.3 to 25 | It rolls up to the lens and stands |
| `stadium` | 25 to 27 | The same camera rises. Ga, ru, da |
| `stop` | 27 to 30 | **Every camera fires.** White, silence. The flashes hang like stars, we fall to the front wheel, which still turns |

**From 1 to 18.8 s nothing is changed any more:** Aditya calls it perfect cinema.

**The chain from the flash to film B:** flash, one beat of nothing, the first heartbeat. Then one line with each beat the visitor scrolls to, and with each line some stars go out:
*Five students. One tiny car. Twenty metres. About one second.* **This is STEM Racing.** All stars out, only the wheel is left, **the heart skips a beat.** Then it comes back harder, and film B begins in the same wheel.

**Aditya on the new film A (take 6):** almost perfect. The start, the engine, the way out at 21 to 23 s and the flash are very good. Three things to change:
1. **The feather is too obvious.** It is a secret. Today it flies past the door in bright gold, and at the end it lies large and lit over the car.
2. **The camera from 25 to 30 s.** It goes back and to the right, then forward and to the left to the wheel. Going out is fine, this zigzag is not. Wanted: up over the car, then down.
3. **The water in the air** at the end must be more glamorous.

**Built on 31 December, in take 8:**
- *Camera, one line up and one down, like a ball thrown into the air.* From the hero picture it rises until it hangs over the car, the stadium a ring of light around it. **The flash comes at the highest point,** where a ball stands still anyway. Then we fall, slowly, and land beside the front wheel, at its height: exactly where film B begins. One curve, never sideways and back. Same length, or a little shorter.
- *Water:* on the way down we fall past the hanging drops. A few come close to the lens, large and round, each with the golden car upside down in it. They carry the sparkle, the feather no longer does.
- *Feather, neither hidden nor obvious* (Aditya). At the door a dark shape crossing the light, with one short golden glint, for half a second. At the end small and a little soft behind the drops, sinking, never over the car and never in the middle. One notices it, and does not know why it is there.

**Still to do:** his yes to this. The team's own "Ga-ru-da" from a phone (`recordings/chant-1.mp3` and so on).

## 3. Film B, the machine
*This is the final plan, agreed, and it is what the code makes.*

| # | What one sees | Ready code | Frames |
|---|---|---|---|
| 0 | **Time is still stopped,** exactly the last picture of A: the drops hang, the car is wet, beautiful light. The heart beats once, **all drops fall at the same moment,** and with their splash the lights switch off. Only the wheel is left | ours | 36 |
| 1 | **Into the wheel, and really into it:** the camera does not stop in front of it, it gets faster until the wheel fills the picture | ours | 24 |
| 2 | **Click.** On one tick the wheel is the wheel of the watch: same middle, same size, same turn. The silver hub is now the red stone, the ring is the golden rim, the spokes are the blue spring | NVIDIA | 20 |
| 3 | Tooth and ruby. **Tick** | NVIDIA | 14 |
| 4 | The blue spring breathes. **In the red stone stands the frozen stadium,** small, upside down | NVIDIA | 40 |
| 5 | Bare gold. **Five ticks, five names,** cut by an invisible hand | NVIDIA's graver | 82 |
| 6 | Huge teeth, a lamp slides over them, then along the gears and through them. The feather between two teeth | Leon 1A, 1D, 1E | 84 |
| 7 | The gear is our wheel. All 23 parts hang over black water | Leon 2A, our car | 30 |
| | *It rests. The page explains the parts, one group at a time* | page | |
| 8 | Five hits close it, each part with its own weight | Leon 2B, our car | 88 |
| 9 | Bolts, a quarter turn, two red marks meet | Leon 2C | 24 |
| 10 | It roars, sinks on its wheels, real breath rolls over the water | Leon 2F | 36 |
| 11 | **The black hall breaks into gold leaf.** Behind it: the start lights of film C | Leon 2G | 40 |

From 0 to 7 one sees no cut. 13.8 s, then the page, then 7.8 s: **21.6 s together.** The rough version was 15 s and showed both halves glued together.

Row 0 is Aditya's: B begins where A ended. The skipped heartbeat of the words comes just before it.

**Row 1 and 2 are Aditya's criticism of the rough version:** it goes towards the wheel, stops, and then cuts to dark teeth. Going in must mean going in, and then it clicks into the clock. The dark teeth move to row 6.

**Built (take 9), all twelve rows.** Not as planned: the stadium in the red stone is only a ring of lights and hardly seen; the breath is a calculated mist, not a simulated one.

**Repaired:** the wheel stands elsewhere at the end of A than at the start of B. The open car jumps when it begins to close. The wheel does not become a gear yet. The car is too dark, the names cannot be read, the sparks are straight sticks.

## 4. Film C, the race
*Built, first rough version (take 10): `race.py`, `mix_c.py`, `blueprint.py`. The race is the original plan, the ending is Aditya's idea of 31 December 2026.*

**One sentence for the light:** from the moment time stops, *only the wind gives light.* The golden lines really light the car, so gold, floor and hand get their light from something one sees.

| # | What one sees | Beats | How it moves |
|---|---|---|---|
| 0 | Five start lights, already there from the gold leaf of film B. Ting by ting. The visitor presses, **and that press fires the car** | page | One ting on each beat. Then nothing at all: that wait is the tension |
| 1 | The pin, a hair from the foil. It trembles. It hits. White gas, and in it the car is already small | 3 | The camera is thrown back by the hit: five frames, each weaker |
| 2 | Beside the front wheel, lamps run over the gold faster and faster. It goes over us | 4 | The camera is bolted to the car and trembles as a bolted one does |
| 3 | **From the side.** The car crosses the picture, its wind drawn as a few golden lines | 2 | The camera follows a little late and catches up |
| 4 | A hair before the finish line **time almost stops,** everything goes dark. Only car and wind are left | 2 | Fast, slower, almost still. Never a dead stop: the wheels still turn a little |
| 5 | **The camera swings 90 degrees, clockwise seen from above, from the side to the front.** The wind turns with it | 3 | One arc at one height, like on a rail. Nothing else moves |
| 6 | The car faces us. It rises. The air becomes **golden wings** | 4 | From the root to the tip, each feather a little after the one before, and a little too far, and back |
| 7 | One feather is missing. Silence. **The feather of films A and B comes down and fills the gap** | 3 | It rocks from side to side as real ones fall, slower and slower |
| 8 | *Ting.* **The car is our logo** | 2 | Everything still. The wings breathe once |
| 9 | The five names | 4 | One on each beat but the last |
| 10 | A gloved hand (**NVIDIA's operator**, Aditya's choice) brings the car down on **a real desk. It is 20 cm long.** Below it lies the blueprint of the same car | 6 | The hand hesitates, grips, and the car dips a little in it: it has weight |

33 beats of our song, **22.7 s, 544 pictures.**

**The engine rages here too** (Aditya, 31 December, after take 10): from the hit of the pin until time stops. Then it is gone at once, and only the wind is left. On the desk there is the truth. The page says that the real car has no engine.

**Why the turn is right:** our logo *is* the car seen from the front, with a wing on each side. The turn puts the real car into the logo.

**Checked against the CAD:** the *arrangement* is the same (rear wing on top, halo, wheels outside, front wing below), the *lines* are not. The real rear wing is much wider (0.80 of the car's width, in the logo 0.46), the body is thicker, and the arms at the wheels do not exist. So:
- *The camera stands near,* about 21 cm of the real car before the front wheels, 5 m in the film. The rear wing is further away and shrinks to the logo's size by itself. A long lens from far would spoil it.
- *The air draws what is missing.* The car sinks into the dark and keeps only thin edges of light. Golden lines of its own wind run along it and settle as the lines of the logo, arms and star last. For one second car and logo lie on each other, then only the logo is left.

Film A shows the crest cut in gold and nobody knows yet what it means. Here one understands it.

**What comes together** (Claude's proposal, on Aditya's wish that something of all three films meets here)
- **The feather, a secret until here:** a shape in the light of the door and something sinking behind the drops (A), between two teeth (B), and now the last piece of the wing (C). In A and B one notices it, but it is never the subject: small, at the side, soon gone. In C for the first time bright and near.
- **Five feathers, five people.** Under the large one the logo has exactly five separate feathers on each side. Each of the five names lights up beside one of them on the left, and its twin on the right glows with it. The writing is that of the graver in film B.
- **The heart:** each feather locks with the tick of film B. Before the last one the heart skips its beat again, as before film B.
- **The sound:** the "ting" of film A, the same one, at the moment the logo is whole. Then our `wings`.
- **The size:** in the dream it was five metres. The hand ends the dream.
- **The desk** (Aditya: Leon's one). His `act5_desk.py` and `desk.py` have all of it: walnut, cutting mat, pencils, calipers, lamp, shavings, a photograph. `act5_carlines.py` draws a blueprint from a model: we give it *our* car, and the photograph becomes one of the team.

**Nothing cuts from 3 to 8.** Speed goes down into the turn and does not stop dead. Before the last feather it is really silent.

**How each part is made, and what can go wrong**
| Row | From | What can go wrong, and what we do |
|---|---|---|
| 0 | page | The film must start in the same moment as the press: it is loaded while the lights come on, first picture ready. Who presses too early gets a friendly "too early" |
| 1 | Ours. Gas: NVIDIA's `medium` kit, calculated by Blender | Without a graphics card gas is slow. First one test picture and its time. Gas is white and cold, never orange: nothing burns |
| 2 | Ours, camera ideas of Leon 3A and 3G, NVIDIA's `simulate.py` for the shake | The same picture as the race in A. So here it is empty, silent and bare: one track, no crowd |
| 3 | Our own `air.bin` | On the site the lines hide the car. At most forty here, thin, bright only where the air is fast |
| 4, 5 | Ours | Seen from above the camera goes from the car's left side to its nose. The nose points left in 3, so the turn follows the movement. 90 degrees in 2 s is quick: nothing else may happen meanwhile |
| 6, 7 | Our feather, enlarged and with real barbs, in the outline of `crest.png`. For reference `blender_wing_generator` (MIT, new, not tested) | **The hardest picture of all films.** Sparks are not wings, that is the fault of the site today. Each line of wind *becomes* one feather, from the root to the tip, twelve large ones, small ones between them. If it looks like a game effect, fewer and larger |
| 7 | page | If a finger sets the feather in, it is live over a resting film: same light, same size, on every phone. Without that it falls by itself, and that version is made first |
| 8, 9 | `mark.png`, names of B | Names must be real text on the page too |
| 10 | **NVIDIA's operator** (Aditya: "just use the NVIDIA guy"): a whole person at the desk, black leather glove with gold thread, a gold cuff. It holds the car, sets it down, opens and leaves. The drawing is made from our CAD in real size, and the car lands exactly on its own view from above. Desk and pencils: Leon | Built |

**Why a hand at all:** it is the one thing that shows how small the car is. And it hands over to the page: the film rests on the car the hand has just put down, and there the partners' part begins, "Your name here", on the same car.

**Too much?** 23 s with eleven rows is full. If one goes, it is the second half of 2 (over us): film A has that shot already.

**Decided:** no second wind tunnel. We link to the engineering site: "See the real wind tunnel" ([garuda-f1.vercel.app/simulate](https://garuda-f1.vercel.app/simulate/)).

**Open:** may the visitor do something at 7? *Claude's proposal:* the last feather follows the finger, and the visitor sets it in. Whoever does nothing sees it come down by itself after three seconds. One gesture, no buttons. This takes the place of the earlier idea of gathering the air.

## 5. What makes it look real
**The measure is our own watch in film B, seconds 3 to 5.** Every picture of the car is laid beside it.

For all three films, before any new shot:
1. **The lens sees real light.** Keep the full brightness of every lamp, lay glow and glints on that, make the picture last.
2. **Everything has a past.** Finger, oil, rubber dust, bright edges on our car.
3. **Things touch.** A rim of water around each tyre.
4. **One reason for the light** in each shot. Black only where it is meant.
5. **The air can be seen,** thinly.
6. **Nothing stands still.** The lamp swings a hair after each tick.

Every cut changes side **and** size, or carries the subject over in the same place. In 240 points of width the subject is still the first thing one sees.

### The car, part by part
Learned from NVIDIA's rally film. It is filmed from the driver's seat, so it teaches rubber, wear, weight, wet and lens. It has no polished body: for gold we learn from their watch.

| Part | Today | What we do | From |
|---|---|---|---|
| **Tyres** | One smooth black ring, letters clean as print | Rubber with the tooth of its mould, a grey waxy film, a thin seam all around, running surface rubbed and dusty, letters worn on top | `wear.py`: `material("rubber")`, `mould_line`, `dust`, `touch` |
| **Wheel cover** | A flat disc | Rings from turning, bright rim where it was gripped, dirt around the bolt | `wear.py`: `edges`, `grime`; watch: `burnish_wheel` |
| **Gold** | Pale and beige in the stadium, blotchy like leather in the dark (side pod) | Finer brushing in one direction for each part, no large clouds, polished where hands lift it. It must always mirror one warm thing, one cold thing and one black thing | watch: `patina`, `_metals`; `touch("hand")` |
| **Side pod** | A plain box, the weakest shape of the car | We cannot change the car. A soft gradient along it, never lit flat from the front | light |
| **Crest from far** | Almost gone in `flank` | A lamp from the side that catches the walls of the cuts, or a little dark in their floors | light |
| **Halo** | Black plastic without scale | Seam, two sink marks, fine grain | `mould_line`, `sink` |
| **Weight** | In `hero` the car seems to hover, its shadow lies apart | Dark line under each tyre, wet track behind it, nose dips 1 mm when it brakes and comes back | `wet.py`: `wetten`, `puddles`; idea of `simulate.py` |
| **Wetness** | Grey dots in the air | Real drops on the body: each a small lens, they stick, creep and run | `wet.py` (made for glass and ground, on a curved body to be tested) |
| **Lens** | Glow laid on a finished picture | On the raw light: soft veil, glow, darker and softer corners, grain only as fine as film | `optics.py`, `lensfilm` |

**Tested (31 December 2026):** `wear.py` runs unchanged in our Blender 5.3.1, seam and ageing included. With its normal amounts one hardly sees a difference on a plain test tyre, so the amounts must be set for our light. It works in real metres, and our car is 5 m long in the film: that fits. Not tested: `wet.py`, the gloves, how much slower the pictures get. Too many layers in one material turn it black, their own check (`_settle`) guards against that.

**Mistakes they wrote down, so that we do not make them**
- A thumb mark is never a round soft disc: it reads as a stamp. It wanders like a palm, with holes.
- Where hands go there is no dust. Dirt in the corners, bright on the edges, never the other way.
- Rubber cracks all lie one way, scratches lie in a few families.
- A sink mark is seen only as a bend in a reflection. No colour.
- No two lamps, screws or parts are the same: each a little warmer, duller, turned.
- They judge by looking at a **crop**, not at the whole picture.

**Order:** one full-size still of the front wheel with a piece of body. When that stands beside the watch, everything else gets the same.

## 6. How it is made and played
- Render at 1920 wide, never small and enlarged. First a test for flicker: eight pictures in a row at full size.
- Rough first, always with sound, with what is bad told first. **One big render of all three at the end.**
- On the page: video that rests, a still under it, text as real text. Own framings for upright phones. Less motion, less data: the stills and the words. One flash of two frames in the whole site, no more.
- Sound: real recordings with free licences, listed in `apps/team/cinema/recordings/CREDITS.md`. Work of others: `apps/team/cinema/licenses/`.

## 7. Where we are
- [x] Film A built, first rough film seen by Aditya, repaired after his criticism
- [x] New rough film A (take 6) sent
- [x] His criticism: almost perfect, three things (section 2)
- [x] The three things changed (take 8, sent)
- [x] His yes to film A, all faults of the final list repaired
- [x] Flicker test of film A at full size: clean. A glow that jumped behind the feather is repaired. It waits for B and C
- [x] Film B, first rough version built and sent
- [x] The final plan of B built (take 9, rendering)
- [x] His criticism of it: scenes between teeth and flight, slower, Leon's camera round the car (B10 to B15)
- [x] B1 to B15 built, looked at in single pictures
- [x] C1 to C15 and the new ending built. Last single pictures, then the one big render
- [x] Film C built rough (take 10), sound included
- [x] His criticism of C: ticking out, engine in, fuller desk, a better ending (C11 to C15)
- [x] His yes to the new ending, and to building B and C
- [ ] The look of section 5 on all three
- [ ] Flicker test, big render
- [x] The page is written around the three films (31 December), with the rough films in it: `apps/team/index.html`, `src/main.ts`, `src/plate.ts`, `src/style.css`
- [x] Live with the rough films since 31 December: garuda-team.vercel.app. Its Vercel project builds `apps/team` from the branch `main`; this version was sent there by hand from our branch
- [x] Aditya's yes to films B and C (31 December). Full renders asked for: A = take 16, watch and lamps = 17, B = 18, C = 19
- [x] The second version of the site is built and lies on a test link for him. The live site is still the first version
- [x] His judgement of its flow: the films become one (table "The order that counts now")
- [x] The entrance with the feather built, full render asked for (take 20)
- [ ] The full films into it: `tools/films.sh a.mp4 b.mp4 c.mp4`, nothing else changes
- [ ] Own framing of the films for upright phones. Now a phone sees the middle of the picture
- The page before the films is kept: `old.html`, `src/old.ts`, `src/old.css`, `src/film/`
- [ ] Live with the full films

## 8. How we work
When Aditya talks, we talk. Built is what he has said "do it" to. Plain English, what is bad comes first.

---

# While building

## 9. The final list
**How we close it** (Aditya, 31 December): he sees each film once and says what goes on this list and what goes off. Then everything on it is
repaired in **one** go, checked in single pictures, and rendered **once** in full quality. No more rough films in between. Good is enough
where nobody looks: the goal is 95 of 100, not perfect.

**A** = everybody notices it, must be repaired. **B** = makes it look more real, worth it. **C** = only we see it, we leave it.
Film A is judged from its whole new version (take 8). Films B and C only from single test pictures until takes 9 and 10 are here.

### Film A, the show
**Approved by Aditya on 31 December 2026** ("film is done, just all your issues"). A1 to A8 and D1 to D3 are repaired in the code and looked at in
single pictures. Next: flicker test at full size. Then it **waits for B and C: all three get one full render together** (Aditya, again on 31 December). The chant (A9) can be exchanged later without rendering.

| No. | What is wrong | Repair | |
|---|---|---|---|
| A1 | **Sparks at 1 s are solid spikes,** like torn paper stuck to the car | Hundreds of thin short ones, white to orange to red, that bounce and die | **A** |
| A2 | **Stadium looks like a game:** a white dot on nearly every seat, lamps all alike, light the same everywhere | A third of the phones, warm and cold, groups and gaps, one side of the stands in the dark, haze under the roof, uneven lamps | **A** |
| A3 | **From above (25.5 to 28 s) the floor is empty and grey,** cracks and skid marks look drawn. The flash comes from nowhere | Wet floor with puddles that mirror the stadium lights, so that crowd and flash are *in the floor*. A pool of light around the car | **A** |
| A4 | While the camera rises the phones turn into white rain | Shorter shutter for the lights in this shot | **A** |
| A5 | Car hovers a little at 24 s, the shadow of its nose lies apart | One main lamp lower, dark contact and a rim of water at each tyre, wet tracks behind it | **A** |
| A6 | Side pod is a flat bright box at 24 s | Darker light on it, a gradient along it | B |
| A7 | 19 s: hardly any movement for half a second, two thirds black | Start the movement earlier | B |
| A8 | 20.5 s: little car in the picture, the puddles are blurry white patches | A little more of the nose, sharper reflections | B |
| A9 | Chant is made by the computer | The team's voices | **A, needs the team** |
| A10 | White stripe at 29.3 s | Repaired in the code | done |
| A11 | Two small white flashes in the first second, feather at the nose | Aditya: "leave that, that's okay" | C |

### Film B, the machine
| No. | What is wrong | Repair | |
|---|---|---|---|
| B1 | Watch, car and gears still have three kinds of light and gold | One gold for all, a touch of warm in the car hall, of cold in the watch | **A** |
| B2 | Gears in the flight are brown, with no depth | Haze, blue steel between the brass, a bright far end | **A** |
| B3 | Sparks of the five hits are straight sticks | The new sparks of A1 | **A** |
| B4 | All parts land in the same way | Heavy ones slower, light ones bounce once, wheels turn as they arrive | B |
| B5 | Gear becomes wheel at 12.5 s: golden arms are suddenly a black disc | Let the arms go dark in the last frames | B |
| B6 | Mist of the roar is thin | Thicker at its front, lit from the tail | B |
| B7 | Feather missing in the flight. Without it the end of C has one hint less | Between two teeth, for half a second | B |
| B8 | Lights in the red stone are hardly seen | | C |
| B9 | Gold leaf looks a little like card when near | More creases, thinner light through it | B |
| B10 | **From the gear teeth to the flight it goes too fast** (Aditya, from Leon's video): scenes are missing, others are too short | Table below | **A** |
| B11 | Assembly: our camera hardly moves | Leon's camera (`shot_2B`): starts low beside the hanging parts and goes about 150 degrees round the car while they land, so that the last part lands as the car faces us. Lamps drop to a third at each hit, small shake | **A** |
| B12 | Car hall is only dark | Two or three tall warm light bars, a blue lamp above. They run through the gold as the camera goes round | **A** |
| B13 | Names: plate looks like wood, the finished name goes blurred | Smooth brass, NVIDIA's cut flowers, line along the edge, blue screws. Each name stays sharp until the next one starts | **A** |
| B14 | Whole watch floats in black | Its round steel case and the green table with small screws, as NVIDIA shows it | B |
| B15 | Start of B no longer fits the new end of A | Built again from the new last picture of A | **A** |

All of B1 to B15 agreed by Aditya on 31 December, except the two marked C. From gear teeth to car, in beats of the song (0.69 s):

| Scene | Leon | Ours now | New | |
|---|---|---|---|---|
| Gear teeth, light climbs over them | 2.0 s | 1.0 s | 1.4 s | he likes it, it only gets time |
| Anchor with red stones, one tick (`shot_1B`) | 0.6 s | missing | 0.7 s | blue behind, dark. Not a copy of the watch scene before: here we are *inside* |
| Balance wheel with blue spring (`shot_1C`) | 0.6 s | missing | 0.7 s | one full swing |
| Along the row of wheels (`shot_1D`) | 1.0 s | 0.5 s | 1.4 s | focus goes from near to far |
| Flight between the gears (`shot_1E`) | 2.3 s | 2.0 s | 2.7 s | blue mist (B2), feather (B7) |
| Gear becomes wheel, pull back (`shot_2A`) | 1.3 s | 1.3 s | 1.4 s | a warm ring of light behind the tyre, which is what joins the two (B5) |

Film B gets about 3.4 s longer, about 25 s together. The sound is laid anew, on the same beat.

### Film C, the race
| No. | What is wrong | Repair | |
|---|---|---|---|
| C1 | Wind behind the car is a tangle | Only lines that leave cleanly, about 25 instead of 42 | **A** |
| C2 | Feathers from near look like leather, one hardly sees single barbs | Finer barbs, light that runs along them | **A** |
| C3 | Between the turn and the wings (4 s into the take) the lines cross each other in all directions | Left lines go left, right ones right, one after the other | **A** |
| C4 | Around the car there is only black, one does not know where it is | A trace of floor, mist low over the track | B |
| C5 | Gas is a soft cloud, not a jet under pressure | A hard white needle first, then the cloud; bits of ice in it | B |
| C6 | Nose of the car sticks out through the logo when the camera moves sideways | Darker nose, less movement | B |
| C7 | On the desk the belly of the gold is greenish from the blue paper | Warm light from below left | B |
| C8 | Glove has no wear | A little shine at the finger tips, creases | C |
| C9 | The last feather cannot be placed by the visitor | Later, on the page. It falls by itself | C |
| C10 | Photo of the team on the desk | A photo | needs the team |
| C11 | **Ticking from 2 to 3.7 s** (Aditya): each lamp that passes has its own short sound | Out. The lamps are only seen, or one soft long swell | **A** |
| C12 | **No engine** (Aditya: it shall rage) | Fires with the gas, revs up through the ride, screams over us, cut off when time stops | **A** |
| C13 | **Desk is empty** (Aditya marked Leon's desk) | Leon's cutting mat, books, cup with pencils, calipers, rubber, shavings, magnifier, photo of the team (`desk_more.py`, MIT). From NVIDIA's table the idea of a steaming cup and many small parts. Ours: spare wheels, bearings, an empty gas cartridge. Order: all of it round the car, none before it | **A** |
| C14 | Two seconds before the last feather nothing moves | Two beats shorter | B |
| C15 | Names are small and pushed to the left | Larger, beside the wings | B |

**The new ending** (Claude's idea, Aditya's yes on 31 December). Setting down the car stays as it is (Aditya: "nice").
1. *Logo becomes a thing.* The golden logo on black does not cut away: the camera pulls back fast, and it is printed on a black card on the desk (Leon's `act5` 5A, there with a photo). Everything before was *in this room*.
2. The hand sets the car down, as now.
3. *Low over the drawing* (Leon's 5B): the camera runs a hand's breadth above the blueprint towards the car. White lines look like a track, the car grows until it is as large as in film A. About 2 s.
4. *Lamp off, click.* The hand has reached for the lamp. Dark, a thin edge of gold. One heartbeat. Then, very low, the engine: it dreams again. That is the first picture of film A, and the three films are a ring.
5. For the page the lamp goes on again: "Your name here" on the same car.

About 3 s longer, 25 to 26 s together.

### All three
| No. | What is wrong | Repair | |
|---|---|---|---|
| D1 | **Glow and glints are laid on the finished picture.** That is the last trace of "computer" | Keep the raw light, then NVIDIA's lens: soft veil, real glow, fine grain | **A** |
| D2 | Water drops are glass balls | Uneven, wobbling shapes, some drawn out, a wet film on the car itself | B |
| D3 | Dust and mist are nearly missing between the lens and the car | A thin layer, seen only in the light | B |
| D4 | Flicker at full size not tested | Eight pictures in a row, before the one big render | **A** |
| D5 | Holes and jumps in the sound | NVIDIA's checker over all three, before the big render | **A** |
| D6 | Real scratches, fingerprints and dents in the gold are few | | C |

**Not on the list, on purpose:** squashed tyres (ours are hard), solved gas (the tool crashes here, nobody will ask), a face for the person,
more scenes.

## 10. What we reuse
| From | Licence | What | For | State |
|---|---|---|---|---|
| Leon, `escapement` | MIT | Gears, three of his shots, his camera (`cinema/leon/`) | B 2, 6 | runs |
| | | `explode_assemble`, `shot_2B`: hover, dart home in 7 frames, a little too far, back; shake 1, -0.6, 0.35, -0.15, 0.05; lamps dip to a third | B 8 | runs, in our measures |
| | | `shot_2C` bolts, `shot_2F` roar, `spark_burst`, `sheen_card`, `mat_blued` | B 9, 10, light | not yet |
| | | `shot_2G`, `build_voxel_room2`: a hall breaks into pieces | B 11 | not yet |
| | | `act5_desk.py`, `desk.py`, `desk_more.py`, `desk_tex.py`, `act5_carlines.py`: the desk and its blueprints | C 10 | not yet |
| | | 3A beside the wheel, 3G over the lens, 3H the chase | A 1, C 3, C 4 | ideas taken |
| Leon, `city-after-dark` | MIT | People. Poses are ours (`fans.py`) | Crowd | runs |
| Leon, `cube-to-cafe-racer` | MIT | Parts that latch, a pause before the last one | B 8 | not yet |
| Leon, `cinetic`, `earshot` | MIT | Rules for cuts and sound | all | sections 11, 13 |
| NVIDIA, The Watchmaker | Apache 2.0 | The whole watch (`cinema/nvidia/`), with 26 RUBIS and 26 | B 3 to 5 | runs |
| | | `script`, `hand`, `k.cut`: cut stroke by stroke | the names | not yet |
| | | `patina`, `lubricate`, `residues`, `burnish_wheel`: how a thing gets a past | our car | not yet |
| NVIDIA, rally | Apache 2.0 | `optics.py`: lens on real light. `reveal.py`: out through a skin that fades. `simulate.py`: a car's weight, 480 steps a second | all, B 7, C | not yet |
| | | `kit/fitout/wear.py`: rubber, seams, wear, dust. `water/wet.py`: drops, puddles, wet ground. `kit/operate`: seams and wear of gloves | our car, C 10 | `wear.py` runs, rest not tested |
| NVIDIA, `nanolize` kit | Apache 2.0 | `medium`: real smoke, `wet`: rings on water, `filmlook.haze`, `tremble`, `burst.py` for flicker, `TELLS.md` for judging | B 10, C, tests | not yet |
| Freesound | CC0 | Engines, De Kuip stadium, heart, ticks, metal | sound | runs |
| Ours | | Car from its CAD, gold, cuts, garage, arena, `air.bin`, `pressure.bin` | everything | |

- What is copied carries its licence in `cinema/licenses/`, and changed files say so. Their names and logos are never shown.
- NVIDIA's wheels go near the lens, Leon's behind. Leon's fog, made for a game engine, stays out.
- Smoke is calculated by Blender itself (Mantaflow): our machines have no graphics card. For live air on the page, to be checked: `three-windline`, `force-field-vfx`.

### What else NVIDIA has for us
Read on 31 December. "Runs" means tried in our Blender 5.3.1, everything else is only read.

| Their tool | What it knows | Where we use it | State |
|---|---|---|---|
| **Motion:** `tremble.py` | How a camera shakes that is bolted on, carried, or in a car behind. From noise in gusts, never regular | C 1 to 3, A 0, `flank` | read |
| **Motion:** `closeup/perform.py` | What makes a movement alive: a small move back before it starts, outer parts arrive later and swing past, small corrections | the hand, the wings, the parts of film B | read |
| **Motion:** `closeup/contact.py` | Fixes the hand to the car. Over 1 mm of sliding is seen near | C 10 | read |
| **Person:** `kit/operate` | A whole person with 45 bones, suit and gloves with seams, built in 8 s | Seams, folds and leather for the glove of *our* hand. Perhaps the sleeve, never a face | **runs** |
| **Water:** `wet.py` | Drops that sit, grow, run and join. Puddles with rings. Wet edges on concrete | Wet track in C 1 to 3, water around the tyres in A and B | loads, on a curved car body not tried |
| **Gas:** `medium` | Calculated once, then only played back | C 1 | **Blender's gas solver crashes in our version.** Way out: the shaped mist of film B's roar, which works, or a small calculation of our own |
| **Lens:** `lensfilm`, `optics.py` | Lens and film grain on the raw light, one look for all films, changed without rendering again | all three, before the big render | read |
| **Checker:** `qc.py` | Looks at every picture of a film for flicker, jumps, single bad pictures and holes in the sound | every take from now on | **runs,** found a hole in the sound of rough film B |
| **Judge:** `TELLS.md`, `CLOSE.md` | How they find what gives a picture away: beside three real photographs, five faults at most, as things one can see | our wheel, wings, hand | in use |

**Their rules we did not follow yet**
- Every repeated thing has 8 to 12 kinds, one in eight stands clearly out of line. Our crowd and lamps are too regular.
- One lamp in ten is dead, one is dim. No two have the same colour.
- A movement is seen only if it crosses 1 % of the picture. Smaller ones are wasted work.
- Under 2 cm nothing gives the size away: a place without screws, joints and scraps looks like a toy. Our stadium has none.
- The lowest part of everything that stands on the ground is darker and duller.
- Black under a tenth of the picture, their rule for a street at night. We break it on purpose in the dark shots, but not where the car is the subject.

### Commercials we learn from
Ideas and craft only, never pictures. Links checked on 31 December 2026; of the films I saw single pictures and the makers' own words, not the movement.

| Film | What we take |
|---|---|
| [McLaren P1, light painting](https://vimeo.com/49665148) (James Medcraft, Marshmallow Laser Feast) | **The wind draws the car.** One sees no car, only light that runs around it, from the real wind tunnel data. Exactly film C, 4 to 8: **watch this one first.** It has few, thick lines with gaps, and black where the car is |
| [Porsche 911 Turbo S, Encounter](https://vimeo.com/260363413) (Arevera), all calculated | A black car on a black road that one still reads: a cold sky as one large soft surface, one thin warm line. They decided on one word for the whole film: brutality |
| [How to light a car](https://vimeo.com/208515491), Bill Bennett, ASC, on a **model car** ([tools](https://nofilmschool.com/2017/03/how-to-light-car-commercial)) | Two huge soft walls, **warm on one side, cold on the other,** black above, and a black strip as a horizon that the body mirrors. No small lamps on the body. Shutter 0.75 |
| [Ferrari SF-26](https://www.youtube.com/watch?v=SkSrX2rM8jk) | From straight above, a car as a black shape in one band of coloured light. For the highest point of film A |
| [Jaeger-LeCoultre 184](https://www.youtube.com/watch?v=IcVEyjpZB2k) | A dark glove puts the thing on a desk with a few tools, one soft light on the wall behind. The end of film C |
| [Honda, Cog](https://www.youtube.com/watch?v=_ve4M4UsJQo) | One part sets off the next, one always knows where to look. For the closing car in film B |
| [Mercedes, First of a New Kind](https://vimeo.com/224434475) (Sehsucht), all calculated | Show enough, never all. For the first half of film A |

## 11. Rules for pictures and cuts
**Picture**
- Say in five words what it is about. The subject is two of three: brightest, sharpest, most colourful.
- Metal is a mirror. Ask not where the lamp is, but **what the gold sees**. Each sheet of light has one hard and one soft side. Black is placed too.
- Nothing one should see lies more than four stops under the main light. After the crest no shot of film A has less than 5 % gold.
- Simple figures only up to 12 % of the picture's height.
- The world is 25 to 1: the car is five metres long. A thumbprint is 0.8 mm of the car, a person 70 mm, a feather 10 mm (larger where it must be seen). Heavy things move slowly.

**Camera**
- No zoom. Constant speed inside a shot. A small irregular drift, never a sine. Bolted, carried and driven cameras tremble differently.
- Shutter: 0.95 race, 0.75 where a gear or wheel must smear, 0.5 normal, 0.2 where one must read. A gear with six arms stays under 30 degrees a frame, or it seems to turn back.
- Look from 24 to 36 degrees above a wheel, never flat from the side.

**Cuts**
- A cut carries something over in the same place and size, or it lies on an event of the music. Otherwise other side **and** other size.
- Cut on the fastest frame. A white flash only because the crowd takes a photograph.
- Wheel to gear works by three rings, not by spokes: outer edge 95 % of the height, bright ring 64 %, centre 20 %, same speed, darkest picture of the film.

**Machine**
- Touching wheels mesh, neighbours turn against each other, speed by the number of teeth. The tick: back by 1 %, jump in one frame, 7 % too far, back.
- Sparks few and small, 3 to 8 frames, falling, white to orange to red.

## 12. How it feels
One word for each part. If the picture does not give it, it is not done.
| | |
|---|---|
| A | thrill, unease, curiosity, awe, "I think I know", being looked at, breath held, **shock,** pride, "I was there", silence |
| B | pulled in, "did I see that?", wonder, precision, tenderness, "that is us", speed, silence, weight, tight, release |
| C | nerves, violence, speed, held breath, wonder, **"so that is the logo",** a smile |

Colours of light: A cold blue and gold. B gold, blue steel and ruby. C white, then black, then only gold.

## 13. Sound
- The song plays once, in film A. Drop on the crest (beat 24.5, 17.44 s). One beat is 16.48 frames, 0.6865 s.
- Real recordings only, each with a cause one sees. A hit begins on its frame, a rush has its peak on the fastest frame, a rise ends a breath before the hit. At most 45 ms early or 75 ms late.
- Three things at a time: one that is there, one that happens, the song. Before a hit, real silence.
- Our car has no engine, it runs on gas. In film A it dreams of one, at the end of B it roars, in C there is only gas. The page says so clearly, for the judges.
- Loudness -14 LUFS, peaks at -1.5. The last word on every sound is Aditya's.

## 14. Numbers and traps
- **Machines:** twenty, no graphics card, one queue for all projects of the account. `film-data/render.json` in the render repository starts a take.
- **Samples:** full size with 14 kept 96 % of the fine detail, small and enlarged 85 %, in the same time. Not yet tested for flicker.
- **Time:** about 80 s of work for a full-size picture of film A on our own machine here, three at once. All three films are guessed at 1.5 to 2 hours, not measured.
- **Blender 5.3:** curves of an action lie in layers (`_curves`). `import bpy` before `mathutils`. No `bpy.ops` in loops.
- Each frame depends only on its own number. Python's `hash` differs from machine to machine. Ask cameras also for the moment just after the last frame, or powers of negative numbers crash there (`max(0, ...)`).
- Fog everywhere makes milk. Dust like snow looks cheap. Lamps may never show as cards in the wet floor.
- Facts on the page only if the team has confirmed them: 23 parts, 8 g of gas, 20 m, about one second (our prediction is 1.07 s).

**Another reader's advice we keep** (ChatGPT, shown by Aditya): easy skipping, a flicker test, one list that rules all shots (`cut.py`, and the page reads the same).
