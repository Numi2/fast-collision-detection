from pathlib import Path
import subprocess as sp
folder=Path('leaf');folder.mkdir(exist_ok=True)
m=Path('joined/Sources/FastCollision/Resources/Bvh8.metal');s=m.read_text()
key='                        float d2 = bvhEdgeDistSqFast(p0, d1, aLen2, invA, pos4[v0].xyz, pos4[v1].xyz);'
assert s.count(key)==1
opts={'control':s,'interval':s.replace(key,'''                        float3 a = pos4[v0].xyz, b = pos4[v1].xyz;
                        if (filterWide && any((min(a,b) > wideQuery.hi) | (max(a,b) < wideQuery.lo))) continue;
'''+key.replace('pos4[v0].xyz, pos4[v1].xyz','a,b')),'lower':s.replace(key,'''                        float3 a = pos4[v0].xyz, b = pos4[v1].xyz;
                        if (filterWide) {
                            float3 gap = max(max(min(a,b) - max(p0,p1), min(p0,p1) - max(a,b)), 0.0f);
                            if (dot(gap,gap) > r2 * 1.005f + 1.0e-6f) continue;
                        }
'''+key.replace('pos4[v0].xyz, pos4[v1].xyz','a,b'))}
for tag,shader in opts.items():
 p=folder/(tag+'.metal');p.write_text(shader)
 for k in (4,8):
  sp.run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math','-DBVH8_TOP_K='+str(k),'-DBVH8_SWEPT='+str(int(k==8)),str(p),'-o',str(folder/(tag+'-'+str(k)+'.metallib'))],check=True)
