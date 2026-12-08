"""Instrument a temporary copy of the official harness to capture all canonical EE proposals."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'Sources/FastCollision/Resources/StKnn.metal'
s=p.read_text()
a=s.index('inline void evalEdgeCand(')
before,s=s[:a],s[a:]
s=s.replace('inline void evalEdgeCand(\n    uint e,','inline void evalEdgeCand(\n    device uint* dst, uint e,')
s=s.replace('    if (oe == INVALID_ID || oe <= e || alreadyInTopK(oe, bestId)) return;', '''    if (oe == INVALID_ID || oe <= e) return;
    uint n = dst[0]++;
    if (n < 96u) dst[n+1u] = oe;
    if (alreadyInTopK(oe,bestId)) return;''')
s=s.replace('device atomic_uint* eeRevOut [[buffer(16)]],','device atomic_uint* eeRevOut [[buffer(16)]],\n    device uint* proposals [[buffer(17)]],')
s=s.replace('    if (e < u.edgeCount) {','    if (e < u.edgeCount) {\n        device uint* dst=proposals + e*97u; dst[0]=0u;')
s=s.replace('evalEdgeCand(e,','evalEdgeCand(dst, e,')
p.write_text(before+s)
p=root/'Sources/FastCollision/FastCollisionEngine.swift'
s=p.read_text().replace('    private let bufStandaloneCounters:', '    private let proposals: MTLBuffer\n    private let bufStandaloneCounters:')
s=s.replace('        bufStandaloneCounters =','        proposals = Self.makeZeroBuf(device, e*97*4)\n        bufStandaloneCounters =')
s=s.replace('        enc.setBuffer(eeRevOut, offset: 0, index: 16)','        enc.setBuffer(eeRevOut, offset: 0, index: 16)\n        enc.setBuffer(proposals, offset:0, index:17)')
s=s.replace('    public func detect(positions:', '''    public func proposedEE() -> Set<UInt64> {
        let p = proposals.contents().assumingMemoryBound(to: UInt32.self)
        var pairs=Set<UInt64>()
        for i in 0..<mesh.edgeCount {
            let n=Int(p[97*i])
            precondition(n<=96)
            for j in 0..<n {
                pairs.insert(UInt64(i)<<32 | UInt64(p[97*i+1+j]))
            }
        }
        return pairs
    }
    public func detect(positions:''')
p.write_text(s)
p=root/'Sources/fcd-bench/main.swift'
s=p.read_text().split('let scenarios = makeScenarios()')[0]+'''
let sc=makeScenarios().first{$0.name=="12K Irregular Sleeve"}!
let mesh=CollisionMesh(restPositions:sc.restPos,faces:sc.faces)
let cfg=CollisionConfig(backend:.stKnn,queryRadius:sc.queryRadius,hashStride:2)
let e=try FastCollisionEngine(device:device,mesh:mesh,config:cfg)
e.reset()
var proposals=[Set<UInt64>](), emitted=[Set<UInt64>]()
var rows=[[String:Any]]()
for step in 0..<sc.steps {
    let frame=sc.makeFrame(step),result=e.detect(positions:frame,queryRadius:sc.queryRadius)
    let out=Set(zip(result.ee0,result.ee1).map{ExactCpuOracle.packKey($0.0,$0.1)})
    let cand=e.proposedEE()
    precondition(out.isSubset(of:cand))
    proposals.append(cand); emitted.append(out)
    if proposals.count>3 {proposals.removeFirst();emitted.removeFirst()}
    if sc.evalSteps.contains(step) {
        let oracle=ExactCpuOracle.evaluate(mesh:mesh,pos:frame,queryRadius:sc.queryRadius,topK:4)
        func count(_ groups:[TieGroup], _ sets:[Set<UInt64>])->Int {
            groups.reduce(0){sum,g in sum+min(g.slots,g.members.filter{key in sets.contains(where:{$0.contains(key)})}.count)}
        }
        let groups=oracle.eeTopKGroups
        rows.append(["step":step,"slots":groups.reduce(0){$0+$1.slots},"proposed":count(groups,proposals),"emitted":count(groups,emitted)])
    }
}
try JSONSerialization.data(withJSONObject:["device":device.name,"scene":sc.name,"stride":2,"rows":rows],options:.sortedKeys).write(to:URL(fileURLWithPath:CommandLine.arguments.last!))
'''
p.write_text(s)
