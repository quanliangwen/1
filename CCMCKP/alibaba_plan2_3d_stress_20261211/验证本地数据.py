"""Independent read-only checker. Does not import construction scripts."""
from pathlib import Path
from collections import Counter,defaultdict
import argparse,csv,gzip,hashlib,json,pickle,struct,time
import numpy as np
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def identifiers(p):
 opener=gzip.open if p.suffix=='.gz' else open
 with opener(p,'rb') as f:
  n=struct.unpack('<I',f.read(4))[0]
  for _ in range(n):
   size=struct.unpack('<I',f.read(4))[0];yield f.read(size).decode('utf-8')
  assert not f.read(1)
def convolution_counts(arrays,limit):
 distribution={0:1};den=1
 for a in arrays:
  histogram=Counter(map(int,a));den*=len(a);new={}
  for partial,count in distribution.items():
   for weight,multiplicity in histogram.items():
    total=partial+weight
    if total<limit:new[total]=new.get(total,0)+count*multiplicity
  distribution=new
 return distribution,den
def verify_qualification_failure(root):
 manifest=read(root/'SHA256SUMS.json');cache={}
 for rel,q in manifest.items():
  p=root/rel;s=p.stat();key=s.st_dev,s.st_ino,s.st_size
  if key not in cache:cache[key]=sha(p)
  assert s.st_size==q['bytes'] and cache[key]==q['sha256']
 extras={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}-set(manifest)
 assert extras<={'SHA256SUMS.json','交付校验结果.json'},extras
 s1=read(root/'metadata/STEP1_SCAN_TRAIN_7SHARDS.json');stats=read(root/'processed/TRAIN_POD_STATISTICS.json');bydm=defaultdict(list)
 for q in stats:
  assert q['training_count']>0 and q['training_mean']==q['training_sum_rt']/q['training_count']
  if q['training_count']>=100:bydm[q['dm']].append(q)
 eligible=[]
 for dm,ps in bydm.items():
  n=sum(p['training_count'] for p in ps);means=[p['training_mean'] for p in ps]
  if len(ps)>=20 and n>=40000 and max(means)/min(means)>=1.3 and max(means)<=100 and sum(p['training_sum_rt'] for p in ps)/n<=50:eligible.append((dm,n,ps))
 eligible.sort(key=lambda q:(-q[1],q[0]))
 assert [q[0] for q in eligible]==[q['dm'] for q in s1['candidate_ranking']]
 # Independent feasibility proof: greedy earliest valid cut maximizes number of positive-count segments.
 ladder=[]
 for target in [r['L_min'] for r in s1['DP_ladder']]:
  count=0
  for dm,n,ps in eligible:
   accumulator=0;segments=0
   for p in sorted(ps,key=lambda p:(p['training_mean'],p['pod'])):
    accumulator+=p['training_count']
    if accumulator>=target:segments+=1;accumulator=0
   if segments>=20:count+=1
  ladder.append(dict(L_min=target,passing_services=count))
 assert ladder==s1['DP_ladder']
 info=read(root/'DATASET_METADATA.json');assert info['formal_cases']==info['formal_instances']==0 and info['algorithm_runs_started']==0
 if info['status']=='STOPPED_TRAINING_QUALIFICATION_GATE':
  assert all(q['passing_services']<60 for q in ladder) and ladder[-1]['L_min']==1500
  assert not (root/'metadata/SELECTION_FROZEN_3D.json').exists() and not (root/'metadata/STEP2_POOLS_AND_HOLDOUT.json').exists()
  details=dict(failure_stage='training',training_DP_ladder=ladder,future_used_for_selection=False)
 else:
  s2=read(root/'metadata/STEP2_POOLS_AND_HOLDOUT.json');bad=[];minimum=10**18;total=0
  for row in s2['tiers']:
   with np.load(root/row['pool_file']) as z:
    n=len(z['rt']);assert n==row['count'];assert np.all((z['timestamp']>=1260000)&(z['timestamp']<1800000))
   total+=n;minimum=min(minimum,n)
   if n<300:bad.append((row['dm'],row['tier'],n))
  assert len(s2['tiers'])==1200 and len(bad)==len(s2['insufficient_future_tiers'])>0
  assert s2['selection_sha256']==sha(root/'metadata/SELECTION_FROZEN_3D.json')
  details=dict(failure_stage='future',future_minimum=minimum,insufficient_future_tiers=len(bad),insufficient_tiers=bad,
               training_selection_refit=False,total_future_observations=total)
 env=read(root/'metadata/STEP0_ENVIRONMENT.json');source=Path(r'E:/CCMCKP/10.28/统一/B1/数据处理/Alibaba_微服务数据_路线1跨分片去重冻结版_20261205')
 original=read(source/'SHA256SUMS.json');source_cache={}
 assert {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}-set(original)<={'SHA256SUMS.json','交付校验结果.json'}
 for rel,q in original.items():
  p=source/rel;s=p.stat();key=s.st_dev,s.st_ino,s.st_size
  if key not in source_cache:source_cache[key]=sha(p)
  assert s.st_size==q['bytes'] and source_cache[key]==q['sha256']
 assert sha(source/'SHA256SUMS.json')==env['source_manifest_sha256']
 return dict(status='VERIFIED_PRESCRIBED_GATE_FAILURE',formal_dataset_pass=False,registered_files_verified=len(manifest),
             original_source_files_unchanged=len(original),algorithm_search_runs=0,
             verification_scope='Independent eligibility and gate checks plus file integrity; no claim of a qualified six-case dataset',**details)
def verify(root):
 begin=time.monotonic();manifest=read(root/'SHA256SUMS.json');hashcache={}
 extras={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}-set(manifest)
 assert extras<={'SHA256SUMS.json','交付校验结果.json'},extras
 for i,(rel,q) in enumerate(manifest.items()):
  p=root/rel;st=p.stat();assert st.st_size==q['bytes'];key=(st.st_dev,st.st_ino,st.st_size)
  if key not in hashcache:hashcache[key]=sha(p)
  assert hashcache[key]==q['sha256'],rel
  if i%2000==0:print('HASH_VERIFIED',i,flush=True)
 env=read(root/'metadata/STEP0_ENVIRONMENT.json');assert len(env['raw_files'])==13
 for q in env['raw_files']:assert sha(root/'raw'/q['name'])==q['sha256']
 sel=read(root/'metadata/SELECTION_FROZEN_3D.json');selected=sel['selected_services'];assert len(selected)==60
 frozen=read(root/'metadata/TRAINING_POOLS_FROZEN_BEFORE_FUTURE.json')
 assert frozen['selection_sha256']==sha(root/'metadata/SELECTION_FROZEN_3D.json') and not frozen['future_raw_analysis_started']
 for rel,digest in frozen['pool_hashes'].items():assert manifest[rel]['sha256']==digest
 assert len(list((root/'processed/benchmarks').rglob('*holdout*')))==0
 parts={k:dict(ti=[],ri=[],sr=[]) for k in range(10)};training_rows=[];future_rows=[];pool_cache={};future_count=[]
 pod_tables={k:list(identifiers(root/'processed/provenance'/f'shard_{k:02d}/selected_podids.bin.gz')) for k in range(7)}
 pod_stats=defaultdict(lambda:[0,0])
 for i,c in enumerate(selected):
  assert len(c['tiers'])==20
  podsets=[set(t['pods']) for t in c['tiers']];assert len(set.union(*podsets))==sum(map(len,podsets))
  for j,tier in enumerate(c['tiers']):
   for future in [False,True]:
    folder='future_pools' if future else 'cleaned_training_pools';p=root/'processed'/folder/f'{c["dm"]}_tier{j:02d}.npz'
    with np.load(p) as z:a={key:z[key].copy() for key in z.files}
    rt,ts,sr=a['rt'],a['timestamp'],a['source_row'];n=len(rt)
    assert all(len(v)==n for v in a.values()) and np.all((rt>0)&(rt<=60000)) and rt.dtype==np.dtype('uint16')
    assert len(np.unique(sr))==n and np.array_equal(np.lexsort((sr,ts)),np.arange(n))
    sh=sr>>np.uint64(32)
    if future:
     assert n>=300 and np.all((ts>=1260000)&(ts<1800000)) and np.all((sh>=7)&(sh<=9));future_count.append(n)
     text=root/'processed/holdout_by_service'/c['dm']/f'tier_{j:02d}_holdout.txt'
     assert np.array_equal(np.loadtxt(text,ndmin=1),rt);future_rows.append(sr)
    else:
     assert n==tier['training_count']>=sel['L_large'] and np.all(ts<1260000) and np.all(sh<7)
     training_rows.append(sr);pool_cache[c['dm'],j]=dict(rt=rt,sr=sr,ts=ts)
    for k in np.unique(sh):
     mask=sh==k
     if not future:
      pi=a['pod_index'][mask];cnt=np.bincount(pi);sums=np.bincount(pi,weights=rt[mask])
      for pid in np.unique(pi):
       pk=pod_tables[int(k)][int(pid)];dm,pod=pk.split('|',1)
       assert dm==c['dm'] and pod in tier['pods']
       pod_stats[pk][0]+=int(cnt[pid]);pod_stats[pk][1]+=int(sums[pid])
     for field,values in [('ti',a['trace_index']),('ri',a['rpc_index']),('sr',sr)]:parts[int(k)][field].append(values[mask])
  if i%15==0:print('POOL_CHECK',i,flush=True)
 # Independent Pod statistics, admissibility, ordering and optimal count-balancing DP.
 declared={p['dm']+'|'+p['pod']:p for p in read(root/'processed/TRAIN_POD_STATISTICS.json')}
 for c in selected:
  pods=[p for pk,p in declared.items() if p['dm']==c['dm'] and p['training_count']>=100]
  pods.sort(key=lambda p:(p['training_mean'],p['pod']))
  assert [p['pod'] for p in pods]==[pod for t in c['tiers'] for pod in t['pods']]
  means=[]
  for p in pods:
   n,s=pod_stats[c['dm']+'|'+p['pod']];assert n==p['training_count'] and s==p['training_sum_rt']
   assert n>=100 and s/n==p['training_mean'];means.append(s/n)
  counts=[p['training_count'] for p in pods];total=sum(counts)
  assert total>=40000 and len(pods)>=20 and max(means)/min(means)>=1.3 and max(means)<=100
  assert sum(p['training_sum_rt'] for p in pods)/total<=50
  prefix=[0]
  for n in counts:prefix.append(prefix[-1]+n)
  previous={0:0}
  for pieces in range(1,21):
   current={}
   for end in range(pieces,len(counts)-(20-pieces)+1):
    possible=[cost+(20*(prefix[end]-prefix[start])-total)**2 for start,cost in previous.items() if start<end and prefix[end]-prefix[start]>=sel['L_large']]
    if possible:current[end]=min(possible)
   previous=current
  recorded=sum((20*t['training_count']-total)**2 for t in c['tiers'])
  assert previous[len(counts)]==recorded
 print('INDEPENDENT_POD_STATISTICS_AND_DP_PASS',flush=True)
 tr=np.concatenate(training_rows);fu=np.concatenate(future_rows)
 assert len(np.unique(tr))==len(tr) and len(np.unique(fu))==len(fu) and not np.intersect1d(tr,fu).size
 # Rebuild the full all-row training trace union, then verify the serialized set exactly.
 train_ids=set();shared=set()
 for k in range(7):
  values=set(identifiers(root/'processed/provenance'/f'shard_{k:02d}/traceids.bin.gz'))
  shared.update(values&train_ids);train_ids.update(values)
 count=0;previous=None
 for value in identifiers(root/'processed/train_traceids.bin'):
  assert value in train_ids and (previous is None or previous<value);previous=value;count+=1
 assert count==len(train_ids);del values
 used_trace_sets=[];exact_seen={};future_key_duplicates=0
 for k in range(10):
  ti=np.concatenate(parts[k]['ti']);ri=np.concatenate(parts[k]['ri']);sr=np.concatenate(parts[k]['sr'])
  keys=(ti.astype(np.uint64)<<np.uint64(32))|ri.astype(np.uint64);assert len(np.unique(keys))==len(keys)
  parents=np.load(root/'processed/provenance'/f'shard_{k:02d}/parent_keys.npy',mmap_mode='r')
  ix=np.searchsorted(parents,keys);valid=ix<len(parents);assert not np.any(parents[ix[valid]]==keys[valid])
  wanted=set(map(int,np.unique(ti)));trace_lookup={i:v for i,v in enumerate(identifiers(root/'processed/provenance'/f'shard_{k:02d}/traceids.bin.gz')) if i in wanted and (k>=7 or v in shared)}
  if k>=7:assert not any(v in train_ids for v in trace_lookup.values())
  used_trace_sets.append(set(trace_lookup.values()))
  # Only traceids seen in more than one shard can produce cross-shard key duplicates.
  repeat_trace=(shared if k<7 else set.union(*used_trace_sets[7:k]) if k>7 else set())
  mask=np.isin(ti,np.array([i for i,v in trace_lookup.items() if v in repeat_trace],dtype=np.uint32))
  # Keep all encountered keys for shared training traces. For future, build candidates after sets below.
  if k<7:
   positions=np.flatnonzero(mask);wanted_rpc=set(map(int,ri[positions]))
   rpc_lookup={i:v for i,v in enumerate(identifiers(root/'processed/provenance'/f'shard_{k:02d}/rpcids.bin.gz')) if i in wanted_rpc}
   for pos in positions:
    key=trace_lookup[int(ti[pos])],rpc_lookup[int(ri[pos])];assert key not in exact_seen;exact_seen[key]=int(sr[pos])
  parts[k]=dict(ti=ti,ri=ri,sr=sr,trace_lookup=trace_lookup) if k>=7 else {}
  print('EXACT_KEYS_AND_TRACE_ISOLATION',k,len(ti),flush=True)
 # Future key check with the exact shared-trace set known for all3 shards.
 shared_future=(used_trace_sets[7]&used_trace_sets[8])|(used_trace_sets[7]&used_trace_sets[9])|(used_trace_sets[8]&used_trace_sets[9]);seen={}
 for k in [7,8,9]:
  q=parts[k];mask=np.isin(q['ti'],np.array([i for i,v in q['trace_lookup'].items() if v in shared_future],dtype=np.uint32));positions=np.flatnonzero(mask)
  wanted=set(map(int,q['ri'][positions]));rpcs={i:v for i,v in enumerate(identifiers(root/'processed/provenance'/f'shard_{k:02d}/rpcids.bin.gz')) if i in wanted}
  for pos in positions:
   key=q['trace_lookup'][int(q['ti'][pos])],rpcs[int(q['ri'][pos])];assert key not in seen;seen[key]=int(q['sr'][pos])
 del train_ids,parts,used_trace_sets
 # Recreate every training sample from its own prescribed RNG prefix and its own-L costs.
 bm=read(root/'processed/benchmarks/BENCHMARK_MANIFEST.json');cases=read(root/'processed/benchmarks/CASES_ALI3D.json');assert len(bm)==3 and len(cases)==6
 previous={};sla_rows=[]
 for m,L in [(15,1000),(30,1500),(60,sel['L_large'])]:
  name=f'ALI3D_{m}_20_{L}_';d=root/'processed/benchmarks'/name;mapping=pickle.loads((d/'node_to_factor.pkl').read_bytes())
  assert mapping=={i:[j*m+i for j in range(20)] for i in range(m)};costs=np.loadtxt(d/'cost.txt');assert len(costs)==20*m
  meta=read(d/'instance_meta.json');items={q['factor_id']:q for q in meta['items']};sample={}
  with np.load(d/'sample_provenance.npz') as z:source=z['source_row'];timestamps=z['timestamp']
  for i,c in enumerate(selected[:m]):
   values=[]
   for j in range(20):
    q=pool_cache[c['dm'],j];perm=np.random.default_rng(np.random.SeedSequence([20261211,int(c['dm'].split('_')[1]),j,1])).choice(len(q['rt']),sel['L_large'],replace=False)
    ix=np.sort(perm[:L]);expected=q['rt'][ix];f=j*m+i;a=np.loadtxt(d/f'{f}_sample.txt',ndmin=1)
    assert len(a)==L and np.array_equal(a,expected) and np.array_equal(source[f],q['sr'][ix]) and np.array_equal(timestamps[f],q['ts'][ix])
    if (c['dm'],j) in previous:assert set(previous[c['dm'],j])<=set(map(int,source[f]))
    previous[c['dm'],j]=source[f].copy();sample[f]=a.astype(np.int64);values.append(a)
   scale=np.median([a.mean()+a.std(ddof=0) for a in values])
   for j,a in enumerate(values):
    noise=np.random.default_rng(np.random.SeedSequence([20261211,int(c['dm'].split('_')[1]),j,2])).uniform(.85,1.15)
    assert costs[j*m+i]==10*scale/max(1e-9,float(a.mean()+a.std(ddof=0)))*noise
  safe=[min(g,key=lambda f:(sample[f].mean()+2.33*sample[f].std(ddof=0),f)) for g in mapping.values()];cheap=[min(g,key=lambda f:(costs[f],f)) for g in mapping.values()]
  limit=meta['T_loose'];s,den=convolution_counts([sample[f] for f in safe],limit);c,denc=convolution_counts([sample[f] for f in cheap],limit);assert den==denc==L**m
  for intensity,T in [('tight',meta['T_tight']),('loose',meta['T_loose'])]:
   ps=sum(n for k,n in s.items() if k<T);pc=sum(n for k,n in c.items() if k<T)
   assert ps*200>=den*199 and pc*20<den*19
   row=next(q for q in cases if q['instance']==name and q['intensity']==intensity)
   assert row['tmax']==T and int(row['safe_exact_probability']['numerator'])==ps and int(row['cheap_exact_probability']['numerator'])==pc
   sla_rows.append(dict(instance=name,intensity=intensity,capacity=T,safe=ps/den,cheap=pc/den))
  print('INDEPENDENT_SLA_PASS',name,flush=True)
 # Rehash all registered source files without calling its historical-parent CLI.
 source=Path(env['source_baseline'].get('source_root','E:/CCMCKP/10.28/统一/B1/数据处理/Alibaba_微服务数据_路线1跨分片去重冻结版_20261205'))
 srcmanifest=read(source/'SHA256SUMS.json');scache={}
 assert {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}-set(srcmanifest)<={'SHA256SUMS.json','交付校验结果.json'}
 for rel,q in srcmanifest.items():
  p=source/rel;s=p.stat();key=s.st_dev,s.st_ino,s.st_size
  if key not in scache:scache[key]=sha(p)
  assert s.st_size==q['bytes'] and scache[key]==q['sha256']
 assert sha(source/'SHA256SUMS.json')==env['source_manifest_sha256']
 return dict(status='PASS',registered_files_verified=len(manifest),source_files_unchanged=len(srcmanifest),raw_files_verified=13,
             training_future_source_rows_disjoint=True,training_future_traceids_disjoint=True,training_global_exact_keys_unique=True,
             future_global_exact_keys_unique=True,minimum_future_observations=min(future_count),training_sample_prefix_sets_verified=True,
             column_major_mapping_verified=True,own_L_costs_verified=True,all_six_exact_SLA_gates_pass=True,cases=sla_rows,
             algorithm_runs_started=0,historical_parent_comparison='UNAVAILABLE_MISSING_OLD_DIRECTORY_DISCLOSED',elapsed_seconds=time.monotonic()-begin)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent);p.add_argument('--report',type=Path);a=p.parse_args()
 info=read(a.root/'DATASET_METADATA.json')
 result=verify(a.root) if info['formal_cases']==6 else verify_qualification_failure(a.root)
 text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
 if a.report:a.report.write_text(text,encoding='utf-8')
 print(text,flush=True)
