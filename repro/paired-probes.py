import json,statistics as s
from pathlib import Path
def summarise(host,kind):
 rows=json.loads(Path('raw',host+'-rotate-'+kind+'.json').read_text())['rows'];scenes=list(dict.fromkeys(r['scene'] for r in rows));out={}
 for k in (2,1):
  a,b=[{r['scene']:list(map(s.mean,r['times'])) for r in rows if r['variant']==t and r['stride']==k} for t in ('base','stream')]
  def pair(ns):
   v=[[sum(x) for x in zip(*(m[n] for n in ns))] for m in (a,b)]
   return s.median(v[0]),s.median(v[1]),s.median(100*(y/x-1) for x,y in zip(*v))
  out[k]={n:pair([n]) for n in scenes};out[k].update(suite=pair(scenes),regular=pair(scenes[:9]))
 return out
if __name__=='__main__':
 for h in ('macmini','numi'):
  for k,row in summarise(h,'confirm').items():
   print(h,k,'suite',row['suite'],'sleeve',row['12K Irregular Sleeve'],'regular',row['regular'],[(n,round(v[-1],2)) for n,v in row.items() if v[-1]>0])
