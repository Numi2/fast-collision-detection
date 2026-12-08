let env = ProcessInfo.processInfo.environment
let target = env["SCENES"] ?? "all"
let checks = env["MODE"] == "verify"
let rounds = Int(env["REPS"] ?? "12")!
let multiplier = Int(env["CAP"] ?? "1")!
var rows = [[String:Any]]()
for sc in makeScenarios() where target=="all" || sc.name.contains(target) {
    let mesh=CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
    let frames=(0..<sc.steps).map(sc.makeFrame)
    for (label,backend,stride) in [("st",CollisionBackend.stKnn,1),("bvh",.bvh8,1),("swept",.bvh8,2)] {
        var c=CollisionConfig(backend:backend,queryRadius:sc.queryRadius,bvhStride:stride)
        if multiplier != 1 {
            c.maxVtPairs = multiplier == 0 ? 1 : mesh.vertexCount * c.resolvedBvhTopK * multiplier
            c.maxEePairs = multiplier == 0 ? 2 : mesh.edgeCount * c.resolvedBvhTopK * multiplier
        }
        let engines=try (0..<2).map{_ in try FastCollisionEngine(device:device,mesh:mesh,config:c)}
        let reps=checks ? 1:rounds
        var errors=0,entries=0,retained=0
        var wall=[[[Double]]](repeating:[],count:2),gpu=wall
        for rep in (checks ? 0 : -1)..<reps {
            engines.forEach{$0.reset()}
            var w=[[Double]](repeating:[],count:2),g=w
            var saved: CollisionResult?, copied=[[UInt32]]()
            for (i,f) in frames.enumerated() {
                for ix in 0..<2 {
                    let k=(i/stride+rep+ix+2)%2, engine=engines[k]
                    let t=DispatchTime.now().uptimeNanoseconds
                    let result = k == 0 ? engine.detectOriginal(positions:f) : engine.detect(positions:f)
                    let elapsed=Double(DispatchTime.now().uptimeNanoseconds-t)*1e-6
                    if i>=5 { w[k].append(elapsed);g[k].append(result.gpuMs) }
                    if checks {
                        let returned=[result.vtV,result.vtF,result.ee0,result.ee1]
                        let actual=engine.exactBufferCopies()
                        if returned != actual {errors+=1}
                        entries+=actual[0].count+actual[2].count
                        if k==1 && i==0 {saved=result;copied=actual}
                        if k==1,let original=saved,i>0 {
                            if [original.vtV,original.vtF,original.ee0,original.ee1] != copied {errors+=1};retained+=1
                        }
                    }
                    // Make release of temporary owned results occur before the next call.
                    withExtendedLifetime(result) {}
                }
            }
            if rep>=0 {for k in 0..<2 {wall[k].append(w[k]);gpu[k].append(g[k])}}
        }
        rows.append(["scene":sc.name,"backend":label,"wall":checks ? []:wall,"gpu":checks ? []:gpu,"frames":frames.count,"errors":errors,"entries":entries,"retentionChecks":retained])
    }
}
try JSONSerialization.data(withJSONObject:["device":device.name,"rows":rows],options:.sortedKeys).write(to:URL(fileURLWithPath:CommandLine.arguments.last!))
