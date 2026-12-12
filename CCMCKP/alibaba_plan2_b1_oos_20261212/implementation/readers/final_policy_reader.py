"""Independent state-machine replay: no optimizer, policy or writer imports."""
from fractions import Fraction as F

def replay_final_policy(raw,archive,selection,cost,near,model_cost,costs):
 m=raw['BE_RO_model'];calls=m['native_calls'];assert m['candidates']==calls
 assert m['implementation_revision']=='B1-v2.4-A3-dual-dynamic-budget' and m['stage2_enabled'] is False
 assert m['global_time_limit_sec']==600 and m['lss_tail_reserve_sec']==30
 assert raw['stage2_enabled'] is False and raw['global_time_limit_sec']==600 and raw['lss_tail_reserve_sec']==30
 score=lambda s:archive[tuple(s)]['private_probability']
 order=lambda xs:sorted(xs,key=lambda s:(cost(s),-score(s),s))
 def cut(pool):
  v=order(pool)
  if len(v)<5:return None
  protect=any(score(s)>=.991 for s in v) and not any(score(s)>=.991 for s in v[:4])
  return v[3 if protect else 4]
 accepted={};attempted=set();at=0;eps=.0003;anchor_count=0;lastfinish=0.
 frames=m['certification_frames'];assert len(frames)<=4
 if not m.get('partial'):assert frames
 def consume(s,tier,fi):
  nonlocal at,eps,anchor_count,lastfinish
  if at==len(calls):assert m.get('partial')=='global_new_call_deadline' and not frames[fi]['complete'];return False
  c=calls[at];at+=1;selection(c['selection']);key=tuple(c['selection']);assert key==s and key not in attempted
  assert c['frame']==fi and c['tier']==c['mode']==tier and c['epsilon_before']==eps
  assert F(c['cost_exact'])==cost(s) and F(c['omega'])==F(archive[s]['omega']) and F(c['lambda'])==F(archive[s]['lambda']) and c['witness']==archive[s]['witness'];near(c['cost'],archive[s]['cost']);assert c['cand_cost']==c['cost']
  assert c['witness_metric']==archive[s]['witness_metric']
  assert c['private_probability']==c['cand_p_fft']==score(s)
  ref=cut(accepted);z=c['stage1_cutoff'];assert z['has_bound']==(ref is not None) and z['reference_selection']==(list(ref) if ref else [])
  assert z['c_ref_exact']==(str(cost(ref)) if ref else None)
  if ref:
   assert F(z['c_cut_exact'])==cost(ref)-F(1,1000000)
   if tier!='anchor':assert cost(s)<=cost(ref)-F(1,1000000)
  if tier=='anchor':assert score(s)>=.991;anchor_count+=1;assert anchor_count<=2
  elif tier=='tier1_ge_099':assert score(s)>=.99
  else:assert tier=='tier2_band' and .99-eps<=score(s)<.99
  assert c['start']==c['launch_t_sec'] and 0<=c['start']<570 and c['start']>=lastfinish
  rem=570-c['start'];assert rem>.5-1e-8 and abs(c['remaining_search_at_launch']-rem)<1e-8
  assert 0<c['cdf_cap_sec']<=min(90,rem)+1e-8 and abs(c['cdf_cap_sec']-min(90,rem))<1e-8
  assert abs(c['slice_deadline']-(c['start']+c['cdf_cap_sec']))<1e-8 and c['slice_deadline']<=570+1e-8
  assert c['start']<=c['finish']<=570.1 and abs(c['finish_t_sec']-c['finish'])<.01
  lastfinish=c['finish']
  attempted.add(s)
  if c['hard_timeout']:assert c['state']=='unknown' and 'certificate' not in c
  if c['state']=='accepted':
   p=c['certificate'];assert int(p['lower_numerator'])*100>=99*int(p['denominator']);accepted[s]=archive[s]['cost'];eps=max(eps,.0002,.99-score(s))
  assert c['passed_099']==(c['state']=='accepted') and c['epsilon_after']==eps
  assert F(c['epsilon_after'])>=F(.0002) and F(c['epsilon_after'])>=F(c['epsilon_before'])
  return True
 for fi,fr in enumerate(frames):
  assert fr['round']==fi and fr['native_begin']==at and 0<=fr['query_count']<=len(m['queries'])
  expected=order(s for s,a in archive.items() if a['private_probability'] is not None and any(o['query_index']<fr['query_count'] for o in a['origins']))
  assert fr['archive']==[list(s) for s in expected]
  trials=[]
  if not any(score(s)>=.991 for s in accepted) and anchor_count<2:
   safes=[s for s in expected if s not in attempted and score(s)>=.991]
   if safes:
    trials=[safes[0]];high=min(safes,key=lambda s:(-score(s),cost(s),s))
    if high!=trials[0] and anchor_count==0:trials.append(high)
  assert fr['anchor_trials']==[list(s) for s in trials]
  partial=False
  for s in trials:
   if not consume(s,'anchor',fi):partial=True;break
   if s in accepted:break
  if not partial:
   for tier in ['tier1_ge_099','tier2_band']:
    for s in expected:
     if s in attempted:continue
     if tier=='tier1_ge_099' and score(s)<.99:continue
     if tier=='tier2_band' and not (.99-eps<=score(s)<.99):continue
     ref=cut(accepted)
     if ref and cost(s)>cost(ref)-F(1,1000000):break
     if not consume(s,tier,fi):partial=True;break
    if partial:break
  if fr['complete']:assert not partial and fr['native_end']==at
  else:assert m.get('partial')=='global_new_call_deadline' and fi==len(frames)-1
 assert at==len(calls) and eps==m['epsilon_fft_final']
 for tier,key in [('anchor','stage1_anchor_calls'),('tier1_ge_099','stage1_tier1_calls'),('tier2_band','stage1_tier2_calls')]:assert m[key]==raw[key]==sum(c['tier']==tier for c in calls)
 pool={tuple(p['selection']):p for p in m['certified_pool']};assert set(pool)==set(accepted)
 for s,p in pool.items():assert p['cost']==accepted[s] and p['source']=='BE_RO_Pure' and 0<=p['found_seconds']<=m['stop_seconds']
 all_order=order(pool);safe=next((s for s in all_order if score(s)>=.991),None)
 assert m['stage1_safe_anchor_certified']==raw['stage1_safe_anchor_certified']==(safe is not None)
 assert m['stage1_safe_anchor_cost']==raw['stage1_safe_anchor_cost']==(archive[safe]['cost'] if safe else None)
 protect=safe is not None and all_order.index(safe)>=5;view=all_order[:5]
 if protect:view=view[:4]+[safe]
 assert m['shortlist_safe_anchor_protected']==raw['shortlist_safe_anchor_protected']==protect
 assert m['shortlist_input_selections']==[list(s) for s in view]
 assert [q['selection'] for q in raw['candidate_shortlist']]==[list(s) for s in sorted(view,key=lambda s:(model_cost(s,costs),s))]
 return accepted
