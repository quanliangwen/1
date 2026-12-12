from pathlib import Path
from itertools import product
import hashlib,json,pickle
import numpy as np
from exact_product import probability
W=Path(__file__).resolve().parent;D=Path(r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset')
tests=[([[1,2],[2,4]],6),([[1,1,3],[2,2],[1,5]],6),([[60000,1],[2,2,3]],4),([[1,2],[1]],2),([[1],[2]],4)]
for arrays,T in tests:
 n,d=probability(arrays,T);outcomes=list(product(*arrays));assert d==len(outcomes) and n==sum(sum(x)<T for x in outcomes)
verified=[]
for c in json.loads((D/'processed/benchmarks/CASES_ALI3D.json').read_text(encoding='utf-8')):
 directory=D/'processed/benchmarks'/c['instance'];meta=json.loads((directory/'instance_meta.json').read_text(encoding='utf-8'))
 for which in ['safe','cheap']:
  chosen=meta['SLA_exact_verification'][which+'_selection']
  arrays=[np.loadtxt(directory/f'{f}_sample.txt',dtype=np.float64).astype(np.int64) for f in chosen]
  n,d=probability(arrays,c['tmax']);expected=c[which+'_exact_probability']
  assert n==int(expected['numerator']) and d==int(expected['denominator'])
  verified.append(dict(case=c['index'],reference=which,numerator=str(n),denominator=str(d)))
result=dict(status='PASS_EXACT_POLYNOMIAL_ENGINE',brute_force_cases=len(tests),frozen_training_reference_checks=len(verified),
            future_pools_opened=False,engine_sha256=hashlib.sha256((W/'exact_product.py').read_bytes()).hexdigest(),details=verified)
(W/'EXACT_ENGINE_VALIDATION.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(result['status'],len(verified),'training checks',flush=True)
