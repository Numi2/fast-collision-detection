import statistics as st,json
from pathlib import Path
hosts=('macmini','numi')
def rows(h,tag):return json.loads(Path('raw',f'{h}-{tag}.json').read_text())['rows']
def comparison(r,tag='ship',baseline='base'):
 arms=r['modes'];a,b=[list(map(st.mean,r['trials'][arms.index(t)])) for t in (baseline,tag)]
 return st.median(a),st.median(b),st.median(100*(y/x-1) for x,y in zip(a,b))
def stages(h,scene,shift,tag):
 r=rows(h,'stages');v=[z['times'] for z in r if (z['scene'],z['shift'],z['tag'])==(scene,shift,tag)]
 return [st.median(t)*1e-6 for t in list(zip(*v))[:4]]
def life(h,sc,shift,tag):
 r=[x for i in range(4) for x in rows(h,f'life-{i}-{tag}') if x['scene']==sc and x['shift']==shift]
 return [st.median(z[k] for z in r) for k in ('meshMs','setupMs','lifetimeMs')]
def main():
 for h in hosts:
  print(h)
  for r in rows(h,'primary'):
   print(r['scene'],r['shift'],r['stride'],*(round(x,3) for x in comparison(r)))
if __name__=='__main__':main()
