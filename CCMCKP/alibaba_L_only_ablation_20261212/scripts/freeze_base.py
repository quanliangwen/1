from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,shutil,subprocess
W=Path(__file__).resolve().parent;D=W.parent/'alibaba_plan2_3d_20261211_work/dataset';O=W.parent/'alibaba_b1_lattice_fix_20261212_work'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert not (W/'BASE_FROZEN.json').exists()
reg=json.loads((D/'SHA256SUMS.json').read_text(encoding='utf-8'));selection=json.loads((D/'metadata/SELECTION_FROZEN_3D.json').read_text(encoding='utf-8'));cases=json.loads((D/'processed/benchmarks/CASES_ALI3D.json').read_text(encoding='utf-8'))
anchors=[];dest=W/'base';dest.mkdir()
for m,L in [(15,1000),(30,1500),(60,1800)]:
 name=f'ALI3D_{m}_20_{L}_';src=D/'processed/benchmarks'/name;out=dest/name;out.mkdir()
 for n in ['cost.txt','node_to_factor.pkl','instance_meta.json']:
  assert sha(src/n)==reg[(src/n).relative_to(D).as_posix()]['sha256'];shutil.copy2(src/n,out/n)
 meta=json.loads((src/'instance_meta.json').read_text(encoding='utf-8'));assert meta['selected_services']==[x['dm'] for x in selection['selected_services'][:m]]
 anchors.append(dict(base_instance=name,m=m,N=20,anchor_L=L,fixed_cost_sha256=sha(out/'cost.txt'),fixed_node_map_sha256=sha(out/'node_to_factor.pkl'),selected_services=meta['selected_services'],cases=[{k:c[k] for k in ['index','instance','m','N','L','intensity','tmax','strict_event']} for c in cases if c['m']==m]))
p=json.loads((O/'PROTOCOL.json').read_text(encoding='utf-8'))
payload=dict(schema='Alibaba_fixed_problem_L_only_ablation_base_v1',created_utc=datetime.now(timezone.utc).isoformat(),dataset_registry_sha256=sha(D/'SHA256SUMS.json'),selection_sha256=sha(D/'metadata/SELECTION_FROZEN_3D.json'),base_instances=anchors,L_levels=[500,1000,1500,1800],base_cases=6,conditions=24,repetitions_per_condition=30,registered_planned_solver_runs=720,version=p['versions']['repaired'],binary_sha256=p['binary_sha256']['repaired'],cpu_assignment=[x['cpu'] for x in p['pairs']],resource_scope='NON_EXCLUSIVE_FIXED_AFFINITY',wall_limit_seconds=600,acceptance_threshold='99/100',event='sum<T',lss_called=False,training_window_ms=[0,1260000],future_window_ms=[1260000,1800000],future_evaluated_before_this_study=True,new_future_values_read_during_construction=False,only_L_changes_within_each_paired_repetition=True,cost_reestimated_at_new_L=False,T_recalibrated_at_new_L=False,service_or_tier_selection_refit=False)
(W/'BASE_FROZEN.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');shutil.copy2(O/'RESOURCES.json',W/'RESOURCES.json')
code=r'''
from pathlib import Path
import json,os,shutil
O=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_b1_lattice_fix_20261212');p=json.loads((O/'campaign/PROTOCOL.json').read_text());cpus=[x['cpu'] for x in p['pairs']]
mem=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024
print(json.dumps(dict(available_GiB=mem/2**30,free_disk_GiB=shutil.disk_usage(O.parent).free/2**30,loadavg=Path('/proc/loadavg').read_text().strip(),all_fixed_cpus_allowed=set(cpus)<=os.sched_getaffinity(0),fixed_cpus=cpus)),flush=True)
'''
r=subprocess.run(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=30);assert r.returncode==0,r.stderr;(W/'PREFLIGHT_RESOURCES.json').write_text(r.stdout,encoding='utf-8');print(r.stdout,flush=True);print('BASE_FROZEN',sha(W/'BASE_FROZEN.json'),flush=True)
