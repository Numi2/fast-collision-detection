from pathlib import Path
import subprocess as sub,shutil,tarfile,io
root=Path.cwd();r=root/'cross';r.mkdir(exist_ok=True);out=root/'bin/cross';out.mkdir(parents=True,exist_ok=True)
def git(*args): return sub.check_output(['git','-C','src',*args])
with tarfile.open(fileobj=io.BytesIO(git('archive','HEAD'))) as t:t.extractall(r)
p='Sources/FastCollision/Resources/StKnn.metal'
s35=git('show','origin/pr-35:'+p).decode();s36=git('show','origin/pr-36:'+p).decode();a=s35.index('// The six-link propagation stencil');b=s36.index('inline void evalEdgeCand(')
joint=s36[:b]+s35[a:].replace('(gap2 > LOCAL_CREASE_R2 || dist2 > LOCAL_CREASE_R2)','dist2 >= LOCAL_CREASE_R2')
for name,s,defs in [('p35',s35,['-DST_EXTENDED_EDGE_RINGS=1']),('p36',s36,[]),('joint',joint,['-DST_EXTENDED_EDGE_RINGS=1'])]:
 f=r/(name+'.metal');f.write_text(s)
 sub.run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math',*defs,str(f),'-o',str(out/(name+'.metallib'))],check=True)
shutil.copy2(root/'bin/lib/base.metallib',out)
p=r/'Sources/FastCollision/FastCollisionEngine.swift';s=p.read_text()
a=s.index('        // Load bundled Metal shaders');b=s.index('        psoStCflCheck',a)
s=s[:a]+'''        let dir = URL(fileURLWithPath:CommandLine.arguments[0]).deletingLastPathComponent()
        let arm = ProcessInfo.processInfo.environment["VARIANT"] ?? "base"
        let extended = stride(from:6,to:mesh.vertAdj8.count,by:8).contains { mesh.vertAdj8[$0] != UInt32.max }
        usesDirectVT = arm == "joint" || arm == "p36"
        usesDirectEE = usesDirectVT || (arm == "p35" && extended)
        let tag = arm == "joint" && !extended ? "p36" : (arm == "p35" && !extended ? "base" : arm)
        let stLib = try device.makeLibrary(URL:dir.appendingPathComponent(tag+".metallib"))
        let lib = dir.deletingLastPathComponent().appendingPathComponent("lib")
        let bvhLib = try device.makeLibrary(URL:lib.appendingPathComponent("bvh-4-0.metallib"))
        let gridLib = try device.makeLibrary(URL:lib.appendingPathComponent("grid.metallib"))
'''+s[b:]
s=s.replace('    private let bufStandaloneCounters:', '    private let usesDirectVT: Bool\n    private let usesDirectEE: Bool\n    private let bufStandaloneCounters:').replace('        enc.setBuffer(vtRevOut, offset: 0, index: 16)', '        enc.setBuffer(vtRevOut, offset: 0, index: 16)\n        if usesDirectVT { enc.setBuffer(bufVertAdj8, offset:0,index:17) }').replace('enc.setBuffer(bufVertGraph8, offset: 0, index: 11)','enc.setBuffer(usesDirectEE ? bufVertAdj8 : bufVertGraph8, offset: 0, index: 11)')
p.write_text(s)
p=r/'Sources/fcd-bench/main.swift';p.write_text(p.read_text().split('let scenarios = makeScenarios()')[0]+Path('st-driver.swift').read_text())
sub.run(['swift','build','-c','release','--product','fcd-bench'],cwd=r,check=True)
shutil.copy2(r/'.build/release/fcd-bench',out/'lab')
