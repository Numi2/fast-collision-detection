import json,statistics as S
from pathlib import Path
def result(host):
 p=Path('raw')/(host+'-rotate-timing.json')
 if not p.exists():return
 d=json.loads(p.read_text())['rows']; allsc=list(dict.fromkeys(r['scene'] for r in d))
 for k in [2,1]:
  for tag in ['rot','stream']:
   a,b=[{r['scene']:list(map(S.mean,r['times'])) for r in d if r['variant']==t and r['stride']==k} for t in ['base',tag]]
   def cmp(ns):
    x=[sum(t) for t in zip(*(a[sc] for sc in ns))];y=[sum(t) for t in zip(*(b[sc] for sc in ns))];delta=[100*(v/u-1) for u,v in zip(x,y)]
    return [round(S.median(x),4),round(S.median(y),4),round(S.median(delta),2)]
   print(host,k,tag,'suite',cmp(allsc),'sleeve',cmp(allsc[-2:-1]),'ordinary',cmp(allsc[:9]),'irregular',cmp(allsc[9:]))
   if tag=='stream':print([(s,cmp([s])[-1]) for s in allsc])
 p=Path('raw')/(host+'-rotate-quality.json')
 if not p.exists():return
 q=json.loads(p.read_text())['rows']
 for k in [2,1]:
  for sc in allsc:
   v=[[S.mean(x) for x in zip(*(r['scores'] for r in q if r['variant']==t and r['stride']==k and r['scene']==sc))] for t in ['base','stream']]
   print(k,sc,'deltas',[round(y-x,3) for x,y in zip(*v)])
 print('invalid',sum(r['invalid'] for r in q))
if __name__=='__main__':
 for h in ['macmini','numi']:result(h)
