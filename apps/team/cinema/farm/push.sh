#!/bin/bash
# push.sh '<render.json>' "message": code and order to both farms
set -e; cd "$(dirname "$0")"
rm -rf render/apps/team/cinema; cp -r ../apps/team/cinema render/apps/team/cinema; rm -rf render/apps/team/cinema/__pycache__; rm -rf render/apps/team/fonts; cp -r ../apps/team/fonts render/apps/team/fonts; rm -rf render/film-data/skies/*puresky*; cp data/silverstone.npz data/oaks.npz data/flow.npz data/driver.blend data/booth.blend data/verge.blend data/visor.npz data/hall.blend render/film-data/; mkdir -p render/film-data/photos; cp data/photos/*.jpg render/film-data/photos/; cp data/tools.blend data/cuts.npz render/film-data/; cp data/skies/overcast_soil.exr data/skies/storm.exr data/skies/arcs.exr data/skies/skies.json render/film-data/skies/
echo "$1" > render/film-data/render.json
T=${TRAILER:+$'\n\n'$TRAILER}  # lines for the end of the commit message, if the session wants them
git -C render add -A; git -C render commit -qm "$2$T"; git -C render push -q origin film 2>&1 | grep -v remote || true
echo "$(date -u +%FT%TZ) $2 | $(git -C render rev-parse HEAD)" >> ../apps/team/film-data.txt
git -C .. add apps docs .github; git -C .. commit -qm "$2$T"; git -C .. push -q origin film-v3-c 2>&1 | grep -v remote || true
git -C render log --oneline -1; git -C .. log --oneline -1
