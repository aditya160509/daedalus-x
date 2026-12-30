# Why Daedalus X is an innovation

**One line:** most F1 in Schools teams design a car, test it once and *hope*. We **predict our race time before we race, lock that prediction away with a fingerprint, and then check it in front of the judges.** Everything else in the app exists to make that prediction good and to prove it is honest.

---

## 1. The problem every team has

A normal team works like this:

1. Draw the car in CAD.
2. Maybe run one CFD simulation and take a nice picture of it.
3. Make the car, race it, and see what happens.

Three things go wrong:
- **Guessing.** Changes are picked by gut feel ("make the wing thinner?"), not by data.
- **No link.** CAD, CFD, rules and race times live in separate tools and folders. Nobody can say *which* CFD run belongs to *which* car.
- **No proof.** A judge can't tell whether a graph was made before or after the race, or whether a number was edited.

## 2. What we do differently: five ideas

### A. Sealed prediction: we predict, then prove it

Before racing, the app predicts our race time with an error band (for example **0.789 s ± 0.010 s**). It turns that prediction into a **SHA-256 hash**, a digital fingerprint, and records it. The hash can't be changed later without everyone noticing.

At the event we type in the real time and press **Reveal**. The app shows ✓ if the real time landed inside our band and ✗ if it didn't.

*Why it's new:* teams usually show results after the race. We commit **before**, so the result can't be faked. This is how real science works (pre-registration), applied to F1 in Schools.

### B. ORACLE: the computer picks the next design to test

CFD runs are slow, so you can only afford a few. ORACLE is a small machine-learning model (a **Gaussian process**) that learns how 4 design choices affect drag:
- front wing angle
- body taper
- nose height
- rear wing chord

After each run it uses **expected improvement**, the same method used to tune real race cars and AI models, to pick the single most useful design to test next. It shows this on an **aero map** (a heat map of predicted drag) with a ★ on the next design.

**Proof it works:** we benchmark ORACLE against random testing with the **same number of runs**. ORACLE finds lower drag faster, and the chart is on the Pit Wall.

*Honest note:* until our own CFD runs are loaded, ORACLE uses clearly labelled **synthetic** data. The app shows a "synthetic" badge until real runs replace it.

### C. FORGE: the rulebook built into the CAD

FORGE checks the **STEM Racing India NF 2025-26** regulations (80 rule entries) and the **World Finals 2026** technical regulations (82 entries: 48 g minimum mass, 34 mm rear wheel gap, 3 mm safety zone, the new halo test and the optional pit stop), each linked to its source page. When a design is saved, it checks the dimensions supported by the CAD and marks each rule **CAD pass / at risk / CAD fail / manual review**, with its margin and units. Rules without a supported measurement stay manual.

On the imported **`orbit_v2` CAD**, FORGE reports a **33.00 mm gap between the front wheels**, below the **38.00 mm minimum** in **T7.2.1, page 29**: a **−5.00 mm CAD margin**. The rule lists 2.5 points per mm per axle, so this flags **12.5 points of potential penalty**. It needs checking on the manufactured car; it is not an official penalty or a measured result.

*Honest by design:* rules that need a scale or ruler (mass, tether guide) are never shown as green. They stay "manual review".

### D. One connected pipeline: CAD → rules → CFD → race

Everything is in one app and linked:

| Step | What happens | Open source we built on |
|---|---|---|
| **Design** | Full CAD in the browser. Open our car, edit it, press **Save as design**. | Chili3D (AGPL), OCCT kernel |
| **Rules** | FORGE checks the saved design automatically | our own |
| **Wind tunnel** | Real OpenFOAM CFD (k-ω SST, moving ground), ParaView-style live 3D viewer, photo-quality renders | OpenFOAM, vtk.js, PyVista |
| **Optimise** | ORACLE learns from each run and picks the next | our own (NumPy/SciPy) |
| **Race** | Race simulation turns drag into a race time, with a Monte Carlo spread, timing tower and reaction trainer | our own |
| **Report** | A one-click PDF engineering report and a presenter mode for judges | Typst |

*Why it's new:* commercial tools like SolidWorks, Ansys and STAR-CCM+ each do one step and cost thousands. We connected the whole chain for free, and it runs in a browser.

### E. Evidence trail: every number can be traced

Every design, CFD run, file and prediction is stored with a **hash** and a timestamp in an evidence log, and press **E** in the app to see it. Any number in the report can be traced back to the exact file and run that produced it. The app can re-check every hash to prove nothing was edited.

## 3. How this scores points (World Finals 2026 judging, 1000 points)

The World Finals 2026 judging guide has no separate "innovation award" points: innovation is scored as the **Innovation** row (0–20) inside the Verbal Presentation, and the rest of the value shows up in the Design & Engineering portfolio rows. The discretionary awards (Innovative Thinking, Research and Development) come on top. So every feature below must point at a row.

| Judging row (max) | What judges want | How Daedalus X backs it |
|---|---|---|
| D&E · Computer Aided Analysis (20) | Design improvements proven by analysis, not just pictures | Two changes proven end to end: CFD drag and race time before and after (see `docs/proven-changes/`); independent second turbulence model as a check |
| D&E · Research & Development (20) | A clear method for choosing what to try next | ORACLE picks the next CFD run; benchmark against random testing; becomes real once it learns from accepted Garuda runs |
| D&E · Testing (20) | Virtual **and** physical testing, compared | Sealed prediction against the real race time; Test Lab data used to calibrate the race model |
| D&E · Design Process Evaluation (20) | Honest look back at what worked and why | Design change history with the evidence log; FORGE findings that changed the car (rear wheel gap) |
| D&E · 3D Modelling (20) | Real CAD of the whole car | In-browser CAD linked to every later number by hash |
| Scrutineering (160) | A legal car | FORGE checks the **World Finals 2026** technical regulations (82 rules with page numbers), not only the India NF set |
| Verbal · Innovation (20) | Something new, explained clearly | Sealed SHA-256 prediction and reveal, done live; the connected CAD → rules → CFD → race loop |
| Project Management (90) | Evidence of planning and decisions | Evidence log and timeline of every decision |
| Racing (250) | A fast car | Lower drag found with fewer runs |
| All categories | **AI Assistance and Verification Log** is mandatory where AI was used; without it the affected categories are capped at 80% | `docs/AI_ASSISTANCE_LOG.md` |

## 4. What to say to a judge (30 seconds)

> "Daedalus X connects CAD, India NF rule checks, CFD and race prediction. FORGE flagged a 33 mm front-wheel gap in our imported example CAD against the 38 mm minimum. That is a CAD finding, still to verify on a manufactured car. Our optimiser proposes the next test; its current benchmark is synthetic. We can seal a predicted race-time interval before a run, then reveal it against the measured result."

## 5. Honest limits (judges respect this)

- ORACLE currently runs on **synthetic data**. It becomes fully real once our long CFD runs (L1–L5) finish.
- CFD is a **simulation**. We say "predicted" and show error bands, never "exact".
- Mass and tether-guide rules still need a **physical** check.
- Still to build: ORACLE generating the CAD geometry automatically, a CFD run wizard, and an evidence graph.

## 6. Where to see each thing in the app

- **Pit Wall:** score, aero map, ORACLE vs random, sealed prediction, rules, hero flow image
- **Design Studio:** CAD, Inspect, Rules
- **Wind Tunnel:** Flow, 3D Flow, Render, Forces, Convergence, Mesh
- **Race:** Replay, Telemetry, Spread, Ghost, Start (reaction trainer)
- **E** key: evidence log · **P** key: presenter mode · **Report PDF** link on the Pit Wall

Code: https://github.com/aditya160509/daedalus-x (open source, AGPL-3.0)
