from fractions import Fraction as F
from copy import deepcopy
from fft_policy_reader import replay_final_policy
def run(entries,planned):
 # Independent synthetic traces exercise both tiers, failed certificates, ties,
 # single-best cutoffs and forbidden post-success calls.
 archive={};costs=[]
 for j,(cost,p) in enumerate(entries):
  costs.append(float(cost));archive[(j,)]=dict(cost=float(cost),private_probability=p,witness={'s':j},witness_metric='sym',omega='1',origins=[{'query_index':0}],**{'lambda':'1'})
 cost=lambda s:sum((F(costs[j]) for j in s),F());score=lambda s:archive[tuple(s)]['private_probability']
 order=lambda xs:sorted(xs,key=lambda s:(cost(s),-score(s),s))
 calls=[];pool={};eps=.0003
 for t,(j,tier,state) in enumerate(planned):
  s=(j,);ref=order(pool)[0] if pool else None
  cut={'has_bound':ref is not None,'reference_selection':list(ref) if ref else [],'c_ref_exact':str(cost(ref)) if ref else None,'c_cut_exact':str(cost(ref)-F(1,1000000)) if ref else None}
  c=dict(selection=[j],frame=0,tier=tier,mode=tier,epsilon_before=eps,cost_exact=str(cost(s)),cost=float(cost(s)),cand_cost=float(cost(s)),witness=archive[s]['witness'],witness_metric='sym',omega='1',private_probability=score(s),cand_p_fft=score(s),stage1_cutoff=cut,start=float(t+1),launch_t_sec=float(t+1),remaining_search_at_launch=597.-t,cdf_cap_sec=90.,slice_deadline=91.+t,finish=1.5+t,finish_t_sec=1.5+t,hard_timeout=False,state=state,passed_099=state=='accepted',**{'lambda':'1'})
  if state=='accepted':
   c['certificate']={'lower_numerator':'99','denominator':'100'};pool[s]=dict(selection=[j],cost=float(cost(s)),source='BE_RO_Pure',found_seconds=1.4+t);eps=max(eps,.0002,.99-score(s))
  c['epsilon_after']=eps;calls.append(c)
 common=dict(lss_tail_reserve_sec=0,io_tail_reserve_sec=2,eval_mode='fft_plus_exact_cdf_only',lss_called=False,global_time_limit_sec=600,stage1_anchor_calls=0,stage1_safe_anchor_certified=False,stage1_safe_anchor_cost=None,shortlist_safe_anchor_protected=False)
 m=dict(common,implementation_revision='B1-v2.4-Eval-FFT-CDF-only',K=1,native_calls=calls,candidates=deepcopy(calls),certification_frames=[dict(round=0,native_begin=0,native_end=len(calls),query_count=1,anchor_trials=[],archive=[list(s) for s in order(archive)],complete=True)],epsilon_fft_final=eps,certified_pool=list(pool.values()),stop_seconds=20.,shortlist_input_selections=[list(s) for s in order(pool)[:1]],stage1_tier1_calls=sum(c['tier']=='tier1_ge_099' for c in calls),stage1_tier2_calls=sum(c['tier']=='tier2_band' for c in calls))
 raw=dict(common,BE_RO_model=m,candidate_shortlist=[pool[s] for s in order(pool)[:1]],stage1_tier1_calls=m['stage1_tier1_calls'],stage1_tier2_calls=m['stage1_tier2_calls'])
 def near(a,b):assert abs(a-b)<1e-8
 return replay_final_policy(raw,archive,lambda s:None,cost,near,lambda s,cs:sum(cs[j] for j in s),costs)
def test():
 cases=[([(1,.991),(2,.992)],[(0,'tier1_ge_099','accepted')]),
 ([(1,.991),(2,.992),(0,.9899)],[(0,'tier1_ge_099','unknown'),(1,'tier1_ge_099','accepted'),(2,'tier2_band','accepted')]),
 ([(1,.9899),(2,.9898)],[(0,'tier2_band','accepted')]),
 ([(1,.991),(2,.9899)],[(0,'tier1_ge_099','unknown'),(1,'tier2_band','unknown')]),
 ([(1,.991),(1,.992)],[(1,'tier1_ge_099','accepted')])]
 for entries,planned in cases:run(entries,planned)
 negatives=[([(1,.991),(2,.991)],[(0,'tier1_ge_099','accepted'),(1,'tier1_ge_099','accepted')]),
 ([(2,.991),(1,.991)],[(0,'tier1_ge_099','accepted')]),
 ([(1,.989),(2,.991)],[(1,'tier1_ge_099','accepted'),(0,'tier2_band','accepted')])]
 for entries,planned in negatives:
  try:run(entries,planned)
  except AssertionError:pass
  else:raise AssertionError('Invalid policy trace accepted')
 return {'valid_tier_traces':len(cases),'invalid_tier_traces_rejected':len(negatives)}
if __name__=='__main__':print(test())
