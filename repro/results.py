import json,statistics as st
from pathlib import Path
def rows(h,t):return json.loads(Path(f'raw/{h}-{t}.json').read_text())['rows']
def metrics(q):
 return [round(st.mean(100*(a/b if b else 1) for a,b in (v[k] for v in q['rows'])),3) for k in ('vt','ee','vc','ec','instantVT','instantEE')]
def timing(r,name,base):
 a,b=[[st.mean(f) for f in r['trials'][r['modes'].index(k)]] for k in [base,name]];return [st.median(a),st.median(b),st.median(100*(y/x-1) for x,y in zip(a,b))]
if __name__=='__main__':
 import sys
 for q in rows(*sys.argv[1:3]): print(q['scene'],q['offset'],q['arm'],metrics(q))
