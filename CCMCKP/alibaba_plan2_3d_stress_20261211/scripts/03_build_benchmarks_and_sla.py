import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
READS=[]
def guard(event,args):
 if event!='open' or not isinstance(args[0],(str,bytes)):return
 p=Path(args[0]).resolve()
 if any(part in {'raw','future_pools','holdout','holdout_by_service'} for part in p.parts):
  raise PermissionError('Raw and holdout directory inputs forbidden, including original-source aliases')
 try:rel=p.relative_to(ROOT.resolve()).as_posix()
 except ValueError:return
 if rel.startswith(('raw/','processed/future_pools/','processed/holdout/','processed/holdout_by_service/')):
  raise PermissionError('SLA construction must not open raw or holdout paths: '+rel)
 READS.append(rel)
sys.addaudithook(guard)
from common_3d import *
from collections import Counter
import pickle,math
source_guard()

def convolve(arrays,K):
 dp=[1]+[0]*K;den=1
 for a in arrays:
  nxt=[0]*(K+1)
  for v,c in Counter(map(int,a)).items():
   if v>K:continue
   for k in range(v,K+1):
    if dp[k-v]:nxt[k]+=dp[k-v]*c
  dp=nxt;den*=len(a)
 return dp,den
def quantile(dp,den,p,q):
 s=0
 for k,v in enumerate(dp):
  s+=v
  if s*q>=den*p:return k+1
 return None
def probability(dp,den,T):
 n=sum(dp[:T]);return dict(numerator=str(n),denominator=str(den),value=n/den)
def calibrate(samples,safe,cheap):
 K=256
 while True:
  ds,den=convolve([samples[f] for f in safe],K);dc,denc=convolve([samples[f] for f in cheap],K);assert den==denc
  low=quantile(ds,den,199,200);high=quantile(dc,den,19,20)
  if low is not None and high is not None:break
  K*=2
  assert K<=1048576,'Quantile support exceeds registered engineering bound; no alternate SLA rule'
 assert low<high,('SLA anchor gate failed',low,high)
 tight=(3*low+high+3)//4;loose=(9*low+11*high+19)//20;assert tight<loose
 cases=[]
 for intensity,T in [('tight',tight),('loose',loose)]:
  ps=probability(ds,den,T);pc=probability(dc,den,T)
  assert int(ps['numerator'])*200>=den*199 and int(pc['numerator'])*20<den*19
  cases.append(dict(intensity=intensity,tmax=T,safe_exact_probability=ps,cheap_exact_probability=pc,gate_pass=True,strict_event='sum<T'))
 return dict(L_safe=low,U_cheap=high,T_tight=tight,T_loose=loose,truncation_K=K,
             L_safe_probability=probability(ds,den,low),L_safe_previous_probability=probability(ds,den,low-1),
             U_cheap_probability=probability(dc,den,high),U_cheap_previous_probability=probability(dc,den,high-1),
             safe_selection=safe,cheap_selection=cheap,cases=cases,strict_event='sum<T')

if __name__=='__main__':
 sel=read(ROOT/'metadata/SELECTION_FROZEN_3D.json');assert sel['status']=='PASS'
 # Reading gate summaries is permitted; future durations are never opened.
 assert read(ROOT/'metadata/FUTURE_GATE_PASSED.json')['status']=='PASS'
 selected=sel['selected_services'];large=sel['L_large'];sizes=[(15,1000),(30,1500),(60,large)]
 draws={}
 for c in selected:
  dm=c['dm'];numeric=int(dm.split('_')[1])
  for j in range(20):
   with np.load(ROOT/'processed/cleaned_training_pools'/f'{dm}_tier{j:02d}.npz') as z:
    order=np.lexsort((z['source_row'],z['timestamp']))
    perm=np.random.default_rng(np.random.SeedSequence([20261211,numeric,j,1])).choice(len(order),large,replace=False)
    draws[dm,j]=dict(rt=z['rt'][order],source_row=z['source_row'][order],timestamp=z['timestamp'][order],perm=perm)
 cases=[];instances=[];manifest={};index=[]
 for m,L in sizes:
  name=f'ALI3D_{m}_20_{L}_';d=ROOT/'processed/benchmarks'/name;d.mkdir(parents=True,exist_ok=False)
  groups={i:[j*m+i for j in range(20)] for i in range(m)}
  (d/'node_to_factor.pkl').write_bytes(pickle.dumps(groups,protocol=4))
  samples={};costs=np.zeros(m*20);items=[];source=np.zeros((m*20,L),dtype=np.uint64);times=np.zeros((m*20,L),dtype=np.uint32)
  for i,c in enumerate(selected[:m]):
   values=[]
   for j in range(20):
    q=draws[c['dm'],j];ix=np.sort(q['perm'][:L]);a=q['rt'][ix];sr=q['source_row'][ix];ts=q['timestamp'][ix]
    assert len(a)==L and len(np.unique(sr))==L and np.all(ts<1260000) and np.all(a>0)
    values.append(dict(a=a,sr=sr,ts=ts,mean=float(a.mean()),sd=float(a.std(ddof=0))))
   scale=float(np.median([q['mean']+q['sd'] for q in values]))
   for j,q in enumerate(values):
    f=j*m+i;a=q['a'];samples[f]=a;source[f]=q['sr'];times[f]=q['ts']
    noise=float(np.random.default_rng(np.random.SeedSequence([20261211,int(c['dm'].split('_')[1]),j,2])).uniform(.85,1.15))
    costs[f]=10*scale/max(1e-9,q['mean']+q['sd'])*noise
    centered=a-a.mean();var=float(np.mean(centered**2));skew=float(np.mean(centered**3)/var**1.5) if var else 0.
    p95,p99=map(float,np.quantile(a,[.95,.99]));np.savetxt(d/f'{f}_sample.txt',a,fmt='%.18e')
    (d/f'{f}_dist.txt').write_text(f'dist_type alibaba_trace_empirical\nsample_mean {q["mean"]:.18e}\nsample_standard_deviation {q["sd"]:.18e}\ndm {c["dm"]}\ntier {j}\np95 {p95:.18e}\np99 {p99:.18e}\nskewness {skew:.18e}\n',encoding='utf-8')
    items.append(dict(factor_id=f,class_i=i,tier_j=j,dm=c['dm'],train_n=L,training_pool_n=c['tiers'][j]['training_count'],
                      sample_mean=q['mean'],sample_std_ddof0=q['sd'],sample_p95=p95,sample_p99=p99,sample_max=int(a.max()),
                      sample_skewness=skew,cost=float(costs[f]),price_noise=noise,
                      source_rows_location=f'sample_provenance.npz source_row[{f}]',num_pods=len(c['tiers'][j]['pods'])))
    index.append(dict(instance=name,class_i=i,tier_j=j,factor_id=f,dm=c['dm'],cost=format(costs[f],'.18e'),
                      sample_file=f'processed/benchmarks/{name}/{f}_sample.txt',
                      holdout_file=f'processed/holdout/{name}/{f}_holdout.txt',
                      canonical_holdout_file=f'processed/holdout_by_service/{c["dm"]}/tier_{j:02d}_holdout.txt'))
  np.savetxt(d/'cost.txt',costs,fmt='%.18e');np.savez_compressed(d/'sample_provenance.npz',source_row=source,timestamp=times)
  safe=[min(g,key=lambda f:(float(samples[f].mean()+2.33*samples[f].std(ddof=0)),f)) for g in groups.values()]
  cheap=[min(g,key=lambda f:(costs[f],f)) for g in groups.values()]
  sla=calibrate(samples,safe,cheap);sla.update(safe_cost=float(costs[safe].sum()),cheap_cost=float(costs[cheap].sum()))
  for row in sla['cases']:cases.append(dict(index=len(cases)+1,instance=name,m=m,N=20,L=L,**row))
  meta=dict(schema='Alibaba_CCMCKP_Plan2_3DStress_v1',instance=name,m=m,N=20,L=L,items=items,
            column_major_factor_id='j*m+i',selected_services=[c['dm'] for c in selected[:m]],SLA_exact_verification=sla,
            T_tight=sla['T_tight'],T_loose=sla['T_loose'],training_window_ms=[0,1260000],future_window_ms=[1260000,1800000],
            SLA_scope='Frozen training-only synthetic capacity; not production end-to-end deadline',
            cost_scope='Seeded inverse mean+populationSD relative proxy; not real cloud tariff or resource causal effect',
            probability_scope='Independent empirical marginal product; not joint request probability or population confidence guarantee',
            sampling_scope='Prefixes of one frozen random draw; chronologically sorted files are nested source-row subsets, not literal text prefixes',
            selection_sha256=sha(ROOT/'metadata/SELECTION_FROZEN_3D.json'),algorithm_runs_started=0)
  write(d/'instance_meta.json',meta);manifest[name]={p.name:sha(p) for p in sorted(d.iterdir()) if p.is_file()}
  instances.append(dict(instance=name,m=m,L=L,SLA=sla,T_per_class_tight=sla['T_tight']/m,T_per_class_loose=sla['T_loose']/m))
  print('EXACT_SLA_FROZEN',name,sla['T_tight'],sla['T_loose'],'per_class_ms',sla['T_tight']/m,sla['T_loose']/m,flush=True)
 write(ROOT/'processed/benchmarks/BENCHMARK_MANIFEST.json',manifest)
 write(ROOT/'processed/benchmarks/CASES_ALI3D.json',cases)
 with (ROOT/'数据索引.csv').open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(index[0]));writer.writeheader();writer.writerows(index)
 write(ROOT/'metadata/STEP3_BUILD_AND_SLA.json',dict(status='PASS',instances=instances,all_six_SLA_gates_pass=True,
       installed_read_guard=True,opened_paths=sorted(set(READS)),future_duration_values_read=False,solver_executed=False,
       holdout_alias_creation='Deferred to finalization to keep all holdout paths outside this construction process'))
