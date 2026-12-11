from common_3d import *
from collections import defaultdict,Counter
import gc,shutil
source_guard();training_guard()

def partition(ps,minimum):
 ps=sorted(ps,key=lambda p:(p['training_mean'],p['pod']));n=len(ps);counts=np.array([p['training_count'] for p in ps],dtype=np.int64)
 s=np.concatenate((np.array([0],dtype=np.int64),np.cumsum(counts)));total=int(s[-1]);INF=np.iinfo(np.int64).max//4
 assert (20*total)**2*20<INF,'DP integer objective bound'
 dp=np.full((21,n+1),INF,dtype=np.int64);back=np.full((21,n+1),-1,dtype=np.int32);dp[0,0]=0
 for k in range(1,21):
  for end in range(k,n-(20-k)+1):
   starts=np.arange(k-1,end);cnt=s[end]-s[starts];valid=(cnt>=minimum)&(dp[k-1,starts]<INF)
   if not np.any(valid):continue
   v=np.full(len(starts),INF,dtype=np.int64);delta=20*cnt[valid]-total
   v[valid]=dp[k-1,starts[valid]]+delta*delta;q=int(np.argmin(v));dp[k,end]=v[q];back[k,end]=starts[q]
 if dp[20,n]>=INF:return None
 tiers=[];end=n
 for k in range(20,0,-1):
  begin=int(back[k,end]);sub=ps[begin:end]
  tiers.append(dict(tier=k-1,pods=[p['pod'] for p in sub],training_count=sum(p['training_count'] for p in sub),
                    training_mean_pod_min=sub[0]['training_mean'],training_mean_pod_max=sub[-1]['training_mean']))
  end=begin
 tiers.reverse();assert end==0 and min(t['training_count'] for t in tiers)>=minimum
 return tiers

def lookup(path,wanted):return {i:v for i,v in enumerate(ids(path)) if i in wanted}

if __name__=='__main__':
 # A coarse filter can exclude only services that cannot meet exact minimums after duplicate removal.
 aggregate=defaultdict(lambda:[0,0,0])
 for k in range(7):
  prefix=CACHE/f'shard_{k:02d}';assert Path(str(prefix)+'.pass2.json').exists()
  saved=Path(str(prefix)+'.pass2_all.json')
  if not saved.exists():shutil.copyfile(Path(str(prefix)+'.pass2.json'),saved)
  with Path(str(prefix)+'.pods.tsv').open(encoding='utf-8',newline='') as f:
   for r in csv.DictReader(f,delimiter='\t'):
    v=aggregate[r['dm'],r['pod']]
    for a,field in enumerate(['count','sum_rt','sum_rt2']):v[a]+=int(r[field])
 rough=defaultdict(list)
 for (dm,pod),(n,s,s2) in aggregate.items():rough[dm].append((pod,n))
 coarse=sorted(dm for dm,ps in rough.items() if sum(n for _,n in ps)>=25000 and sum(n>=100 for _,n in ps)>=20)
 assert len(coarse)<65535
 mapping=CACHE/'coarse_mapping.tsv';index={dm:i for i,dm in enumerate(coarse)}
 with mapping.open('w',encoding='utf-8',newline='\n') as f:
  for dm,pod in sorted(aggregate):
   if dm in index:f.write(f'{dm}\t{pod}\t{index[dm]}\n')
 write(ROOT/'metadata/COARSE_TRAINING_CANDIDATES.json',dict(services=coarse,count=len(coarse),arbitrary_top120_cap=False,
       policy='All rough services >=25000 calls and >=20 Pods each with rough count>=100; exact eligibility cannot increase after dedup'))
 del aggregate,rough;gc.collect();print('COARSE_CANDIDATES',len(coarse),flush=True)
 for k in range(7):
  out=CACHE/f'candidate_{k:02d}.bin';done=CACHE/f'candidate_{k:02d}.complete.json'
  if not done.exists():
   scanner('candidate',k,mapping,out)
   write(done,dict(bytes=out.stat().st_size,sha256=sha(out),dtype_bytes=CDT.itemsize))
 # Exact full-string trace union and intersections; no fixed-width hash is treated as an identity.
 all_train=set();shared=set();per_shard=[]
 for k in range(7):
  current=set(ids(CACHE/f'shard_{k:02d}.traceids.bin'));shared.update(current&all_train);all_train.update(current)
  per_shard.append(len(current));print('TRACE_UNION',k,len(all_train),'shared',len(shared),flush=True)
 del current;ordered=sorted(all_train)
 with (ROOT/'processed/train_traceids.bin').open('wb') as f:
  f.write(struct.pack('<I',len(ordered)))
  for value in ordered:b=value.encode('utf-8');f.write(struct.pack('<I',len(b)));f.write(b)
 trace_union_n=len(ordered);del ordered,all_train;gc.collect()
 write(ROOT/'metadata/TRAIN_TRACEID_UNION.json',dict(count=trace_union_n,per_shard_unique_all_rows=per_shard,
       shared_traceids_across_training_shards=len(shared),sha256=sha(ROOT/'processed/train_traceids.bin'),
       scope='All traceids observed in pass1, including rows failing later filters'))
 seen={};removed=[];podstats=defaultdict(lambda:[0,0,0]);shards=[]
 for k in range(7):
  a=np.memmap(CACHE/f'candidate_{k:02d}.bin',dtype=CDT,mode='r')
  ti={i:v for i,v in enumerate(ids(CACHE/f'shard_{k:02d}.traceids.bin')) if v in shared}
  mask=np.isin(a['trace_index'],np.array(list(ti),dtype=np.uint32));rows=np.flatnonzero(mask)
  ri=lookup(CACHE/f'shard_{k:02d}.rpcids.bin',set(map(int,a['rpc_index'][rows])));drop=[]
  for ix in rows:
   key=ti[int(a['trace_index'][ix])],ri[int(a['rpc_index'][ix])];sr=int(a['source_row'][ix])
   if key in seen:
    assert seen[key]['source_row']<sr;drop.append(int(ix))
    removed.append(dict(traceid=key[0],rpc_id=key[1],kept=seen[key],removed=dict(shard=k,index=int(ix),source_row=sr)))
   else:seen[key]=dict(shard=k,index=int(ix),source_row=sr)
  np.save(CACHE/f'candidate_{k:02d}_removed_indices.npy',np.array(drop,dtype=np.int64),allow_pickle=False)
  keep=np.ones(len(a),dtype=bool);keep[drop]=False;ps=list(ids(CACHE/f'shard_{k:02d}.selected_podids.bin'))
  counts=np.bincount(a['pod_index'][keep],minlength=len(ps));sums=np.bincount(a['pod_index'][keep],weights=a['rt'][keep],minlength=len(ps))
  sums2=np.bincount(a['pod_index'][keep],weights=a['rt'][keep].astype(np.uint64)**2,minlength=len(ps))
  for pi,pk in enumerate(ps):
   n=int(counts[pi]);v=podstats[pk]
   assert sums[pi].is_integer() and sums2[pi].is_integer() and sums2[pi]<2**53
   v[0]+=n;v[1]+=int(sums[pi]);v[2]+=int(sums2[pi])
  shards.append(dict(shard_id=k,pass1=read(CACHE/f'shard_{k:02d}.pass1.json'),
                     pass2=read(CACHE/f'shard_{k:02d}.pass2_all.json'),coarse_observations=len(a),cross_shard_duplicates_removed=len(drop)))
  print('EXACT_TRAIN_DEDUP',k,'rows',len(a),'removed',len(drop),flush=True)
  del a,mask,rows,ti,ri,keep,ps;gc.collect()
 bydm=defaultdict(list);allpods=[]
 for pk,(n,s,s2) in sorted(podstats.items()):
  dm,pod=pk.split('|',1);p=dict(dm=dm,pod=pod,training_count=n,training_sum_rt=s,training_sum_rt2=s2,training_mean=s/n)
  allpods.append(p)
  if n>=100:bydm[dm].append(p)
 write(ROOT/'processed/TRAIN_POD_STATISTICS.json',allpods)
 candidates=[];rejected=[]
 for dm,ps in bydm.items():
  n=sum(p['training_count'] for p in ps);means=[p['training_mean'] for p in ps]
  weighted=sum(p['training_sum_rt'] for p in ps)/n;ratio=max(means)/min(means)
  reasons=[]
  if len(ps)<20:reasons.append('qualified_pods_lt20')
  if n<40000:reasons.append('qualified_calls_lt40000')
  if ratio<1.3:reasons.append('heterogeneity_lt1.3')
  if weighted>50:reasons.append('service_mean_gt50ms')
  if max(means)>100:reasons.append('slowest_qualified_pod_mean_gt100ms')
  row=dict(dm=dm,qualified_training_calls=n,qualified_pods=len(ps),mean_ratio=ratio,weighted_mean_ms=weighted,max_pod_mean_ms=max(means))
  if reasons:rejected.append(dict(row,reasons=reasons))
  else:candidates.append(row)
 candidates.sort(key=lambda q:(-q['qualified_training_calls'],q['dm']));ladder=[];chosen=None
 for minimum in [2000,1800,1600,1500]:
  valid=[]
  for c in candidates:
   tiers=partition(bydm[c['dm']],minimum)
   if tiers is not None:valid.append(dict(c,tiers=tiers))
  ladder.append(dict(L_min=minimum,passing_services=len(valid)));print('DP_LADDER',minimum,len(valid),flush=True)
  if len(valid)>=60:chosen=(minimum,valid[:60]);break
 status='PASS' if chosen else 'FAIL_INSUFFICIENT_TRAINING_QUALIFIED_SERVICES'
 report=dict(status=status,shards=shards,coarse_candidate_count=len(coarse),candidate_count=len(candidates),candidate_ranking=candidates,
             rejected_services=rejected,DP_ladder=ladder,train_cross_shard_duplicates_removed=len(removed),duplicate_records=removed,
             future_read_for_selection=False,exact_identity='full traceid and rpc_id strings; first valid source_row retained',
             duplicate_scope='all coarse-candidate valid observed leaves across shards0..6',
             DP_objective='Exact integer 20^2-rescaled squared count imbalance; ascending split index tie-break',
             source_raw_hashes={str(k):sha(ROOT/'raw'/f'CallGraph_{k}.tar.gz') for k in range(7)})
 write(ROOT/'metadata/STEP1_SCAN_TRAIN_7SHARDS.json',report)
 if not chosen:raise SystemExit('TRAINING_GATE_FAILED; no future archive opened, no relaxed criteria or fabricated cases')
 minimum,selected=chosen
 write(ROOT/'metadata/SELECTION_FROZEN_3D.json',dict(status='PASS',selected_services=selected,L_large=minimum,selected_count=60,tiers_per_service=20,
       master_seed=20261211,training_window_ms=[0,1260000],future_window_ms=[1260000,1800000],future_opened_for_selection=False,
       freeze_utc=datetime.now(timezone.utc).isoformat(),selection_policy='first60 exact-qualified services in prescribed training count order'))
 with (ROOT/'metadata/mapping_1200.tsv').open('w',encoding='utf-8',newline='\n') as f:
  for i,c in enumerate(selected):
   for t in c['tiers']:
    for pod in t['pods']:f.write(f"{c['dm']}\t{pod}\t{i*20+t['tier']}\n")
 print('STEP1_FROZEN',minimum,'services60 tiers1200',flush=True)
