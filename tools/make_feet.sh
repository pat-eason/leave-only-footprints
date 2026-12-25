#!/bin/zsh
# tools/make_feet.sh   works out the contact shadow of every model used in the stages. Run it after adding or changing models.
set -e; cd "$(dirname "$0")/.."; d=$(mktemp -d); NOCHECK=1 T=300 tools/play.sh feet $d --headless | grep -E "^  (feet|FAIL)|RESULT|SCRIPT"
ffmpeg -loglevel error -y -f rawvideo -pix_fmt gray -s 1280x1280 -i $d/feet.raw game/assets/generated/feet.png; ls -la game/assets/generated/feet.*
