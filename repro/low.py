from pathlib import Path
import subprocess as sub,shutil
r=Path('cross');out=Path('bin/low');out.mkdir(exist_ok=True)
q='Sources/FastCollision/Resources/StKnn.metal'
def frozen(ref):return sub.check_output(['git','-C','src','show',ref+':'+q],text=True)
base=frozen('HEAD');p36=frozen('origin/pr-36');joint=(r/'joint.metal').read_text()
def regular(s):
 s=s.replace('uint secondarySlot = 1u + u.detectCount % 3u;', 'uint secondarySlot = 1u;')
 return s.replace('uint slot = (k + u.detectCount) & 7u;', 'uint slot = k;')
vt=base[:base.index('inline void evalEdgeCand(')]
vt=vt.replace('    device atomic_uint* vtRevOut [[buffer(16)]],','    device atomic_uint* vtRevOut [[buffer(16)]],\n    device const uint* direct8 [[buffer(17)]],')
assert 'direct8 [[buffer(17)]]' in vt
vt=vt.replace('ring6[k] = nv;','ring6[k] = direct8[gBase + k];').replace('(gap2 > LOCAL_CREASE_R2 || d2 > LOCAL_CREASE_R2)','d2 >= LOCAL_CREASE_R2')
ee=base[base.index('inline void evalEdgeCand('):].replace('(gap2 > LOCAL_CREASE_R2 || dist2 > LOCAL_CREASE_R2)','dist2 >= LOCAL_CREASE_R2')
opt=regular(joint[joint.index('// The six-link propagation stencil'):])
p36vt=p36[:p36.index('inline void evalEdgeCand(')]
cases={'six':vt+ee,'sixfast':vt+opt,'widefast':p36vt+opt,'boundary':vt.replace('uint ring6[6];','bool fullRing = direct8[gBase+5] != INVALID_ID;\n        uint ring6[6];').replace('ring6[k] = direct8[gBase + k];','ring6[k] = fullRing ? nv : direct8[gBase+k];')+opt}
for name,s in cases.items():
 f=r/(name+'.metal');f.write_text(s)
 sub.run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math','-DST_EXTENDED_EDGE_RINGS=1',str(f),'-o',str(out/(name+'.metallib'))],check=True)
for f in ['base','joint','p36','p35']:shutil.copy2(Path('bin/cross')/(f+'.metallib'),out)
p=r/'Sources/FastCollision/FastCollisionEngine.swift';s=p.read_text().replace('usesDirectVT = arm == "joint" || arm == "p36"', 'let low = ["six","sixfast","widefast","boundary"].contains(arm)\n        usesDirectVT = low || arm == "joint" || arm == "p36"').replace('let tag = arm == "joint"', 'let tag = low && extended ? "joint" : arm == "joint"')
p.write_text(s)
sub.run(['swift','build','--package-path',r,'-c','release','--product','fcd-bench'],check=True)
shutil.copy2(r/'.build/release/fcd-bench',out/'lab')
