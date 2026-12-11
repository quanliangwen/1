"""Independent train-only audits of native certificates and failed inner SLA."""
from pathlib import Path
import json,sys,hashlib
import numpy as np
W=Path(__file__).resolve().parents[1];O=Path('E:/codex/CCMCKP/us_bts_mirror_20261210_work')
sys.path.insert(0,str(O/'scripts'));from exact_integer import convolve
def probability(arrays,t):
 a,d=convolve(arrays,t-1);return sum(a),d
reg=json.loads((W/'metadata/REGRESSION_VERIFIED.json').read_text());bench=O/'processed/benchmarks/BTS_10_VARN_500_'
checks=[]
for row in reg['rows']:
 candidates=[row['result']] if row['result'] else []
 if row.get('retained'):candidates+=row['retained']
 for candidate in candidates:
  ids=candidate['selection'];arrays=[np.loadtxt(bench/f'{fid}_sample.txt',dtype=np.int32) for fid in ids];n,d=probability(arrays,456);c=candidate['certificate']
  assert d==int(c['denominator']);assert int(c['lower_numerator'])<=n<=int(c['upper_numerator'])
  if c['lower_numerator']==c['upper_numerator']:assert n==int(c['lower_numerator'])
  checks.append(dict(run=row['name'],selection=ids,exact_numerator=str(n),denominator=str(d)))
source=json.loads((W/'metadata/BUILD_VERIFIED.json').read_text())
for name,h in source['source_sha256'].items():assert hashlib.sha256((W/'solver_source'/name).read_bytes()).hexdigest()==h,name
I=W/'inner_2022';frozen=json.loads((I/'metadata/SELECTION_FROZEN.json').read_text());sla=json.loads((I/'metadata/STEP3_SLA_EXACT.json').read_text());proofs=[]
options=[o for m in frozen['markets'] for o in m['options']];arrays=[]
for o in options:
 name='_'.join(map(str,o['key']));pool=np.load(I/'processed/train_pools'/(name+'.npz'));assert set(pool['flight_date']//10000)=={2022}
 token=np.frombuffer(hashlib.sha256(name.encode()).digest()[:8],dtype='<u4');seed=[20261210,o['origin_market'],o['dest_market'],int(token[0]),int(token[1]),1]
 idx=np.random.default_rng(np.random.SeedSequence(seed)).choice(len(pool['arr_delay_min']),500,replace=False);arrays.append(pool['arr_delay_min'][idx])
for rule,rows in sla['attempts'].items():
 for m,row in rows.items():
  L,U=row['L_safe'],row['U_cheap'];sc,sd=convolve([arrays[x] for x in row['safe']],L-1);cc,cd=convolve([arrays[x] for x in row['cheap']],U-1)
  sn,cn=sum(sc),sum(cc);assert sn*200>=sd*199 and (sn-sc[-1])*200<sd*199;assert cn*20>=cd*19 and (cn-cc[-1])*20<cd*19
  proofs.append(dict(rule=rule,m=int(m),L_safe=L,U_cheap=U,no_separating_SLA=L>=U,safe_at_L=str(sn),safe_before_L=str(sn-sc[-1]),safe_denominator=str(sd),cheap_at_U=str(cn),cheap_before_U=str(cn-cc[-1]),cheap_denominator=str(cd)))
assert any(p['no_separating_SLA'] for p in proofs if p['rule']=='mean_plus_2.33_std') and any(p['no_separating_SLA'] for p in proofs if p['rule']=='p99')
out=dict(status='PASS_AUDIT',native_certificate_checks=len(checks),source_files_verified=len(source['source_sha256']),inner_training_only=True,independent_quantile_checks=len(proofs)*2,proofs=proofs,regression_certificates=checks)
(W/'metadata/INDEPENDENT_PREFLIGHT_AUDIT.json').write_text(json.dumps(out,indent=2),encoding='utf-8',newline='\n')
print('PASS',len(checks),'native certificates;',len(proofs)*2,'inner quantile boundary checks; no validation or holdout accessed')
