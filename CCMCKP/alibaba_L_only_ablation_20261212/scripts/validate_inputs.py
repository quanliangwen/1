from pathlib import Path
import json,hashlib,tarfile,numpy as np
W=Path(__file__).resolve().parent;D=W.parent/'alibaba_plan2_3d_20261211_work/dataset'
read=lambda n:json.loads((W/n).read_text(encoding='utf-8'))
F=read('INPUTS_FROZEN.json');B=read('BASE_FROZEN.json');M=read('TRAINING_FILE_SHA256.json');I=read('INSTANCE_INFO.json');R=read('RUN_REGISTRY.json');DM=read('DRAW_MANIFEST.json')
sha=lambda b:hashlib.sha256(b).hexdigest();h=hashlib.sha256()
with (W/F['archive']).open('rb') as f:
 for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
assert h.hexdigest()==F['archive_sha256'];draws={};pools={};seen=set();sample_files=0;observations=0;hardlinks=0
for rep in range(1,31):
 p=W/'draws'/f'draw_{rep:02d}.npz';assert sha(p.read_bytes())==DM['draw_hashes'][p.name]
 with np.load(p,allow_pickle=False) as z:draws[rep]=z['pool_indices'].copy();assert draws[rep].shape==(1200,1800)
 for row in draws[rep]:assert len(np.unique(row))==1800
with tarfile.open(W/F['archive'],'r|gz') as t:
 for m in t:
  assert m.name not in seen;seen.add(m.name)
  if m.islnk():
   assert m.name in M and m.linkname in M and M[m.name]==M[m.linkname] and m.linkname.startswith('anchors/');hardlinks+=1;continue
  assert m.isfile();b=t.extractfile(m).read()
  if m.name=='TRAINING_FILE_SHA256.json':assert sha(b)==F['inventory_sha256'];continue
  assert sha(b)==M[m.name],m.name
  if not m.name.endswith('_sample.txt'):continue
  _,name,file=m.name.split('/');q=I[name];mval=q['m'];fid=int(file.split('_')[0]);i=fid%mval;j=fid//mval;rep=q['draw_rep'];L=q['L'];dm=q['selected_services'][i];key=(dm,j)
  if key not in pools:
   p=D/'processed/cleaned_training_pools'/f'{dm}_tier{j:02d}.npz';assert sha(p.read_bytes())==DM['training_pool_hashes'][p.relative_to(D).as_posix()]
   with np.load(p,allow_pickle=False) as z:pools[key]=z['rt'].copy();assert np.all(z['timestamp']<1260000)
  a=np.fromstring(b,dtype=np.int64,sep='\n');assert len(a)==L and np.all(a>0) and np.all(a<=60000);ix=np.sort(draws[rep][i*20+j,:L]);assert np.array_equal(a,pools[key][ix]),m.name
  sample_files+=1;observations+=L
assert seen==set(M)|{'TRAINING_FILE_SHA256.json'};assert sample_files==252000 and observations==302400000 and hardlinks==720
assert len(R)==720 and len({r['identity'] for r in R})==720
for r in R:
 c=r['case'];a=next(a for a in B['base_instances'] if a['m']==c['m']);base=next(x for x in a['cases'] if x['index']==c['base_case_index']);assert c['tmax']==base['tmax'] and r['seed']==960000+r['rep'] and r['cpu']==B['cpu_assignment'][r['rep']-1]
q=dict(status='PASS_ALL_NATIVE_INPUTS_REAL_NESTED_AND_FIXED_PROBLEM',sample_files=sample_files,observations=observations,hardlinks_cost_and_node_maps=hardlinks,instances=360,solver_runs=720,draws=30,all_sample_values_reconstructed_from_frozen_training_pool_indices=True,all_draw_indices_unique_within_item=True,all_cost_and_node_bytes_identical_across_L=True,all_T_identical_across_L=True,all_inventory_hashes_verified=len(M),archive_sha256=F['archive_sha256'])
(W/'INPUT_VALIDATION.json').write_text(json.dumps(q,indent=2)+'\n');print(json.dumps(q),flush=True)
