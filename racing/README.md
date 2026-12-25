# Racing data

- `circuits.py` turns open data into the 25 real circuits of the race game (`apps/race`).
- `car.py` turns one of our designs into a full-size body for the game.
- `gps/` holds four fast qualifying laps per circuit and the official corner positions.

The laps come from [OpenF1](https://openf1.org) (CC BY-NC-SA 4.0) and the corner positions from
[MultiViewer](https://multiviewer.app). Road shape and widths come from the
[TUMFTM racetrack database](https://github.com/TUMFTM/racetrack-database) (LGPL-3.0). `gps/` and the
circuit file made from it stay under CC BY-NC-SA 4.0: credit, no commercial use, same licence.
None of these projects is part of or approved by Formula 1.
