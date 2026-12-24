#!/bin/zsh
# usage: build_characters.sh <ual.gltf>
cd "$(dirname "$0")/.."; L=${TMPDIR:-/tmp}
for k in male female; do (blender --factory-startup -b --python tools/blender/build_characters.py -- $k "$1" $PWD/assets_src/mh/data $PWD/game/assets/characters/explorer_$k.glb > $L/char_$k.log 2>&1; grep -E "WROTE|Traceback|Error:" $L/char_$k.log) & done; wait
