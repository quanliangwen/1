from pathlib import Path
import subprocess,json
W=Path(__file__).resolve().parent;HOST='junhao@10.112.162.60';R='/home/junhao/quan/parallel_test_solver/CCMKCP/work/alibaba_L_only_ablation_20261212'
assert json.loads((W/'INPUT_VALIDATION.json').read_text())['status'].startswith('PASS_');assert json.loads((W/'DEPLOYED.json').read_text())['status'].startswith('DEPLOYED');pr=json.loads((W/'PREREGISTERED.json').read_text());assert pr['status'].startswith('PREREGISTERED')
assert not (W/'LAUNCH.json').exists()
subprocess.run(['scp','-q',str(W/'PREREGISTERED.json'),str(W/'INPUT_VALIDATION.json'),HOST+':'+R+'/'],check=True)
code=r'''
from pathlib import Path
from datetime import datetime,timezone
import os,json,hashlib,subprocess,shutil
H=Path('__R__');O=H.parent/'alibaba_b1_lattice_fix_20261212';C=H/'campaign';assert not C.exists(),'No duplicate campaign'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();op=json.loads((O/'campaign/PROTOCOL.json').read_text());B=json.loads((H/'BASE_FROZEN.json').read_text());F=json.loads((H/'INPUTS_FROZEN.json').read_text());pr=json.loads((H/'PREREGISTERED.json').read_text());assert json.loads((H/'INPUT_VALIDATION.json').read_text())['status'].startswith('PASS_')
pins={}
for n,h in op['source_pins'].items():
 if n=='controller.py':continue
 assert sha(H/n)==h,n;pins[n]=h
for n in ['controller.py','INPUTS_FROZEN.json','INPUT_VALIDATION.json','PREREGISTERED.json']:pins[n]=sha(H/n)
assert sha(H/'TRAINING_FILE_SHA256.json')==F['inventory_sha256'];assert sha(H/'ANALYSIS_PLAN.json')==F['analysis_plan_sha256'];assert sha(H/'BASE_FROZEN.json')==F['base_sha256']
mem=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024;assert mem>98*2**30,mem;assert shutil.disk_usage(H).free>12*2**30
assert set(B['cpu_assignment'])<=os.sched_getaffinity(0)
P=dict(schema='B1_fixed_problem_paired_training_draw_L_ablation_v1',created_utc=datetime.now(timezone.utc).isoformat(),registered_runs=720,base_cases=6,conditions=24,repetitions=30,L_levels=[500,1000,1500,1800],repeat_unit='independent paired training draw plus common solver seed',seeds=list(range(960001,960031)),version=B['version'],binary_sha256=B['binary_sha256'],workers=30,threads=1,cpus=B['cpu_assignment'],controller_cpu=0,monitored_cpus=sorted(set(B['cpu_assignment']+[c+128 for c in B['cpu_assignment']])),resource_scope='NON_EXCLUSIVE_FIXED_AFFINITY',address_space_limit_bytes=12*2**30,rss_guard_bytes=6*2**30,wall_limit_seconds=600,search_end_seconds=598,hard_guard_seconds=599,acceptance_threshold='99/100',event='sum<T',lss_called=False,L_order=json.loads((H/'PAIRED_ORDER.json').read_text()),source_pins=pins,inventory_file='TRAINING_FILE_SHA256.json',inventory_sha256=F['inventory_sha256'],input_count=F['inventory_files'],training_archive_sha256=F['archive_sha256'],analysis_plan_sha256=F['analysis_plan_sha256'],preregistration_commit=pr['commit'],all_base_costs_and_T_fixed=True,all_inputs_sealed_before_search=True,no_future_observations_transferred=True,future_evaluation_after_all_search_and_audit=True,source_or_seed_changed_by_future=False,audit_overlaps_search=False,failed_runs_retained_no_retries=True,no_external_solutions_or_cross_run_evaluation_cache=True,preflight_available_GiB=mem/2**30,preflight_load=Path('/proc/loadavg').read_text().strip())
C.mkdir()
for name in ['runs','archives','clocks','logs','outcomes']:(C/name).mkdir()
(C/'PROTOCOL.json').write_text(json.dumps(P,indent=2)+'\n')
with (C/'controller.log').open('xb') as log:
 p=subprocess.Popen(['python3','-u',str(H/'controller.py')],cwd=H,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'),start_new_session=True)
print(json.dumps(dict(status='LAUNCHED',pid=p.pid,registered_runs=720,cpus=P['cpus'],binary_sha256=P['binary_sha256'],protocol_sha256=sha(C/'PROTOCOL.json'),preregistration_commit=pr['commit'])),flush=True)
'''.replace('__R__',R)
q=subprocess.run(['ssh','-o','BatchMode=yes',HOST,'python3 -'],input=code,capture_output=True,text=True,encoding='utf-8',timeout=90);(W/'LAUNCH_LOG.txt').write_text(q.stdout+q.stderr,encoding='utf-8');assert q.returncode==0,(q.stdout,q.stderr);(W/'LAUNCH.json').write_text(q.stdout,encoding='utf-8');print(q.stdout,flush=True)
subprocess.run(['scp','-q',HOST+':'+R+'/campaign/PROTOCOL.json',str(W/'PROTOCOL.json')],check=True)
