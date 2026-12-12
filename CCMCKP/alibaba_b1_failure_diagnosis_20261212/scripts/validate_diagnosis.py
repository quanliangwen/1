from pathlib import Path
from collections import Counter
from fractions import Fraction
from math import prod,gcd
import json,hashlib,time,numpy as np
W=Path(__file__).resolve().parent;S=W/'stage';OLD=Path(r'E:/codex/CCMCKP/alibaba_plan2_b1_oos_20261212_work');D=Path(r'E:/codex/CCMCKP/alibaba_plan2_3d_20261211_work/dataset')
z=json.loads((S/'RUN_DIAGNOSTICS.json').read_text(encoding='utf-8'));calls=json.loads((S/'CDF_CALLS.json').read_text(encoding='utf-8'));probes=json.loads((S/'EXACT_TRAINING_CANDIDATES.json').read_text());grid=json.loads((S/'INDEPENDENT_GRID_PROBE.json').read_text())
loose=[r for r in z['runs'] if r['case_index']==6];tight=[r for r in z['runs'] if r['case_index']==5]
assert len(loose)==len(tight)==30 and sum(r['valid'] for r in loose)==1 and all(r['valid'] for r in tight)
assert all(r['successful_selection_present_in_archive'] and r['winning_tier1_rank']==10 for r in loose)
assert len(set(tuple(r['eligible_tier1_ids'][:10]) for r in loose))==1
firstsix=loose[0]['eligible_tier1_ids'][:6];firstnine=loose[0]['eligible_tier1_ids'][:9]
for r in loose[1:]:
 cc=[c for c in calls if c['run_id']==r['run_id']]
 assert len(cc)==6 and [c['candidate_id'] for c in cc]==firstsix and all(c['state']=='unknown' and c['hard_timeout'] for c in cc)
 assert all(abs(c['cdf_cap_sec']-90)<1e-9 for c in cc[:5]) and cc[-1]['cdf_cap_sec']<90
assert all(r['query_time_limit_count']==0 for r in z['runs'])
byid={q['candidate_id']:q for q in probes['candidates']}
assert all(byid[k]['dyadic_strict_boundary_stalls'] for k in firstnine)
assert byid[z['successful_loose_selection_id']]['strict_pass_099']
# Independent ordinary DP, a distinct implementation from packed polynomials.
def direct_dp(arrays,T):
 hs=[Counter(map(int,a)) for a in arrays];K=T+1-sum(min(h) for h in hs);dp=[1]+[0]*(K-1)
 for h in hs:
  v=[0]*K;low=min(h)
  for w,n in h.items():
   w-=low
   if w>=K:continue
   for j in range(K-w):
    if dp[j]:v[j+w]+=dp[j]*n
  dp=v
 return sum(dp[:-1]),sum(dp),prod(map(len,arrays))
cache={};independent=[]
for k in firstnine+[z['successful_loose_selection_id']]:
 q=byid[k];arrays=[]
 for fid in q['selection']:
  if fid not in cache:
   values=np.loadtxt(D/'processed/benchmarks/ALI3D_60_20_1800_'/f'{fid}_sample.txt',dtype=float);assert np.all(values==np.floor(values));cache[fid]=values.astype(np.int64)
  arrays.append(cache[fid])
 start=time.perf_counter();n,nc,d=direct_dp(arrays,479)
 assert (n,nc,d)==(int(q['strict_numerator']),int(q['closed_numerator']),int(q['denominator']))
 independent.append(dict(candidate_id=k,independent_DP_matches=True,seconds=time.perf_counter()-start))
q=byid[firstsix[0]];aligned=next(g for g in grid['grids'] if g['bins']==479);fine=next(g for g in grid['grids'] if g['bins']==65536)
assert aligned['lower_numerator']==aligned['upper_numerator']==q['strict_numerator'] and aligned['infeasible']
assert fine['lower_numerator']==q['strict_numerator'] and fine['upper_numerator']==q['closed_numerator'] and not fine['infeasible'] and not fine['accepted']
assert 65536>60*479 and all(gcd(b,479)==1 for b in [1024,4096,16384,65536,262144,1048576])
P=json.loads((OLD/'campaign/PROTOCOL.json').read_text())
for n,h in P['input_pins'].items():
 rel=n.split('/inputs/',1)[1];p=D/'processed/benchmarks'/rel if '/' in rel else OLD/'implementation/input_snapshots'/rel
 assert hashlib.sha256(p.read_bytes()).hexdigest()==h
receipt=dict(status='PASS_LOG_AND_MATHEMATICAL_DIAGNOSIS',failed_loose_runs_reviewed=29,tight_control_runs_reviewed=30,all_failed_runs_had_the_successful_selection=True,same_first_six_timeouts_all_failures=True,winning_tier1_rank_all_runs=10,nine_earlier_candidates_exactly_below_099_but_closed_above_099=True,ordinary_integer_DP=independent,GMP_independent_grid_bounds_match_exact_lattice=True,all_2108_original_input_pins_unchanged=True,original_run_outputs_replaced=False,algorithm_modified=False,new_optimizer_runs=0,future_data_read=False,load_attribution='Timing evidence supports a shared-resource/pre-CDF slowdown contribution; no paired idle-versus-load causal replay, so no exclusive hardware attribution or percentage is claimed')
(S/'VALIDATION.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(receipt))
