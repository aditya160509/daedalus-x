"""Run the API: `uv run daedalus-api` (binds to localhost only).

If the cockpit has been built (`pnpm build`), the same process serves it too, so viewing the
app needs no Node server.
"""

import uvicorn
from fastapi.staticfiles import StaticFiles

from daedalus.api import app
from daedalus.paths import REPO_ROOT

COCKPIT = REPO_ROOT / "apps/cockpit/out"


def main() -> None:
    if COCKPIT.is_dir():
        app.mount("/api", app)  # the cockpit calls /api/v1/...; next dev proxies the same path
        app.mount("/", StaticFiles(directory=COCKPIT, html=True))
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
