let env=ProcessInfo.processInfo.environment
let tags=(env["VARIANTS"] ?? "base").components(separatedBy:",")
let selected=env["SCENE"] ?? "all", timing=env["MODE"]=="time"
let reps=Int(env["REPS"] ?? "1")!
let strides=(env["STRIDES"] ?? "2,1").split(separator:",").map{Int($0)!}
var rows=[[String:Any]]()
func keys(_ a:[UInt32],_ b:[UInt32])->Set<UInt64>{
    Set(zip(a,b).map{ExactCpuOracle.packKey($0.0,$0.1)})
}
func recall(_ groups:[TieGroup],_ window:[Set<UInt64>])->Double{
    var slots=0,hit=0
    for g in groups {
        slots+=g.slots
        var found=0
        for key in g.members where found<g.slots {if window.contains(where:{$0.contains(key)}){found+=1}}
        hit+=found
    }
    return slots==0 ? 100 : 100*Double(hit)/Double(slots)
}
for sc in makeScenarios() where selected=="all" || sc.name.localizedCaseInsensitiveContains(selected) {
    let frames=(0..<sc.steps).map(sc.makeFrame)
    setenv("GRAPH","base",1)
    let mesh=CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
    var oracles=[Int:ExactOracleResult]()
    if !timing {for i in sc.evalSteps{oracles[i]=ExactCpuOracle.evaluate(mesh:mesh,pos:frames[i],queryRadius:sc.queryRadius,topK:4)}}
    let windowFrames=Set(sc.evalSteps.flatMap{[$0-2,$0-1,$0]})
    for stride in strides{
        let engines=try tags.map{tag -> FastCollisionEngine in
            let parts=tag.components(separatedBy:"+")
            setenv("VARIANT",parts[0],1)
            setenv("GRAPH",parts.count>1 ? parts[1]:"base",1)
            let m=parts.count>1 ? CollisionMesh(restPositions:sc.restPos,faces:sc.faces):mesh
            return try FastCollisionEngine(device:device,mesh:m,config:CollisionConfig(backend:.stKnn,queryRadius:sc.queryRadius,hashStride:stride))
        }
        var trials=[[[Double]]](repeating:[],count:tags.count)
        for rep in (timing ? -1 : 0)..<reps {
            for e in engines {e.reset()}
            var times=[[Double]](repeating:[],count:tags.count),scores=[[Double]](repeating:Array(repeating:0,count:5),count:tags.count)
            var recentV=[[Set<UInt64>]](repeating:[],count:tags.count),recentE=recentV
            var invalid=Array(repeating:0,count:tags.count)
            for (i,f) in frames.enumerated(){
                for k in tags.indices {
                    let j=(k+i+rep+tags.count)%tags.count,e=engines[j]
                    if !timing && windowFrames.contains(i){
                        let res=e.detect(positions:f)
                        let vt=keys(res.vtV,res.vtF),ee=keys(res.ee0,res.ee1)
                        for (a,b) in zip(res.ee0,res.ee1) {
                            if a>=b || Int(b)>=mesh.edgeCount {invalid[j]+=1;continue}
                            let x=Int(a)*2,y=Int(b)*2
                            if mesh.edges[x]==mesh.edges[y] || mesh.edges[x]==mesh.edges[y+1] || mesh.edges[x+1]==mesh.edges[y] || mesh.edges[x+1]==mesh.edges[y+1] {invalid[j]+=1}
                        }
                        for (a,b) in zip(res.vtV,res.vtF) {
                            if Int(a)>=mesh.vertexCount || Int(b)>=mesh.faceCount {invalid[j]+=1;continue}
                            let x=Int(b)*3
                            if mesh.faces[x]==a || mesh.faces[x+1]==a || mesh.faces[x+2]==a {invalid[j]+=1}
                        }
                        recentV[j].append(vt); recentE[j].append(ee)
                        if recentE[j].count>3{recentV[j].removeFirst(); recentE[j].removeFirst()}
                        if let o=oracles[i] {
                            let v=[recall(o.vtCritGroups,recentV[j]),recall(o.eeCritGroups,recentE[j]),recall(o.vtTopKGroups,recentV[j]),recall(o.eeTopKGroups,recentE[j]),Double(res.vtV.count+res.ee0.count)/Double(max(1,o.vtAllCount+o.eeAllCount))]
                            for bit in v.indices {scores[j][bit]+=v[bit]/Double(sc.evalSteps.count)}
                        }
                    }else{
                        let t=f.withUnsafeBufferPointer{e.detectRaw(positionsPtr:$0.baseAddress!,queryRadius:sc.queryRadius,outVtV:nil,outVtF:nil,outEe0:nil,outEe1:nil).gpuMs}
                        if i>=5 {times[j].append(t)}
                    }
                }
            }
            if rep>=0 {
                for j in tags.indices {
                    if timing{trials[j].append(times[j])}
                    else{rows.append(["scene":sc.name,"variant":tags[j],"stride":stride,"rep":rep,"scores":scores[j],"invalid":invalid[j]]);print(sc.name,stride,tags[j],scores[j].map{String(format:"%.3f",$0)}.joined(separator:" "));fflush(stdout)}
                }
            }
        }
        if timing {for j in tags.indices {rows.append(["scene":sc.name,"variant":tags[j],"stride":stride,"times":trials[j]])}}
    }
    try JSONSerialization.data(withJSONObject:["device":device.name,"rows":rows],options:.sortedKeys).write(to:URL(fileURLWithPath:CommandLine.arguments.last!))
}
