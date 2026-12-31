"""Where in the one film there is something to read, in seconds: there a phone shows the whole width of the picture.

python3 tools/read.py <entrance: 0 or 1> <lamps: 0 or 1> [frames of film a]
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cinema"))
import cut

entrance, lamps, long = (int(v) for v in (*sys.argv[1:3], sys.argv[3] if len(sys.argv) > 3 else 0))
a, b, c = (cut.spans(f) for f in ("a", "b", "c"))
begin = sum(cut.ENTRANCE.values()) * entrance
zero = min(first for first, _ in a.values())
end_a = begin + (long or max(first + n for first, n in a.values()) - zero)
end_b = end_a + sum(cut.MACHINE.values()) + cut.EXTRA["lamps"] * lamps
found = [[(begin - 66) / 24, begin / 24, 1.0]] if entrance else []  # the line, while the camera goes back from it
found += [[(begin + a[s][0] - zero) / 24, (begin + a[s][0] - zero + a[s][1]) / 24, 1.1] for s in ("spine", "crest")]
found.append([(end_a + b["names"][0]) / 24, (end_a + b["names"][0] + b["names"][1]) / 24, 1.1])
wings = c["wind"][0] + round(7 * 24 * 60 / cut.BPM)  # from the first feather to the card on the desk
found.append([(end_b + wings) / 24, (end_b + c["card"][0] + 6) / 24, 1.1])
print(json.dumps([[round(v, 2) for v in f] for f in found]))
