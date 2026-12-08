from pathlib import Path
import json,statistics as st
metrics=['engineMs','meshToFirstMs','trajectoryMs','pipelineMs','orderMs','allocDelta','restGpuMs']
def records(h,arm,backend,which):
    rows=[]
    for p in Path('raw').glob(f'{h}-{arm}-{backend}-[3S]*-[0-3].json'):
        for i,r in enumerate(json.loads(p.read_text())['rows']):
            if (which=='warm' and r['trial']!=0) or (which=='first' and i==0):
                rows.append(r)
    return rows
def stats(h,sc,backend='st',which='warm'):
    pair=[]
    for arm in ['base','after']:
        group=[r for r in records(h,arm,backend,which) if r['scene']==sc]
        pair.append({k:st.median(r[k] for r in group) for k in metrics} if group else {})
    return pair
def cross(h):
    q=json.loads(Path(f'raw/{h}-cross-qual.json').read_text())['rows']; t=json.loads(Path(f'raw/{h}-cross-time.json').read_text())['rows']
    for k in [2,1]:
        for arm in ['base','p35','p36','joint']:
            group=[r['scores'] for r in q if r['stride']==k and r['variant']==arm]
            base,alt=[next(r['times'] for r in t if r['stride']==k and r['variant']==tag) for tag in ['base',arm]]
            yield k,arm,[st.median(a) for a in zip(*group)], st.median((st.mean(y)/st.mean(x)-1)*100 for x,y in zip(base,alt))
def verify(h):
    for name in ['bvh-equal-s1','bvh-equal-s2','switch-s1','switch-s2','grid-equal']:
        a,b=[json.loads(Path(f'raw/{h}-{arm}-{name}.json').read_text())['rows'] for arm in ['base','after']]
        assert len(a)==len(b)
        print(h,name,len(a),sum(x!=y for x,y in zip(a,b)),sum(x['nEE']+x['nVT'] for x in a))
def read(h):
    data=json.loads(Path(f'raw/{h}-read-perf-all-1.json').read_text())['rows']
    for kind in ['st','bvh','swept']:
        selected=[r for r in data if r['backend']==kind]
        for scene in ['all','32K Two-Layer Shear','32K Single-Layer Fold','12K Irregular Sleeve']:
            g=[r for r in selected if scene=='all' or r['scene']==scene]; groups=[]
            for arm in [0,1]:
                groups.append([sum(st.mean(r['wall'][arm][rep]) for r in g) for rep in range(len(g[0]['wall'][0]))])
            a,b=groups
            yield kind,scene, *map(st.median,[a,b]),st.median((y/x-1)*100 for x,y in zip(a,b))
if __name__=='__main__':
    for h in ['macmini','numi']:
        for scene in ['32K Two-Layer Shear','32K Single-Layer Fold','12K Irregular Sleeve']:
            a,b=stats(h,scene)
            if b:print(h,scene,[(k,round(a[k],2),round(b[k],2)) for k in metrics[:6]])
        if Path(f'raw/{h}-after-score.json').exists():verify(h)
        if Path(f'raw/{h}-cross-time.json').exists():
            for r in cross(h):print(h, r[0],r[1],r[2][2:4],round(r[3],1))
        if Path(f'raw/{h}-read-perf-all-1.json').exists():
            for row in read(h): print(h,row)
