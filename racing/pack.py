"""List our car in a game package that already holds the circuits: python racing/pack.py <package>"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from car import LIVERIES

package = Path(sys.argv[1])
manifest = json.loads((package / "mod.json").read_text())
manifest["cars"] = [
    {
        "id": "garuda",
        "title": "Garuda NF26",
        "sub": "Our car at full size, on 2026 F1 physics",
        "badge": "Garuda",
        "classId": "f1",
        "year": 2026,
        "physics": "f12026-car",
        "model": "cars/garuda/car.glb",
        "sound": {"car": "lc26"},
        "skins": [
            {"id": k, "name": f"#{num} {name}", "swatch": [one, two], "files": ["body.png"]}
            for k, (name, one, two, num) in LIVERIES.items()
        ],
    }
]
manifest["credit"] = {
    "author": "Daedalus X",
    "url": "https://github.com/aditya160509/daedalus-x",
    "license": "AGPL-3.0",
    "licenseUrl": "https://www.gnu.org/licenses/agpl-3.0.html",
}
(package / "mod.json").write_text(json.dumps(manifest, indent=2))
