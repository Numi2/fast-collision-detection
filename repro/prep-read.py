from pathlib import Path
import subprocess,tarfile,io,shutil
r=Path('read-lab');r.mkdir(exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','-C','src','archive','HEAD']))) as ar:ar.extractall(r)
e=Path('Sources/FastCollision/FastCollisionEngine.swift');old=(r/e).read_text();new=(Path('readback')/e).read_text()
a=old.index('    public func detect(positions:');b=old.index('\n    }',a)+6
idx=new.index('    public func detect(positions:')
s=new[:idx]+old[a:b].replace('func detect(','func detectOriginal(')+'''
    public func exactBufferCopies() -> [[UInt32]] {
        let counts=bufStandaloneCounters.contents().assumingMemoryBound(to:UInt32.self)
        let vt=min(maxVtPairs,Int(counts[0])), ee=min(maxEePairs,Int(counts[1]))
        return [(bufStandaloneVtV,vt),(bufStandaloneVtF,vt),(bufStandaloneEe0,ee),(bufStandaloneEe1,ee)].map { buffer,count in
            Array(UnsafeBufferPointer(start:buffer.contents().assumingMemoryBound(to:UInt32.self),count:count))
        }
    }

'''+new[idx:]
a=s.index('        // Load bundled Metal shaders');b=s.index('        psoStCflCheck',a);loader=(Path('lab-base')/e).read_text();loader=loader[loader.index('        let stLib, bvhLib'):loader.index('        psoStCflCheck',loader.index('        let stLib, bvhLib'))]
(r/e).write_text(s[:a]+loader+s[b:])
m=r/'Sources/fcd-bench/main.swift';m.write_text(m.read_text().split('let scenarios = makeScenarios()')[0]+Path('read-driver.swift').read_text())
subprocess.run(['swift','build','--package-path',r,'-c','release','--product','fcd-bench'],check=True)
d=Path('bin/read');d.mkdir(exist_ok=True);shutil.copy2(r/'.build/release/fcd-bench',d/'lab');shutil.copytree(r/'.build/release/FastCollision_FastCollision.bundle',d/'FastCollision_FastCollision.bundle',dirs_exist_ok=True)
