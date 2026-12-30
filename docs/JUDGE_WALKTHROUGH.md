# Judge walkthrough: Daedalus X in 8 minutes

Use this order at the pit display and in the verbal presentation. Each stop names the World Finals 2026 judging row it earns points in, the page to open and the single sentence to say. Practise it with a stopwatch. If something won't load, open **Frozen demo** (`/demo`), which works offline.

| # | Time | Page | What to show | What to say | Judging row it backs |
|---|---|---|---|---|---|
| 1 | 0:00 | Pit Wall `/` | The sealed prediction card and its SHA-256 fingerprint | "We locked our race-time prediction before this event. Here is the fingerprint; we'll reveal it against our real time." | Verbal · Innovation; D&E · Testing |
| 2 | 0:45 | Design Studio `/design` | Open the Garuda car and press **Save as design** | "Every design starts here and is saved with a hash, so every later number traces back to one exact CAD file." | D&E · 3D Modelling; D&E · Design Process Evaluation |
| 3 | 1:30 | Pit Wall → Legal panel, season **World Finals 2026** | FORGE results for the saved car | "FORGE checks the World Finals 2026 technical regulations, with the page number for each rule. It caught our rear wheel gap at 30.3 mm against the 34 mm minimum, so we narrowed the rear wheels before manufacture." | Scrutineering; D&E · Design Process Evaluation |
| 4 | 2:30 | Wind Tunnel `/simulate` | The CFD run for the car, the mesh study and the flow view | "Real OpenFOAM CFD with a moving ground and rotating wheels. We checked it with a second, independent turbulence model and the two agree within a few percent." | D&E · Computer Aided Analysis |
| 5 | 3:30 | Pit Wall → design change history | v2 → narrow rear wheels, v2 → sidepods: drag and race time before and after | "Two changes, each proven by analysis: we only kept a change when CFD and the race model both said it was faster." | D&E · Computer Aided Analysis; D&E · R&D |
| 6 | 4:30 | Pit Wall → ORACLE aero map | The ★ next design and the benchmark against random testing | "ORACLE learns from our CFD runs and picks the next design to test, so we needed fewer runs to find low drag." | D&E · R&D; Verbal · Innovation |
| 7 | 5:30 | Test Lab `/lab` | Physical test data (launch, wheel spin-down, load tests) next to the model | "Our model is calibrated against our own track and bench tests, not just simulation." | D&E · Testing |
| 8 | 6:30 | Race `/race` | The race-time prediction with its Monte Carlo spread | "Drag goes in, race time comes out, with an error band from our measured variation." | Racing; D&E · Testing |
| 9 | 7:15 | Evidence log (press **E**) | Re-check every hash | "Any number in our portfolio can be traced to the file and run that made it, and the app can prove none were edited." | Project Management; Verbal · Innovation |
| 10 | 7:45 | Pit Wall | Type the real race time and press **Reveal** (at the event) | "This is the moment: our sealed prediction against the real result." | Verbal · Innovation |

**Don't open in front of judges:** the race game, Night GP or anything else that isn't on this list. Judges score the engineering; extras take time away from it.

**Before every event**

- [ ] Season set to **World Finals 2026** on the Legal panel.
- [ ] The prediction is sealed and its fingerprint is printed in the portfolio.
- [ ] Frozen demo opens offline on the pit display laptop.
- [ ] The AI Assistance and Verification Log (`docs/AI_ASSISTANCE_LOG.md`) is complete and printed.
