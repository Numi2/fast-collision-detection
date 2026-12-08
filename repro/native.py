from pathlib import Path
import subprocess as sp,tarfile,io,shutil
w=Path.cwd();root=w/'native';root.mkdir(exist_ok=True)
def writeLib(p):
 s=p.read_text();a=s.index('        // Load bundled Metal shaders');b=s.index('        psoStCflCheck',a);part=s[a:b]
 import re
 part=re.sub(r'        let (stLib|gridLib|bvhLib) = try',r'        \1 = try',part)
 s=s[:a]+r'''        let stLib, gridLib, bvhLib: MTLLibrary
        if let path=ProcessInfo.processInfo.environment["LIBDIR"] {
            let d=URL(fileURLWithPath:path)
            let t=ProcessInfo.processInfo.environment["SHADER"] ?? "base"
            stLib=try device.makeLibrary(URL:d.appendingPathComponent("st.metallib"))
            gridLib=try device.makeLibrary(URL:d.appendingPathComponent("grid.metallib"))
            bvhLib=try device.makeLibrary(URL:d.appendingPathComponent("\(t)-\(topK)-\(swept ? 1 : 0).metallib"))
        } else {
'''+part+'        }\n'+s[b:];p.write_text(s)
for tag in ('base','ship'):
 r=root/tag;r.mkdir(exist_ok=True)
 with tarfile.open(fileobj=io.BytesIO(sp.check_output(['git','-C','src','archive','HEAD']))) as tf:tf.extractall(r)
 if tag=='ship':sp.run(['git','apply',w/'pruning.patch'],cwd=r,check=True)
 res=r/'Sources/FastCollision/Resources'
 for k,sw in [(4,0),(8,1),(12,1),(5,0),(16,0)]:
  sp.run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math','-DBVH8_TOP_K='+str(k),'-DBVH8_SWEPT='+str(sw),str(res/'Bvh8.metal'),'-o',str(w/'bin'/f'{tag}-{k}-{sw}.metallib')],check=True)
 if tag=='base':sp.run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math',str(res/'StKnn.metal'),'-o',str(w/'bin/st.metallib')],check=True)
 writeLib(r/'Sources/FastCollision/CollisionPipelines.swift')
 od=w/'native-bin'/tag;od.mkdir(parents=True,exist_ok=True)
 def build(name):
  sp.run(['swift','build','--package-path',r,'-c','release','--product','fcd-bench'],check=True);shutil.copy2(r/'.build/release/fcd-bench',od/name);shutil.copytree(r/'.build/release/FastCollision_FastCollision.bundle',od/'FastCollision_FastCollision.bundle',dirs_exist_ok=True)
 build('score')
 p=r/'Sources/fcd-bench/main.swift';s=p.read_text().split('let scenarios = makeScenarios()')[0]+'''
var rows=[[String:Any]]()
let reps=Int(ProcessInfo.processInfo.environment["REPS"] ?? "8")!
let now={ProcessInfo.processInfo.systemUptime}
for sc in makeScenarios() where sc.name.hasPrefix("32K") {
    for shift in [Float(0),64] {
        let frames=(0..<25).map {i in sc.makeFrame(i).map{$0+shift}}
        for rep in -1..<reps {
            let t0=now()
            let mesh=CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
            let t1=now()
            let e=try FastCollisionEngine(device:device,mesh:mesh,config:CollisionConfig(backend:.bvh8,queryRadius:sc.queryRadius,bvhStride:1))
            let t2=now()
            var gpu=0.0
            for f in frames {gpu+=f.withUnsafeBufferPointer{e.detectRaw(positionsPtr:$0.baseAddress!,queryRadius:sc.queryRadius,outVtV:nil,outVtF:nil,outEe0:nil,outEe1:nil).gpuMs}}
            let t3=now()
            if rep>=0 {rows.append(["scene":sc.name,"shift":shift,"rep":rep,"meshMs":1000*(t1-t0),"setupMs":1000*(t2-t1),"lifetimeMs":1000*(t3-t0),"gpuMs":gpu])}
        }
    }
}
try JSONSerialization.data(withJSONObject:["device":device.name,"rows":rows],options:.sortedKeys).write(to:URL(fileURLWithPath:CommandLine.arguments.last!))
''';p.write_text(s);build('lifetime')
