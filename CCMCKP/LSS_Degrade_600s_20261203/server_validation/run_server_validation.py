import datetime, hashlib, json, os, pathlib, platform, socket, subprocess, sys, time
ROOT=pathlib.Path(__file__).resolve().parent
os.chdir(ROOT)
result_dir=ROOT/'results/server_validation_600s'
result_dir.mkdir(parents=True,exist_ok=True)
output=result_dir/'lab_3_5_30_t14_seed832273_600s.json'
cmd=[sys.executable,'run_lss_degrade.py','--instance','benchmark/benchmark/LAB_3_5_30_','--tmax','14','--seconds','600','--seed','832273','--output',str(output)]
meta=dict(hostname=socket.gethostname(),platform=platform.platform(),python=sys.version,started_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),command=cmd,wrapper_pid=os.getpid(),runner_sha256=hashlib.sha256((ROOT/'run_lss_degrade.py').read_bytes()).hexdigest(),status='running')
(result_dir/'execution.json').write_text(json.dumps(meta,indent=2))
start=time.monotonic()
env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONUNBUFFERED='1')
try:
 with (result_dir/'run.log').open('w') as log:
  done=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=630)
 meta['returncode']=done.returncode
 meta['status']='completed' if done.returncode==0 else 'failed'
except Exception as exc:
 meta['status']='failed';meta['error']=repr(exc)
finally:
 meta['wall_elapsed_s']=time.monotonic()-start
 meta['finished_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
 (result_dir/'execution.json').write_text(json.dumps(meta,indent=2))
 print(json.dumps(meta,indent=2),flush=True)
