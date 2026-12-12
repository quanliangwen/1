from pathlib import Path
from fractions import Fraction as F
from datetime import datetime,timezone
from math import comb
import json,csv,statistics,hashlib,numpy as np
W=Path(__file__).resolve().parent;S=W/'stage';z=json.loads((S/'OOS_EVALUATION.json').read_text(encoding='utf-8'));plan=json.loads((W/'ANALYSIS_PLAN.json').read_text());assert z['registered']==720
rows=z['rows'];assert len(rows)==720;idx=np.random.default_rng(2026121249).integers(0,30,size=(100000,30))
def sf(a):return F(int(a['numerator']),int(a['denominator']))
def g(r):return max(F(0),sf(r['training'])-sf(r['future']))
def signtest(pos,neg):
 n=pos+neg
 return sum(comb(n,k) for k in range(pos,n+1))/2**n if n else 1.
def holm(p):
 order=sorted(range(len(p)),key=lambda i:(p[i],i));ans=[0.]*len(p);prev=0.
 for j,i in enumerate(order):prev=max(prev,(len(p)-j)*p[i]);ans[i]=min(1.,prev)
 return ans
assert signtest(30,0)==2**-30 and signtest(0,0)==1 and holm([.01,.03,.2])==[.03,.06,.2]
def ci(v):
 a=np.asarray(v,dtype=float)
 if not len(a):return [None,None]
 if len(a)==30:b=a[idx].mean(axis=1)
 else:
  # A descriptive complete-case interval; failures are disclosed separately.
  b=a[np.random.default_rng(2026121249).integers(0,len(a),size=(100000,len(a)))].mean(axis=1)
 return [float(np.quantile(b,.025)),float(np.quantile(b,.975))]
groups=[]
for base in range(1,7):
 for L in [500,1000,1500,1800]:
  rr=sorted([r for r in rows if r['case']['base_case_index']==base and r['case']['L']==L],key=lambda r:r['rep']);assert len(rr)==30;gg=[r for r in rr if r['valid']];c=rr[0]['case']
  def vals(k):return [r[k] for r in gg]
  tp=[r['training']['probability'] for r in gg];fp=[r['future']['probability'] for r in gg];gap=[r['training']['probability']-r['future']['probability'] for r in gg];gp=[float(g(r)) for r in gg];short=[float(max(F(0),F(99,100)-sf(r['future']))) for r in gg]
  def mean(a):return statistics.mean(a) if a else None
  groups.append(dict(base_case_index=base,m=c['m'],N=20,L=L,intensity=c['intensity'],T_ms=c['tmax'],registered=30,valid=len(gg),failed=30-len(gg),future_pass_count=sum(r['future']['passes_099'] for r in gg),unconditional_attainment=sum(r['future']['passes_099'] for r in gg)/30,cost_mean=mean(vals('cost')),cost_sd=statistics.stdev(vals('cost')) if len(gg)>1 else None,train_mean=mean(tp),future_mean=mean(fp),future_mean_CI95=ci(fp),future_min=min(fp) if fp else None,signed_gap_mean=mean(gap),positive_gap_mean=mean(gp),positive_gap_mean_CI95=ci(gp),shortfall_099_mean=mean(short),mean_seconds=mean([r['whole_seconds'] for r in rr]),unique_valid_selections=len({tuple(r['selection']) for r in gg})))
comparisons=[];paired=[]
for base in range(1,7):
 for L in [1000,1500,1800]:
  pairs=[]
  for rep in range(1,31):
   a=next(r for r in rows if r['case']['base_case_index']==base and r['case']['L']==500 and r['rep']==rep);b=next(r for r in rows if r['case']['base_case_index']==base and r['case']['L']==L and r['rep']==rep);assert a['cpu']==b['cpu'] and a['seed']==b['seed']
   att_a=bool(a['valid'] and a['future']['passes_099']);att_b=bool(b['valid'] and b['future']['passes_099']);q=dict(base_case_index=base,L=L,rep=rep,seed=a['seed'],cpu=a['cpu'],valid_500=a['valid'],valid_L=b['valid'],attainment_500=att_a,attainment_L=att_b)
   if a['valid'] and b['valid']:
    d=g(a)-g(b);q.update(positive_gap_decrease=float(d),positive_gap_decrease_exact=str(d),future_probability_change=b['future']['probability']-a['future']['probability'],cost_change=b['cost']-a['cost'],cost_change_pct=100*(b['cost']-a['cost'])/a['cost']);pairs.append((a,b,d))
   paired.append(q)
  ds=[float(q[2]) for q in pairs];pos=sum(q[2]>0 for q in pairs);neg=sum(q[2]<0 for q in pairs);ties=len(pairs)-pos-neg;aa=[q for q in paired if q['base_case_index']==base and q['L']==L];gains=sum(not q['attainment_500'] and q['attainment_L'] for q in aa);losses=sum(q['attainment_500'] and not q['attainment_L'] for q in aa)
  comparisons.append(dict(base_case_index=base,L_reference=500,L=L,paired_valid=len(pairs),missing_pairs=30-len(pairs),improved_pairs=pos,worsened_pairs=neg,tied_pairs=ties,mean_positive_gap_decrease=statistics.mean(ds) if ds else None,mean_positive_gap_decrease_CI95=ci(ds),sign_test_one_sided_raw_p=signtest(pos,neg),mean_future_probability_change=statistics.mean(q[1]['future']['probability']-q[0]['future']['probability'] for q in pairs) if pairs else None,mean_cost_change=statistics.mean(q[1]['cost']-q[0]['cost'] for q in pairs) if pairs else None,attainment_gains=gains,attainment_losses=losses))
adj=holm([q['sign_test_one_sided_raw_p'] for q in comparisons])
for q,p in zip(comparisons,adj):q['holm_adjusted_p']=p;q['evidence_typical_gap_reduction']=bool(q['missing_pairs']==0 and q['mean_positive_gap_decrease']>0 and p<.05)
out=dict(schema='L_only_ablation_preplanned_conditional_analysis_v1',created_utc=datetime.now(timezone.utc).isoformat(),analysis_plan_sha256=hashlib.sha256((W/'ANALYSIS_PLAN.json').read_bytes()).hexdigest(),registered=720,independent_training_draw_replicates=30,groups=groups,comparisons=comparisons,paired_rows=paired,significant_gap_reduction_comparisons=sum(q['evidence_typical_gap_reduction'] for q in comparisons),family_size=18,bootstrap_replicates=100000,bootstrap_seed=2026121249,inference_scope=plan['scope'],holdout_previously_evaluated=True,sign_test_targets_direction_frequency_not_mean=True)
(S/'ANALYSIS.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def csvwrite(name,rr):
 with (S/name).open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
csvwrite('GROUP_SUMMARY_24.csv',groups);csvwrite('PLANNED_COMPARISONS_18.csv',comparisons)
# Optional fields differ across successful and missing pairs.
with (S/'PAIRED_DIFFERENCES_540.csv').open('w',encoding='utf-8-sig',newline='') as f:
 fields=list(dict.fromkeys(k for r in paired for k in r));w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(paired)
print(json.dumps(dict(status='ANALYZED_PREPLANNED_18_COMPARISONS',significant=out['significant_gap_reduction_comparisons'],groups=groups,comparisons=comparisons),ensure_ascii=True))
