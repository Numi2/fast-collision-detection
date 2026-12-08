from pathlib import Path
import tarfile,subprocess as sp,shutil,re,sys,io
w=Path.cwd();root=w/'production';out=root/'Sources';out.mkdir(exist_ok=True,parents=True)
# In reproduction pass SOURCE_BASE, SOURCE_SWEEP and SOURCE_SPEED pointing to the three snapshots.
import os
def snap(repo,rev,dest):
 with tarfile.open(fileobj=io.BytesIO(sp.check_output(['git','-C',repo,'archive',rev]))) as f:f.extractall(dest)
modules=['Original','FastCollision','LeafSpeed']
refs=['origin/main','HEAD','HEAD'];repos=[w/'src',w/'src',w/'speed']
envkeys=['SOURCE_BASE','SOURCE_SWEEP','SOURCE_SPEED']
for mod,ref,repo,envkey in zip(modules,refs,repos,envkeys):
 if envkey in os.environ:r=Path(os.environ[envkey])
 else:r=root/'trees'/mod;r.mkdir(exist_ok=True,parents=True);snap(repo,ref,r)
 shutil.copytree(r/'Sources/FastCollision',out/mod,dirs_exist_ok=True)
 p=out/mod/'CollisionPipelines.swift';s=p.read_text();a=s.index('        // Load bundled Metal shaders');b=s.index('        psoStCflCheck',a)
 raw=re.sub(r'        let (stLib|gridLib|bvhLib) = try',r'        \1 = try',s[a:b])
 tag={'Original':'current','FastCollision':'swept','LeafSpeed':'speed'}[mod]
 s=s[:a]+'''        let stLib, bvhLib, gridLib: MTLLibrary
        if let dir = ProcessInfo.processInfo.environment["PRODUCTION_LIBS"] {
            let url = URL(fileURLWithPath: dir)
            stLib = try device.makeLibrary(URL: url.appendingPathComponent("current-st.metallib"))
            gridLib = try device.makeLibrary(URL: url.appendingPathComponent("current-grid.metallib"))
            bvhLib = try device.makeLibrary(URL: url.appendingPathComponent("TAG-\\(topK)-\\(swept ? 1 : 0).metallib"))
        } else {
'''.replace('TAG',tag)+raw+'        }\n'+s[b:];p.write_text(s)
 score=out/('Score'+mod);score.mkdir(exist_ok=True)
 for name in ['main.swift','Oracle.swift']:
  (score/name).write_text((r/'Sources/fcd-bench'/name).read_text().replace('import FastCollision','import '+mod))
 metal=['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math']
 res=r/'Sources/FastCollision/Resources'
 for k,sw in [(4,0),(8,1),(12,1),(4,1),(16,1),(5,1),(5,0),(16,0)]:
  sp.run(metal+['-DBVH8_TOP_K='+str(k),'-DBVH8_SWEPT='+str(sw),str(res/'Bvh8.metal'),'-o',str(w/'bin'/f'{tag}-{k}-{sw}.metallib')],check=True)
 if mod=='Original':
  for name,b in [('StKnn','st'),('GridHash','grid')]:
   sp.run(metal+[str(res/(name+'.metal')),'-o',str(w/'bin'/f'current-{b}.metallib')],check=True)
targets=['.target(name:"'+m+'", resources:[.copy("Resources")])' for m in modules]
# Bundle.module.url uses flat resource paths.
targets=[t.replace('.copy("Resources")',','.join('.copy("Resources/'+s+'.metal")' for s in ['Bvh8','GridHash','StKnn'])) for t in targets]
targets+=['.executableTarget(name:"Score'+m+'",dependencies:["'+m+'"])' for m in modules]
targets+=['.executableTarget(name:"Replay",dependencies:["Original","FastCollision","LeafSpeed"])']
(root/'Package.swift').write_text('// swift-tools-version: 5.10\nimport PackageDescription\nlet package=Package(name:"TwoMac",platforms:[.macOS(.v14)],targets:['+',\n'.join(targets)+'],swiftLanguageVersions:[.v5])\n')
p=out/'Replay';p.mkdir(exist_ok=True);shutil.copy2(out/'ScoreFastCollision/Oracle.swift',p/'Oracle.swift')
s=(out/'ScoreFastCollision/main.swift').read_text().split('let scenarios = makeScenarios()')[0]
arm=''
for name,mod in zip(['base','swept','speed'],modules):
 arm+=f'''    if name == "{name}" || name == "{name}Room" {{
        let mesh = {mod}.CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
        let cfg = {mod}.CollisionConfig(backend:.bvh8,queryRadius:sc.queryRadius,maxVtPairs:room ? limit*mesh.vertexCount : maxVT,maxEePairs:room ? limit*mesh.edgeCount : maxEE,bvhStride:stride,bvhTopK:k)
        let engine = try {mod}.FastCollisionEngine(device:device,mesh:mesh,config:cfg)
        return Arm(reset: {{engine.reset()}}, owned: {{f in engine.detect(positions:f).gpuMs}}, raw: {{ f in f.withUnsafeBufferPointer {{engine.detectRaw(positionsPtr:$0.baseAddress!,queryRadius:sc.queryRadius,outVtV:nil,outVtF:nil,outEe0:nil,outEe1:nil).gpuMs}} }}, detect: {{f in let r=engine.detect(positions:f);return ([pack(r.vtV,r.vtF),pack(r.ee0,r.ee1)],r.gpuMs)}})
    }}
'''
(p/'main.swift').write_text(s.replace('import FastCollision','import FastCollision\nimport Original\nimport LeafSpeed')+Path('replay.swift').read_text().replace('    // FACTORIES',arm))
sp.run(['swift','build','--package-path',root,'-c','release'],check=True)
for d in (root/'.build/release').iterdir():
 if d.name in ['Replay']+['Score'+m for m in modules]:shutil.copy2(d,w/'bin'/d.name)
 if d.name.endswith('.bundle'):shutil.copytree(d,w/'bin'/d.name,dirs_exist_ok=True)
