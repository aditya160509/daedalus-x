"""Build the public web copy: a folder Vercel can serve as it is.

    NEXT_PUBLIC_HOSTED=1 pnpm --dir apps/cockpit build && uv run python scripts/site.py site

A second folder reuses the results of a site built before, for a change to the app alone:

    uv run python scripts/site.py site old-site

Vercel gives a small, short-lived computer with no CAD kernel, no solver and nowhere to save. So
live answers (races, rules, points, strength) come from the normal API in one Python function, and
everything big or slow is worked out here and saved as plain files:

    public/          the built app, plus hosted/ with the 3D models, CAD and airflow results
    api/index.py     the API, read-only
    src, rulebooks   what the API needs
    data/            the small records it reads
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from daedalus.api import app
from daedalus.paths import REPO_ROOT, data_root

REQUIREMENTS = """fastapi>=0.162.0
numpy>=2.5.4
openpyxl>=3.1.5
pint>=0.26.2
pydantic>=2
python-multipart>=0.0.20
pyyaml>=6
rtree>=1.4.1
scipy>=1.18.1
trimesh>=5.2.0
"""

INDEX = '''"""The API on Vercel: read-only, with its records copied somewhere writable."""

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DATA = Path("/tmp/daedalus-data")
if not DATA.exists():
    shutil.copytree(ROOT / "data", DATA)
os.environ["DAEDALUS_DATA"] = str(DATA)
os.environ["DAEDALUS_READ_ONLY"] = "1"

from fastapi import FastAPI  # noqa: E402

from daedalus.api import app as api  # noqa: E402

app = FastAPI(openapi_url=None)


@app.middleware("http")
async def keep(request, call_next):
    """Vercel keeps finished answers near the visitor. The records only change with a new deploy."""
    answer = await call_next(request)
    live = request.url.path.rstrip("/").endswith(("/health", "/status"))
    if request.method == "GET" and answer.status_code == 200 and not live:
        answer.headers.setdefault("Cache-Control", "public, max-age=0, s-maxage=86400")
    return answer


app.mount("/api", api)
'''

# Slow or large answers, by route. Each is asked once here and served as a file.
DESIGN_FILES = ("display.glb", "source.step")
RUN_FILES = (
    "viz.bin",
    "wake.json",
    "vtk/velocity.json",
    "vtk/velocity.bin",
    "mesh-diagnostics",
)
FIXED = ("oracle/pareto", "oracle/sensitivity")
# The saved results this script makes itself: what the wind tunnel draws out of viz.bin.
SCENE_FILES = {"viz.json": "scene.json", "viz.bin": "scene.bin"}
SCENE_PARTS = {
    "surface": ("positions", "indices", "scalar", "group"),
    "oilflow": ("positions", "offsets", "scalar"),
}
FOREVER = "public, max-age=31536000, immutable"
RUN_RECORDS = ("*.json", "postProcessing/**/*.dat", "viz/*.json")


def _save(client: TestClient, route: str, public: Path) -> bool:
    answer = client.get(f"/v1/{route}")
    if answer.status_code != 200:
        print(f"  left out {route}: {answer.status_code} {answer.text[:90]}")
        return False
    target = public / "hosted" / route
    if not target.suffix:
        target = target.with_name(target.name + ".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(answer.content)
    return True


def _copy(source: Path, target: Path, patterns: tuple[str, ...]) -> None:
    for pattern in patterns:
        for path in source.glob(pattern):
            if path.is_file():
                out = target / path.relative_to(source)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, out)


def _round(values: np.ndarray, step: float) -> np.ndarray:
    """Drop digits nobody can see. A power of two leaves zero bits, which pack away."""
    return (np.round(values.astype(np.float64) / step) * step).astype("<f4")


def _scene(run: Path, meta_path: Path) -> None:
    """viz.bin with only the parts the wind tunnel draws."""
    meta = json.loads(meta_path.read_text())
    data = (run / "viz.bin").read_bytes()
    chunks: list[bytes] = []
    size = 0
    for name, layer in meta["layers"].items():
        for key, ref in list(layer.items()):
            if not (isinstance(ref, dict) and "offset" in ref):
                continue
            if key not in SCENE_PARTS.get(name, ()):
                layer[key] = {**ref, "offset": 0, "length": 0}
                continue
            kind = {"f32": "<f4", "u32": "<u4", "u8": "u1"}[ref["type"]]
            part = np.frombuffer(data, kind, ref["length"], ref["offset"])
            if ref["type"] == "f32":  # a micrometre, or a ten-thousandth of the value shown
                part = _round(part, 2**-20 if key == "positions" else 2**-13)
            raw = part.tobytes()
            layer[key] = {**ref, "offset": size}
            chunks.append(raw + bytes(-len(raw) % 4))
            size += len(chunks[-1])
        layer.pop("scalars", None)
    meta["bytes"] = size
    (run / "scene.bin").write_bytes(b"".join(chunks))
    (run / "scene.json").write_text(json.dumps(meta))


def _results(site: Path) -> None:
    """Work out and save everything Vercel cannot."""
    public, data = site / "public", site / "data"
    root = data_root()
    client = TestClient(app, raise_server_exceptions=False)
    for design in sorted(p.parent for p in root.glob("designs/*/geometry.json")):
        _copy(design, data / "designs" / design.name, ("*.json", "pointsmap/*"))
        for name in DESIGN_FILES:
            _save(client, f"designs/{design.name}/{name}", public)
    for run in sorted(p.parent for p in root.glob("runs/*/daedalus_result.json")):
        _copy(run, data / "runs" / run.name, RUN_RECORDS)
        for name in RUN_FILES:
            _save(client, f"cfd/runs/{run.name}/{name}", public)
    for route in FIXED:
        _save(client, route, public)
    for folder in ("f1", "stress", "factory", "studies"):
        if (root / folder).is_dir():
            shutil.copytree(root / folder, data / folder)
    for store in ("evidence.sqlite3",):
        if (root / store).is_file():
            shutil.copy2(root / store, data / store)


def _answers(site: Path) -> None:
    """Ask everything the pages ask when they open, and save it as one file.

    scripts/site_questions.json lists the questions exactly as the browser sends them. One that no
    longer matches is only slower: the page asks the live server instead.
    """
    kept: dict[str, object] = {}
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(site / "data", folder, dirs_exist_ok=True)
        os.environ |= {"DAEDALUS_DATA": folder, "DAEDALUS_READ_ONLY": "1"}
        client = TestClient(app, raise_server_exceptions=False)
        for ask in json.loads((REPO_ROOT / "scripts/site_questions.json").read_text()):
            method, path, body = ask["method"], ask["path"], ask["body"]
            answer = client.request(
                method, path, content=body or None, headers={"content-type": "application/json"}
            )
            if answer.status_code == 200:
                kept[f"{method} {path} {body}"] = answer.json()
            else:
                print(f"  no saved answer for {method} {path}: {answer.status_code}")
    out = site / "public/hosted/answers.json"
    out.write_text(json.dumps(kept, separators=(",", ":")))
    print(f"  {len(kept)} saved answers, {out.stat().st_size / 1e6:.1f} MB")


def build(site: Path, old: Path | None) -> None:
    if site.exists():
        if not (site / "vercel.json").is_file():
            raise SystemExit(f"{site} exists and is not a site folder")
        shutil.rmtree(site)
    public, data = site / "public", site / "data"
    shutil.copytree(REPO_ROOT / "apps/cockpit/out", public)
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(REPO_ROOT / "src/daedalus", site / "src/daedalus", ignore=skip)
    shutil.copytree(REPO_ROOT / "rulebooks", site / "rulebooks")
    _copy(REPO_ROOT, site, ("LICENSE", "THIRD_PARTY.md"))

    if old:  # a new app over the results already published
        shutil.copytree(old / "public/hosted", public / "hosted")
        shutil.copytree(old / "data", data)
    else:
        _results(site)
    for run in sorted(p.parent for p in public.glob("hosted/cfd/runs/*/viz.bin")):
        _scene(run, data / "runs" / run.name / "viz/viz.json")
    _answers(site)
    rewrites = [
        {
            "source": f"/api/v1/cfd/runs/:run/{name}",
            "destination": f"/hosted/cfd/runs/:run/{scene}",
        }
        for name, scene in SCENE_FILES.items()
    ]
    rewrites += [
        {"source": f"/api/v1/{route}", "destination": f"/hosted/{route}.json"} for route in FIXED
    ]
    rewrites += [
        {
            "source": f"/api/v1/designs/:design/{name}",
            "destination": f"/hosted/designs/:design/{name}",
        }
        for name in DESIGN_FILES
    ]
    rewrites += [
        {
            "source": f"/api/v1/cfd/runs/:run/{name}",
            "destination": f"/hosted/cfd/runs/:run/{name}{'' if Path(name).suffix else '.json'}",
        }
        for name in RUN_FILES
        if name not in SCENE_FILES
    ]
    rewrites.append({"source": "/api/:path*", "destination": "/api/index"})
    config = {
        "$schema": "https://openapi.vercel.sh/vercel.json",
        "framework": None,
        "buildCommand": "",
        "outputDirectory": "public",
        "functions": {"api/index.py": {"maxDuration": 60, "excludeFiles": "public/**"}},
        "rewrites": rewrites,
        "headers": [
            {
                "source": "/hosted/(.*)",
                "headers": [{"key": "Cache-Control", "value": "public, max-age=3600"}],
            },
            # These names change with their content, so browsers never need to ask again.
            *(
                {"source": source, "headers": [{"key": "Cache-Control", "value": FOREVER}]}
                for source in (
                    "/_next/static/(.*)",
                    "/race-game/assets/(.*)",
                    "/cad/(.*).wasm",
                    "/hosted/answers.json",
                )
            ),
        ],
    }
    (site / "vercel.json").write_text(json.dumps(config, indent=2) + "\n")
    (site / "requirements.txt").write_text(REQUIREMENTS)
    (site / ".python-version").write_text("3.12\n")
    (site / "api").mkdir()
    (site / "api/index.py").write_text(INDEX)
    size = sum(p.stat().st_size for p in site.rglob("*") if p.is_file())
    largest = max((p for p in site.rglob("*") if p.is_file()), key=lambda p: p.stat().st_size)
    print(f"{site}: {size / 1e6:.0f} MB, largest {largest} {largest.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
