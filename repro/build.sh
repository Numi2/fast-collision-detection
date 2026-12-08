#!/bin/bash
set -eu
scripts=$(cd "$(dirname "$0")" && pwd)
dest=${1:?Pass a new build directory}
mkdir "$dest"
cd "$dest"
cp "$scripts/"{driver.swift,read-driver.swift,st-driver.swift,prep.py,prep-read.py,cross.py,low.py,change.patch,readback.patch} .
git clone -q https://github.com/LuckyIYI/fast-collision-detection.git src
git -C src checkout -qd 7947feef33b28eebd71503308e828cee6b5a2a00
git -C src fetch -q https://github.com/Numi2/fast-collision-detection.git refs/heads/evidence/stknn-sleeve-pre-direct-neighbor-merge:refs/remotes/origin/pr-35
git -C src fetch -q origin fa277e209ca67615bf6c6e3c1638044ef892c915:refs/remotes/origin/pr-36
mkdir readback
git -C src archive HEAD | tar -x -C readback
(cd readback && git apply ../readback.patch)
mkdir -p bin/lib
res=src/Sources/FastCollision/Resources
for cfg in 4:0 8:1;do
    xcrun -sdk macosx metal -std=metal3.0 -ffast-math -DBVH8_TOP_K="${cfg%:*}" -DBVH8_SWEPT="${cfg#*:}" "$res/Bvh8.metal" -o "bin/lib/bvh-${cfg%:*}-${cfg#*:}.metallib"
done
xcrun -sdk macosx metal -std=metal3.0 -ffast-math "$res/StKnn.metal" -o bin/lib/base.metallib
xcrun -sdk macosx metal -std=metal3.0 -ffast-math "$res/GridHash.metal" -o bin/lib/grid.metallib
python3 prep.py
python3 prep-read.py
python3 cross.py
python3 low.py
