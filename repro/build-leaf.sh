#!/bin/bash
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
dest=${1:?Pass a new directory}
mkdir "$dest"
cd "$dest"
git clone -q https://github.com/LuckyIYI/fast-collision-detection.git joined
git -C joined checkout -qd 149dc33a753974b044cf053ee772fe79e0456fd1
mkdir lab
git -C joined archive 831696c6dd470eb69295e724fd0ea81779831c4a | tar -xf - -C lab
(cd lab && git apply "$scripts/leaf-harness.diff")
python3 "$scripts/leaf-screen.py"
res=lab/Sources/FastCollision/Resources
for entry in StKnn:st GridHash:grid;do
    xcrun -sdk macosx metal -std=metal3.0 -ffast-math "$res/${entry%:*}.metal" -o "leaf/${entry#*:}.metallib"
done
swift build --package-path lab -c release --product fcd-bench
cp lab/.build/release/fcd-bench leaf/lab
