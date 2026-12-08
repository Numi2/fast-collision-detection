let env = ProcessInfo.processInfo.environment
let mode = env["MODE"] ?? "setup"
let selected = env["SCENES"] ?? "32K"
let n = Int(env["REPS"] ?? "5")!
let kind = env["BACKEND"] ?? "st"
let testStride = Int(env["STRIDE"] ?? "1")!
let backend: CollisionBackend = kind == "st" ? .stKnn : kind == "bvh" ? .bvh8 : .gridHash
func now() -> Double { ProcessInfo.processInfo.systemUptime * 1000 }
func digest(_ a: [UInt32], _ b: [UInt32]) -> String {
    let keys = zip(a,b).map { UInt64($0.0) << 32 | UInt64($0.1) }.sorted()
    return keys.withUnsafeBytes { SHA256.hash(data: $0).map {String(format:"%02x",$0)}.joined() }
}
var results = [[String:Any]]()
for sc in makeScenarios() where selected == "all" || sc.name.contains(selected) {
    let frames = (0..<sc.steps).map(sc.makeFrame)
    let config = CollisionConfig(backend:backend,queryRadius:sc.queryRadius,bvhStride:testStride)
    if mode=="setup" {
        for rep in 0..<n {
            try autoreleasepool {
                let start=now()
                let mesh=CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
                let afterMesh=now(), beforeBytes=device.currentAllocatedSize
                let engine=try FastCollisionEngine(device:device,mesh:mesh,config:config)
                let afterEngine=now(), afterBytes=device.currentAllocatedSize
                let first=engine.detect(positions:frames[0])
                let afterFirst=now()
                var gpu=0.0
                for f in frames.dropFirst() { gpu += engine.detect(positions:f).gpuMs }
                let end=now()
                results.append(["scene":sc.name,"trial":rep,"backend":kind,"stride":testStride,"vertices":mesh.vertexCount,"faces":mesh.faceCount,"edges":mesh.edgeCount,"meshMs":afterMesh-start,"engineMs":afterEngine-afterMesh,"meshToFirstMs":afterFirst-start,"engineToFirstMs":afterFirst-afterMesh,"trajectoryMs":end-start,"restGpuMs":gpu,"pipelineMs":engine.profilePipelineMs,"orderMs":engine.profileOrderMs,"allocDelta":Int64(afterBytes)-Int64(beforeBytes),"firstVT":first.vtV.count,"firstEE":first.ee0.count])
            }
        }
    } else {
        let mesh=CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
        var cfg=config
        // Room for both swept samples, independently of the initial backend.
        cfg.maxVtPairs=mesh.vertexCount*32; cfg.maxEePairs=mesh.edgeCount*32
        var initial=cfg
        if mode=="switch" { initial.backend = .stKnn }
        let engine=try FastCollisionEngine(device:device,mesh:mesh,config:initial)
        if mode=="switch" {
            _=engine.detect(positions:frames[0])
            engine.reset()
            engine.config=cfg
        }
        for pass in 0..<(mode=="switch" ? 2:1) {
            if pass>0 {engine.config.backend = .gridHash; _=engine.detect(positions:frames[0]);engine.reset();engine.config=cfg}
            for (i,f) in frames.enumerated() {
                let r=engine.detect(positions:f)
                let countEE=Set(zip(r.ee0,r.ee1).map {UInt64($0.0)<<32|UInt64($0.1)}).count
                let countVT=Set(zip(r.vtV,r.vtF).map {UInt64($0.0)<<32|UInt64($0.1)}).count
                results.append(["scene":sc.name,"stride":testStride,"frame":i,"pass":pass,"nVT":r.vtV.count,"nEE":r.ee0.count,"uniqueVT":countVT,"uniqueEE":countEE,"vt":digest(r.vtV,r.vtF),"ee":digest(r.ee0,r.ee1),"defaultVCap":max(64,mesh.vertexCount*cfg.resolvedBvhTopK),"defaultECap":max(64,mesh.edgeCount*cfg.resolvedBvhTopK)])
            }
        }
    }
}
try JSONSerialization.data(withJSONObject:["device":device.name,"rows":results],options:.sortedKeys).write(to:URL(fileURLWithPath:CommandLine.arguments.last!))
