#!/bin/bash
# sheet.sh folder shot wide columns out: all pictures of a shot on one sheet
rm -rf out/sheet; mkdir -p out/sheet; for f in $1/$2/*.png; do convert $f -resize $3x -gravity northwest -fill white -pointsize 18 -annotate +5+3 "$(basename $f .png)" out/sheet/$(basename $f .png).jpg; done; montage out/sheet/*.jpg -tile $4x -geometry +2+2 $5
