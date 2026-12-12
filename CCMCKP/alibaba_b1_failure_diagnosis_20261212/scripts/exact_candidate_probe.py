from pathlib import Path
from fractions import Fraction
from collections import Counter
import json,sys,time,csv,hashlib,numpy as np
W=Path(__file__).resolve().parent;S=W/'stage';OLD=Path(r'E:/codex/CCMCKP/alibaba_plan2_b1_oos_20261212_work');D=Path(r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset');sys.path.insert(0,str(OLD))
from exact_product import probability
calls=json.loads((S/'CDF_CALLS.json').read_text(encoding='utf-8'));cache={};results=[];seen=set()
for call in calls:
 key=(call['case_index'],call['candidate_id'])
 if key in seen:continue
 seen.add(key);ci=call['case_index'];name='ALI3D_60_20_1800_';T=355 if ci==5 else 479;arrays=[]
 for fid in call['selection']:
  if fid not in cache:
   p=D/'processed/benchmarks'/name/f'{fid}_sample.txt';v=[Fraction(t) for t in p.read_text().split()];assert all(a.denominator==1 for a in v)
   cache[fid]=np.array([a.numerator for a in v],dtype=np.int64)
  arrays.append(cache[fid])
 start=time.perf_counter();n,d=probability(arrays,T);nc,dc=probability(arrays,T+1);assert d==dc==1800**60
 q=dict(case_index=ci,candidate_id=call['candidate_id'],selection=call['selection'],cost=call['cost'],private_fft=call['private_probability'],exact_strict_probability=n/d,exact_closed_probability=nc/d,boundary_atom_probability=(nc-n)/d,strict_numerator=str(n),closed_numerator=str(nc),denominator=str(d),strict_pass_099=n*100>=99*d,closed_pass_099=nc*100>=99*d,dyadic_strict_boundary_stalls=(n*100<99*d<=nc*100),probe_seconds=time.perf_counter()-start)
 results.append(q)
(S/'EXACT_TRAINING_CANDIDATES.json').write_text(json.dumps(dict(future_data_read=False,original_results_replaced=False,method='Integer lattice exact polynomial counts at T and T+1',candidates=results),indent=2)+'\n')
fields=[k for k in results[0] if k not in ['selection','strict_numerator','closed_numerator','denominator']]
with (S/'EXACT_TRAINING_CANDIDATES.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.DictWriter(fp,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(results)
for q in results[:12]:print({k:v for k,v in q.items() if k not in ['selection','strict_numerator','closed_numerator','denominator']})
print('TOTAL',len(results),'STALLED',sum(q['dyadic_strict_boundary_stalls'] for q in results))
