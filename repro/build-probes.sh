#!/bin/bash
set -euo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
dest=${1:?Pass a new directory}
mkdir "$dest"
cd "$dest"
git clone -q https://github.com/LuckyIYI/fast-collision-detection.git checkout
git -C checkout checkout -qd 149dc33a753974b044cf053ee772fe79e0456fd1
mkdir -p bin/lib bin/rotate
res=checkout/Sources/FastCollision/Resources
metal=(xcrun -sdk macosx metal -std=metal3.0 -ffast-math)
"${metal[@]}" "$res/StKnn.metal" -o bin/rotate/base.metallib
"${metal[@]}" "$res/GridHash.metal" -o bin/lib/grid.metallib
for cfg in 4:0 8:1;do
    "${metal[@]}" -DBVH8_TOP_K="${cfg%:*}" -DBVH8_SWEPT="${cfg#*:}" "$res/Bvh8.metal" -o "bin/lib/bvh-${cfg%:*}-${cfg#*:}.metallib"
done
(cd checkout && git apply "$scripts/rotating-probes.patch")
"${metal[@]}" "$res/StKnn.metal" -o bin/rotate/stream.metallib
python3 - "$scripts/st-driver.swift" <<'PY'
from pathlib import Path
import sys
p=Path('checkout/Sources/FastCollision/FastCollisionEngine.swift')
s=p.read_text()
a=s.index('        // Load bundled Metal shaders')
b=s.index('        psoStCflCheck',a)
s=s[:a]+r'''        let dir = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent()
        let tag = ProcessInfo.processInfo.environment["VARIANT"] ?? "base"
        let lib = dir.deletingLastPathComponent().appendingPathComponent("lib")
        let stLib = try device.makeLibrary(URL: dir.appendingPathComponent(tag+".metallib"))
        let bvhLib = try device.makeLibrary(URL: lib.appendingPathComponent("bvh-\(config.resolvedBvhTopK)-\(config.bvhStride > 1 ? 1 : 0).metallib"))
        let gridLib = try device.makeLibrary(URL: lib.appendingPathComponent("grid.metallib"))
'''+s[b:]
p.write_text(s)
PY
swift build --package-path checkout -c release --product fcd-bench
cp checkout/.build/release/fcd-bench bin/rotate/score
python3 - "$scripts/st-driver.swift" <<'PY'
from pathlib import Path
import sys
p=Path('checkout/Sources/fcd-bench/main.swift')
p.write_text(p.read_text().split('let scenarios = makeScenarios()')[0]+Path(sys.argv[1]).read_text())
PY
swift build --package-path checkout -c release --product fcd-bench
cp checkout/.build/release/fcd-bench bin/rotate/lab
