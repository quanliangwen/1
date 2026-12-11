from common_3d import *
from collections import Counter
import gc,shutil
source_guard()

def save_provenance(k):
 dest=ROOT/'processed/provenance'/f'shard_{k:02d}';dest.mkdir(parents=True,exist_ok=True)
 for field in (['traceids','rpcids','selected_podids'] if k<7 else ['traceids','rpcids']):
  with (CACHE/f'shard_{k:02d}.{field}.bin').open('rb') as src,gzip.GzipFile(filename=str(dest/f'{field}.bin.gz'),mode='wb',mtime=0,compresslevel=1) as dst:
   for b in iter(lambda:src.read(8*1024*1024),b''):dst.write(b)
 np.save(dest/'parent_keys.npy',np.fromfile(CACHE/f'shard_{k:02d}.parents.bin',dtype='<u8'),allow_pickle=False)
 for part in ['pass1','pass2']:
  p=CACHE/f'shard_{k:02d}.{part}.json'
  if k<7 and part=='pass2':p=CACHE/f'shard_{k:02d}.pass2_all.json'
  shutil.copyfile(p,dest/f'{part}.json')

def output_pools(arrays,selected,future):
 allrows=np.concatenate(arrays);order=np.lexsort((allrows['source_row'],allrows['timestamp'],allrows['slot']));allrows=allrows[order]
 assert len(np.unique(allrows['source_row']))==len(allrows)
 counts=np.bincount(allrows['slot'],minlength=1200);edges=np.concatenate(([0],np.cumsum(counts)));report=[]
 for slot in range(1200):
  i,j=divmod(slot,20);dm=selected[i]['dm'];a=allrows[edges[slot]:edges[slot+1]];n=len(a)
  assert np.all(a['rt']>0) and np.all(a['rt']<=60000)
  if future:assert np.all(a['timestamp']>=1260000) and np.all(a['timestamp']<1800000)
  else:assert np.all(a['timestamp']<1260000) and n==selected[i]['tiers'][j]['training_count']
  folder='future_pools' if future else 'cleaned_training_pools';p=ROOT/'processed'/folder/f'{dm}_tier{j:02d}.npz'
  fields=['timestamp','rt','source_row','trace_index','rpc_index']+(['pod_index'] if 'pod_index' in a.dtype.names else [])
  np.savez_compressed(p,**{field:a[field] for field in fields})
  q=dict(dm=dm,class_i=i,tier=j,count=n,pool_file=p.relative_to(ROOT).as_posix(),pool_sha256=sha(p))
  if future:
   text=ROOT/'processed/holdout_by_service'/dm/f'tier_{j:02d}_holdout.txt';text.parent.mkdir(parents=True,exist_ok=True)
   np.savetxt(text,a['rt'],fmt='%.18e');q.update(holdout_n=n,holdout_file=text.relative_to(ROOT).as_posix(),holdout_sha256=sha(text))
  report.append(q)
  if slot%200==0:print('POOLS',folder,slot,'count',n,flush=True)
 return report

if __name__=='__main__':
 sel=read(ROOT/'metadata/SELECTION_FROZEN_3D.json');assert sel['status']=='PASS';selected=sel['selected_services']
 freeze_hash=sha(ROOT/'metadata/SELECTION_FROZEN_3D.json');mapping=ROOT/'metadata/mapping_1200.tsv'
 mapdict={}
 for i,c in enumerate(selected):
  for t in c['tiers']:
   for pod in t['pods']:mapdict[c['dm']+'|'+pod]=i*20+t['tier']
 training=[]
 for k in range(7):
  a=np.memmap(CACHE/f'candidate_{k:02d}.bin',dtype=CDT,mode='r');ps=list(ids(CACHE/f'shard_{k:02d}.selected_podids.bin'))
  ps_slot=np.array([mapdict.get(pk,-1) for pk in ps],dtype=np.int16);sl=ps_slot[a['pod_index']]
  keep=sl>=0;keep[np.load(CACHE/f'candidate_{k:02d}_removed_indices.npy')]=False
  b=np.empty(int(keep.sum()),dtype=CDT)
  for name in DT.names:b[name]=a[name][keep]
  b['pod_index']=a['pod_index'][keep]
  b['slot']=sl[keep];b.tofile(CACHE/f'training_selected_{k:02d}.bin');training.append(b);save_provenance(k)
  print('TRAIN_POOL_ROWS',k,len(b),flush=True)
 train_report=output_pools(training,selected,False);del training;gc.collect()
 assert min(q['count'] for q in train_report)>=sel['L_large']
 write(ROOT/'metadata/TRAINING_POOLS_FROZEN_BEFORE_FUTURE.json',dict(status='PASS',selection_sha256=freeze_hash,
       pool_hashes={q['pool_file']:q['pool_sha256'] for q in train_report},future_raw_analysis_started=False,
       freeze_utc=datetime.now(timezone.utc).isoformat()))
 # Only now may future archives be opened for analysis.
 future=[];future_shards=[]
 for k in [7,8,9]:
  scanner('parents',k);out=CACHE/f'future_selected_{k:02d}.bin';scanner('extract',k,mapping,out)
  a=np.fromfile(out,dtype=DT);future.append(a);save_provenance(k)
  future_shards.append(dict(shard_id=k,pass1=read(CACHE/f'shard_{k:02d}.pass1.json'),pass2=read(CACHE/f'shard_{k:02d}.pass2.json'),selected_before_global_dedup=len(a)))
 seen_traces=set();shared=set()
 for k,a in zip([7,8,9],future):
  wanted=set(map(int,np.unique(a['trace_index'])));values={v for i,v in enumerate(ids(CACHE/f'shard_{k:02d}.traceids.bin')) if i in wanted}
  shared.update(values&seen_traces);seen_traces.update(values)
 del seen_traces,values,wanted;gc.collect();seen={};removed=[]
 for idx,(k,a) in enumerate(zip([7,8,9],future)):
  ti={i:v for i,v in enumerate(ids(CACHE/f'shard_{k:02d}.traceids.bin')) if v in shared}
  ix=np.flatnonzero(np.isin(a['trace_index'],np.array(list(ti),dtype=np.uint32)))
  wanted=set(map(int,a['rpc_index'][ix]));ri={i:v for i,v in enumerate(ids(CACHE/f'shard_{k:02d}.rpcids.bin')) if i in wanted};drop=[]
  for row in ix:
   key=ti[int(a['trace_index'][row])],ri[int(a['rpc_index'][row])];sr=int(a['source_row'][row])
   event=dict(shard=k,index=int(row),source_row=sr,slot=int(a['slot'][row]),rt=int(a['rt'][row]),timestamp=int(a['timestamp'][row]))
   if key in seen:
    assert seen[key]['source_row']<sr;drop.append(int(row));removed.append(dict(traceid=key[0],rpc_id=key[1],kept=seen[key],removed=event))
   else:seen[key]=event
  keep=np.ones(len(a),dtype=bool);keep[drop]=False;future[idx]=a[keep]
  future_shards[idx]['selected_after_global_dedup']=int(keep.sum());future_shards[idx]['cross_shard_duplicates_removed']=len(drop)
 future_report=output_pools(future,selected,True);nums=np.array([q['count'] for q in future_report]);failed=[q for q in future_report if q['count']<300]
 report=dict(status='PASS' if not failed else 'FAIL_FUTURE_MINIMUM_300',training_window_ms=[0,1260000],future_window_ms=[1260000,1800000],
             training_tiers=train_report,tiers=future_report,shards=future_shards,future_cross_shard_duplicates_removed=len(removed),duplicate_records=removed,
             future_count_summary=dict(min=int(nums.min()),p05=float(np.quantile(nums,.05)),median=float(np.median(nums)),max=int(nums.max())),
             insufficient_future_tiers=failed,training_freeze_changed=False,selection_sha256=freeze_hash,solver_executed=False)
 assert sha(ROOT/'metadata/SELECTION_FROZEN_3D.json')==freeze_hash
 write(ROOT/'metadata/STEP2_POOLS_AND_HOLDOUT.json',report)
 if failed:raise SystemExit(f'FUTURE_GATE_FAILED: {len(failed)} frozen tiers below300; no training refit or benchmark construction permitted')
 write(ROOT/'metadata/FUTURE_GATE_PASSED.json',dict(status='PASS',selection_sha256=freeze_hash))
 print('STEP2_PASS','future_min',int(nums.min()),'total',int(nums.sum()),flush=True)
