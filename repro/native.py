"""Create a temporary paired timing harness using Apple's runtime Metal compiler."""
import io
import subprocess
import sys
import tarfile
from pathlib import Path

package = Path(__file__).resolve().parent
repo, dest = [Path(arg).resolve() for arg in sys.argv[1:3]]
dest.mkdir(parents=True, exist_ok=False)
archive = subprocess.check_output(['git','-C',repo,'archive','eb2c132d4513885ee7acc2f16730ea6b857664c7'])
with tarfile.open(fileobj=io.BytesIO(archive)) as tf:
    tf.extractall(dest)
shader = dest / 'Sources/FastCollision/Resources/StKnn.metal'
(dest / 'original.metal').write_bytes(shader.read_bytes())
subprocess.run(['git','apply',package.parent/'release.patch'], cwd=dest, check=True)
engine = dest / 'Sources/FastCollision/FastCollisionEngine.swift'
s = engine.read_text()
s = s.replace('        let stSrc = try String(contentsOf: stUrl, encoding: .utf8)', '''        let baseline = ProcessInfo.processInfo.environment["VARIANT"] == "base"
        let baselineURL = URL(fileURLWithPath: ProcessInfo.processInfo.environment["BASE_SHADER"]!)
        let stSrc = try String(contentsOf: baseline ? baselineURL : stUrl, encoding: .utf8)''')
s = s.replace('source: stSrc, options: stOpts', 'source: stSrc, options: baseline ? opts : stOpts')
s = s.replace('bufStEdgeNeighbors = mesh.hasExtendedVertexRings ?', 'bufStEdgeNeighbors = !baseline && mesh.hasExtendedVertexRings ?')
engine.write_text(s)
main = dest / 'Sources/fcd-bench/main.swift'
driver = (package / 'driver.swift').read_text()
driver = driver.replace('var rows=[[String:Any]]()', 'let readback = env["READBACK"] == "1"\nvar rows=[[String:Any]]()')
driver = driver.replace('let t=f.withUnsafeBufferPointer', 'let t = readback ? e.detect(positions:f).gpuMs : f.withUnsafeBufferPointer')
main.write_text(main.read_text().split('let scenarios = makeScenarios()')[0] + driver)
subprocess.run(['swift','build','-c','release','--product','fcd-bench'], cwd=dest, check=True)
