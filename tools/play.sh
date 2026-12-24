#!/bin/zsh
# tools/play.sh <script> <outdir> [--headless]  — automated playthrough, prints checks and unique errors
cd "$(dirname "$0")/.."; if [ -z "$NOCHECK" ]; then g=$(python3 tools/gdcheck.py 2>&1); case "$g" in *bad=0*) ;; *) echo "$g"; echo "compile errors, not running"; exit 1;; esac; fi; mkdir -p $2; timeout ${T:-110} godot $3 --path game res://tests/play.tscn -- $1 $2 > $2/$1.txt 2>&1
grep -E "^  |^PLAY|^\(" $2/$1.txt | grep -vE "^ +(at:|\[)" ; echo "--- errors"; grep -A1 -E "ERROR|WARNING" $2/$1.txt | grep -vE "^--" | paste - - | sort | uniq -c | sort -rn | cut -c1-260 | head -${N:-20}

n=$(grep -c "SCRIPT ERROR" $2/$1.txt); if grep -q "^PLAY $1 done, checks=[1-9][0-9]* fails=0" $2/$1.txt && [ $n -eq 0 ]; then echo "RESULT $1 PASS"; else echo "RESULT $1 FAIL (script errors: $n, or a failed check, or it never finished)"; exit 1; fi
