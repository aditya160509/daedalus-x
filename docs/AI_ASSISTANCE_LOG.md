# AI Assistance and Verification Log — Team Garuda

Daedalus X already builds the **software** part of this log automatically from git history (every commit with an AI co-author trailer), served at `/v1/evidence/ai-log.csv`. That only covers code. This file covers everything else: car design, CFD set-up, rules reading, supplier research and writing. Hand in both together.

World Finals 2026 judging asks every team that used AI to hand in this log. If it is missing, the affected judging categories are capped at 80%. Check the column list against the official World Finals template when it is published for 2027 and copy the rows across if the template differs.

**Rules we follow**

1. One row per piece of work where an AI tool did more than fix spelling.
2. "How we checked it" must name a real check: a hand calculation, a CFD run, a measurement, a test, a source document. "Read it and it looked right" is not a check.
3. The person in "Checked by" owns the result. If nobody on the team can explain it, it does not go in the portfolio.
4. Keep prompts and raw AI output in `evidence/ai/` with the row ID as the file name, so a judge can see exactly what the tool gave us and what we changed.

| ID | Date | Team member | AI tool | What we asked for | What we used from it | What we changed or rejected | How we checked it | Checked by | Portfolio / evidence link |
|---|---|---|---|---|---|---|---|---|---|
| AI-001 | | | | | | | | | |
| AI-002 | | | | | | | | | |
| AI-003 | | | | | | | | | |

**Rows we already know we need** (fill in the details, dates and evidence links):

| ID | Area | What to record |
|---|---|---|
| AI-0xx | Car design | AI-suggested geometry changes (tether channel, nose module, wing mounts, sidepods): which ones were kept, and the CFD runs that decided it |
| AI-0xx | CFD | Help setting up the OpenFOAM cases and the independent Spalart-Allmaras check against the Daedalus k-omega SST pipeline |
| AI-0xx | Rules | Help reading the India NF and World Finals technical regulations; each claimed limit checked against the PDF page that FORGE cites |
| AI-0xx | Bearings | Supplier and part research (myonic hybrid MR63 bearings); dimensions checked against the supplier datasheet |
| — | Software | Comes from `/v1/evidence/ai-log.csv`; add the team's review note to each row before printing |
| AI-0xx | Writing | Emails, portfolio text and resume lines drafted with AI help; facts checked by the named team member |
