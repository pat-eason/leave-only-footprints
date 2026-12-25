#!/bin/zsh
# usage: build_characters.sh <ual.gltf> [parts]     pictures first (the bodies read their colours), then both bodies. With "parts" the skeleton and clips are left alone.
cd "$(dirname "$0")/.."; L=${TMPDIR:-/tmp}; O=$PWD/game/assets/characters; M=$PWD/assets_src/mh/data; K="Traceback|Error|line "
if [ "$2" != parts ]; then blender --factory-startup -b --python tools/blender/build_character_textures.py -- $M $O > $L/char_tex.log 2>&1; grep -E "$K" $L/char_tex.log | grep -v mpfb; fi
for k in male female; do blender --factory-startup -b --python tools/blender/build_characters.py -- $k "$1" $M $O $2 > $L/char_$k.log 2>&1; grep -E "WROTE|$K" $L/char_$k.log | grep -v mpfb; ls $O/parts/${k}_*.glb | wc -l; done
timeout 600 godot --headless --path game --import > $L/char_import.log 2>&1; grep -E "ERROR|WARNING" $L/char_import.log | sort | uniq -c | head
