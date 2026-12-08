"""Build two Metal implementations into a paired benchmark, or a proposal tracer.

Usage: python3 build.py /path/to/fast-collision-detection /tmp/new-output
The repository must contain the pinned base commit. The candidate is in release.patch.
"""
import io
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

package = Path(__file__).resolve().parent
repo, output = [Path(p).resolve() for p in sys.argv[1:3]]
output.mkdir(parents=True, exist_ok=False)
base_revision = 'eb2c132d4513885ee7acc2f16730ea6b857664c7'
archive = subprocess.check_output(['git', '-C', repo, 'archive', base_revision])

def extract(name):
    root = output / name
    root.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive)) as tf:
        tf.extractall(root)
    return root

def run(args, cwd):
    subprocess.run(args, cwd=cwd, check=True)

base = extract('base-src')
candidate = extract('candidate-src')
run(['git', 'apply', package.parent / 'release.patch'], candidate)
metal_dir = Path('Sources/FastCollision/Resources')
storage = output / 'bin'
storage.mkdir()
# Compile through the same relative path to compare ordinary-mesh binaries.
scratch = output / 'compile'
scratch.mkdir()
def compile_shader(source, name, *flags):
    shutil.copyfile(source, scratch / 'query.metal')
    run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math',*flags,
         '-c','query.metal','-o','same.air'], scratch)
    run(['xcrun','-sdk','macosx','metallib','same.air','-o', storage / (name + '.metallib')], scratch)

compile_shader(base / metal_dir / 'StKnn.metal', 'base')
for mode in [0, 1]:
    compile_shader(candidate / metal_dir / 'StKnn.metal', f'gate{mode}', f'-DST_EXTENDED_EDGE_RINGS={mode}')
assert (storage/'base.metallib').read_bytes() == (storage/'gate0.metallib').read_bytes()
compile_shader(base / metal_dir / 'GridHash.metal','grid')
for k in [4, 8]:
    for swept in [0, 1]:
        compile_shader(base / metal_dir / 'Bvh8.metal', f'bvh-{k}-{swept}', f'-DBVH8_TOP_K={k}', f'-DBVH8_SWEPT={swept}')

def setup(root, trace=False):
    p = root / 'Sources/FastCollision/FastCollisionEngine.swift'
    s = p.read_text()
    a = s.index('        // Load bundled Metal shaders')
    b = s.index('        psoStCflCheck', a)
    s = s[:a] + '''        let dir = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent()
        let variant = ProcessInfo.processInfo.environment["VARIANT"] ?? "base"
        let extended = variant == "gated" && mesh.hasExtendedVertexRings
        let tag = variant == "gated" ? (extended ? "gate1" : "gate0") : "base"
        let stLib = try device.makeLibrary(URL: dir.appendingPathComponent(tag + SUFFIX + ".metallib"))
        let bvh = "bvh-\\(config.resolvedBvhTopK)-\\(config.bvhStride > 1 ? 1 : 0).metallib"
        let bvhLib = try device.makeLibrary(URL: dir.appendingPathComponent(bvh))
        let gridLib = try device.makeLibrary(URL: dir.appendingPathComponent("grid.metallib"))
''' + s[b:]
    s = s.replace('tag + SUFFIX', 'tag + "-trace"' if trace else 'tag')
    s = s.replace('bufStEdgeNeighbors = mesh.hasExtendedVertexRings ?', 'bufStEdgeNeighbors = extended ?')
    p.write_text(s)

def swift(root, name):
    run(['swift','build','-c','release','--product','fcd-bench'], root)
    shutil.copy2(root / '.build/release/fcd-bench', storage / name)

main = Path('Sources/fcd-bench/main.swift')
setup(candidate)
swift(candidate, 'score')
s = (candidate/main).read_text().split('let scenarios = makeScenarios()')[0]
(candidate/main).write_text(s + (package/'driver.swift').read_text())
swift(candidate, 'lab')
tracer = extract('trace-src')
run(['git','apply',package.parent/'release.patch'], tracer)
for root, name, flags in [(base, 'base-trace', []), (tracer, 'gate1-trace', ['-DST_EXTENDED_EDGE_RINGS=1'])]:
    run([sys.executable, package/'trace.py', root], output)
    compile_shader(root / metal_dir / 'StKnn.metal', name, *flags)
setup(tracer, trace=True)
swift(tracer, 'trace')
