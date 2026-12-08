struct Arm { let reset:()->Void; let owned:([Float])->Double; let raw:([Float])->Double; let detect:([Float])->([[UInt64]],Double) }
func pack(_ a:[UInt32],_ b:[UInt32])->[UInt64] { zip(a,b).map{UInt64($0.0)<<32 | UInt64($0.1)}.sorted() }
func makeArm(_ name:String,_ sc:Scenario,_ stride:Int,_ k:Int,_ maxVT:Int,_ maxEE:Int)throws ->Arm {
    let room=name.hasSuffix("Room"),limit=2*(k>0 ? k : min(16,4*stride))
    // FACTORIES
    fatalError(name)
}
let env=ProcessInfo.processInfo.environment
let mode=env["MODE"] ?? "time", names=(env["ARMS"] ?? "base,speed").components(separatedBy:",")
let shifts=(env["OFFSETS"] ?? "0,64").split(separator:",").map{Float($0)!}
let strides=(env["STRIDES"] ?? "1,2").split(separator:",").map{Int($0)!}
let reps=Int(env["REPS"] ?? "1")!, k=Int(env["TOPK"] ?? "0")!, maxVT=Int(env["VT"] ?? "0")!, maxEE=Int(env["EE"] ?? "0")!
var rows=[[String:Any]]()
func hits(_ g:[TieGroup], _ s:Set<UInt64>)->[Int] {
 var n=0,h=0;for x in g {n+=x.slots;var f=0;for id in x.members where f<x.slots && s.contains(id) {f+=1};h+=f};return [h,n]
}
for sc in makeScenarios() where env["SCENES"]=="all" || sc.name.hasPrefix(env["SCENES"] ?? "32K") {
 for offset in shifts {
  let frames=(0..<sc.steps).map {i -> [Float] in
   var f=sc.makeFrame(i);let moving=env["MOTION"]=="1";let x=moving ? offset*Float(i)/Float(sc.steps-1):offset
   for j in 0..<f.count/3 {f[3*j]+=x;f[3*j+1]+=moving ? -x:x;f[3*j+2]+=moving ? x*0.5:x};return f
  }
  var oracles=[Int: ExactOracleResult]()
  if mode=="quality" {
   let mesh=FastCollision.CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
   for i in sc.evalSteps { oracles[i]=ExactCpuOracle.evaluate(mesh:mesh,pos:frames[i],queryRadius:sc.queryRadius) }
  }
  for stride in strides {
   if mode == "life" {
    var setup = [[Double]](repeating: [], count: names.count), total = setup, gpu = setup
    for rep in -1..<reps {
     for j in names.indices {
      let a = (j+rep+names.count) % names.count
      try autoreleasepool {
      let start = ProcessInfo.processInfo.systemUptime
      let arm = try makeArm(names[a],sc,stride,k,maxVT,maxEE)
      let built = ProcessInfo.processInfo.systemUptime
      var g = 0.0
      for f in frames { g += arm.owned(f) }
      let finished = ProcessInfo.processInfo.systemUptime
      if rep >= 0 {
       setup[a].append(1000*(built-start));total[a].append(1000*(finished-start));gpu[a].append(g)
      }
      }
     }
    }
    rows.append(["scene":sc.name,"shift":offset,"stride":stride,"modes":names,"setup":setup,"life":total,"gpu":gpu])
    print(sc.name,offset,stride,"life");fflush(stdout)
    continue
   }
   let arms=try names.map{try makeArm($0,sc,stride,k,maxVT,maxEE)}
   var trials=[[[Double]]](repeating:[],count:names.count), wall=trials, quality=[[String:Any]](), different=0,duplicates=0, checks=0, subsetFailures=0
   for rep in (mode=="time" || mode=="wall" ? -1 : 0)..<(mode=="time" || mode=="wall" ? reps : 1) {
    arms.forEach{$0.reset()};var gpu=[[Double]](repeating:[],count:arms.count), cpu=gpu
    var recent=[[[Set<UInt64>]]](repeating:[],count:arms.count)
    for (i,f) in frames.enumerated() {
     var ref=[[UInt64]]()
     for j in arms.indices {
      let a=(mode=="time" || mode=="wall") ? (j+i/stride+rep+arms.count)%arms.count : j
      if mode=="time" || mode=="wall" {
       let now=ProcessInfo.processInfo.systemUptime
       if mode=="time" {gpu[a].append(arms[a].raw(f))}
       else {gpu[a].append(arms[a].owned(f))}
       cpu[a].append(1000*(ProcessInfo.processInfo.systemUptime-now));continue
      }
      let (pairs,_)=arms[a].detect(f)
      if mode=="quality" {
       let sets=pairs.map{Set($0)};recent[a].append(sets);if recent[a].count>3 {recent[a].removeFirst()}
       if let o=oracles[i] {
        let vt=recent[a].reduce(into:Set<UInt64>()){$0.formUnion($1[0])},ee=recent[a].reduce(into:Set<UInt64>()){$0.formUnion($1[1])}
        quality.append(["i":i,"arm":names[a],"vt":hits(o.vtTopKGroups,vt),"ee":hits(o.eeTopKGroups,ee),"vc":hits(o.vtCritGroups,vt),"ec":hits(o.eeCritGroups,ee),"iv":hits(o.vtTopKGroups,sets[0]),"ie":hits(o.eeTopKGroups,sets[1]),"count":pairs.map{$0.count},"unique":sets.map{$0.count}])
       }
      } else if a==0 {ref=pairs} else {
       checks+=1
       if mode=="union" {
        for t in 0..<2 {
         let full=Set(ref[t]), actual=Set(pairs[t])
         if names[a]=="base" {if !actual.isSubset(of:full) {subsetFailures+=1}}
         else {if full != actual {different+=1};duplicates+=pairs[t].count-actual.count}
        }
       } else if pairs != ref {different+=1}
      }
     }
    }
    if rep>=0 {for a in arms.indices {trials[a].append(gpu[a]);wall[a].append(cpu[a])}}
   }
   rows.append(["scene":sc.name,"shift":offset,"stride":stride,"modes":names,"trials":trials,"wall":wall,"quality":quality,"checks":checks,"different":different,"duplicates":duplicates,"subsetFailures":subsetFailures])
   print(sc.name,offset,stride,checks,different,duplicates);fflush(stdout)
  }
 }
}
try JSONSerialization.data(withJSONObject:["device":device.name,"rows":rows],options:.sortedKeys).write(to:URL(fileURLWithPath:CommandLine.arguments.last!))
