#!/usr/bin/env bash
# Everything the film needs, in one go. Run it from the root of the repository; safe to run again.
#
#   bash apps/team/cinema/setup.sh
#
# It fills film-work/, which git ignores:
#   ref/escapement  Leon Lin's film          ref/watch     NVIDIA, The Watchmaker
#   ref/nanolize    NVIDIA's lesson cards    ref/rally     NVIDIA, the rally car
#   ref/rallybench  water, evening light, wet road (MIT)
#   ref/firsttracks air put on after the render (MIT)
#   ref/windowseat  clouds and drops without a graphics card (MIT)
#   ref/castle      Leon's sky and woods (MIT)
#   ref/f1round2    a Formula 1 film of code: stands, fences, people, trees (GPL 3)
#   ref/formularacing  Silverstone from the open map (MIT, data ODbL)
#   ref/manhattan, ref/amber   steam and roofs; cup and table (MIT)
#   ref/nv-...      all other films of NVIDIA (Apache 2.0)
#   render          the second repository, whose twenty machines render
#   data            car.npz, cuts.npz, crest.png, mark.png
#   blender         Python with Blender 5.3.1
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
mkdir -p film-work/ref
cd film-work
export GIT_LFS_SKIP_SMUDGE=1

get() { # folder, address, branch
  [ -d "$1/.git" ] || git clone -q --depth 1 ${3:+-b "$3"} "$2" "$1"
  echo "$1 $(git -C "$1" log -1 --format='%h %s' | cut -c1-70)"
}
get ref/escapement https://github.com/Leonxlnx/escapement
get ref/watch https://github.com/NVlabs/nanolize code2video-watchmaker
get ref/rally https://github.com/NVlabs/nanolize code2video-rally
get ref/nanolize https://github.com/NVlabs/nanolize
get ref/rallybench https://github.com/matthewthedude/rallybench-film
get ref/firsttracks https://github.com/RWitzner/first-tracks-ski-film
get ref/windowseat https://github.com/elcronos/window-seat
get ref/castle https://github.com/Leonxlnx/castle-cinematic
get ref/f1round2 https://github.com/aipulsedaily/f1-round2
get ref/formularacing https://github.com/Berkay2002/formula-racing
get ref/manhattan https://github.com/Prithvi-Web/cinematic-city-blender
get ref/amber https://github.com/KhademOHAli1/amber-window
# all films of NVIDIA (Apache 2.0), each in its own branch
for film in apollo-11 black-hole concorde fish-market last-bowl pear-tree projection-booth pyramids relay-station robot-badminton space-elevator street-corner-after-rain; do
  get "ref/nv-$film" https://github.com/NVlabs/nanolize "code2video-$film"
done
# of this one only Silverstone is wanted, not its 500 MB
[ -f ref/opentrack-silverstone.geojson ] || curl -fsSL -o ref/opentrack-silverstone.geojson \
  https://raw.githubusercontent.com/chendo/opentrackdata/main/web/data/silverstone.geojson
get render https://github.com/krishna31102004/blender-render-repo film
git -C render pull -q --ff-only origin film || echo "render could not be brought up to date: look at it before you go on"

mkdir -p data
[ -f data/tum.csv ] || curl -fsSL -o data/tum.csv https://raw.githubusercontent.com/TUMFTM/racetrack-database/master/tracks/Silverstone.csv
cp -r render/film-data/{skies,surfaces,photos} data/
cp render/film-data/*.npz render/film-data/*.blend render/film-data/*.png render/film-data/sounds/*.mp3 data/
cp -r ../apps/team/cinema/farm/. .   # orders, fetching, joining, checks: they run here, in film-work
mkdir -p out/log
[ -f data/f2002.mp3 ] || echo "MISSING: data/f2002.mp3, Aditya's recording of the Ferrari engine. Ask him for it; without it there is no sound."

if [ "$(uname)" = Linux ] && [ "$(id -u)" = 0 ] && ! ldconfig -p | grep -q libXxf86vm; then
  apt-get update -qq || true
  apt-get install -qq -y libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 \
    libsm6 libice6 ffmpeg > /dev/null
fi
[ -x blender/bin/python ] || uv venv -q --python 3.13 blender
uv pip install -q --python blender/bin/python bpy==5.3.1 numpy scipy pillow OpenEXR

blender/bin/python ../apps/team/cinema/shoot.py data/car.npz data out crest --at 0.51 --wide 96 --samples 1 \
  | tail -1
echo "Ready. Now read docs/team-site/SITE-FILM.md, section F43 first"
