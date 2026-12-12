"""Independent deterministic replay of own-archive feasibility-first scheduling."""
from fractions import Fraction as F
def replay_final_policy(raw,archive,selection,cost,near,model_cost,costs):
 m=raw['BE_RO_model'];calls=m['native_calls'];assert m['candidates']==calls
 assert m['implementation_revision']=='B1-v2.4-IntLattice-FeasibilityFirst'
 assert m['certification_schedule']=='own_archive_fft_desc_then_original_cost_tiers' and m['integer_lattice_exact_CDF']
 for z in [m,raw]:
  assert z['lss_tail_reserve_sec']==0 and z['io_tail_reserve_sec']==2 and z['global_time_limit_sec']==600
  assert z['eval_mode']=='fft_plus_exact_cdf_only' and z['lss_called'] is False
 score=lambda s:archive[s]['private_probability']
 order=lambda xs:sorted(xs,key=lambda s:(cost(s),-score(s),s))
 accepted={};attempted=set();at=0;eps=.0003;lastfinish=0.
 frames=m['certification_frames'];assert len(frames)<=4
 def consume(s,tier,fi):
  nonlocal at,eps,lastfinish
  if at==len(calls):assert m.get('partial')=='global_new_call_deadline' and not frames[fi]['complete'];return False
  c=calls[at];at+=1;selection(c['selection']);assert tuple(c['selection'])==s and s not in attempted
  assert c['frame']==fi and c['tier']==c['mode']==tier and c['epsilon_before']==eps
  assert F(c['cost_exact'])==cost(s) and c['witness']==archive[s]['witness']
  assert F(c['omega'])==F(archive[s]['omega']) and F(c['lambda'])==F(archive[s]['lambda'])
  assert c['witness_metric']==archive[s]['witness_metric'];near(c['cost'],float(cost(s)))
  assert c['cand_cost']==c['cost'] and c['private_probability']==c['cand_p_fft']==score(s)
  ref=min(accepted,key=lambda x:(cost(x),-score(x),x)) if accepted else None
  z=c['stage1_cutoff'];assert z['has_bound']==(ref is not None) and z['reference_selection']==(list(ref) if ref else [])
  assert (F(z['c_ref_exact']) if ref else z['c_ref_exact'])==(cost(ref) if ref else None)
  if ref:assert F(z['c_cut_exact'])==cost(ref)-F(1,1000000) and cost(s)<=cost(ref)-F(1,1000000)
  assert tier in ['feasibility_first','tier1_ge_099','tier2_band']
  if tier=='tier1_ge_099':assert score(s)>=.99
  if tier=='tier2_band':assert .99-eps<=score(s)<.99
  assert c['start']==c['launch_t_sec'] and lastfinish<=c['start']<598
  rem=598-c['start'];assert rem>.5-1e-8 and abs(c['remaining_search_at_launch']-rem)<1e-8
  assert abs(c['cdf_cap_sec']-min(90,rem))<1e-8 and abs(c['slice_deadline']-(c['start']+c['cdf_cap_sec']))<1e-8
  # Cleanup is assessed against the recorded enclosing run, not an arbitrary
  # 0.1-second grace. The computation's requested deadline still ends <=598.
  assert c['start']<=c['finish']<=m['stop_seconds']<=600 and abs(c['finish_t_sec']-c['finish'])<.01
  lastfinish=c['finish'];attempted.add(s)
  if c['hard_timeout']:assert c['state']=='unknown' and 'certificate' not in c
  if c['state']=='accepted':
   p=c['certificate'];assert int(p['lower_numerator'])*100>=99*int(p['denominator']);accepted[s]=archive[s]['cost'];eps=max(eps,.0002,.99-score(s))
  assert c['passed_099']==(c['state']=='accepted') and c['epsilon_after']==eps
  return True
 for fi,fr in enumerate(frames):
  assert fr['round']==fi and fr['native_begin']==at and fr['anchor_trials']==[]
  if fi:assert not accepted
  expected=order(s for s,a in archive.items() if a['private_probability'] is not None and any(o['query_index']<fr['query_count'] for o in a['origins']))
  assert fr['archive']==[list(s) for s in expected];partial=False;seed_attempts=[]
  if not accepted:
   for s in sorted(expected,key=lambda s:(-score(s),cost(s),s)):
    if s in attempted:continue
    seed_attempts.append(list(s))
    if not consume(s,'feasibility_first',fi):partial=True;break
    if s in accepted:break
  assert fr['feasibility_first_attempts']==seed_attempts
  if not partial:
   for tier in ['tier1_ge_099','tier2_band']:
    for s in expected:
     if s in attempted:continue
     if tier=='tier1_ge_099' and score(s)<.99:continue
     if tier=='tier2_band' and not(.99-eps<=score(s)<.99):continue
     if accepted and cost(s)>min(cost(x) for x in accepted)-F(1,1000000):break
     if not consume(s,tier,fi):partial=True;break
     if s in accepted:break
    if partial:break
  if fr['complete']:assert not partial and fr['native_end']==at
  else:assert m.get('partial')=='global_new_call_deadline' and fi==len(frames)-1
 assert at==len(calls) and eps==m['epsilon_fft_final']
 for tier,key in [('feasibility_first','feasibility_first_calls'),('tier1_ge_099','stage1_tier1_calls'),('tier2_band','stage1_tier2_calls')]:
  assert m[key]==sum(c['tier']==tier for c in calls)
  if tier!='feasibility_first':assert raw[key]==m[key]
 pool={tuple(p['selection']):p for p in m['certified_pool']};assert set(pool)==set(accepted)
 for s,p in pool.items():assert p['cost']==accepted[s] and p['source']=='BE_RO_Pure' and 0<=p['found_seconds']<=m['stop_seconds']
 for z in [m,raw]:assert z['stage1_safe_anchor_certified'] is False and z['stage1_safe_anchor_cost'] is None and z['shortlist_safe_anchor_protected'] is False and z['stage1_anchor_calls']==0
 view=order(pool)[:1];assert m['shortlist_input_selections']==[list(s) for s in view] and [q['selection'] for q in raw['candidate_shortlist']]==[list(s) for s in view]
 return accepted
