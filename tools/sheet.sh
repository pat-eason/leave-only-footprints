#!/bin/zsh
# tools/sheet.sh <dir> <cols> name1 name2 ... -> <dir>/all.jpg contact sheet
d=$1; c=$2; shift 2; rm -rf $d/.sh; mkdir -p $d/.sh; i=0
for n in $@; do ffmpeg -v error -y -i $d/$n.jpg -vf scale=800:450:force_original_aspect_ratio=decrease,pad=800:450 $d/.sh/$(printf %02d $i).png; i=$((i+1)); done
ffmpeg -v error -y -i $d/.sh/%02d.png -vf tile=${c}x$(( (i+c-1)/c )) -frames:v 1 $d/all.jpg
