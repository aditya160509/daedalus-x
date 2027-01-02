#!/bin/bash
# finish.sh <name> <folders, newest first>: calm flicker (never in the watch), join with the gold entrance, sound, one mp4
set -e; cd "$(dirname "$0")"; N=$1; D=$2; C=../apps/team/cinema; V=${VENV:-/tmp/claude-0/s/838329603328/scratchpad/sttenv/bin/python}
rm -rf calm; mkdir -p calm/in
for s in $(python3 -c "
import sys,os;sys.path.insert(0,'$C');os.environ['FILM']='v3';import cut
w='feather click tick heart names teeth anchor balance train flight'.split()
print(*[('m_'+s[2:] if s[:2]=='n_' else s) for s,_ in cut.THIRD if s not in w])"); do
  mkdir -p calm/in/$s; for d in $(echo $D | tr ',' '\n' | tac); do [ -d $d/$s ] && for f in $d/$s/*.png; do ln -sf "$(realpath $f)" calm/in/$s/; done; done; echo $s; done | xargs -P 4 -I{} $V $C/steady.py calm calm/in/{} calm/{}
blender/bin/python join3.py calm,$D,ready --gold
ffmpeg -nostdin -v error -y -r 24 -i f3/%05d.png -i ${SOUND:-out/mixgb.wav} -c:v libx264 -crf 17 -preset medium -pix_fmt yuv420p -x264-params aq-mode=3 -c:a aac -b:a 256k -shortest -movflags +faststart out/$N.mp4
ffprobe -v error -show_entries format=duration,size -of csv out/$N.mp4; ffmpeg -nostdin -hide_banner -i out/$N.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:" | tail -2
