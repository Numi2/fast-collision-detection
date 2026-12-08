import sys,subprocess,tarfile,io,shutil,re
from pathlib import Path
root=Path.cwd()
def run(cmd,cwd):subprocess.run(cmd,check=True,cwd=cwd)
for arm in sys.argv[1:] or ['base','after']:
 r=root/('lab-'+arm);r.mkdir(exist_ok=True)
 with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','-C','src','archive','HEAD']))) as ar: ar.extractall(r)
 if arm=='after': run(['git','apply',root/'change.patch'],r)
 e=r/'Sources/FastCollision/FastCollisionEngine.swift';sg=e.read_text()
 sg=sg.replace('    public init(device:', '    public private(set) var profilePipelineMs = 0.0\n    public private(set) var profileOrderMs = 0.0\n\n    public init(device:',1)
 a=sg.index('        pipelines = try CollisionPipelines' if arm=='after' else '        // Load bundled Metal shaders')
 sg=sg[:a]+'        let pipelineStart = ProcessInfo.processInfo.systemUptime\n'+sg[a:]
 sg=sg.replace('        // Static mesh buffers','        profilePipelineMs = 1000 * (ProcessInfo.processInfo.systemUptime - pipelineStart)\n\n        // Static mesh buffers')
 if arm=='base':
  sg=sg.replace('        var vertCentroids =','        let orderStart = ProcessInfo.processInfo.systemUptime\n        var vertCentroids =').replace('        // GridHash buffers','        profileOrderMs = 1000 * (ProcessInfo.processInfo.systemUptime - orderStart)\n        // GridHash buffers')
 else:
  sg=sg.replace('        if config.backend == .bvh8 { _ = bvh8Buffers }','        let orderStart = ProcessInfo.processInfo.systemUptime\n        if config.backend == .bvh8 { _ = bvh8Buffers }\n        profileOrderMs = 1000 * (ProcessInfo.processInfo.systemUptime - orderStart)')
 e.write_text(sg)
 p=e if arm=='base' else e.with_name('CollisionPipelines.swift')
 s=p.read_text();a=s.index('        // Load bundled Metal shaders');b=s.index('        psoStCflCheck',a)
 body=s[a:b];key='topK' if arm=='after' else 'config.resolvedBvhTopK';swept='swept' if arm=='after' else 'config.bvhStride > 1'
 body=re.sub(r'        let (stLib|gridLib|bvhLib) = try',r'        \1 = try',body)
 seg='''        let stLib, bvhLib, gridLib: MTLLibrary
        if let path = ProcessInfo.processInfo.environment["LIBDIR"] {
            let dir = URL(fileURLWithPath: path)
            stLib = try device.makeLibrary(URL:dir.appendingPathComponent("base.metallib"))
            bvhLib = try device.makeLibrary(URL:dir.appendingPathComponent("bvh-\\(KEY)-\\(SWEPT ? 1 : 0).metallib"))
            gridLib = try device.makeLibrary(URL:dir.appendingPathComponent("grid.metallib"))
        } else {
'''.replace('KEY',key).replace('SWEPT',swept)+body+'        }\n'
 p.write_text(s[:a]+seg+s[b:])
 # Compile the original score driver before installing diagnostic main.
 run(['swift','build','-c','release','--product','fcd-bench'],r)
 out=root/'bin'/arm;out.mkdir(parents=True,exist_ok=True)
 shutil.copy2(r/'.build/release/fcd-bench',out/'score')
 shutil.copytree(r/'.build/release/FastCollision_FastCollision.bundle',out/'FastCollision_FastCollision.bundle',dirs_exist_ok=True)
 main=r/'Sources/fcd-bench/main.swift'
 main.write_text('import CryptoKit\n'+main.read_text().split('let scenarios = makeScenarios()')[0]+(root/'driver.swift').read_text())
 run(['swift','build','-c','release','--product','fcd-bench'],r)
 shutil.copy2(r/'.build/release/fcd-bench',out/'lab')
