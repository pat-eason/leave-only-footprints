#!/bin/zsh
# tools/shot.sh <outdir> <views...>  — renders views, prints timings and unique errors
cd "$(dirname "$0")/.."; mkdir -p $1; timeout 100 godot --path game -s tests/shot.gd -- "$@" > $1/log.txt 2>&1
grep -vE "^\s*$|^Godot|^Metal|^OpenGL|backtrace|^ +\[|^ +at:" $1/log.txt | sort | uniq -c | sort -rn | cut -c1-230 | head -${N:-22}
