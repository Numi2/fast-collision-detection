#!/bin/bash
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
mkdir "${1:?Pass a new build directory}"
cd "$1"
mkdir -p bin lab profile
git clone -q https://github.com/LuckyIYI/fast-collision-detection.git src
git -C src checkout -qd 7ec3dbe02aec702b8e90f43ccf2795836be62521
for kind in lab profile;do
 git -C src archive cd62d736f5518a1cd57d53a6ecc8ad3694ea9a1f | tar -xf - -C "$kind"
 (cd "$kind" && git apply "$scripts/$kind.diff")
 swift build --package-path "$kind" -c release --product fcd-bench
 cp "$kind/.build/release/fcd-bench" "bin/$kind"
done
metal=(xcrun -sdk macosx metal -std=metal3.0 -ffast-math)
res=Sources/FastCollision/Resources
"${metal[@]}" "src/$res/StKnn.metal" -o bin/st.metallib
"${metal[@]}" "src/$res/GridHash.metal" -o bin/grid.metallib
mkdir -p "variants/$res"
for tag in ${SHADERS_TO_BUILD:-base ship local block mesh idrad keeptree single guarded release strict release-count strict-count release-reuse-count base-count local-count owners-count idrad-count keeptree-count};do
 cp "src/$res/Bvh8.metal" "variants/$res/Bvh8.metal"
 if test "$tag" = ship;then
  (cd variants && git apply --include="$res/Bvh8.metal" "$scripts/pruning.patch")
 elif test "$tag" != base;then
  (cd variants && git apply "$scripts/shaders/$tag.diff")
 fi
 for cfg in ${CONFIGS:-4:0 8:1 12:1};do
  k=${cfg%:*};s=${cfg#*:}
  "${metal[@]}" -DBVH8_TOP_K="$k" -DBVH8_SWEPT="$s" "variants/$res/Bvh8.metal" -o "bin/$tag-$k-$s.metallib"
 done
done
cp "$scripts/pruning.patch" .
