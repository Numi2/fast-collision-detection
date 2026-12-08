#!/bin/bash
set -euo pipefail
cd "${1:?Pass the build directory}/bin"
out="${OUT:-$PWD/results}"
mkdir -p "$out"
for i in 1 2 3 4 5;do
 case "$i" in
  1) modes="FastCollision LeafSpeed Original";;
  2) modes="LeafSpeed Original FastCollision";;
  3) modes="Original FastCollision LeafSpeed";;
  4) modes="LeafSpeed FastCollision Original";;
  5) modes="FastCollision Original LeafSpeed";;
 esac
 for m in $modes;do "./Score$m" --json "$out/score-$i-$m.json" >"$out/score-$i-$m.log";done
done
