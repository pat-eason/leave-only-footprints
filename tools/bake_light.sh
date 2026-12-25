#!/bin/zsh
# tools/bake_light.sh <stage> [samples]   path-traces a stage's daylight. Run it after changing the building, its props or their materials. About 10-15 minutes.
set -e; cd "$(dirname "$0")/.."; id=${1:-ashby}; spp=${2:-128}; d=${LIGHT_DIR:-$(mktemp -d)}; mkdir -p $d; export STAGE=$id OUT=$d NOCHECK=1 T=300
tools/play.sh lightexport $d/log --headless | grep -E "^  (items|tri|FAIL)|RESULT"
blender -b --factory-startup -P tools/blender/bake_light.py -- $d $spp | grep -E "^page|Error|built"
blender -b --factory-startup -P tools/blender/finish_light.py -- $d | grep -E "^page|^probes|Error"
tools/play.sh lightpack $d/log | grep -E "^  (saved|FAIL)|RESULT"
tools/play.sh lightprobes $d/log | grep -E "^  (lit|FAIL)|RESULT"
