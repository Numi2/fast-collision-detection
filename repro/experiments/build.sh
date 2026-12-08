#!/bin/bash
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
cd "${1:?Pass the directory created by repro/build.sh}"
mkdir -p lab
git -C history archive cd62d736f5518a1cd57d53a6ecc8ad3694ea9a1f | tar -xf - -C lab
(cd lab && git apply "$scripts/driver.patch")
swift build -c release --package-path lab --product fcd-bench
cp lab/.build/release/fcd-bench bin/Lab
cp bin/current-st.metallib bin/st.metallib
cp bin/current-grid.metallib bin/grid.metallib
res=Sources/FastCollision/Resources/Bvh8.metal
mkdir -p "variant/$(dirname "$res")"
for tag in release packet packet4 packet8 cache cachedir cacheids lock4 lock8 leafalways leafdense leafleaf;do
 cp "base/$res" "variant/$res"
 if test "$tag" != release;then (cd variant && git apply "$scripts/$tag.patch");fi
 for cfg in 4:0 8:1;do
  k=${cfg%:*}; swept=${cfg#*:}
  xcrun -sdk macosx metal -std=metal3.0 -ffast-math -DBVH8_TOP_K="$k" -DBVH8_SWEPT="$swept" "variant/$res" -o "bin/$tag-$k-$swept.metallib"
 done
done
