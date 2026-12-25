"""The API on Vercel: read-only, with its records copied somewhere writable."""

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
