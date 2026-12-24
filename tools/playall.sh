#!/bin/zsh
# tools/playall.sh <outdir> [scripts...]  — every scripted playthrough, headless, 3 at a time. Exit 1 if any fails.
cd "$(dirname "$0")/.."; python3 tools/gdcheck.py | tee /dev/stderr | grep -q "bad=0" || { echo "compile errors, not running"; exit 1; }; o=$1; shift; mkdir -p $o; q=($@); [ ${#q} -eq 0 ] && q=(entry keys upstairs attic floors coop saves pad solo)
print -l $q | xargs -P 3 -I{} sh -c "NOCHECK=1 T=100 N=8 tools/play.sh {} $o --headless > $o/{}.sum 2>&1"
for n in $q; do echo "== $n"; grep -vE "GDScript backtrace|Parameter \"material\" is null|leaked at exit|still in use at exit" $o/$n.sum; done; ! grep -hq "RESULT .* FAIL" $o/*.sum
