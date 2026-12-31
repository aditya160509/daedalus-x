# Sound

The music (`ember`, `wings`, `pad`, `pulse`, `spark`, `hit`, `rise`, `pass`) is our own. `tools/score.py` writes it.

The recordings are CC0 1.0, cut and levelled by Leon Lin for "This House Doesn't Exist"
(https://github.com/Leonxlnx/this-house-doesnt-exist), whose CREDITS.md lists every source:

- `metal0`: dropped cutlery, Freesound 86141 and 86142 by acrober, 419972 by 14G_Panska_Kaminkova_A
- `air`: Freesound 50751 by RutgerMuller
- `burst`: Freesound 370339 by devilqube
- `latch0`, `latch1`, `close`, `set0`, `roll`, `tick`: door, car door, drawer and key recordings from the same list

`run` is the team's own remix with its drums taken out. `tools/beat.py` replaces them with drums made
from sine waves, noise and the CC0 recordings above. Nothing of the original drum recording is in it.

# The hand

`film/hand.bin` is made by `tools/hand.py` from "3D Human Hand Model", CC0 1.0,
https://willitblender.dev/assets/1fda09d0-bcdd-4696-a555-aff3022443ea

- `heart.mp3`: the same recording as in the films, see `../../cinema/recordings/CREDITS.md` (CC0).
- `ting.mp3`: made by `bell` in `../../cinema/mix_c.py`, our own.

The call at the start lights (`cinema/call.mp3`, in the film) is a computer voice: Kokoro 82M by hexgrad, Apache 2.0, preset voice `bm_george`,
made into a stadium loudspeaker by `cinema/call.py`. It copies no real commentator and uses no recording of a race.
