"""Build the native scoreboard and construction benchmark for the secondary bounds experiment."""
from pathlib import Path
import io, tarfile, subprocess as sp, shutil, sys
w=Path.cwd();tag=sys.argv[1];r=w/'native'/tag; r.mkdir(exist_ok=True,parents=True)
with tarfile.open(fileobj=io.BytesIO(sp.check_output(['git','-C','src','archive','7ec3dbe']))) as tf: tf.extractall(r)
sp.run(['git','apply',w/'pruning.patch'],cwd=r,check=True)
metal='Sources/FastCollision/Resources/Bvh8.metal'
if (w/'shaders'/f'{tag}.metal').is_file():
 shutil.copy2(w/'shaders'/f'{tag}.metal',r/metal)
else:
 shutil.copy2(w/'src'/metal,r/metal)
 sp.run(['git','apply',Path(__file__).resolve().parent/'shaders'/f'{tag}.diff'],cwd=r,check=True)
eng=r/'Sources/FastCollision/FastCollisionEngine.swift'
s=eng.read_text().replace('func nodeBuffer(_ total: Int, leafCount: UInt32) -> MTLBuffer {\n                FastCollisionEngine.makeZeroBuf(device, total * 96 + (total - Int(leafCount)) * 192)','''func nodeBuffer(_ total: Int, leafCount: UInt32, storeRelativeBounds: Bool = false) -> MTLBuffer {
                let compactBytes = total * 96
                let wideBytes = (total - Int(leafCount)) * 192
                // Edge queries can select the relative compact tree after the 16-byte frame origin.
                let relativeBytes = storeRelativeBounds ? 16 + compactBytes : 0
                return FastCollisionEngine.makeZeroBuf(device, compactBytes + wideBytes + relativeBytes)''').replace('leafCount: edgeCounts[0])','leafCount: edgeCounts[0], storeRelativeBounds: true)')
assert s!=eng.read_text();eng.write_text(s)
for k,sw in [(4,0),(8,1),(12,1),(5,0),(16,0)]:
 sp.run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math','-DBVH8_TOP_K='+str(k),'-DBVH8_SWEPT='+str(sw),str(r/metal),'-o',str(w/'bin'/f'{tag}-{k}-{sw}.metallib')],check=True)
# native.py generates the ordinary/precompiled shader loader and the 25-frame lifetime driver.
shutil.copy2(w/'native/ship/Sources/FastCollision/CollisionPipelines.swift',r/'Sources/FastCollision/')
od=w/'native-bin'/tag;od.mkdir(parents=True,exist_ok=True)
def build(name):
 sp.run(['swift','build','--package-path',r,'-c','release','--product','fcd-bench'],check=True)
 shutil.copy2(r/'.build/release/fcd-bench',od/name)
 shutil.copytree(r/'.build/release/FastCollision_FastCollision.bundle',od/'FastCollision_FastCollision.bundle',dirs_exist_ok=True)
build('score')
shutil.copy2(w/'native/ship/Sources/fcd-bench/main.swift',r/'Sources/fcd-bench/main.swift')
build('lifetime')
