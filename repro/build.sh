#!/bin/bash
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
mkdir "${1:?Pass a new build directory}"
cd "$1"
mkdir bin base swept mask
git clone -q https://github.com/LuckyIYI/fast-collision-detection.git history
parent=f5e11f4586ed38a2d36c60f9717b68872225fdca
for dst in base swept mask; do git -C history archive "$parent" | tar -xf - -C "$dst"; done
(cd swept && git apply "$scripts/swept-union.patch")
(cd mask && git apply "$scripts/leaf-mask.patch")
cp "$scripts/replay.swift" .
SOURCE_BASE="$PWD/base" SOURCE_SWEEP="$PWD/swept" SOURCE_SPEED="$PWD/mask" python3 "$scripts/production.py"
