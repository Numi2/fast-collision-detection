func encoded(_ a: [UInt32], _ b: [UInt32]) -> Set<UInt64> {
    Set(zip(a,b).map { UInt64($0.0) << 32 | UInt64($0.1) })
}
var samples = [[String:Any]]()
for sc in makeScenarios() where sc.name.hasPrefix("32K") {
    for shift: Float in [0.0625, 64] {
        try autoreleasepool {
            let mesh = CollisionMesh(restPositions: sc.restPos, faces: sc.faces)
            let k = 8
            let single = try FastCollisionEngine(device: device, mesh: mesh,
                config: CollisionConfig(backend: .bvh8, queryRadius: sc.queryRadius, bvhStride: 1, bvhTopK: k))
            let reference = try FastCollisionEngine(device: device, mesh: mesh,
                config: CollisionConfig(backend: .bvh8, queryRadius: sc.queryRadius, maxVtPairs: 16*mesh.vertexCount,
                                        maxEePairs: 16*mesh.edgeCount, bvhStride: 2, bvhTopK: k))
            func positions(_ i: Int) -> [Float] {
                var f = sc.makeFrame(i)
                let x = shift * Float(i) / Float(sc.steps-1)
                for j in 0..<mesh.vertexCount { f[3*j] += x; f[3*j+1] -= x; f[3*j+2] += x * 0.5 }
                return f
            }
            for i in 0..<sc.steps {
                try autoreleasepool {
                    let f = positions(i), full = reference.detect(positions:f)
                    guard sc.evalSteps.contains(i) else { return }
                    let step = i - i % 2
                    let cur = positions(step), prev = positions(step-2)
                    func predict(_ scale: Float) -> CollisionResult {
                        single.detect(positions: zip(cur,prev).map { $0.0 + ($0.0 - $0.1)*scale })
                    }
                    let mid = predict(0.25), end = predict(0.5)
                    let streams = [("VT", mesh.vertexCount, mid.vtV, mid.vtF, end.vtV, end.vtF, full.vtV, full.vtF),
                                   ("EE", mesh.edgeCount, mid.ee0, mid.ee1, end.ee0, end.ee1, full.ee0, full.ee1)]
                    for (kind,n,a,b,c,d,e,g) in streams {
                        let m = encoded(a,b), t = encoded(c,d), merged = encoded(e,g)
                        var filled = [UInt8](repeating: 0, count: n), shared = filled
                        for pair in m {
                            let owner=Int(pair >> 32)
                            filled[owner] += 1
                            if t.contains(pair) {shared[owner] += 1}
                        }
                        samples.append(["scene":sc.name,"ramp":shift,"frame":i,"kind":kind,"owners":n,
                                        "fullMid":filled.filter { $0 == UInt8(k) }.count,
                                        "fullShared":shared.filter { $0 == UInt8(k) }.count,
                                        "unionDifference":merged.symmetricDifference(m.union(t)).count])
                    }
                }
            }
        }
    }
}
try JSONSerialization.data(withJSONObject:["device":device.name,"samples":samples],options:.sortedKeys)
    .write(to:URL(fileURLWithPath:CommandLine.arguments.last!))
